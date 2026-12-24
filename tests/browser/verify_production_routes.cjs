/* Production bundle only. Every API request is fulfilled locally before network
 * access, irrespective of the baked public API hostname. No provider/AWS calls. */
const assert=require('node:assert/strict'),path=require('node:path'),{spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const fixture=require('../fixtures/visual_snapshot.cjs')();
const root=path.resolve(__dirname,'../..'),origin='http://127.0.0.1:4182';
const server=spawn(process.execPath,[path.join(root,'frontend/node_modules/vite/bin/vite.js'),'preview','--host','127.0.0.1','--port','4182','--strictPort'],{cwd:path.join(root,'frontend'),stdio:['ignore','pipe','pipe']});
let logs='';server.stdout.on('data',v=>logs+=v);server.stderr.on('data',v=>logs+=v);
const routes=[['/','Global Overview'],['/aircraft','Aircraft Explorer'],['/traffic','Traffic Analytics'],['/regions','Regional Intelligence'],['/operations','Operational Intelligence'],['/pipeline','Pipeline Monitoring'],['/manual','Flight Manual'],['/radar','Flight Radar']];
(async()=>{let browser;try{
for(let i=0;;i++){if(server.exitCode!==null)throw Error(logs);try{await fetch(origin);break}catch{if(i>100)throw Error('Preview did not start');await new Promise(r=>setTimeout(r,100))}}
browser=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1100},serviceWorkers:'block'});const page=await context.newPage();let requests=0;const blocked=[],errors=[],assets=[];
page.on('pageerror',e=>errors.push(e.message));
await context.route('**/*',async r=>{const url=new URL(r.request().url());if(url.pathname.includes('/api/v1/')){
 const data=url.pathname.endsWith('/dashboard')?(requests++,fixture):url.pathname.endsWith('/health')?{service:'AERIQ API',status:'healthy',environment:'test',version:'1'}:{execution_id:null,status:'NOT_STARTED'};
 return r.fulfill({json:{success:true,data}});
}if(url.origin!==origin){blocked.push(url.origin);return r.abort()}if(url.pathname.endsWith('.js'))assets.push(url.pathname);return r.continue()});
await page.goto(origin);await page.getByRole('heading',{level:1,name:'Global Overview'}).waitFor();await page.locator('.aircraft-status-donut').waitFor();const baseline=requests;
assert.ok(!assets.some(n=>/FlightManualPage|FlightRadarPage|GlobeRadar|AircraftExplorerPage/.test(n)),'Unvisited routes were prefetched');
assert.equal(await page.getByRole('button',{name:'Update data',exact:true}).count(),0);
const initialAssets=[...new Set(assets)];
for(const [,name]of routes.slice(1)){
 await page.getByRole('link',{name,exact:true}).first().click();await page.getByRole('heading',{level:1,name,exact:true}).waitFor();
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),1440);
}
assert.equal(requests,baseline,'Navigation refetched shared snapshot');
await page.goBack();await page.getByRole('heading',{level:1,name:'Flight Manual',exact:true}).waitFor();
await page.goForward();await page.getByRole('heading',{level:1,name:'Flight Radar',exact:true}).waitFor();assert.equal(requests,baseline);
await page.getByRole('link',{name:'Aircraft Explorer',exact:true}).first().click();await page.getByRole('heading',{level:1,name:'Aircraft Explorer'}).waitFor();
const catalogSearch=page.getByRole('searchbox',{name:'Search aircraft',exact:true});await catalogSearch.fill('TEST-120');await page.getByRole('button',{name:'000078',exact:true}).waitFor();
await catalogSearch.fill('NO-MATCH-FIXTURE');await page.getByText('No aircraft records match this search.',{exact:true}).waitFor();await catalogSearch.fill('');
await page.getByRole('link',{name:'Flight Radar',exact:true}).first().click();await page.getByRole('heading',{level:1,name:'Flight Radar'}).waitFor();
const radarSearch=page.getByRole('searchbox',{name:'Search ICAO, registration, type or callsign'});await radarSearch.fill('TEST1');await page.getByLabel('Aircraft status',{exact:true}).selectOption('grounded');
await page.getByLabel('Minimum altitude',{exact:true}).fill('30000');await page.getByText('No published latest positions match the current filters.',{exact:true}).waitFor();
await page.getByLabel('Minimum altitude',{exact:true}).fill('');await page.getByLabel('Aircraft status',{exact:true}).selectOption('all');await radarSearch.fill('');assert.equal(requests,baseline);
for(const [route,name]of routes){await page.goto(origin+route);await page.getByRole('heading',{level:1,name,exact:true}).waitFor()}
assert.deepEqual(blocked,[]);assert.deepEqual(errors,[]);console.log(JSON.stringify({directRoutes:8,cachedRoutes:8,backForward:'passed',aircraftSearchFilters:'passed',routePrefetch:'none',initialJavaScriptAssets:initialAssets,externalNetworkRequests:0,pageErrors:0,realDataVerified:false}));await context.close();
}finally{if(browser)await browser.close();server.kill('SIGTERM')}})().catch(e=>{console.error(e);process.exitCode=1});
