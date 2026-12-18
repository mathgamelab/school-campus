# 내 컴퓨터에서 첫 학교를 여는 방법

교사는 [저장소 주소](https://github.com/mathgamelab/school-campus)와 정식 학교명을 알려 주세요. 같은 이름의 학교가 있으면 GPT가 주소를 묻습니다. 다음 작업은 학교를 만들 컴퓨터에서 GPT가 진행합니다.

**제작에는 Blender 4.5 이상이 필요합니다.** 첫 작업에서 학교 건물과 운동장, 도로를 Blender로 만들고 편집 가능한 `campus.blend`를 저장합니다. 이어서 같은 배치로 브라우저에서 볼 수 있는 `index.html`을 만듭니다. Three.js와 WebGL은 화면을 보여 주는 데 쓸 수 있습니다. 학교 모델을 만드는 단계는 생략하지 않습니다.

## 1. 전용 폴더에서 시작

교사가 허용한 새 로컬 폴더를 작업 위치로 사용합니다. 설치 승인이 필요한 환경이면 설치하기 전에 승인을 받습니다. 동기화 폴더나 공유 드라이브에 비공개 자료를 두지 않습니다. 아래 명령은 macOS 예시입니다. Windows에서는 `python3` 자리에 `py -3` 또는 설치된 Python 경로를 씁니다. Python 3.9 이상을 권장합니다. 아래 도구는 표준 라이브러리만 사용합니다.

```sh
git clone --depth 1 https://github.com/mathgamelab/school-campus.git kit
cd kit
python3 -B tools/setup.py --install
```

이미 받은 저장소가 있으면 그대로 확인해 사용합니다. Git이 없으면 공개 저장소에서 **Code → Download ZIP**으로 받거나 GPT가 같은 [원본 압축 파일](https://github.com/mathgamelab/school-campus/archive/refs/heads/main.zip)을 받아 새 폴더에 풉니다. 내려받은 폴더에서 파일을 살핀 뒤 진행하세요. Python이 없으면 학교에서 허용한 [Python 설치 방법](https://www.python.org/downloads/)을 확인하고 설치 권한 범위에서 준비합니다. 원본에 학교별 파일을 추가하거나 개인 자료를 GitHub로 전송하지 않습니다.

## 2. Blender 설치 명령이 하는 일

`--install`을 붙여 실행하면 설치된 Blender 4.5 이상을 먼저 찾습니다. 있으면 바로 사용하고, 없으면 공식 배포본을 받아 설치합니다. 다른 폴더에 설치했다면 `BLENDER_PATH`에 실행 파일의 전체 경로를 지정하세요. Windows에서는 저장소 폴더에서 다음 명령을 씁니다.

```powershell
py -3 -B tools/setup.py --install
```

- [Blender 공식 배포처](https://download.blender.org/release/Blender4.5/)의 4.5 LTS 목록에서 최신 수정판과 운영체제에 맞는 파일을 찾습니다. 다운로드한 파일의 SHA-256을 공식 목록과 비교합니다. 필요한 여유 공간을 확인합니다.
- macOS의 사용자 Applications 폴더에는 검증한 앱을 복사합니다. Windows 사용자 폴더의 LocalAppData 아래 SchoolCampus에는 포터블 ZIP을 풉니다. Intel과 Apple Silicon, Windows x64와 ARM64용 파일을 구분합니다. 학교 보안 설정이나 관리자 권한을 변경하지 않습니다.
- 설치가 제한되거나 로컬 실행 권한이 없을 때는 공개 자료 조사와 아래 배치 파일까지 준비합니다. 설치를 막는 원인과 [공식 설치 안내](https://www.blender.org/releases/4-5/)를 전하고, Blender를 실행할 수 있는 환경에서 이어 갑니다. 웹 화면만 만든 상태로 첫 시안을 마무리하지 않습니다.

## 3. 학교별 결과 생성

GPT가 확인한 학교명, 전체 도로명주소, 근거에 따라 `kit` 옆에 학교별 비공개 작업 폴더 `school`을 만들고 `school/site.json`을 작성합니다. 아래는 입력 형식만 보여 주는 가상 연습 자료입니다. 각 건물은 이름, 중심 X, 중심 Y, 폭, 깊이, 높이, 층수, 근거 순으로 작성합니다. 단위는 m입니다. 공개 가능한 외관 정보만 넣습니다.

```json
{
  "name": "모형연습고등학교",
  "address": "연습용 가상 주소",
  "note": "임시 배치, 현장 확인 전",
  "field": [-15, -9, 74, 40],
  "road": [0, -42, 140, 9],
  "blocks": [
    ["본관", -12, 24, 78, 15, 16, 4, "연습용 추정"],
    ["별관", 40, 11, 16, 40, 12, 3, "연습용 추정"]
  ]
}
```

```sh
python3 -B tools/create.py ../school/site.json ../school/index.html
python3 -B tools/setup.py --launch --index ../school/index.html
```

첫 명령은 Blender를 백그라운드에서 실행합니다. `school/campus.blend`에 학교 모델을 저장한 뒤 `school/index.html`을 만듭니다. 모델에서 각 건물과 운동장, 도로, 조경을 따로 편집할 수 있습니다. 이때 이미지는 따로 렌더하지 않습니다. 기존 파일이 있으면 새 폴더를 사용하세요.

두 번째 명령은 로컬 앱을 열고 대기합니다. 이때 브라우저 주소는 `http://127.0.0.1:8765/`입니다. 같은 주소와 브라우저를 쓰면 기존 사진 기록을 다시 볼 수 있습니다. 포트가 사용 중이면 원인을 확인하고 `python3 -B tools/local_app.py --port 8766 --index ../school/index.html`처럼 다른 포트로 열 수 있습니다. 그 경우 이전 주소의 사진은 자동으로 따라오지 않습니다.

앱을 종료하려면 실행한 창에서 Ctrl+C를 누릅니다. 렌더가 진행 중이라면 먼저 완료하거나 중지하세요. 다음에 열 때는 두 번째 명령만 사용합니다. `--index`를 빼면 가상의 예제 학교가 열립니다. 다른 컴퓨터에서 이미 만든 앱을 다시 열 때는 `--install --launch --index ../school/index.html`을 쓸 수 있습니다.

두 파일은 같은 배치 정보를 사용합니다. Blender에서 직접 편집한 내용은 웹에 자동 반영되지 않습니다. 변경한 형상은 앱에도 반영하세요. 건물의 방향과 형태, 정문, 조경, 도로가 기본 형식보다 복잡하면 GPT가 학교별 앱과 Blender 변환부를 함께 확장하고 다른 학교용 도구와 분리해 보관합니다.

## 4. 공개 외관 사본 만들기

원본 사진이나 실내 자료가 들어간 파일을 사용하지 마세요. 교사가 승인한 **외관 전용** HTML에서 시작합니다. 다음 명령은 제작용 구역을 빼고 새 웹 폴더에 한 파일만 만듭니다.

```sh
python3 -B tools/export_web.py ../school/index.html ../web-v1
```

검사는 알려진 제작용 기능과 표시를 대상으로 합니다. 새로 추가한 데이터의 공개 가능 여부는 별도로 검토합니다. [배포 전 확인](sites.md)을 마친 `web-v1/index.html`만 ChatGPT Sites로 보냅니다. 설치 도구, 사진 파일, 원본 작업 폴더와 서버는 올리지 않습니다.
