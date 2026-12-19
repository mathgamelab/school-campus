"""Run 'python3 -B tools/check_renderer.py'. Add --smoke to render one temporary PNG."""
import copy
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import local_app

SMOKE = '--smoke' in sys.argv
if SMOKE:
    sys.argv.remove('--smoke')

SAMPLE = {
    'camera': dict(projection='orthographic', target=[0, 0, 0], yaw=.49, tilt=.72,
                   orthoWidth=240, orthoHeight=150, season='겨울', night=True),
    'edge': 960, 'site': [0, 0, 168, 116], 'field': [-22, -12, 83, 46],
    'road': [0, -50, 158, 10],
    'blocks': [[-20, 27, 84, 15, 16, 4], [42, 19, 20, 37, 12, 3], [43, -21, 27, 21, 10, 2]],
    'trees': [[15, 50, 3], [-6, -42, 3], [60, -35, 3]]
}


class Tests(unittest.TestCase):
    def test_project_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve() / '가상 캠퍼스'
            for page in ['index.html', 'school/index.html', 'school/v2/index.html']:
                engine = local_app.Renderer(None, project / page)
                self.assertEqual(engine.output, project / '렌더링')
            other = project / '다른 학교'
            self.assertEqual(local_app.render_folder(other / 'index.html'), other / '렌더링')
            self.assertEqual(local_app.Renderer(None).output, local_app.HERE.parent / '렌더링')

    def test_camera(self):
        cfg = local_app.validate(SAMPLE)
        self.assertEqual(cfg['size'], [960, 600])
        self.assertEqual(cfg['scale'], 240)
        self.assertEqual(cfg['season'], 3)
        self.assertTrue(cfg['night'])
        portrait = copy.deepcopy(SAMPLE)
        portrait['camera'].update(orthoWidth=150, orthoHeight=240)
        self.assertEqual(local_app.validate(portrait)['size'], [600, 960])

    def test_large_render(self):
        for edge in (3840, 7680):
            self.assertRaises(ValueError, local_app.validate, dict(SAMPLE, edge=edge))
            scene = local_app.validate(dict(SAMPLE, edge=edge, confirmed=True))
            self.assertEqual(scene['size'], [edge, edge * 5 // 8])

    def test_untrusted_values(self):
        for change in [dict(edge=10000), dict(field=[0, 0, -1, 0]), dict(blocks=[[0, 0, 8, 8, 20, 0]]),
                       dict(trees=[[0, 0, float('nan')]]), dict(blocks=SAMPLE['blocks'] * 100)]:
            self.assertRaises(ValueError, local_app.validate, dict(SAMPLE, **change))
        self.assertNotIn('output', local_app.validate(dict(SAMPLE, output='unknown.png')))

    @unittest.skipUnless(SMOKE, 'Use --smoke with Blender 4.5 or newer')
    def test_render(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            engine = local_app.Renderer(local_app.find_blender(), project / 'school' / 'index.html')
            self.assertIsNotNone(engine.blender)
            self.assertEqual(engine.output, project / '렌더링')
            try:
                self.assertTrue(engine.start(local_app.validate(SAMPLE)))
                engine.worker.join(timeout=180)
                self.assertEqual(engine.state, 'done')
                with (engine.output / engine.filename).open('rb') as f:
                    header = f.read(24)
                self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n')
                self.assertEqual(struct.unpack('>II', header[16:]), (960, 600))
            finally:
                engine.cancel()
                if engine.worker:
                    engine.worker.join()


if __name__ == '__main__':
    unittest.main()
