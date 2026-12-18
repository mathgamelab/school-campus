"""Create the editable Blender campus first, then its offline viewer."""
from pathlib import Path
import argparse
import json
import math
import os
import shlex
import sys
import shutil
import subprocess
import tempfile

from local_app import find_blender, validate

TEMPLATE = Path(__file__).resolve().parents[1] / 'template' / 'index.html'
SCENE = Path(__file__).resolve().with_name('blender_scene.py')


def model_data(site):
    """Use the same metre coordinates, planting pattern and summer view as the template."""
    blocks = [b[1:7] for b in site['blocks']]
    road, field = site['road'], site['field']
    bounds = [field, road, *(b[:4] for b in blocks)]
    left = min(x-w/2 for x, y, w, d in bounds)-5
    right = max(x+w/2 for x, y, w, d in bounds)+5
    bottom = min(y-d/2 for x, y, w, d in bounds)-3
    top = max(y+d/2 for x, y, w, d in bounds)+11
    width, depth = right-left, top-bottom
    cx, cy = (left+right)/2, (bottom+top)/2
    trees = []

    def plant(x, y):
        if not any(abs(i-x) < w/2+2.5 and abs(j-y) < d/2+2.5 for i, j, w, d in bounds):
            trees.append([x, y, 3.2+.6*math.cos(x*.23+y*.7)])

    rx, ry, rw, rt = road
    x = left+7
    while x < right-4:
        if abs(x-(rx+rw*.155)) > 7:
            plant(x, ry+rt/2+4.4)
        plant(x, top-4.5)
        x += max(7.5, width/34)
    for x in (left+4.2, right-4.2):
        y = bottom+9
        while y < top-9:
            plant(x, y)
            y += max(8, depth/27)

    span = math.hypot(width, depth) + max(b[4] for b in blocks)
    camera = dict(projection='orthographic', target=[cx, cy, 0], yaw=.49, tilt=.72,
                  orthoWidth=span*1.6, orthoHeight=span, season='여름', night=False)
    data = validate(dict(camera=camera, edge=1920, field=field, road=road, trees=trees,
                         surroundings=site.get('surroundings'), materials=site.get('materials'),
                         blocks=blocks, site=[cx, cy, width, depth]))
    data['names'] = [row[0] for row in site['blocks']]
    data['school'] = site['name']
    return data


def model_path(destination):
    return destination.with_name('campus.blend') if destination.stem.lower() == 'index' else destination.with_suffix('.blend')


def save_model(scene, output):
    blender = find_blender()
    if not blender:
        raise RuntimeError('Blender 4.5 이상이 필요합니다. tools/setup.py --install을 먼저 실행하세요.')
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        source, draft = Path(folder)/'scene.json', Path(folder)/'campus.blend'
        source.write_text(json.dumps(scene), encoding='utf-8')
        subprocess.run([blender, '--background', '--factory-startup', '--disable-autoexec',
                        '--python-exit-code', '1', '--python', str(SCENE),
                        '--', str(source), str(draft)], cwd=folder, check=True)
        # Never overwrite a teacher's edited model. Publish only after Blender exits.
        with draft.open('rb') as src, output.open('xb') as dest:
            shutil.copyfileobj(src, dest)


def build(data, destination):
    def label(s):
        if type(s) is not str or not s.strip() or len(s) > 250:
            raise ValueError('학교명, 주소와 건물별 근거를 확인하세요.')
        return s.strip()

    def dimension(n, positive=False):
        if (type(n) not in (int, float) or not math.isfinite(n) or abs(n) > 10000
                or (positive and not .5 <= n <= 3000)):
            raise ValueError('미터 단위 위치와 크기를 확인하세요.')
        return n

    def rect(row):
        if type(row) is not list or len(row) != 4:
            raise ValueError('중심 X, 중심 Y, 폭, 깊이를 확인하세요.')
        return [dimension(n, i >= 2) for i, n in enumerate(row)]

    site = {key: label(data.get(key)) for key in ('name', 'address', 'note')}
    for key in ('field', 'road'):
        site[key] = rect(data.get(key))
    rows = data.get('blocks')
    if type(rows) is not list or not 1 <= len(rows) <= 150:
        raise ValueError('건물 목록을 확인하세요.')
    site['blocks'] = []
    for row in rows:
        if (type(row) is not list or len(row) != 8 or type(row[6]) is not int
                or not 1 <= row[6] <= 60 or dimension(row[5], True) > 300):
            raise ValueError('건물 정보의 길이, 높이 또는 층수를 확인하세요.')
        site['blocks'].append([label(row[0]), *rect(row[1:5]), row[5], row[6], label(row[7])])
    site['surroundings'] = data.get('surroundings')
    site['materials'] = data.get('materials')
    scene = model_data(site)
    site['surroundings'] = scene['surroundings']
    site['materials'] = scene['materials']
    html = TEMPLATE.read_text(encoding='utf-8')
    start = html.index('const SITE = ') + len('const SITE = ')
    end = html.index(';\n</script>', start)
    content = json.dumps(site, indent=2, ensure_ascii=False).replace('<', r'\u003c')
    destination = Path(destination).expanduser().resolve()
    if destination.suffix.lower() != '.html' or TEMPLATE.parent.parent in destination.parents:
        raise ValueError('공개 저장소 바깥 새 폴더의 HTML 파일을 지정하세요.')
    model = model_path(destination)
    for path in (destination, model):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f'기존 파일을 보존합니다. 새 폴더를 지정하세요. {path}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    save_model(scene, model)
    with destination.open('x', encoding='utf-8') as f:
        f.write(html[:start] + content + html[end:])
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, help='교명과 주소를 확인한 뒤 준비한 외관 JSON')
    parser.add_argument('output', type=Path, help='새로 만들 학교 앱의 index.html')
    args = parser.parse_args()
    try:
        page = build(json.loads(args.data.read_text(encoding='utf-8-sig')), args.output)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'학교 제작 중단. {exc}\n')
    print(model_path(page))
    print(page)
    cmd = [sys.executable, '-B', str(SCENE.with_name('setup.py')), '--launch', '--index', str(page)]
    print('다음 명령으로 학교별 로컬 앱을 열어 주세요. 사진 등록과 Blender 정밀 렌더를 사용할 수 있습니다.')
    print(subprocess.list2cmdline(cmd) if os.name == 'nt' else shlex.join(cmd))
