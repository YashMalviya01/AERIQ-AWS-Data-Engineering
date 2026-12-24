/* Batch 5B: real WebGL/Motion, fixture-only API, all nonlocal traffic blocked.
 * Requires an existing Playwright installation via PLAYWRIGHT_MODULE.
 */
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const {spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const fixture=require('../fixtures/visual_snapshot.cjs')();
const root=path.resolve(__dirname,'../..'), origin='http://127.0.0.1:4178';
const server=spawn(process.execPath,[path.join(root,'frontend/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','4178','--strictPort','--bypass-lock'],{cwd:path.join(root,'frontend'),stdio:['ignore','pipe','pipe'],env:{...process.env,VITE_API_BASE_URL:origin+'/mock',VITE_COGNITO_AUTHORITY:'',VITE_COGNITO_CLIENT_ID:''}});
let logs='';server.stdout.on('data',v=>logs+=v);server.stderr.on('data',v=>logs+=v);
const destinations=[['/','Global Overview'],['/radar','Flight Radar'],['/aircraft','Aircraft Explorer'],['/traffic','Traffic Analytics'],['/regions','Regional Intelligence'],['/operations','Operational Intelligence'],['/pipeline','Pipeline Monitoring'],['/manual','Flight Manual']];
const result={viewports:[],navigationChecks:0,external:[],errors:[],screenshots:[],checks:[]};
async function navigate(page,name){
  const link=page.getByRole('link',{name,exact:true}).first();
  if(!await link.isVisible())await page.getByRole('button',{name:'Open navigation menu'}).click();
  await link.click();await page.getByRole('heading',{level:1,name,exact:true}).waitFor();
}
async function checkLayout(page,name,width){
  await page.waitForFunction(()=>[...document.querySelectorAll('.kpi-card')].every(c=>{let n=c;while(n instanceof HTMLElement){if(Number(getComputedStyle(n).opacity)<.98)return false;n=n.parentElement}return !!c.querySelector('.metric-value')&&!c.querySelector('.loading-state')}));
  const state=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,width:innerWidth,heading:document.querySelector('h1').getBoundingClientRect().top,header:document.querySelector('.app-header').getBoundingClientRect().bottom,background:getComputedStyle(document.body).backgroundColor,scrollY}));
  assert.ok(state.scroll<=width+1,`${name}@${width}: horizontal overflow ${state.scroll}`);
  assert.ok(state.heading>=state.header-1,`${name}@${width}: heading hidden under sticky header (${state.heading}/${state.header}, scroll ${state.scrollY})`);
  assert.equal(state.background,'rgb(232, 237, 242)');
  result.navigationChecks++;
}
(async()=>{let browser;try{
  for(let i=0;;i++){if(server.exitCode!==null)throw Error(logs);try{await fetch(origin);break}catch{if(i>100)throw Error('Server startup');await new Promise(r=>setTimeout(r,100))}}
  browser=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
  const context=await browser.newContext({viewport:{width:1440,height:1100},reducedMotion:'no-preference',serviceWorkers:'block'});
  let requests=0;
  await context.route('**/*',async route=>{const url=new URL(route.request().url());if(url.origin!==origin){result.external.push(url.origin);return route.abort()}if(!url.pathname.startsWith('/mock/'))return route.continue();let data;if(url.pathname.endsWith('/dashboard')){requests++;data=fixture}else if(url.pathname.endsWith('/health'))data={service:'AERIQ API',status:'healthy',environment:'test',version:'1'};else data={execution_id:null,status:'NOT_STARTED'};try{await route.fulfill({json:{success:true,data}})}catch{}});
  const page=await context.newPage();page.on('pageerror',e=>result.errors.push(e.message));
  await page.goto(origin);await page.locator('.kpi-card .metric-value').first().waitFor();
  const snapshotBaseline=requests;
  for(const width of (process.argv.includes('--interactions-only') ? [] : [320,390,768,1024,1440,1920])){
    await page.setViewportSize({width,height:1100});
    for(const [,name] of destinations){await navigate(page,name);await checkLayout(page,name,width);
      if(name==='Flight Radar'){
        await page.locator('.radar-globe canvas').waitFor();
        await page.locator('.radar-globe').scrollIntoViewIfNeeded();
        await page.waitForFunction(()=>{const container=document.querySelector('.radar-globe__viewport').getBoundingClientRect(),canvas=document.querySelector('.radar-globe canvas').getBoundingClientRect();return Math.abs(container.width-canvas.width)<2&&Math.abs(container.height-canvas.height)<2});
        const box=await page.locator('.radar-globe__viewport').boundingBox();assert.ok(box.width<=width&&box.height>=300);
        if([390,1440].includes(width)){const file=`/tmp/aeriq-5b-globe-${width}.png`;await page.screenshot({path:file});result.screenshots.push(file)}
      }
      if(name==='Traffic Analytics'){
        const charts=page.locator('.category-chart');assert.equal(await charts.count(),2);
        for(const chart of await charts.all()){
          await chart.scrollIntoViewIfNeeded();
          await chart.locator('.recharts-yAxis-tick-labels text').first().waitFor();
          const ticks=await chart.locator('.recharts-yAxis-tick-labels text').evaluateAll(nodes=>nodes.map(n=>({text:n.textContent,y:n.getBoundingClientRect().top,height:n.getBoundingClientRect().height})));
          assert.equal(ticks.length,20);for(let i=1;i<ticks.length;i++)assert.ok(ticks[i].y-ticks[i-1].y>=30,'Category rows overlap');
        }
        if([390,1440].includes(width)){await charts.first().scrollIntoViewIfNeeded();const file=`/tmp/aeriq-5b-charts-${width}.png`;await page.screenshot({path:file});result.screenshots.push(file)}
      }
    }
    assert.equal(requests,snapshotBaseline,'Route changes must not fetch extra dashboard snapshots');
    result.viewports.push(width);console.log('PASS responsive routes and chart/globe geometry',width);
  }
  for(const width of [320,1440]) {
    await page.setViewportSize({width,height:1100});await navigate(page,'Flight Manual');
    const anchor=page.getByRole('navigation',{name:'Flight manual chapters'}).locator('a').nth(7);
    const target=(await anchor.getAttribute('href')).slice(1);await anchor.click();
    await page.waitForFunction(id=>{const top=document.getElementById(id).getBoundingClientRect().top,header=document.querySelector('.app-header').getBoundingClientRect().bottom;return top>=header&&top<header+48},target);
  }
  result.checks.push('manual chapter anchors clear the measured mobile and desktop sticky header');
  await page.setViewportSize({width:1440,height:1100});await navigate(page,'Flight Radar');
  const globe=page.locator('.radar-globe__viewport');await globe.scrollIntoViewIfNeeded();
  await page.locator('.globe-marker--aircraft').first().waitFor();
  const visible=page.locator('.globe-marker--aircraft:visible').first();await visible.focus();await page.keyboard.press('Enter');
  await page.locator('.globe-marker--selected').waitFor();assert.match(page.url(),/icao24=/);
  await page.getByRole('button',{name:'Reset camera',exact:true}).click();await page.waitForTimeout(850);assert.doesNotMatch(page.url(),/icao24=/);
  await globe.scrollIntoViewIfNeeded();const before=await globe.screenshot();
  await page.getByRole('button',{name:'Zoom in on globe'}).click();await page.waitForTimeout(350);const after=await globe.screenshot();assert.ok(!before.equals(after),'Zoom did not change rendered globe');
  await page.getByRole('button',{name:'Reset camera',exact:true}).click();await page.waitForTimeout(850);
  await globe.scrollIntoViewIfNeeded();const rotatedBefore=await globe.screenshot();
  const bounds=await globe.boundingBox();await page.mouse.move(bounds.x+bounds.width/2,bounds.y+bounds.height/2);
  await page.mouse.down();await page.mouse.move(bounds.x+bounds.width/2+100,bounds.y+bounds.height/2+20,{steps:12});await page.mouse.up();await page.waitForTimeout(400);
  assert.ok(!rotatedBefore.equals(await globe.screenshot()),'Dragging did not rotate globe');
  await page.getByRole('button',{name:'Reset camera',exact:true}).click();await page.waitForTimeout(850);
  await page.getByLabel('Geographic camera preset').selectOption('asia');await globe.scrollIntoViewIfNeeded();
  await page.waitForFunction(()=>document.querySelector('output[aria-label="Globe camera center, latitude and longitude"]').value==='Center 25.0°, 105.0°');
  await page.getByRole('button',{name:'Reset camera',exact:true}).click();await page.waitForTimeout(850);
  await globe.scrollIntoViewIfNeeded();
  await page.waitForFunction(()=>document.querySelector('output[aria-label="Globe camera center, latitude and longitude"]').value==='Center 18.0°, 10.0°');
  result.checks.push('manual globe rotation, geographic presets and reset reaches the actual global center');
  for(const mode of ['Flight Trails','Route Network','Airports','All Aircraft']) { const control=page.getByRole('button',{name:mode,exact:true});await control.click();assert.equal(await control.getAttribute('aria-pressed'),'true'); }
  await page.getByRole('button',{name:'Traffic Density',exact:true}).click();await globe.scrollIntoViewIfNeeded();const density=await globe.screenshot();
  await page.getByRole('checkbox',{name:'Traffic density',exact:true}).uncheck();await globe.scrollIntoViewIfNeeded();
  assert.ok(!density.equals(await globe.screenshot()),'Hex-bin density layer did not affect canvas');
  await page.getByRole('checkbox',{name:'Traffic density',exact:true}).check();await globe.scrollIntoViewIfNeeded();
  const densityFile='/tmp/aeriq-5b-density.png';await page.screenshot({path:densityFile});result.screenshots.push(densityFile);
  result.checks.push('keyboard aircraft selection, camera reset from global, zoom, actual density rendering');
  await page.getByRole('button',{name:'All Aircraft',exact:true}).click();
  await page.getByRole('checkbox',{name:'Aircraft markers',exact:true}).uncheck();assert.equal(await page.locator('.globe-marker--aircraft').count(),0);
  await page.getByRole('checkbox',{name:'Aircraft markers',exact:true}).check();
  result.checks.push('accessible layer controls and marker visibility');
  await navigate(page,'Traffic Analytics');const chart=page.locator('.category-chart').first();await chart.scrollIntoViewIfNeeded();
  const bar=chart.locator('.recharts-bar-rectangle path').first();await bar.hover();
  await page.locator('.chart-tooltip-portal .chart-tooltip').waitFor();
  const tooltip=await page.locator('.chart-tooltip-portal').boundingBox();assert.ok(tooltip.x>=0&&tooltip.x+tooltip.width<=1440&&tooltip.y>=0&&tooltip.y+tooltip.height<=1100);
  assert.match(await page.locator('.chart-tooltip-portal').textContent(),/International Airport/);assert.match(await page.locator('.chart-tooltip-portal').textContent(),/aircraft observations/);
  result.checks.push('full-name and unit tooltip remains within viewport');
  await navigate(page,'Aircraft Explorer');await page.getByRole('button',{name:'Explore all 25 categories'}).click();await page.getByText('All 25 categories',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Explore accessible values'}).click();assert.equal(await page.locator('.category-chart__table tbody tr').count(),25);
  result.checks.push('all categories remain accessible beyond the ranking');
  await navigate(page,'Pipeline Monitoring');await page.locator('.architecture__route').scrollIntoViewIfNeeded();
  await page.waitForFunction(()=>document.querySelector('.architecture').dataset.flowActive==='true');
  const dot=page.locator('.architecture__flow-dot').first();const initial=await dot.evaluate(n=>getComputedStyle(n).offsetDistance);await page.waitForTimeout(300);const moved=await dot.evaluate(n=>getComputedStyle(n).offsetDistance);assert.notEqual(initial,moved);
  await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));await page.waitForFunction(()=>document.querySelector('.architecture').dataset.flowActive==='false');
  await page.emulateMedia({reducedMotion:'reduce'});await page.locator('.architecture__route').scrollIntoViewIfNeeded();assert.equal(await dot.evaluate(n=>getComputedStyle(n).display),'none');
  result.checks.push('illustrative flow moves, pauses offscreen and respects reduced motion');
  // WebGL fallback has a separate isolated context, with no requests to production.
  const fallback=await context.newPage();await fallback.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){return type==='webgl'||type==='experimental-webgl'||type==='webgl2'?null:original.call(this,type,...args)}});
  await fallback.goto(origin+'/radar');await fallback.getByText('Current renderer: lightweight coordinate map',{exact:true}).waitFor();assert.equal(await fallback.locator('.radar-globe canvas').count(),0);await fallback.close();result.checks.push('coordinate-map fallback');
  assert.deepEqual(result.external,[]);assert.deepEqual(result.errors,[]);
  fs.writeFileSync(process.argv.includes('--interactions-only')?'/tmp/aeriq-5b-interactions-results.json':'/tmp/aeriq-5b-browser-results.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result));await context.close();
}finally{if(browser)await browser.close();server.kill('SIGTERM')}})().catch(error=>{console.error(error);process.exitCode=1});
