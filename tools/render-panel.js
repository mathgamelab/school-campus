// local_app.py injects this script only into the single loopback page it serves.
(() => {
  if (location.hostname !== '127.0.0.1' || typeof window.campusCamera !== 'function') return;
  document.querySelector('#renderOpen.launchHelp')?.remove();
  const style = document.createElement('style');
  style.textContent = `
    #renderOpen {position:fixed;right:var(--side);top:calc(var(--top) + 76px);font-size:14px;
      box-shadow:0 4px 20px #11222230;border-radius:15px}
    #renderOpen,#renderStart {background:var(--ac);color:#192f2c;font-weight:700}
    :is(#renderOpen,#renderStart):hover {background:#ffcd73}
    .clean #renderOpen,body:has(#settings.open) #renderOpen {display:none}
    #renderDialog {width:min(440px,94vw)}
    #renderDialog label {display:flex;align-items:center;justify-content:space-between;gap:9px}
    #renderQuality {padding:7px 12px;max-width:68%;border:1px solid var(--line)}
    #renderDialog :is(p,output) {font-size:14px;line-height:1.55}
    #renderDialog output {display:block;color:var(--ac);overflow-wrap:anywhere;white-space:pre-line}
    #renderDialog .choice {margin:14px 0;padding:12px 0;border-block:1px solid var(--line)}
    #renderDialog .choice p {margin-bottom:0}
    #renderDialog #renderWarning {color:#ffcf9e}
    #renderDialog :is(#renderStart,#renderCancel) {width:100%;margin:16px 0 0}
    #renderDialog button:disabled {opacity:.55;cursor:wait}
    #renderDialog #renderCancel {color:#ffd3cd;border:1px solid #fa9279}
    @media(max-width:930px),(pointer:coarse) and (max-width:1366px) {
      #renderOpen {top:calc(var(--top) + 70px + clamp(96px,25vw,136px));font-size:13px}
      body:has(#photoPanel:not([hidden])) #renderOpen {display:none}
    }
    @media(max-width:620px) {#renderOpen .long {display:none}}
    @media(max-height:500px) {#renderOpen {top:calc(var(--top) + 58px)}}
  `;
  document.head.append(style);
  document.body.insertAdjacentHTML('beforeend', `
    <button id="renderOpen" aria-label="Blender 정밀 렌더 시작하기" aria-haspopup="dialog">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h16v16H4ZM4 16l5-6 4 4 3-3 4 5"/><circle cx="15" cy="8" r="1"/></svg>
      <span id="renderTitle"><span class="long">Blender </span>정밀 렌더<span class="long"> 시작하기</span></span>
    </button>
    <dialog id="renderDialog" aria-labelledby="renderHeading">
      <h2><span id="renderHeading">Blender 정밀 렌더</span>
        <button id="renderClose" aria-label="닫기" autofocus>✕</button></h2>
      <p id="renderView"></p>
      <p>현재 구도와 학교별 설정으로 Blender가 장면을 다시 만듭니다. 등록한 사진과 campus.blend에서 직접 고친 부분은 자동으로 반영되지 않습니다.</p>
      <section class="choice">
        <label>긴 변 기준
          <select id="renderQuality">
            <option value="960">시험용 960px</option>
            <option value="1920" selected>고화질 1920px</option>
            <option value="3840">4K 3840px</option>
            <option value="7680">8K 7680px</option>
          </select>
        </label>
        <p id="renderDimensions"></p>
        <p id="renderWarning" hidden></p>
      </section>
      <p>PNG는 현재 프로젝트의 렌더링 폴더에 저장됩니다.<br><span style="overflow-wrap:anywhere" id="renderFolder"></span><br>완료될 때까지 로컬 서버를 켜 두세요.</p>
      <output id="renderStatus" role="status">Blender를 확인하고 있습니다.</output>
      <button id="renderStart" disabled>Blender 정밀 렌더 시작하기</button>
      <button id="renderCancel" hidden>렌더 중지</button>
    </dialog>
  `);
  const get = id => document.getElementById(id);
  const open = get('renderOpen'), dialog = get('renderDialog'), quality = get('renderQuality');
  const start = get('renderStart'), cancel = get('renderCancel'), message = get('renderStatus');
  const title = get('renderTitle'), label = title.innerHTML, warning = get('renderWarning');
  let camera, timer, sequence = 0, locked = false;

  function dimensions() {
    const edge = Number(quality.value);
    const scale = edge / Math.max(camera.orthoWidth, camera.orthoHeight);
    const w = Math.round(camera.orthoWidth * scale), h = Math.round(camera.orthoHeight * scale);
    get('renderDimensions').textContent = w + ' × ' + h + 'px / 현재 화면 비율 유지';
    warning.hidden = edge < 3840;
    warning.textContent = '1920px보다 픽셀이 ' + (edge / 1920) ** 2 +
      '배 많습니다. 처리 시간이 길어지고 메모리와 저장 공간도 더 필요합니다. 압축 전 RGB 한 장은 약 ' +
      Math.ceil(w * h * 3 / 1e6) + 'MB입니다. 먼저 시험용으로 구도를 확인하세요.';
  }

  async function request(path, body = {}) {
    clearTimeout(timer);
    const current = ++sequence;
    start.disabled = cancel.disabled = true;
    try {
      const response = await fetch('/' + path, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-Campus': '__LOCAL_KEY__'},
        body: JSON.stringify(body),
        cache: 'no-store'
      });
      if (current !== sequence) return;
      if (response.status === 409) return request('status');
      if (response.status === 400 || response.status === 413) {
        message.textContent = '배치 데이터, 카메라 범위와 학교별 재질 설정을 확인하세요.';
        start.disabled = false;
        return;
      }
      if (!response.ok) throw Error();
      const {state, file, folder, path: saved} = await response.json();
      if (current !== sequence) return;
      get('renderFolder').textContent = folder || '';
      locked = state === 'running' || state === 'stopping';
      get('renderView').hidden = locked;
      dialog.querySelector('.choice').hidden = locked;
      quality.disabled = locked;
      start.hidden = locked;
      start.disabled = state === 'missing';
      cancel.hidden = !locked;
      cancel.disabled = state === 'stopping';
      title.innerHTML = locked ? '렌더 진행 확인' : label;
      message.textContent = ({
        idle: '원하는 구도와 해상도를 확인한 뒤 시작하세요.',
        running: '렌더 중입니다. 이 창을 닫아도 시작할 때 고정한 구도로 계속 렌더합니다.',
        stopping: '렌더를 중지하고 있습니다.',
        cancelled: '렌더를 중지했습니다.',
        done: '저장 완료\n' + (saved || file) + '\n\n학교의 외관 공유 허가를 받은 뒤 GPT에 “@Sites 승인한 외관만 비공개로 배포해 줘. 새 주소 앞부분은 학교 이름만 짧게 영문으로 써 줘.”라고 요청하세요.',
        error: '렌더에 실패했습니다. 터미널에서 Blender 메시지를 확인하세요.',
        full: '저장 공간을 512MB 이상 확보하세요.',
        missing: 'Blender 4.5 이상을 설치한 뒤 로컬 서버를 다시 실행하세요. 설치 위치가 다르면 BLENDER_PATH에 실행 파일을 지정하세요.'
      })[state];
      if (locked) timer = setTimeout(() => request('status'), 1100);
    } catch {
      message.textContent = '로컬 서버에 연결할 수 없습니다. 서버를 확인하고 화면을 새로 고쳐 주세요.';
    }
  }

  open.onclick = () => {
    stop();
    settings();
    camera = window.campusCamera();
    get('renderView').textContent = [camera.building || '전체 보기', camera.season,
      camera.night ? '밤' : '낮'].join(' / ') + ' 구도로 고정했습니다.';
    dimensions();
    dialog.showModal();
    request('status');
  };
  get('renderClose').onclick = () => dialog.close();
  quality.onchange = dimensions;
  start.onclick = () => {
    if (locked) return;
    const edge = Number(quality.value);
    if (edge >= 3840 && !confirm(warning.textContent + '\n이 해상도로 렌더를 시작할까요?')) return;
    // Exclude school/address fields, photo data and building names.
    const {building, ...view} = camera;
    request('render', {
      camera: view, edge, confirmed: edge >= 3840,
      site: [centerX, centerY, spanX, spanY], road, field, surroundings: SITE.surroundings,
      materials: SITE.materials,
      blocks: blocks.map(row => row.slice(1, 7)), trees: trees.map(t => t.slice(1, 4))
    });
  };
  cancel.onclick = () => request('cancel');
  request('status');
})();
