"""Build the offline text fallback from the same public files as GitHub."""
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
names = ['AGENTS.md', 'docs/setup.md', 'docs/security.md', 'docs/fieldwork.md', 'docs/council.md', 'docs/interface.md', 'docs/production.md', 'docs/sites.md']
parts = ['# 우리 학교 가상 캠퍼스 만들기', '템플릿 © @행복한윤쌤', '공식 저장소 https://github.com/mathgamelab/school-campus', '이 파일에는 제작 순서와 기본 외관 HTML이 들어 있습니다. 설치와 Blender 출력 도구는 GitHub 저장소에서 받습니다. 학교명을 확인하는 대화부터 시작하세요.']
for name in names:
    s = (root/name).read_text(encoding='utf-8')
    s = re.sub(r'\[([^\]]+)\]\((?!https?:)[^)]+\)', r'\1', s)
    parts.append(s.strip())
html = (root/'template/index.html').read_text(encoding='utf-8').strip()
assert '</html>' in html.lower() and '@행복한윤쌤' in html and '```' not in html
parts.extend(['# 기본 앱 원문', '다음 코드 블록 안의 내용만 index.html로 저장합니다.', '```html\n' + html + '\n```'])
(root/'START.md').write_text('\n\n'.join(parts)+'\n', encoding='utf-8')
