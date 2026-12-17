const {chromium}=require('playwright'),assert=require('node:assert/strict');
const from=process.argv[2]||__dirname+'/../template/index.html';
const file=require('node:url').pathToFileURL(from).href;
const path=require('node:path');
(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true});
 const issues=[];
 try{
  for(const [width,height,dpr] of [[1280,800,1],[390,844,2],[320,568,2],[844,390,2],[568,320,2]]){
   const p=await b.newPage({viewport:{width,height},deviceScaleFactor:dpr,isMobile:dpr>1,hasTouch:dpr>1,offline:true});
   p.setDefaultTimeout(3000);
   p.on('pageerror',e=>issues.push(e.message));
   p.on('request',r=>{if(!r.url().startsWith('file:'))issues.push(r.url())});
   await p.goto(file);
   assert.equal(await p.title(),await p.evaluate(()=>school+' 가상 캠퍼스'));
   assert.equal(await p.textContent('#heading'),await p.title());
   if(process.argv[3])assert.equal(await p.title(),process.argv[3]+' 가상 캠퍼스');
   const screenshot=(suffix='')=>!process.env.SHOTS||![1280,390].includes(width)||suffix?Promise.resolve():
     p.screenshot({path:path.join(process.env.SHOTS,(width===1280?'demo':'mobile')+'.png'),scale:'css'});
   await screenshot();
   assert.notEqual(await p.locator('#brand').evaluate(e=>getComputedStyle(e).backgroundColor),'rgba(0, 0, 0, 0)');
   assert.deepEqual(issues,[]);
   let metrics=await p.evaluate(()=>[document.querySelector('footer nav').offsetWidth,innerWidth,
    ...Array.from(document.querySelectorAll('button,select')).filter(e=>e.offsetWidth).map(e=>Math.min(e.offsetWidth,e.offsetHeight))]);
   console.log(width,'nav',metrics[0],'minimum target', Math.min(...metrics.slice(2)));
   assert.ok(metrics[0]<=metrics[1]&&Math.min(...metrics.slice(2))>=44);
   const before=await p.locator('#v').screenshot();
   await p.click('#brand');
   await p.waitForSelector('dialog[open]');
   assert.equal(await p.locator('#guide').isVisible(),false);
   assert.match(await p.textContent('dialog'),/템플릿 © @행복한윤쌤/);

   await p.keyboard.press('Escape');
   assert.equal(await p.locator('dialog').isVisible(),false);
   await p.click('#light');
   assert.ok(!before.equals(await p.locator('#v').screenshot()));

   const hit=await p.evaluate(()=>{
    const d=Math.min(devicePixelRatio,2);
    for(let x=8;x<innerWidth;x+=6)for(let y=8;y<innerHeight;y+=6){
     const B=hits.slice().reverse().find(([p])=>g.isPointInPath(p,x*d,y*d));
     if(B&&B[1][0]==='본관')return [x+2,y+1]
    }
   });
   console.log('hit',hit);
   if(dpr>1)await p.touchscreen.tap(...hit);else await p.mouse.click(...hit);
   console.log('selected',await p.locator('#info').textContent());
   assert.match(await p.locator('#info').textContent(),/본관/);
   assert.ok(await p.locator('#info').isVisible());
   const info=await p.locator('#info').boundingBox();
   assert.ok(info.x>=0&&info.x+info.width<=width&&info.y>=0&&info.y+info.height<=height);
   assert.match(await p.textContent('#info'),/임시 배치, 현장 확인 전/);
   await p.selectOption('#pick','별관');
   assert.match(await p.textContent('#info'),/별관/);
   await p.click('#all');
   const tools=async()=>{if(!await p.locator('#in').isVisible())await p.click('#menu')};
   await tools();await p.click('#in');await p.click('#out');
   await p.selectOption('#season',{label:'겨울'});
   await tools();await p.click('#clean');
   const oldMap=await p.evaluate(()=>$('mini').toDataURL());
   await p.keyboard.press('ArrowRight');
   await p.click('#restore');
   if(height>500)assert.notEqual(await p.evaluate(()=>$('mini').toDataURL()),oldMap);
   await p.click('#reset');
   await p.click('#fly');await p.waitForTimeout(150);await p.click('#fly');
   assert.ok(await p.evaluate(()=>yaw>.49));
   await p.click('#fly'); await p.click('#brand');
   assert.equal(await p.evaluate(()=>fly),false);
   await p.keyboard.press('Escape');
   await p.click('#reset');assert.equal(await p.evaluate(()=>yaw),.49);
   await p.mouse.move(width/2,height/2);await p.mouse.down();await p.mouse.move(width/2+70,height/2+30,{steps:10});await p.mouse.up();
   assert.ok(await p.evaluate(()=>yaw>.49));
   await p.mouse.wheel(0,-100);await p.waitForTimeout(50);assert.ok(await p.evaluate(()=>zoom>1));
   if(dpr>1){
    const cdp=await p.context().newCDPSession(p);
    const touch=(type,...points)=>cdp.send('Input.dispatchTouchEvent',{type:'touch'+type,touchPoints:points.map(([x,y],id)=>({x,y,id}))});
    await touch('Start',[120,190],[180,190]);await touch('Move',[90,190],[210,190]);await touch('End');
    assert.ok(await p.evaluate(()=>zoom>1.8));
   }
   await p.close();
  }
  const source=require('fs').readFileSync(from,'utf8');
  for (const [url,enabled] of [['https://example.org/mock',true],['http://example.org/unsecure',false]]){
   const p=await b.newPage({offline:true});
   await p.setContent(source.replace(/DORMS_URL\s*=\s*''/,"DORMS_URL='"+url+"'"));
   await p.click('#brand',{timeout:3000});
   assert.equal(await p.locator('#guide').isVisible(),enabled);
   assert.equal(await p.getAttribute('#guide','href'),enabled?url:null);
   await p.close();
  }
  console.log('Guide link visibility and target passed');
  assert.deepEqual(issues,[]);
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,400));process.exitCode=1});
