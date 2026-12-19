"""Serve just the campus app on loopback and run a single local Blender job."""
import argparse
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from landscape import surroundings
from photo_guide import load_for_school
from surfaces import surfaces

HERE = Path(__file__).resolve().parent
TOKEN = secrets.token_hex(32)


def render_folder(index):
    # Anchor to the selected project even when the launcher runs from another directory.
    folder = Path(index).resolve().parent
    if folder == HERE.parent / 'template':
        folder = HERE.parent
    elif folder.name == 'school':
        folder = folder.parent
    elif folder.parent.name == 'school' and re.fullmatch(r'v[0-9]+', folder.name):
        folder = folder.parent.parent
    return folder / '렌더링'


def find_blender():
    candidates = [os.environ.get('BLENDER_PATH'), shutil.which('blender')]
    if os.name == 'nt':
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'SchoolCampus'
        candidates.extend(sorted(base.glob('blender-4.5.*-windows-*/blender.exe'), reverse=True))
        base = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Blender Foundation'
        candidates.extend(sorted(base.glob('Blender */blender.exe'), reverse=True))
    else:
        for base in (Path('/Applications'), Path.home() / 'Applications'):
            candidates.extend(sorted(base.glob('Blender*.app/Contents/MacOS/Blender'), reverse=True))
    for path in candidates:
        if not path or not Path(path).is_absolute() or not Path(path).is_file():
            continue
        try:
            version = subprocess.check_output([str(path), '--version'], timeout=10,
                                              stderr=subprocess.DEVNULL)
            match = re.search(rb'Blender (\d+)\.(\d+)', version)
            if match and tuple(map(int, match.groups())) >= (4, 5):
                return str(path)
        except (OSError, subprocess.SubprocessError):
            continue


def validate(data):
    # Only numeric geometry and approved surfaces. No paths, labels or code.
    def check(value):
        if not value:
            raise ValueError

    def number(n, low=-10000, high=10000):
        check(type(n) in (float, int) and math.isfinite(n) and low <= n <= high)
        return n

    def coords(row, length):
        check(type(row) is list and len(row) == length)
        return [number(n) for n in row]

    def rect(row):
        x, y, w, h = coords(row, 4)
        return [x, y, number(w, .5, 3000), number(h, .5, 3000)]

    c = data['camera']
    check(c['projection'] == 'orthographic' and type(c['night']) is bool)
    season = ['봄', '여름', '가을', '겨울'].index(c['season'])
    w, h = number(c['orthoWidth'], .1, 50000), number(c['orthoHeight'], .1, 50000)
    edge = data['edge']
    check(type(edge) is int and edge in (960, 1920, 3840, 7680))
    check(edge < 3840 or data.get('confirmed') is True)
    check(.1 <= w / h <= 10)
    blocks = []
    cells = 0
    check(type(data['blocks']) is list and type(data['trees']) is list)
    for row in data['blocks']:
        check(type(row) is list and len(row) == 6)
        x, y, width, depth = rect(row[:4])
        height, floors = number(row[4], .5, 300), number(row[5], 1, 60)
        check(type(floors) is int)
        cells += int((width + depth + 6) * floors)
        check(cells <= 40000 and len(blocks) < 150)
        blocks.append([x, y, width, depth, height, floors])
    trees = [coords(t, 3) for t in data['trees']]
    check(len(trees) <= 500 and all(.1 <= t[2] <= 20 for t in trees))
    site, target = rect(data['site']), coords(c['target'], 3)
    extent = max(2000, math.dist(site[:2], target[:2]) + math.hypot(*site[2:]) + abs(target[2]) + 500)
    return dict(blocks=blocks, trees=trees, field=rect(data['field']), road=rect(data['road']),
                materials=surfaces(data.get('materials'), len(blocks)),
                surroundings=surroundings(data.get('surroundings'), site, data['road']),
                site=site, target=target, distance=extent, yaw=number(c['yaw'], -1e8, 1e8),
                tilt=number(c['tilt'], .01, 1.57), scale=max(w, h), night=c['night'], season=season,
                size=[round(edge * dim / max(w, h)) for dim in (w, h)])


