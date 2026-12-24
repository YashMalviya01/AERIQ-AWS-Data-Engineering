/* Actual OIDC client + locally controlled identity/API responses, never Cognito.
 * RSA key is ephemeral test-only; no real identities/tokens/credentials loaded. */
const assert=require('node:assert/strict'),path=require('node:path'),{spawn}=require('node:child_process'),crypto=require('node:crypto');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const snapshot=require('../fixtures/dashboard_snapshot.json');
const origin='http://127.0.0.1:4184',issuer=origin+'/oidc',root=path.resolve(__dirname,'../..');
const {privateKey,publicKey}=crypto.generateKeyPairSync('rsa',{modulusLength:2048});
const publicJwk={...publicKey.export({format:'jwk'}),kid:'local-fixture',use:'sig',alg:'RS256'};
const jwt=payload=>{const encode=x=>Buffer.from(JSON.stringify(x)).toString('base64url');const unsigned=encode({alg:'RS256',kid:'local-fixture',typ:'JWT'})+'.'+encode(payload);return unsigned+'.'+crypto.sign('RSA-SHA256',Buffer.from(unsigned),privateKey).toString('base64url')};
const server=spawn(process.execPath,[path.join(root,'frontend/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','4184','--strictPort','--bypass-lock'],{cwd:path.join(root,'frontend'),stdio:['ignore','pipe','pipe'],env:{...process.env,VITE_API_BASE_URL:origin+'/mock',VITE_COGNITO_AUTHORITY:issuer,VITE_COGNITO_CLIENT_ID:'local-fixture-client',VITE_COGNITO_REDIRECT_URI:origin,VITE_COGNITO_LOGOUT_URI:origin}});
let logs='';server.stdout.on('data',v=>logs+=v);server.stderr.on('data',v=>logs+=v);
(async()=>{let browser;try{
for(let i=0;;i++){if(server.exitCode!==null)throw Error(logs);try{await fetch(origin);break}catch{if(i>100)throw Error('Local auth server startup');await new Promise(r=>setTimeout(r,100))}}
browser=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
for(const role of ['recruiter','administrator','failed']){
 const context=await browser.newContext({viewport:{width:1440,height:1100},serviceWorkers:'block'});const page=await context.newPage();let nonce,challenge,exchanges=0,posts=0;const external=[],errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await context.route('**/*',async route=>{const request=route.request(),url=new URL(request.url());if(url.origin!==origin){external.push(url.origin);return route.abort()}
  const json=data=>route.fulfill({json:data});
  if(url.pathname==='/oidc/.well-known/openid-configuration')return json({issuer,authorization_endpoint:issuer+'/authorize',token_endpoint:issuer+'/token',jwks_uri:issuer+'/keys',response_types_supported:['code'],subject_types_supported:['public'],id_token_signing_alg_values_supported:['RS256'],code_challenge_methods_supported:['S256']});
  if(url.pathname==='/oidc/keys')return json({keys:[publicJwk]});
  if(url.pathname==='/oidc/authorize'){
   nonce=url.searchParams.get('nonce');challenge=url.searchParams.get('code_challenge');assert.equal(url.searchParams.get('code_challenge_method'),'S256');assert.ok(challenge);
   const callback=new URL(url.searchParams.get('redirect_uri'));assert.equal(callback.origin,origin);callback.searchParams.set('code','local-fixture-code');callback.searchParams.set('state',url.searchParams.get('state'));
   return route.fulfill({status:302,headers:{location:callback.href},body:''});
  }
  if(url.pathname==='/oidc/token'){
   const form=new URLSearchParams(request.postData());assert.equal(form.get('code'),'local-fixture-code');assert.equal(crypto.createHash('sha256').update(form.get('code_verifier')).digest('base64url'),challenge);exchanges++;
   if(role==='failed')return route.fulfill({status:400,json:{error:'invalid_grant',error_description:'Local test rejection'}});
   const now=Math.floor(Date.now()/1000);return json({access_token:'local-'+role,token_type:'Bearer',expires_in:3600,scope:'openid email',id_token:jwt({iss:issuer,sub:'local-'+role,aud:'local-fixture-client',iat:now,exp:now+3600,nonce,email:'fixture@example.invalid','cognito:groups':role==='administrator'?['aeriq-admins']:['aeriq-recruiters']})});
  }
  if(url.pathname.startsWith('/mock/')){
   if(request.method()==='POST'){posts++;assert.equal(role,'administrator');assert.equal(request.headers().authorization,'Bearer local-administrator');return route.fulfill({status:409,json:{success:false,error:{code:'PIPELINE_BUSY',message:'Fixture pipeline is busy.'}}})}
   const data=url.pathname.endsWith('dashboard')?snapshot:url.pathname.endsWith('health')?{service:'AERIQ API',status:'healthy',environment:'test',version:'1'}:{execution_id:null,status:'NOT_STARTED'};return json({success:true,data});
  }
  return route.continue();
 });
 await page.goto(origin);await page.getByRole('button',{name:'Administrator sign-in',exact:true}).waitFor();await page.getByRole('button',{name:'Administrator sign-in',exact:true}).click();if(role==='failed'){
  await page.getByText('Authentication unavailable',{exact:true}).waitFor();assert.equal(exchanges,1);assert.equal(await page.getByRole('button',{name:'Update data',exact:true}).count(),0);assert.ok(!page.url().includes('code='));assert.deepEqual(errors,[]);assert.deepEqual(external,[]);console.log('PASS failed callback handled once without unhandled errors or update access');await context.close();continue;
 }
 await page.getByRole('button',{name:'Sign out of administrator session',exact:true}).waitFor();assert.equal(exchanges,1);
 if(role==='administrator'){
  await page.getByRole('button',{name:'Update data',exact:true}).click();await page.getByRole('dialog',{name:'Confirm data update'}).waitFor();assert.equal(posts,0);await page.getByRole('button',{name:'CONFIRM UPDATE',exact:true}).click();await page.getByText(/pipeline.*busy/i).first().waitFor();assert.equal(posts,1);
 }else{assert.equal(await page.getByRole('button',{name:'Update data',exact:true}).count(),0);assert.equal(posts,0)}
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);console.log('PASS',role,'local OIDC code/PKCE flow and manual-update visibility; zero external requests');await context.close();
}
}finally{if(browser)await browser.close();server.kill('SIGTERM')}})().catch(e=>{console.error(e);process.exitCode=1});
