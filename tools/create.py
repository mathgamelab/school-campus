"""Make a new local campus file from checked exterior data, without remote calls."""
from pathlib import Path
import argparse
import json
import math

TEMPLATE = Path(__file__).resolve().parents[1] / 'template' / 'index.html'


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
    html = TEMPLATE.read_text(encoding='utf-8')
    start = html.index('const SITE = ') + len('const SITE = ')
    end = html.index(';\n</script>', start)
    content = json.dumps(site, indent=2, ensure_ascii=False).replace('<', r'\u003c')
    destination = Path(destination).expanduser().resolve()
    if destination.suffix.lower() != '.html' or TEMPLATE.parent.parent in destination.parents:
        raise ValueError('공개 저장소 바깥 새 폴더의 HTML 파일을 지정하세요.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('x', encoding='utf-8') as f:
        f.write(html[:start] + content + html[end:])
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path, help='교명과 주소를 확인한 뒤 준비한 외관 JSON')
    parser.add_argument('output', type=Path, help='새로 만들 학교 앱의 index.html')
    args = parser.parse_args()
    print(build(json.loads(args.data.read_text(encoding='utf-8-sig')), args.output))
