"""Offline test for the exact example in docs/setup.md and a separate web build."""
from pathlib import Path
import json
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from create import build
from export_web import export


class Project(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.local = Path(folder.name)/'school/index.html'
        self.web = Path(folder.name)/'web-v1'
        guide = (ROOT/'docs/setup.md').read_text(encoding='utf-8')
        self.data = json.loads(guide.split('```json\n')[1].split('```')[0])
        # Keep these offline fixtures independent of the computer's Blender installation.
        def write_fixture(args, **kwargs):
            Path(args[-1]).write_bytes(b'fixture')
        for mock in (patch('create.find_blender', return_value='blender'),
                     patch('create.subprocess.run', side_effect=write_fixture)):
            mock.start()
            self.addCleanup(mock.stop)

    def test_school(self):
        app = build(self.data, self.local)
        public = export(app, self.web)
        html = public.read_text(encoding='utf-8')
        self.assertIn(self.data['name'], html)
        self.assertNotIn('가온별고등학교', html)
        self.assertIn('템플릿 © @행복한윤쌤', html)
        self.assertIn('시점 고정', app.read_text(encoding='utf-8'))
        self.assertIn('Blender 정밀 렌더 시작하기', app.read_text(encoding='utf-8'))
        self.assertIn('"surroundings"', html)
        self.assertNotIn('launchHelp', html)
        self.assertNotIn('renderOpen', html)
        self.assertFalse(re.search('사진 등록|시점 고정|업로드하기|렌더|indexedDB|127.0.0.1', html))
        self.assertEqual(list(self.web.iterdir()), [public])
        with self.assertRaises(FileExistsError):
            build(self.data, self.local)
        with self.assertRaises(ValueError):
            export(app, self.web)

    def test_public_input_fields(self):
        self.data['name'] = '연습학교 </script>'
        self.data['internalMemo'] = 'PRIVATE_NOT_FOR_PUBLICATION'
        self.data['surroundings']['memo'] = 'PRIVATE_NOT_FOR_PUBLICATION'
        page = build(self.data, self.local).read_text(encoding='utf-8')
        self.assertIn(r'연습학교 \u003c/script>', page)
        self.assertNotIn('PRIVATE_NOT_FOR_PUBLICATION', page)

    def test_unsurveyed_background(self):
        del self.data['surroundings']
        html = build(self.data, self.local).read_text(encoding='utf-8')
        site = json.loads(html.split('const SITE = ')[1].split(';\n</script>')[0])
        self.assertEqual(site['blocks'], self.data['blocks'])
        outer = site['surroundings']
        self.assertTrue(outer['provisional'])
        self.assertTrue(outer['trees'])
        self.assertFalse(outer['buildings'])
        self.assertEqual(len(outer['roads']), 2)

    def test_invalid_road(self):
        self.data['surroundings']['roads'] = [[0, 0, 0, 0, 10]]
        with self.assertRaises(ValueError):
            build(self.data, self.local)

    def test_data_validation(self):
        with self.assertRaises(ValueError):
            build(self.data, ROOT/'school'/'index.html')
        self.data['field'][2] = -1
        with self.assertRaises(ValueError):
            build(self.data, self.local)
        self.assertFalse(self.local.exists())

    def test_offline_copy(self):
        fallback = (ROOT/'START.md').read_text(encoding='utf-8')
        code = fallback.split('```html\n')[-1].split('\n```')[0]
        self.assertEqual(code.strip(), (ROOT/'template/index.html').read_text(encoding='utf-8').strip())
        for path in [ROOT/'README.md', ROOT/'AGENTS.md', *(ROOT/'docs').glob('*.md')]:
            for href in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
                if not href.startswith('https://'):
                    self.assertTrue((path.parent / href).exists(), href)


if __name__ == '__main__':
    unittest.main()
