/* Actual published aviation data only. No fixtures or mocked API responses.
 * An isolated production preview is proxied only for static hosting under the
 * existing allowed localhost origin; the user's dev server is left untouched.
 */
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=path.resolve(__dirname,'../..'),preview='http://127.0.0.1:4186',origin='http://localhost:5173',api='https://tjgx4x7o84.execute-api.ap-southeast-2.amazonaws.com';
const snapshot=JSON.parse(fs.readFileSync('/tmp/aeriq-6c-release/snapshot.private.json','utf8'));
assert.equal(JSON.parse(fs.readFileSync('/tmp/aeriq-6c-release/api-live-verified.json','utf8')).stack,'UPDATE_COMPLETE');
const server=spawn(process.execPath,[path.join(root,'frontend/node_modules/vite/bin/vite.js'),'preview','--host','127.0.0.1','--port','4186','--strictPort'],{cwd:path.join(root,'frontend'),stdio:['ignore','pipe','pipe']});let logs='';server.stdout.on('data',v=>logs+=v);server.stderr.on('data',v=>logs+=v);
const destinations=[['/','Global Overview'],['/radar','Flight Radar'],['/aircraft','Aircraft Explorer'],['/traffic','Traffic Analytics'],['/regions','Regional Intelligence'],['/operations','Operational Intelligence'],['/pipeline','Pipeline Monitoring'],['/manual','Flight Manual']];
(async()=>{let browser,diagnosticPage;try{
for(let i=0;;i++){if(server.exitCode!==null)throw Error(logs);try{await fetch(preview);break}catch{if(i>100)throw Error('Production preview startup');await new Promise(r=>setTimeout(r,100))}}
browser=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1100},reducedMotion:'no-preference',serviceWorkers:'block'});const page=await context.newPage();diagnosticPage=page;const errors=[],blocked=[],requests=[];let dashboardRequests=0;
page.on('response',async response=>{if(response.url().startsWith(api))console.log('LIVE RESPONSE',new URL(response.url()).pathname,response.status(),await response.headerValue('access-control-allow-origin'))});
page.on('requestfailed',request=>console.log('REQUEST FAILED',new URL(request.url()).pathname,request.failure()?.errorText));
page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
await context.route('**/*',async route=>{const request=route.request(),url=new URL(request.url());
 if(url.origin===origin){const response=await route.fetch({url:new URL(url.pathname+url.search,preview).href});return route.fulfill({response})}
 if(url.origin===api){assert.equal(request.method(),'GET','No update/ingestion requests allowed');requests.push(url.pathname);if(url.pathname.endsWith('/dashboard'))dashboardRequests++;return route.continue()}
 blocked.push(url.origin);return route.abort();
});
async function navigate(name){const link=page.getByRole('link',{name,exact:true}).first();if(!await link.isVisible())await page.getByRole('button',{name:'Open navigation menu'}).click();await link.click();await page.getByRole('heading',{level:1,name,exact:true}).waitFor()}
async function visibleKpis(){await page.waitForFunction(()=>[...document.querySelectorAll('.kpi-card')].every(card=>{for(let n=card;n instanceof HTMLElement;n=n.parentElement)if(Number(getComputedStyle(n).opacity)<.98)return false;return card.querySelector('.metric-value')?.textContent.trim()&&!card.querySelector('.loading-state')}))}
async function canvasFrame(){await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))}
await page.goto(origin);await page.locator('.aircraft-status-donut__center .metric-value').waitFor({timeout:60_000});await visibleKpis();const baseline=dashboardRequests;assert.equal(baseline,1,'Production must use one shared initial snapshot request');
assert.equal(await page.getByRole('button',{name:'Update data',exact:true}).count(),0);
await page.locator('.kpi-card').filter({has:page.getByText('Observed aircraft',{exact:true})}).getByText('16,524',{exact:true}).waitFor();
const rankings=page.getByRole('table',{name:'Observed airport connection rankings'});assert.equal(await rankings.locator('tbody tr').count(),10);
const top=rankings.locator('tbody tr').first();assert.match(await top.textContent(),/KACK.*KBOS.*50.*50/);assert.equal(await top.locator('.route-code').getAttribute('title'),'Nantucket Memorial Airport → Boston Logan International Airport');
const navigationChecks=[];
for(const width of (process.argv.includes('--interactions-only')?[]:[390,768,1440])){
 await page.setViewportSize({width,height:1100});
 for(const [,name]of destinations){await navigate(name);await visibleKpis();
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width,`${name}@${width} overflow`);
  assert.equal(await page.getByRole('button',{name:'Update data',exact:true}).count(),0);
  assert.equal(await page.getByText('Snapshot not yet published',{exact:true}).count(),0);
  if(name==='Operational Intelligence'){
   const value=await page.locator('.gauge__caption strong').textContent();assert.match(value,/89\.47%/);assert.equal(await page.locator('.gauge__outline').count(),0);
   const alt=page.getByRole('article',{name:'Altitude distribution',exact:true});assert.equal(await alt.locator('.recharts-yAxis-tick-labels text').count(),7);
  }
  if(name==='Flight Manual')assert.equal(await page.getByRole('navigation',{name:'Flight manual chapters'}).locator('a').count(),13);
  navigationChecks.push({width,page:name});
 }
 assert.equal(dashboardRequests,baseline,'Navigation must retain cached valid snapshot');console.log('PASS all 8 actual-data pages, KPI visibility and no overflow at',width);
}
await navigate('Flight Radar');const viewport=page.locator('.radar-globe__viewport');await viewport.scrollIntoViewIfNeeded();await viewport.locator('canvas').waitFor();await page.locator('.globe-marker--aircraft:visible').first().waitFor();
assert.equal(await page.getByRole('checkbox',{name:'Historical trails',exact:true}).isChecked(),true);
assert.equal(await page.getByRole('checkbox',{name:'Aircraft markers',exact:true}).isChecked(),true);
const camera=page.getByLabel('Geographic camera preset');await camera.selectOption('africa');await viewport.scrollIntoViewIfNeeded();await page.waitForFunction(()=>document.querySelector('output[aria-label="Globe camera center, latitude and longitude"]').value==='Center 2.0°, 20.0°');await canvasFrame();
const canvas=viewport.locator('canvas');const trailsOn=await canvas.screenshot();await page.getByRole('checkbox',{name:'Historical trails',exact:true}).uncheck();await canvasFrame();const trailsOff=await canvas.screenshot();assert.ok(!trailsOn.equals(trailsOff),'Actual historical paths must affect the canvas');await page.getByRole('checkbox',{name:'Historical trails',exact:true}).check();
for(const mode of ['All Aircraft','Flight Trails','Route Network','Airports','Traffic Density']){const button=page.getByRole('button',{name:mode,exact:true});await button.click();assert.equal(await button.getAttribute('aria-pressed'),'true');await viewport.scrollIntoViewIfNeeded();await canvasFrame()}
await page.getByRole('button',{name:'Route Network',exact:true}).click();await camera.selectOption('north-america');await viewport.scrollIntoViewIfNeeded();await page.waitForFunction(()=>document.querySelector('output[aria-label="Globe camera center, latitude and longitude"]').value==='Center 38.0°, -98.0°');await canvasFrame();
const arcsOn=await canvas.screenshot();await page.getByRole('checkbox',{name:'Airport connections',exact:true}).uncheck();await canvasFrame();const arcsOff=await canvas.screenshot();assert.ok(!arcsOn.equals(arcsOff),'Published airport connections must visibly render');await page.getByRole('checkbox',{name:'Airport connections',exact:true}).check();await canvasFrame();await page.screenshot({path:'/tmp/aeriq-6c-real-routes.png'});
await page.getByRole('button',{name:'Traffic Density',exact:true}).click();await viewport.scrollIntoViewIfNeeded();await canvasFrame();const densityOn=await canvas.screenshot();await page.getByRole('checkbox',{name:'Traffic density',exact:true}).uncheck();await canvasFrame();assert.ok(!densityOn.equals(await canvas.screenshot()),'Actual sampled density must affect canvas');
await page.getByRole('button',{name:'Reset camera',exact:true}).click();await viewport.scrollIntoViewIfNeeded();await page.waitForFunction(()=>document.querySelector('output[aria-label="Globe camera center, latitude and longitude"]').value==='Center 18.0°, 10.0°');
await navigate('Aircraft Explorer');const search=page.getByRole('searchbox',{name:'Search aircraft',exact:true});await search.fill(snapshot.data.aircraft.directory[0].icao24);await page.getByRole('button',{name:snapshot.data.aircraft.directory[0].icao24.toUpperCase(),exact:true}).waitFor();await search.fill('');
await navigate('Operational Intelligence');await page.screenshot({path:'/tmp/aeriq-6c-real-operations.png'});
await navigate('Flight Manual');await page.goBack();await page.getByRole('heading',{level:1,name:'Operational Intelligence'}).waitFor();await page.goForward();await page.getByRole('heading',{level:1,name:'Flight Manual'}).waitFor();
assert.equal(dashboardRequests,1);assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
const result={actual_data:true,real_motion:true,real_webgl:true,route_viewport_checks:navigationChecks.length||JSON.parse(fs.readFileSync('/tmp/aeriq-6c-release/navigation-verified.json','utf8')).route_viewport_checks,viewports:[390,768,1440],dashboard_requests:dashboardRequests,api_GET_paths:requests,synthetic_responses:0,console_errors:errors,blocked_external_requests:blocked,all_five_modes:'passed',route_arcs:'rendered actual source data',historical_trails:'rendered alongside positions',density:'passed',camera_reset:'passed',public_viewer_update_controls:'absent',back_forward_cache:'passed'};
fs.writeFileSync('/tmp/aeriq-6c-release/live-browser-results.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result));await context.close();
}catch(error){if(diagnosticPage&&!diagnosticPage.isClosed()){const text=(await diagnosticPage.locator('body').innerText()).slice(0,4500);fs.writeFileSync('/tmp/aeriq-6c-release/browser-failure-state.txt',text);console.error(text);await diagnosticPage.screenshot({path:'/tmp/aeriq-6c-browser-failure.png'});}throw error;}finally{if(browser)await browser.close();server.kill('SIGTERM')}})().catch(error=>{console.error(error);process.exitCode=1});
