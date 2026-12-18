"""Build the offline text fallback from the same public files as GitHub."""
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
names = ['AGENTS.md', 'docs/setup.md', 'docs/security.md', 'docs/fieldwork.md', 'docs/council.md', 'docs/interface.md', 'docs/production.md', 'docs/sites.md']
parts = ['# 우리 학교 가상 캠퍼스 만들기', '템플릿 © @행복한윤쌤', '공식 저장소 https://github.com/mathgamelab/school-campus', '첫 모델은 Blender 4.5 이상에서 campus.blend로 저장한 뒤 웹 화면을 만듭니다. 학교명과 주소를 확인하고 GitHub에서 도구를 포함한 전체 저장소를 받으세요. 마지막 HTML은 화면 참고용입니다.']
for name in names:
    s = (root/name).read_text(encoding='utf-8')
    s = re.sub(r'\[([^\]]+)\]\((?!https?:)[^)]+\)', r'\1', s)
    parts.append(s.strip())
html = (root/'template/index.html').read_text(encoding='utf-8').strip()
assert '</html>' in html.lower() and '@행복한윤쌤' in html and '```' not in html
parts.extend(['# 기본 앱 원문', '아래 코드는 Blender로 모델을 저장한 후 사용할 화면 템플릿입니다. 이 예제만 복사해 학교 모델 제작을 마치지 마세요.', '```html\n' + html + '\n```'])
(root/'START.md').write_text('\n\n'.join(parts)+'\n', encoding='utf-8')
