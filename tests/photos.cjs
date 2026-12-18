const {chromium}=require('playwright'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process'),fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const dir=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'photos-test-'));
const file=path.resolve(__dirname,'../template/index.html');
const app=fs.readFileSync(file,'utf8');
const website=path.join(dir,'web');
const build=(input=file,dest=website)=>execFileSync('python3',
  [path.resolve(__dirname,'../tools/export_web.py'),input,dest],{stdio:'pipe'});
(async()=>{
  build();
  assert.throws(()=>build());
  const bad=path.join(dir,'bad.html');
  fs.writeFileSync(bad,app.replace('<!-- LOCAL_END -->',''));
  assert.throws(()=>build(bad,path.join(dir,'reject')));
  const stripped=path.join(website,'index.html');
  assert.deepEqual(fs.readdirSync(website),['index.html']);
  assert.doesNotMatch(fs.readFileSync(stripped,'utf8'),/photoDesk|photoMap|sightline|LOCAL_BEGIN|photos.json|indexedDB|campusCamera|업로드하기/i);
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1280,height:800},offline:true});
    page.setDefaultTimeout(4000);
    const issues=[];
    page.on('pageerror',e=>issues.push(e.message));
    page.on('request',r=>{if(!/^(file:|blob:)/.test(r.url()))issues.push(r.url())});
    await page.goto(pathToFileURL(file).href);
    await page.click('#renderOpen');
    assert.match(await page.textContent('#launchHelp'),/--install --launch --index/);
    await page.keyboard.press('Escape');
    const camera=()=>page.evaluate(()=>window.campusCamera());
    const click=id=>page.click('#'+id);
    await page.selectOption('#pick',{index:1});
    await page.selectOption('#season',{label:'겨울'});
    await click('light');
    const initial=await camera();
    await page.mouse.move(550,370);
    await page.keyboard.down('Shift');
    await page.mouse.down();await page.mouse.move(600,410);await page.mouse.up();
    await page.keyboard.up('Shift');
    await page.keyboard.press('ArrowRight');await page.keyboard.press('ArrowDown');await click('in');
    const saved=await camera();
    for(const key of ['target','yaw','tilt','zoom'])assert.notDeepEqual(initial[key],saved[key]);
    assert.equal(saved.orthoWidth/saved.orthoHeight,1280/800);
    await click('photoToggle');
    await click('freeze');
    await page.mouse.wheel(0,-120);await page.keyboard.press('r');
    await page.keyboard.press('ArrowLeft');assert.deepEqual(await camera(),saved);
    await click('pointsSummary');
    const point=(x,y)=>page.locator('#photoMap').click({position:{x,y}});
    await point(110,145);await point(110,145);
    assert.match(await page.textContent('#pointReadout'),/서로 다른/);
    await click('resetPoints');
    await page.focus('#photoMap');await page.keyboard.press('Enter');
    await page.keyboard.press('Shift+ArrowRight');await page.keyboard.press('Enter');
    assert.match(await page.textContent('#pointReadout'),/90.0°/);
    await click('resetPoints');
    await point(110,145);
    const png=await page.screenshot({clip:{x:850,y:340,width:10,height:10}});
    fs.writeFileSync(path.join(dir,'test.png'),png);
    const upload=async()=>{
      await page.fill('#photoMemo','운동장에서 본관 쪽 <b>창문</b>');
      await page.setInputFiles('#photoFile',{name:'외관03.png',mimeType:'image/png',buffer:png});
      assert.equal(await page.inputValue('#photoNumber'),'외관03');
      await click('upload');
    };
    await upload();
    assert.match(await page.textContent('#pointReadout'),/다시 표시/);
    await point(110,64);
    const marked=await page.textContent('#pointReadout');
    assert.match(marked,/방위각 0.0°/);
    assert.deepEqual(await camera(),saved);
    await click('pointsSummary');
    await upload();await page.waitForSelector('#photoList article');
    assert.equal(await page.locator('#photoList small b').count(),0);
    await click('freeze');await upload();
    await page.waitForFunction(()=>document.getElementById('photoStatus').textContent.includes('같은 번호'));
    await page.reload();await click('photoToggle');
    await page.waitForSelector('#photoList article');
    assert.equal(await page.locator('#photoList article').count(),1);
    const download=async id=>{
      const [file]=await Promise.all([page.waitForEvent('download'),click(id)]);
      const output=path.join(dir,file.suggestedFilename());
      await file.saveAs(output);
      return output;
    };
    const log=await download('jsonOut'),zip=await download('zipOut');
    const entry=JSON.parse(fs.readFileSync(log)).photos[0];
    assert.deepEqual(entry.camera,saved);
    const {origin,target,bearingDeg,axes,unit}=entry.sightline;
    assert.equal(origin[0],target[0]);assert.ok(origin[1]<target[1]);
    assert.equal(bearingDeg,0);assert.deepEqual(axes,['east','north']);assert.equal(unit,'m');
    assert.equal(entry.path,'photos/외관03.png');
    execFileSync('python3',['-c',`import zipfile,sys,json,pathlib
archive,log,png=map(pathlib.Path,sys.argv[1:])
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 assert z.read('photos.json')==log.read_bytes()
 assert z.read(json.loads(log.read_bytes())['photos'][0]['path'])==png.read_bytes()`,zip,log,path.join(dir,'test.png')]);
    await page.getByText('시점 보기',{exact:true}).click();
    assert.deepEqual(await camera(),saved);
    await page.setViewportSize({width:320,height:568});await click('photoToggle');
    assert.ok(await page.locator('#photoMap').isVisible());
    assert.equal(await page.textContent('#pointReadout'),marked);
    assert.ok(await page.locator('#photoPanel').evaluate(el=>el.scrollWidth<=el.clientWidth&&el.getBoundingClientRect().right<=innerWidth));
    page.once('dialog',d=>d.accept());
    await page.getByText('삭제',{exact:true}).click();
    await page.waitForSelector('#photoList article',{state:'detached'});
    await page.reload();await click('photoToggle');
    await page.waitForFunction(()=>document.getElementById('photoCount').textContent.includes('0장'));
    await click('freeze');await upload();await page.waitForSelector('#photoList article');
    assert.equal(JSON.parse(fs.readFileSync(await download('jsonOut'))).photos[0].sightline,null);
    await page.goto(pathToFileURL(stripped).href);
    assert.equal(await page.locator('#photoDesk').count(),0);
    assert.equal(await page.locator('#renderOpen').count(),0);
    assert.deepEqual(issues,[]);
    for(const [url,enabled] of [['https://example.com/',false],['http://127.0.0.1:9999/',true]]){
      const p=await browser.newPage({offline:true});
      await p.route('**/*',route=>route.fulfill({body:app,contentType:'text/html'}));
      await p.goto(url);
      assert.equal(await p.locator('#photoDesk').isVisible(),enabled);
      assert.equal(await p.evaluate(()=>typeof window.campusCamera==='function'),enabled);
      assert.equal(await p.locator('#renderOpen').isVisible(),enabled);
    }
    // Simulate the loopback service without starting Blender or rendering a frame.
    const local=await browser.newPage({offline:true});
    local.setDefaultTimeout(4000);
    const panel=fs.readFileSync(path.resolve(__dirname,'../tools/render-panel.js'),'utf8');
    let submitted;
    await local.route('**/*',r=>{
      const req=r.request();
      if(req.method()==='GET')return r.fulfill({body:app.replace('</body>',()=>'<script>'+panel+'</script></body>'),contentType:'text/html'});
      if(req.url().endsWith('/render'))submitted=req.postDataJSON();
      return r.fulfill({json:submitted?{state:'done',file:'example.png'}:{state:'idle'}});
    });
    await local.goto('http://127.0.0.1:8765/');
    assert.equal(await local.locator('#renderOpen').count(),1);
    await local.click('#renderOpen');
    await local.click('#renderStart');
    await local.getByText(/승인한 외관만/).waitFor();
    assert.equal(submitted.edge,1920);
    assert.ok(submitted.surroundings.roads.length);
    assert.ok(submitted.surroundings.buildings.length);
    assert.equal(submitted.blocks.length,3);
    assert.ok(!('address' in submitted));
    console.log('Photo capture, lock, duplicate, storage, export, restore, mobile, delete and public isolation passed');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>fs.rmSync(dir,{recursive:true,force:true}));