class Renderer:
    def __init__(self, blender, index=HERE.parent / "template" / "index.html"):
        self.output = render_folder(index)
        self.blender = blender
        self.lock = threading.RLock()
        self.process = None
        self.worker = None
        self.state = 'idle' if blender else 'missing'
        self.filename = ''

    def start(self, scene):
        with self.lock:
            if not self.blender or self.state in ('running', 'stopping'):
                return False
            self.state, self.filename = 'running', ''
            self.worker = threading.Thread(target=self.render, args=(scene,))
            self.worker.start()
            return True

    def render(self, scene):
        result = 'error'
        name = ''
        try:
            self.output.mkdir(mode=0o700, parents=True, exist_ok=True)
            if shutil.disk_usage(self.output).free < 512 * 1024**2:
                result = 'full'
                return
            with tempfile.TemporaryDirectory(dir=self.output) as folder:
                dest = Path(folder) / 'render.png'
                config = Path(folder) / 'scene.json'
                config.write_text(json.dumps(scene), encoding='utf-8')
                with self.lock:
                    if self.state == 'stopping':
                        return
                    self.process = subprocess.Popen(
                        [self.blender, '--background', '--factory-startup', '--disable-autoexec',
                         '--python-exit-code', '1', '--python', str(HERE / 'blender_scene.py'),
                         '--', str(config), str(dest)], cwd=folder, stdin=subprocess.DEVNULL)
                if self.process.wait() == 0 and dest.is_file():
                    with self.lock:
                        if self.state == 'stopping':
                            return
                        name = datetime.now().strftime('Campus-%Y%m%d-%H%M%S-') + secrets.token_hex(3) + '.png'
                        dest.replace(self.output / name)
                        result = 'done'
        except OSError as exc:
            print('렌더 저장 또는 실행 오류', exc)
        finally:
            with self.lock:
                self.process = None
                if result == 'done':
                    self.filename, self.state = name, result
                else:
                    self.state = 'cancelled' if self.state == 'stopping' else result

    def cancel(self):
        with self.lock:
            if self.state != 'running':
                return
            self.state = 'stopping'
            process = self.process
        if process and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
            except ProcessLookupError:
                pass


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Avoid retaining requests or their paths in a terminal log.
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def reply(self, status, body=b'', kind='application/json', disposition=None):
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; "
                         "style-src 'unsafe-inline'; connect-src 'self'; img-src data: blob:; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Type', kind if disposition else kind + '; charset=utf-8')
        if disposition:
            self.send_header('Content-Disposition', disposition + '; filename="guide.pdf"')
            self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') != self.server.host:
            return self.reply(403)
        if self.server.guide:
            prefix, pdf = self.server.guide
            if self.path in (prefix+'/guide.pdf', prefix+'/save/guide.pdf'):
                return self.reply(200, pdf, 'application/pdf',
                                  'attachment' if self.path == prefix+'/save/guide.pdf' else 'inline')
        if self.path not in ('/', '/index.html'):
            return self.reply(404)
        html = self.server.guide_html if self.server.guide else self.server.index.read_text(encoding='utf-8')
        panel = (HERE / 'render-panel.js').read_text(encoding='utf-8').replace('__LOCAL_KEY__', TOKEN)
        html = html.replace('</body>', '<script>' + panel + '</script></body>')
        self.reply(200, html.encode(), 'text/html')

    def do_POST(self):
        if (self.headers.get('Host') != self.server.host or
                self.headers.get('Origin') != 'http://' + self.server.host or
                self.headers.get('X-Campus') != TOKEN or
                self.headers.get_content_type() != 'application/json'):
            return self.reply(403)
        engine = self.server.engine
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 256 * 1024:
                return self.reply(413)
            payload = json.loads(self.rfile.read(length))
            if self.path == '/render':
                if not engine.start(validate(payload)):
                    return self.reply(409)
            elif self.path == '/cancel':
                engine.cancel()
            elif self.path != '/status':
                return self.reply(404)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError, OverflowError, RecursionError):
            return self.reply(400)
        with engine.lock:
            status = dict(state=engine.state, file=engine.filename, folder=str(engine.output),
                          path=str(engine.output / engine.filename) if engine.filename else "")
        self.reply(200, json.dumps(status).encode())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--index', type=Path, default=HERE.parent / 'template' / 'index.html')
    parser.add_argument('--guide', type=Path, help='이 학교의 guide-camera.pdf')
    args = parser.parse_args()
    if not args.index.is_file() or args.index.suffix.lower() != '.html':
        parser.error('가상 캠퍼스 HTML 경로를 확인하세요.')
    guide = guide_html = None
    if args.guide:
        try:
            html = args.index.read_text(encoding='utf-8')
            pdf, coords = load_for_school(args.guide, html)
            marker = '<!-- LOCAL_BEGIN -->'
            if marker not in html or 'id="guideViewPlan"' not in html:
                parser.error('촬영 구도 보기를 지원하는 최신 템플릿의 학교별 로컬 앱을 지정하세요.')
            prefix = '/guide/' + secrets.token_hex(20)
            guide = (prefix, pdf)
            payload = json.dumps(dict(prefix=prefix, plan=coords, size=len(pdf))).replace('<', r'\u003c')
            # Bind one immutable school/plan/print snapshot until the server restarts.
            tag = '<script type="application/json" id="campusPlan">' + payload + '</script>'
            guide_html = html.replace(marker, marker + tag, 1)
        except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
            parser.error(f'촬영 지시서를 연결하지 못했습니다. {exc}')
    engine = Renderer(find_blender(), args.index)
    print('정밀 렌더 저장 폴더', engine.output, flush=True)
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as http:
        http.host = '127.0.0.1:' + str(http.server_port)
        http.engine, http.index = engine, args.index
        http.guide, http.guide_html = guide, guide_html
        url = 'http://' + http.host + '/'
        print(url, '종료 Ctrl+C', engine.blender or 'Blender 4.5 이상을 설치하고 다시 실행하세요.', flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            engine.cancel()
            if engine.worker:
                engine.worker.join()


if __name__ == '__main__':
    main()
