"""Extract only the public exterior from the self-contained campus template."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
START, END = '<!-- LOCAL_BEGIN -->', '<!-- LOCAL_END -->'


def export(source, destination):
    text = source.read_text(encoding='utf-8')
    if not text.count(START) or text.count(START) != text.count(END):
        raise ValueError("로컬 전용 구역의 시작과 끝 표시를 확인하세요.")
    public = re.sub(re.escape(START) + r'.*?' + re.escape(END), '', text, flags=re.S)
    for token in ('LOCAL_BEGIN', 'LOCAL_END', 'indexeddb', 'campusCamera', 'photoPanel',
                  'photoGuide', 'guideCanvas', 'campusPlan', 'guide.pdf', 'CAMPUS_GUIDE_V1', '촬영 지시서 업로드',
                  '업로드하기', 'render-panel.js', 'renderOpen', 'launchHelp', 'tools/setup.py',
                  'type="file"', 'data:image/', '127.0.0.1'):
        if token.lower() in public.lower():
            raise ValueError(f"공개본에서 검토할 항목을 발견했습니다. {token}")
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError("공개본은 빈 폴더에만 저장합니다. 새 폴더 이름을 지정하세요.")
    output = destination / 'index.html'
    with output.open('x', encoding='utf-8') as f:
        f.write(public)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', nargs='?', type=Path, default=ROOT/'template/index.html')
    parser.add_argument('destination', nargs='?', type=Path, default=ROOT/'web')
    args = parser.parse_args()
    print(export(args.source, args.destination))
