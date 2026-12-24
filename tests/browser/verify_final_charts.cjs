/* Focused chart verification; fixture data only, no external runtime traffic. */
const assert=require('node:assert/strict'),path=require('node:path'),{spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const snapshot=require('../fixtures/visual_snapshot.cjs')();
Object.assign(snapshot.data.overview.metrics,{aircraft_observed:120,airborne:84,grounded:24,unknown_status:12});snapshot.data.radar.positions.forEach((row,i)=>{row.on_ground=i<84?false:i<108?true:null});
const root=path.resolve(__dirname,'../..'),origin='http://127.0.0.1:4180';
const server=spawn(process.execPath,[path.join(root,'frontend/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','4180','--strictPort','--bypass-lock'],{cwd:path.join(root,'frontend'),stdio:['ignore','pipe','pipe'],env:{...process.env,VITE_API_BASE_URL:origin+'/mock',VITE_COGNITO_AUTHORITY:'',VITE_COGNITO_CLIENT_ID:''}});let logs='';server.stdout.on('data',v=>logs+=v);server.stderr.on('data',v=>logs+=v);
(async()=>{let browser;try{
for(let i=0;;i++){if(server.exitCode!==null)throw Error(logs);try{await fetch(origin);break}catch{if(i>100)throw Error('Local server did not start');await new Promise(r=>setTimeout(r,100))}}
browser=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1100},reducedMotion:'no-preference',serviceWorkers:'block'});const page=await context.newPage();const external=[],errors=[];let requests=0;
page.on('pageerror',e=>errors.push(e.message));await context.route('**/*',async route=>{const url=new URL(route.request().url());if(url.origin!==origin){external.push(url.origin);return route.abort()}if(!url.pathname.startsWith('/mock/'))return route.continue();const data=url.pathname.endsWith('dashboard')?(requests++,snapshot):url.pathname.endsWith('health')?{service:'AERIQ API',status:'healthy',environment:'test',version:'1'}:{execution_id:null,status:'NOT_STARTED'};try{await route.fulfill({json:{success:true,data}})}catch{}});
async function navigate(name){const link=page.getByRole('link',{name,exact:true}).first();if(!await link.isVisible())await page.getByRole('button',{name:'Open navigation menu'}).click();await link.click();await page.getByRole('heading',{level:1,name,exact:true}).waitFor()}
await page.goto(origin);await page.locator('.aircraft-status-donut__center .metric-value').filter({hasText:'120'}).waitFor();const baseline=requests;
for(const width of [390,768,1440]){
 await page.setViewportSize({width,height:1100});await navigate('Global Overview');
 await page.locator('.aircraft-status-donut__center .metric-value').filter({hasText:'120'}).waitFor();
 const donut=page.getByRole('article',{name:'Aircraft status',exact:true}),regional=page.getByRole('article',{name:'Regional traffic comparison',exact:true}),history=page.getByRole('article',{name:'Historical traffic observations',exact:true});
 await page.waitForFunction(()=>[...document.querySelectorAll('.analytical-grid__item')].every(n=>n.style.gridRowEnd.startsWith('span')));
 const db=await donut.boundingBox(),rb=await regional.boundingBox(),hb=await history.boundingBox();assert.ok(db.height<500,`Donut is too tall: ${db.height}`);
 if(width===1440){assert.ok(db.height>=380&&db.height<=440,`Desktop donut ${db.height}`);assert.ok(rb.height>700);assert.ok(hb.y>=db.y+db.height&&hb.y<rb.y+rb.height,'Historical card did not fill the space below the compact donut');}
 const legend=await page.getByRole('list',{name:'Aircraft status counts and percentages'}).textContent();assert.match(legend,/84 \(70%\)/);assert.match(legend,/24 \(20%\)/);assert.match(legend,/12 \(10%\)/);
 const palette=await donut.locator('.recharts-pie-sector path').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('fill')));assert.deepEqual(palette,['#4B9876','#FFAD00','#667580']);
 await regional.scrollIntoViewIfNeeded();await regional.locator('.recharts-yAxis-tick-labels text').first().waitFor();const labels=await regional.locator('.recharts-yAxis-tick-labels text').evaluateAll(nodes=>nodes.map(n=>n.getBoundingClientRect().top));assert.equal(labels.length,20);for(let i=1;i<labels.length;i++)assert.ok(labels[i]-labels[i-1]>=30);
 if(width===1440){await donut.scrollIntoViewIfNeeded();await page.screenshot({path:'/tmp/aeriq-final-compact-charts-desktop.png'})}
 for(const name of ['Traffic Analytics','Regional Intelligence','Operational Intelligence','Aircraft Explorer']){
  await navigate(name);await page.waitForFunction(()=>[...document.querySelectorAll('.analytical-grid__item')].every(n=>n.style.gridRowEnd.startsWith('span')));
  assert.ok(await page.locator('.analytical-grid').count());
  assert.ok((await page.locator('.chart-card').evaluateAll(nodes=>nodes.map(n=>getComputedStyle(n).backgroundColor))).every(c=>c==='rgb(255, 255, 255)'));
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
 }
 assert.equal(requests,baseline,'Layout changes must not add API calls');console.log('PASS chart layout, status palette/proportions and 20 readable categories at',width);
}
// A zero leading category must not shift the unknown-status slice color.
snapshot.data.overview.metrics={...snapshot.data.overview.metrics,aircraft_observed:120,airborne:0,grounded:0,unknown_status:120};snapshot.data.radar.positions.forEach(p=>p.on_ground=null);
await page.goto(origin);await page.locator('.aircraft-status-donut__legend').waitFor();await page.waitForFunction(()=>document.querySelectorAll('.recharts-pie-sector path').length===1);assert.equal(await page.locator('.recharts-pie-sector path').getAttribute('fill'),'#667580');
assert.deepEqual(external,[]);assert.deepEqual(errors,[]);console.log(JSON.stringify({viewportWidths:[390,768,1440],analyticalPagesChecked:5,zeroLeadingSliceColor:'passed',externalRequests:0,pageErrors:0}));await context.close();
}finally{if(browser)await browser.close();server.kill('SIGTERM')}})().catch(e=>{console.error(e);process.exitCode=1});
