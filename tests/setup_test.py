"""Offline checks. From the repository root run python3 -B tests/setup_test.py."""
import contextlib
import hashlib
from http.client import IncompleteRead
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import zipfile

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
import local_app
import setup

VERSION = '4.5.17'
WINDOWS = 'blender-4.5.17-windows-x64'
LISTING = b'<a href="blender-4.5.17.sha256">17</a><a href="blender-4.5.9.sha256">9</a>'


def response(data):
    obj = io.BytesIO(data)
    obj.url = setup.BASE
    return obj


def archive_bytes(*entries):
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, 'w') as archive:
        for name in entries:
            archive.writestr(name, b'placeholder')
    return memory.getvalue()


class SetupTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        stack.enter_context(patch.dict(os.environ, {'LOCALAPPDATA': str(self.home), 'BLENDER_PATH': ''}))
        stack.enter_context(patch.object(Path, 'home', return_value=self.home))
        stack.enter_context(patch.object(setup.platform, 'system', return_value='Windows'))
        stack.enter_context(patch.object(setup.platform, 'machine', return_value='AMD64'))
        stack.enter_context(patch.object(setup.shutil, 'disk_usage', return_value=SimpleNamespace(free=20 * 1024**3)))
        stack.enter_context(patch.object(setup.shutil, 'which', return_value=None))
        # Even a failed test may not download, install or launch anything.
        self.network = stack.enter_context(patch.object(setup.urllib.request, 'urlopen',
                                                       side_effect=AssertionError('Unexpected network request')))
        self.run = stack.enter_context(patch.object(subprocess, 'run'))
        self.launch = stack.enter_context(patch.object(subprocess, 'call', return_value=0))
        self.version = stack.enter_context(patch.object(subprocess, 'check_output',
                                                       return_value=b'Blender 4.5.17 LTS\n'))

    def command(self, *args):
        with patch.object(sys, 'argv', ['setup.py', *args]):
            return setup.main()

    def fake_release(self, contents, checksum=None):
        digest = checksum or hashlib.sha256(contents).hexdigest()
        manifest = ('0' * 64 + '  unrelated.zip\r\n' + digest.upper() +
                    ' *' + WINDOWS + '.zip\r\n').encode()
        self.network.side_effect = [response(LISTING), response(manifest), response(contents)]

    def test_existing_blender_launches_selected_html_without_install(self):
        exe = self.home / 'Blender'
        exe.touch()
        os.environ['BLENDER_PATH'] = str(exe)
        page = self.home / '학교 모델' / 'index.html'
        self.assertEqual(self.command('--install', '--launch', '--index', str(page)), 0)
        self.network.assert_not_called()
        self.run.assert_not_called()
        self.launch.assert_called_once_with([sys.executable, str(TOOLS / 'local_app.py'), '--index', str(page)])
        self.assertEqual(self.version.call_args[0][0], [str(exe), '--version'])

    def test_older_program_is_kept_and_child_uses_new_executable(self):
        old = self.home / 'old-blender'
        old.write_bytes(b'keep')
        os.environ['BLENDER_PATH'] = str(old)
        self.fake_release(archive_bytes(WINDOWS + '/blender.exe'))
        exe = self.home / 'SchoolCampus' / WINDOWS / 'blender.exe'
        self.version.side_effect = lambda argv, **kwargs: b'Blender 4.5.17' if argv[0] == str(exe) else b'Blender 4.4.0'
        self.assertEqual(self.command('--install', '--launch'), 0)
        self.launch.assert_called_once()
        self.assertEqual(os.environ['BLENDER_PATH'], str(exe))
        self.assertEqual(old.read_bytes(), b'keep')

    def test_unsupported_system_without_blender_stops_before_launch(self):
        with patch.object(setup.platform, 'system', return_value='Linux'), patch.object(setup, 'find_blender', return_value=None):
            self.assertEqual(self.command('--install'), 1)
            self.assertEqual(self.command('--install', '--launch'), 1)
        self.network.assert_not_called()
        self.launch.assert_not_called()

    def test_incomplete_response_stops_before_launch(self):
        self.network.side_effect = IncompleteRead(b'')
        with patch.object(setup, 'find_blender', return_value=None):
            self.assertEqual(self.command('--install', '--launch'), 1)
        self.launch.assert_not_called()
        self.assertFalse((self.home / 'SchoolCampus').exists())

    def test_architecture(self):
        self.assertEqual(setup.package('Windows', 'AMD64'), ('windows-x64.zip', self.home / 'SchoolCampus'))
        self.assertEqual(setup.package('Windows', 'aarch64')[0], 'windows-arm64.zip')
        self.assertEqual(setup.package('Darwin', 'arm64'), ('macos-arm64.dmg', self.home / 'Applications'))
        self.assertEqual(setup.package('Darwin', 'x86_64')[0], 'macos-x64.dmg')
        with self.assertRaises(ValueError):
            setup.package('Windows', 'x86')

    def test_latest_release_uses_numeric_order_and_exact_checksum(self):
        self.fake_release(b'demo')
        self.assertEqual(setup.release('windows-x64.zip'),
                         (VERSION, WINDOWS + '.zip', hashlib.sha256(b'demo').hexdigest()))
        urls = [call[0][0].full_url for call in self.network.call_args_list]
        self.assertEqual(urls, [setup.BASE, setup.BASE + 'blender-4.5.17.sha256'])

    def test_missing_platform_checksum_fails_closed(self):
        self.fake_release(b'demo')
        with self.assertRaises(ValueError):
            setup.release('macos-arm64.dmg')
        self.assertEqual(self.network.call_count, 2)

    def test_mismatched_archive_digest_prevents_extraction(self):
        self.fake_release(b'bad file', 'a' * 64)
        with patch.object(setup, 'unpack_windows') as unpack:
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                setup.install()
            unpack.assert_not_called()
        self.assertEqual(list((self.home / 'SchoolCampus').iterdir()), [])

    def test_windows_extraction_and_local_discovery(self):
        self.fake_release(archive_bytes(WINDOWS + '/blender.exe', WINDOWS + '/data/example.txt'))
        exe = setup.install()
        self.assertEqual(exe, self.home / 'SchoolCampus' / WINDOWS / 'blender.exe')
        self.assertTrue((exe.parent / 'data' / 'example.txt').is_file())
        with patch.object(local_app, 'os', SimpleNamespace(name='nt', environ=os.environ)):
            self.assertEqual(local_app.find_blender(), str(exe))

    def test_checks_space_again_before_extraction(self):
        self.fake_release(archive_bytes(WINDOWS + '/blender.exe'))
        free = [SimpleNamespace(free=6 * 1024**3), SimpleNamespace(free=1024)]
        with patch.object(setup.shutil, 'disk_usage', side_effect=free):
            with self.assertRaises(OSError):
                setup.install()
        self.assertEqual(list((self.home / 'SchoolCampus').iterdir()), [])

    def test_rejects_unexpected_paths_before_extracting(self):
        archive = self.home / (WINDOWS + '.zip')
        for entry in ('other/blender.exe', WINDOWS + '/../elsewhere', WINDOWS + '/C:/other',
                      WINDOWS + '/sub\\file'):
            with self.subTest(entry=entry):
                archive.write_bytes(archive_bytes(WINDOWS + '/blender.exe', entry))
                with self.assertRaises(ValueError):
                    setup.unpack_windows(archive, self.home)
                self.assertFalse((self.home / WINDOWS).exists())

    def test_preserves_existing_folder(self):
        original = self.home / 'SchoolCampus' / WINDOWS
        original.mkdir(parents=True)
        (original / 'note').write_bytes(b'keep')
        self.fake_release(b'demo')
        with self.assertRaises(FileExistsError):
            setup.install()
        self.assertEqual((original / 'note').read_bytes(), b'keep')
        self.assertEqual(self.network.call_count, 2)

    def test_mac_unmounts_when_assessment_fails(self):
        self.run.side_effect = [None, subprocess.CalledProcessError(1, 'spctl'), None]
        with self.assertRaises(subprocess.CalledProcessError):
            setup.unpack_mac(self.home / 'test.dmg', self.home)
        calls = [call[0][0][:2] for call in self.run.call_args_list]
        self.assertEqual(calls, [['/usr/bin/hdiutil', 'attach'], ['/usr/sbin/spctl', '--assess'],
                                 ['/usr/bin/hdiutil', 'detach']])

    def test_mac_mock_install_matches_local_discovery(self):
        app = self.home / 'Applications' / 'Blender-4.5.17.app'
        archive = 'blender-4.5.17-macos-arm64.dmg'
        digest = hashlib.sha256(b'fake').hexdigest()
        manifest = (digest + '  ' + archive).encode()
        self.network.side_effect = [response(LISTING), response(manifest), response(b'fake')]
        def mock_copy(argv, **kwargs):
            if argv[0] == '/usr/bin/ditto':
                folder = Path(argv[-1]) / 'Contents' / 'MacOS'
                folder.mkdir(parents=True)
                (folder / 'Blender').touch()
        self.run.side_effect = mock_copy
        with patch.object(setup.platform, 'system', return_value='Darwin'), patch.object(setup.platform, 'machine', return_value='arm64'):
            exe = setup.install()
        self.assertEqual(exe, app / 'Contents' / 'MacOS' / 'Blender')
        # Ignore system-wide installations on the machine running the tests.
        self.version.side_effect = lambda argv, **kwargs: b'Blender 4.5.17' if argv[0] == str(exe) else b''
        with patch.object(local_app, 'os', SimpleNamespace(name='posix', environ=os.environ)):
            self.assertEqual(local_app.find_blender(), str(exe))


if __name__ == '__main__':
    unittest.main()
