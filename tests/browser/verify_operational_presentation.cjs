/* Focused chart verification; fixture data only, no external runtime traffic. */
const assert=require('node:assert/strict'),path=require('node:path'),{spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const snapshot=require('../fixtures/visual_snapshot.cjs')();
Object.assign(snapshot.data.overview.metrics,{aircraft_observed:120,airborne:84,grounded:24,unknown_status:12});snapshot.data.radar.positions.forEach((row,i)=>{row.on_ground=i<84?false:i<108?true:null});
snapshot.data.operations.altitude_distribution=['unknown','40000_plus','30000_39999','20000_29999','10000_19999','below_10000','ground'].map((altitude_band,i)=>({altitude_band,observation_count:i+1}));
snapshot.data.operations.speed_distribution=['unknown','500_plus','400_499','250_399','100_249','below_100'].map((speed_band,i)=>({speed_band,observation_count:i+1}));
const root=path.resolve(__dirname,'../..'),origin='http://127.0.0.1:4180';
const server=spawn(process.execPath,[path.join(root,'frontend/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','4180','--strictPort','--bypass-lock'],{cwd:path.join(root,'frontend'),stdio:['ignore','pipe','pipe'],env:{...process.env,VITE_API_BASE_URL:origin+'/mock',VITE_COGNITO_AUTHORITY:'',VITE_COGNITO_CLIENT_ID:''}});let logs='';server.stdout.on('data',v=>logs+=v);server.stderr.on('data',v=>logs+=v);
(async()=>{let browser;try{
for(let i=0;;i++){if(server.exitCode!==null)throw Error(logs);try{await fetch(origin);break}catch{if(i>100)throw Error('Local server did not start');await new Promise(r=>setTimeout(r,100))}}
browser=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1100},reducedMotion:'no-preference',serviceWorkers:'block'});const page=await context.newPage();const external=[],errors=[];let requests=0;
page.on('pageerror',e=>errors.push(e.message));await context.route('**/*',async route=>{const url=new URL(route.request().url());if(url.origin!==origin){external.push(url.origin);return route.abort()}if(!url.pathname.startsWith('/mock/'))return route.continue();const data=url.pathname.endsWith('dashboard')?(requests++,snapshot):url.pathname.endsWith('health')?{service:'AERIQ API',status:'healthy',environment:'test',version:'1'}:{execution_id:null,status:'NOT_STARTED'};try{await route.fulfill({json:{success:true,data}})}catch{}});
async function navigate(name){const link=page.getByRole('link',{name,exact:true}).first();if(!await link.isVisible())await page.getByRole('button',{name:'Open navigation menu'}).click();await link.click();await page.getByRole('heading',{level:1,name,exact:true}).waitFor()}
await page.goto(origin+'/operations');await page.locator('.gauge__caption strong').waitFor();const baseline=requests;
for(const width of [390,768,1440]){
 await page.setViewportSize({width,height:1100});
 const gauge=page.locator('.gauge');await gauge.scrollIntoViewIfNeeded();
 assert.equal(await gauge.locator('.gauge__outline').count(),0);
 assert.match(await gauge.locator('strong').textContent(),/^77[.,]78%$/);
 assert.equal(await gauge.locator('.gauge__label').textContent(),'Airborne share');
 assert.equal(await gauge.locator('.gauge__track').evaluate(n=>getComputedStyle(n).stroke),'rgb(232, 237, 242)');
 assert.equal(await gauge.locator('.gauge__value').evaluate(n=>getComputedStyle(n).stroke),'rgb(215, 25, 33)');
 const bounds=await gauge.boundingBox(),caption=await gauge.locator('.gauge__caption strong').boundingBox();
 assert.ok(caption.x>bounds.x+bounds.width*.15&&caption.x+caption.width<bounds.x+bounds.width*.85,'Value overlaps gauge ring');
 for(const [title,expected,unit] of [
 ['Altitude distribution',['Ground','Below 10,000','10,000–19,999','20,000–29,999','30,000–39,999','40,000+','Unknown'],'ft'],
 ['Ground speed distribution',['Below 100','100–249','250–399','400–499','500+','Unknown'],'kt']]){
  const card=page.getByRole('article',{name:title,exact:true});await card.scrollIntoViewIfNeeded();
  const labels=card.locator('.recharts-yAxis-tick-labels text');await labels.first().waitFor();
  assert.deepEqual(await labels.locator('title').allTextContents(),expected);
  await card.getByRole('button',{name:'Explore accessible values'}).click();
  assert.match(await card.locator('table caption').textContent(),new RegExp('\\('+unit+'\\)'));
  assert.equal(await card.locator('tbody tr').count(),expected.length);
  assert.equal(await card.locator('tbody tr').first().locator('td').textContent(),String(expected.length));
  await card.getByRole('button',{name:'Hide accessible values'}).click();
 }
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
 await gauge.scrollIntoViewIfNeeded();await page.screenshot({path:'/tmp/aeriq-operational-'+width+'.png'});
 console.log('PASS gauge, ordered distributions, units, preserved counts and no overflow at',width);
}
assert.deepEqual(external,[]);assert.deepEqual(errors,[]);assert.equal(requests,baseline);console.log('PASS real Motion animations; 0 external requests; 0 page errors; no added snapshot requests during resize');await context.close();
}finally{if(browser)await browser.close();server.kill('SIGTERM')}})().catch(e=>{console.error(e);process.exitCode=1});
