"""Check for Blender. With --install, add Blender 4.5 LTS for this user only."""
import argparse
import hashlib
from http.client import HTTPException
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from local_app import find_blender

BASE = 'https://download.blender.org/release/Blender4.5/'


def package(system, machine):
    arch = {'amd64': 'x64', 'x86_64': 'x64', 'arm64': 'arm64', 'aarch64': 'arm64'}.get(machine.lower())
    if system not in ('Darwin', 'Windows') or not arch:
        raise ValueError('자동 설치는 macOS와 Windows의 x64, ARM64에서 지원합니다.')
    if system == 'Darwin':
        return f'macos-{arch}.dmg', Path.home()/'Applications'
    return f'windows-{arch}.zip', Path(os.environ.get('LOCALAPPDATA', Path.home()/'AppData'/'Local'))/'SchoolCampus'


def read(name='', destination=None):
    request = urllib.request.Request(BASE + name, headers={'User-Agent': 'SchoolCampus-Setup/3'})
    with urllib.request.urlopen(request, timeout=90) as response:
        if not response.url.startswith('https://'):
            raise ValueError('HTTPS로 연결할 수 없습니다.')
        if destination is None:
            return response.read(1024 * 1024).decode('utf-8')
        checksum = hashlib.sha256()
        with destination.open('xb') as file:
            for chunk in iter(lambda: response.read(1024 * 1024), b''):
                checksum.update(chunk)
                file.write(chunk)
        return checksum.hexdigest()


def release(suffix):
    listing = read()
    versions = re.findall(r'href="blender-4\.5\.(\d+)\.sha256"', listing)
    if not versions:
        raise ValueError('공식 버전 목록을 확인할 수 없습니다.')
    version = '4.5.' + str(max(map(int, versions)))
    filename = f'blender-{version}-{suffix}'
    manifest = read('blender-' + version + '.sha256')
    line = re.search(r'^([a-fA-F0-9]{64})[ \t]+\*?' + re.escape(filename) + r'\r?$', manifest, re.M)
    if not line:
        raise ValueError('이 기기에 맞는 공식 체크섬을 찾지 못했습니다.')
    return version, filename, line.group(1).lower()


def unpack_windows(archive, stage):
    top = archive.stem
    with zipfile.ZipFile(archive) as src:
        total = 0
        for item in src.infolist():
            name = item.filename
            path = PurePosixPath(name)
            total += item.file_size
            if (not path.parts or path.parts[0] != top or '..' in path.parts or
                    '\\' in name or ':' in name or total > 6 * 1024**3):
                raise ValueError('압축 파일 구조를 확인하세요.')
        if shutil.disk_usage(stage).free < total + 256 * 1024**2:
            raise OSError('압축을 풀 디스크 공간이 부족합니다.')
        src.extractall(stage)
    if not (stage/top/'blender.exe').is_file():
        raise ValueError('압축 파일에 Blender가 없습니다.')
    return stage/top


def unpack_mac(archive, stage):
    mount = stage/'volume'
    mount.mkdir()
    subprocess.run(['/usr/bin/hdiutil', 'attach', '-readonly', '-nobrowse', '-mountpoint',
                    str(mount), str(archive)], check=True)
    try:
        app = mount/'Blender.app'
        subprocess.run(['/usr/sbin/spctl', '--assess', '--type', 'execute', str(app)], check=True)
        subprocess.run(['/usr/bin/ditto', str(app), str(stage/'Blender.app')], check=True)
    finally:
        subprocess.run(['/usr/bin/hdiutil', 'detach', str(mount)], check=True)
    return stage/'Blender.app'


def install():
    suffix, folder = package(platform.system(), platform.machine())
    version, name, digest = release(suffix)
    folder.mkdir(parents=True, exist_ok=True)
    mac = suffix.endswith('dmg')
    target = folder/(f'Blender-{version}.app' if mac else Path(name).stem)
    if target.exists() or target.is_symlink():
        raise FileExistsError(f'기존 설치를 유지합니다. {target}')
    if shutil.disk_usage(folder).free < 4 * 1024**3:
        raise OSError('설치 전 디스크 여유 공간을 4 GiB 이상 확보해 주세요.')
    print('Blender 공식 파일을 받습니다.', BASE + name, flush=True)
    with tempfile.TemporaryDirectory(prefix='.campus-', dir=folder) as temp:
        stage = Path(temp)
        archive = stage/name
        if read(name, archive) != digest:
            raise ValueError('다운로드 파일의 SHA-256이 공식 목록과 다릅니다. 설치를 중단합니다.')
        source = unpack_mac(archive, stage) if mac else unpack_windows(archive, stage)
        source.rename(target)
    return target/'Contents'/'MacOS'/'Blender' if mac else target/'blender.exe'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', help='기존 버전이 없으면 사용자 폴더에 설치')
    parser.add_argument('--launch', action='store_true', help='점검 후 로컬 앱 열기')
    parser.add_argument('--index', type=Path, help='다른 학교의 index.html 경로')
    parser.add_argument('--guide', type=Path, help='로컬 앱에 연결할 좌표 포함 촬영 지시서')
    args = parser.parse_args()
    if args.guide and not (args.launch and args.index):
        parser.error('--guide는 --launch 및 학교별 --index와 함께 사용하세요.')
    blender = find_blender()
    if not blender and args.install:
        try:
            os.environ['BLENDER_PATH'] = str(install())
            blender = find_blender()
        except (OSError, ValueError, HTTPException, subprocess.SubprocessError, zipfile.BadZipFile) as e:
            print('자동 설치를 마치지 못했습니다.', e, file=sys.stderr)
    if not blender:
        print('학교 모델 제작에는 Blender 4.5 이상이 필요합니다. '
              'tools/setup.py --install로 설치하거나 BLENDER_PATH에 실행 파일을 지정하세요.',
              file=sys.stderr)
        return 1
    print('Blender 모델 제작 준비 완료', blender, flush=True)
    if args.launch:
        cmd = [sys.executable, str(Path(__file__).with_name('local_app.py'))]
        if args.index:
            cmd.extend(['--index', str(args.index)])
        if args.guide:
            cmd.extend(['--guide', str(args.guide)])
        return subprocess.call(cmd)
    return 0


if __name__ == '__main__':
    sys.exit(main())
