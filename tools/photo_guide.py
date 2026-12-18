"""Attach local camera data to a final, unsigned printable PDF. Standard library only."""
import argparse
import base64
import json
import math
from pathlib import Path
import re
import unicodedata

MARKER = b'%CAMPUS_GUIDE_V1:'
END = re.compile(rb'(?m)^startxref\s+([0-9]+)\s+%%EOF\s*\Z')


def label(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError('지시서의 학교명, 장면 제목과 촬영 설명을 확인하세요.')
    return unicodedata.normalize('NFC', value.strip())


def point(value):
    if (not isinstance(value, list) or len(value) != 3 or
            not all(type(n) in (int, float) and abs(n) <= 10000 for n in value)):
        raise ValueError('위치는 모형의 [동쪽, 북쪽, 높이] 순으로 미터 단위 숫자 세 개를 씁니다.')
    return value


def plan(data):
    if (not isinstance(data, dict) or data.get('version') != 1 or
            not isinstance(data.get('shots'), list) or not 1 <= len(data['shots']) <= 200):
        raise ValueError('지시서 형식과 장면 수(1~200)를 확인하세요.')
    output = dict(version=1, school=label(data.get('school'), 250), shots=[])
    if 'address' in data:
        output['address'] = label(data['address'], 250)
    seen = set()
    for row in data['shots']:
        if not isinstance(row, dict):
            raise ValueError('각 장면은 번호, 제목, 위치와 설명을 가진 객체로 작성하세요.')
        key = label(row.get('id'), 24).upper()
        if not re.fullmatch('[A-Z0-9가-힣][A-Z0-9가-힣_-]{0,23}', key) or key in seen:
            raise ValueError('촬영 번호를 확인하세요. ' + key)
        seen.add(key)
        start, end = point(row.get('from')), point(row.get('to'))
        if math.dist(start[:2], end[:2]) < .01:
            raise ValueError(key + '의 촬영 지점과 바라보는 지점을 구분하세요.')
        shot = {k: label(row.get(k), 80 if k == 'title' else 300)
                for k in ('title', 'where', 'look', 'include')}
        shot.update({'id': key, 'from': start, 'to': end})
        output['shots'].append(shot)
    return output


def attach(data, printable, output):
    # Write only the allow-listed fields. No paths, images, GPS or credentials.
    coords = plan(data)
    payload = json.dumps(coords, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if len(payload) > 1024 * 1024 or printable.stat().st_size > 24 * 1024 * 1024:
        raise ValueError('JSON은 1MB, 완성한 PDF는 24MB까지 열 수 있습니다.')
    pdf = printable.read_bytes()
    trailer = END.search(pdf)
    if (not pdf.startswith(b'%PDF-') or not trailer or int(trailer[1]) >= trailer.start()
            or any(item in pdf for item in (MARKER, b'/ByteRange', b'/Encrypt', b'/Linearized'))):
        raise ValueError('원본 인쇄용 PDF를 확인하세요. 서명, 암호, 웹 최적화와 기존 좌표가 없어야 합니다.')
    # All referenced offsets remain unchanged. The final startxref stays at EOF.
    updated = pdf[:trailer.start()] + MARKER + base64.b64encode(payload) + b'\n' + pdf[trailer.start():]
    if len(updated) > 24 * 1024 * 1024:
        raise ValueError('완성한 지시서가 24MB를 넘습니다. 그림을 줄여 주세요.')
    with output.open('xb') as stream:
        stream.write(updated)
    return coords['shots'][0]


def load_for_school(path, html):
    """Recover the exact original print bytes from ONE explicitly selected bundle."""
    if path.suffix.lower() != '.pdf' or not path.is_file() or path.stat().st_size > 24 * 1024**2:
        raise ValueError('이 학교의 좌표 포함 PDF를 지정하세요. 최대 24MB입니다.')
    pdf = path.read_bytes()
    tail = END.search(pdf)
    offset = pdf.rfind(MARKER)
    if (not pdf.startswith(b'%PDF-') or not tail or offset <= 0 or pdf.count(MARKER) != 1
            or offset >= tail.start() or int(tail[1]) >= offset or pdf[offset-1:offset] != b'\n'
            or tail.start()-offset > 1500000):
        raise ValueError('--guide에는 photo_guide.py가 만든 guide-camera.pdf를 지정하세요.')
    raw = base64.b64decode(pdf[offset+len(MARKER):tail.start()].rstrip(b'\r\n'), validate=True)
    if len(raw) > 1024**2:
        raise ValueError('촬영 좌표의 크기가 1MB를 넘습니다.')
    coords = plan(json.loads(raw.decode('utf-8')))
    # create.py writes SITE as literal JSON. Never evaluate HTML or JavaScript.
    marker = 'const SITE = '
    if marker not in html:
        raise ValueError('제작한 학교의 index.html을 지정하세요.')
    site, _ = json.JSONDecoder().raw_decode(html.split(marker, 1)[1].lstrip())
    if (not isinstance(site, dict) or coords['school'] != label(site.get('name'), 250)
            or coords.get('address') != label(site.get('address'), 250)):
        raise ValueError('학교 이름과 주소가 같은 지시서만 연결할 수 있습니다.')
    return pdf[:offset]+pdf[tail.start():], coords


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('json', type=Path, help='번호와 촬영 위치가 담긴 JSON')
    parser.add_argument('pdf', type=Path, help='같은 번호를 쓴 인쇄용 PDF')
    parser.add_argument('output', type=Path, help='앱에서 열 새 PDF')
    args = parser.parse_args()
    first = attach(json.loads(args.json.read_text(encoding='utf-8-sig')), args.pdf, args.output)
    print(args.output)
    print('학교 모델을 다듬기 위해 촬영 지시서에 따라 사진을 찍어 주세요.')
    print(first['id'], first['where'], first['look'])
    print('한 화면에 담을 것', first['include'])
    print(f"사진을 {first['id']}.jpg처럼 번호에 맞춰 저장해 주세요.")
    print('제작자는 학교별 앱 실행 명령에 --guide 옵션으로 위 좌표 PDF를 연결하세요.')
    print('사진 등록 → 촬영 구도 보기에서 바로 시작하세요. 인쇄하려면 PDF 열기나 PDF 저장을 누르세요.')
    print('사진은 GPT에 자동 전송되지 않습니다. 대화에 번호와 고칠 점을 알려 주세요.')
