/* Focused additional Batch 5B checks. Fixture-only requests, real Motion/WebGL. */
const assert=require('node:assert/strict');const path=require('node:path');const {spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const makeFixture=require('../fixtures/visual_snapshot.cjs');
const root=path.resolve(__dirname,'../..'),origin='http://127.0.0.1:4179';
const server=spawn(process.execPath,[path.join(root,'frontend/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','4179','--strictPort','--bypass-lock'],{cwd:path.join(root,'frontend'),stdio:['ignore','pipe','pipe'],env:{...process.env,VITE_API_BASE_URL:origin+'/mock',VITE_COGNITO_AUTHORITY:'',VITE_COGNITO_CLIENT_ID:''}});
let logs='';server.stdout.on('data',v=>logs+=v);server.stderr.on('data',v=>logs+=v);
const results=[];
(async()=>{let browser;try{
 for(let i=0;;i++){if(server.exitCode!==null)throw Error(logs);try{await fetch(origin);break}catch{if(i>100)throw Error('Local server startup');await new Promise(r=>setTimeout(r,100))}}
 browser=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 async function session(snapshot,width=1440){
  const context=await browser.newContext({viewport:{width,height:1100},reducedMotion:'no-preference',serviceWorkers:'block'});const page=await context.newPage();let requests=0;const errors=[],external=[];
  page.on('pageerror',e=>errors.push(e.message));await context.route('**/*',async r=>{const url=new URL(r.request().url());if(url.origin!==origin){external.push(url.origin);return r.abort()}if(!url.pathname.startsWith('/mock/'))return r.continue();const data=url.pathname.endsWith('dashboard')?(requests++,snapshot):url.pathname.endsWith('health')?{service:'AERIQ API',status:'healthy',environment:'test',version:'1'}:{execution_id:null,status:'NOT_STARTED'};try{await r.fulfill({json:{success:true,data}})}catch{}});
  return{context,page,errors,external,requests:()=>requests};
 }
 async function navigate(page,name){const link=page.getByRole('link',{name,exact:true}).first();if(!await link.isVisible())await page.getByRole('button',{name:'Open navigation menu'}).click();await link.click();await page.getByRole('heading',{level:1,name,exact:true}).waitFor()}
 const snapshot=makeFixture();snapshot.data.radar.trajectories=snapshot.data.radar.trajectories.map((p,i)=>({...p,icao24:i<2?p.icao24:(0xff0000+Math.floor(i/2)).toString(16)}));
 const s=await session(snapshot);await s.page.goto(origin);await s.page.locator('.kpi-card .metric-value').first().waitFor();const baseline=s.requests();
 for(const width of [390,768,1440]){
  await s.page.setViewportSize({width,height:1100});await navigate(s.page,'Global Overview');
  await s.page.waitForFunction(()=>[...document.querySelectorAll('.kpi-card')].every(c=>Number(getComputedStyle(c.parentElement).opacity)>.99));
  const cards=await s.page.locator('.kpi-card').evaluateAll(nodes=>nodes.map(card=>{
    const icon=card.querySelector('svg'),title=card.querySelector('h3'),value=card.querySelector('.metric-value'),unit=card.querySelector('.kpi-card__unit');const b=card.getBoundingClientRect(),i=icon.getBoundingClientRect(),t=title.getBoundingClientRect(),v=value.getBoundingClientRect(),u=unit.getBoundingClientRect();
    return {height:b.height,width:b.width,x:b.x,y:b.y,iconCenter:i.x+i.width/2,cardCenter:b.x+b.width/2,iconBottom:i.bottom,titleTop:t.top,titleBottom:t.bottom,valueTop:v.top,valueBottom:v.bottom,unitTop:u.top,background:getComputedStyle(card).backgroundColor,align:getComputedStyle(value).textAlign,overflow:card.scrollWidth>card.clientWidth};
  }));assert.equal(cards.length,6);
  for(const card of cards){assert.ok(Math.abs(card.cardCenter-card.iconCenter)<2);assert.ok(card.iconBottom<=card.titleTop);assert.ok(card.titleBottom<=card.valueTop);assert.ok(card.valueBottom<=card.unitTop);assert.equal(card.align,'center');assert.equal(card.background,'rgb(255, 255, 255)');assert.ok(!card.overflow)}
  assert.ok(Math.max(...cards.map(c=>c.height))-Math.min(...cards.map(c=>c.height))<2);
  if(width===1440){assert.equal(new Set(cards.map(c=>Math.round(c.y))).size,2);assert.equal(new Set(cards.map(c=>Math.round(c.x))).size,3);await s.page.screenshot({path:'/tmp/aeriq-5b-centered-kpis.png'})}
  const surfaces=await s.page.locator('.chart-card,.chart-card__body,.chart-card__plot,.dashboard-panel,.table-scroll').evaluateAll(nodes=>nodes.map(n=>getComputedStyle(n).backgroundColor));assert.ok(surfaces.every(c=>c==='rgb(255, 255, 255)'));
  await navigate(s.page,'Flight Radar');await s.page.getByRole('checkbox',{name:'Historical trails',exact:true}).waitFor();assert.equal(await s.page.getByRole('checkbox',{name:'Historical trails',exact:true}).isChecked(),true);assert.equal(await s.page.getByRole('checkbox',{name:'Aircraft markers',exact:true}).isChecked(),true);
  await s.page.getByText(/Historical trails for 20 aircraft from eligible observations/).waitFor();const globe=s.page.locator('.radar-globe__viewport');await globe.scrollIntoViewIfNeeded();await globe.locator('canvas').waitFor();
  await s.page.getByLabel('Geographic camera preset').selectOption('europe');await globe.scrollIntoViewIfNeeded();await s.page.waitForFunction(()=>document.querySelector('output[aria-label="Globe camera center, latitude and longitude"]').value==='Center 50.0°, 16.0°');
  assert.ok(await s.page.locator('.globe-marker--aircraft:visible').count()>0);const on=await globe.screenshot();await s.page.getByRole('checkbox',{name:'Historical trails',exact:true}).uncheck();await globe.scrollIntoViewIfNeeded();const off=await globe.screenshot();assert.ok(!on.equals(off),'Eligible historical observations must visibly affect WebGL canvas alongside aircraft markers');
  await s.page.getByRole('checkbox',{name:'Historical trails',exact:true}).check();await globe.scrollIntoViewIfNeeded();if(width===1440)await s.page.screenshot({path:'/tmp/aeriq-5b-visible-trails.png'});
  assert.equal(await globe.evaluate(n=>getComputedStyle(n).backgroundColor),'rgb(20, 35, 46)');
  assert.equal(await s.page.evaluate(()=>document.documentElement.scrollWidth),width);assert.equal(s.requests(),baseline);results.push(`PASS centered white KPIs and simultaneous historical trails at ${width}px`);console.log(results.at(-1));
 }
 assert.deepEqual(s.errors,[]);assert.deepEqual(s.external,[]);await s.context.close();
 for(const mode of ['absent','restricted','gaps']){
  const data=makeFixture();if(mode==='gaps')data.data.radar.trajectories=[{...data.data.radar.trajectories[0],observed_at:'2026-12-21T09:00:00Z'},{...data.data.radar.trajectories[1],observed_at:'2026-12-21T10:00:00Z'}];else data.data.radar.trajectories=[];
  if(mode==='restricted')data.data.documentation.availability.trajectories='unavailable_public_permission_unconfirmed_or_prohibited';
  const state=await session(data,390);await state.page.goto(origin+'/radar');await state.page.getByRole('heading',{name:'Historical trajectory availability',exact:true}).waitFor();
  await state.page.getByText(mode==='restricted'?/Historical trajectory data is unavailable under/:mode==='absent'?/contains no historical trajectory observations/:/No continuous historical trail can be drawn/).waitFor();
  assert.deepEqual(state.external,[]);assert.deepEqual(state.errors,[]);await state.context.close();results.push(`PASS explicit ${mode} explanation`);console.log(results.at(-1));
 }
 console.log(JSON.stringify({results,externalRequests:0,realMotion:true,realWebGL:true}));
}finally{if(browser)await browser.close();server.kill('SIGTERM')}})().catch(e=>{console.error(e);process.exitCode=1});
