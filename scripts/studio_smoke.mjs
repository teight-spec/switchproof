/** Optional genuine-browser QA. Node 22+, installed Chrome, no npm dependencies. */
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {spawn,execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const repo=fileURLToPath(new URL('../',import.meta.url));
const temp=await fs.mkdtemp(path.join(os.tmpdir(),'switchproof-browser-'));
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const python=process.env.PYTHON||'python3';
const chrome=process.env.CHROME||({darwin:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',linux:'google-chrome'}[process.platform]);
if(!chrome)throw Error('Set CHROME to the installed browser executable.');
let browser,web,socket;
async function waitFor(f, timeout=18000){const end=Date.now()+timeout;let last;while(Date.now()<end){try{const v=await f();if(v)return v}catch(e){last=e}await pause(90)}throw Error('Timed out: '+(last||f.toString()).toString().slice(0,200))}
try{
 web=spawn(python,['-u','-c','from switchproof.studio import create_server;s=create_server();print("http://"+s.host+s.prefix,flush=True);s.serve_forever()'],{cwd:repo,stdio:['ignore','pipe','pipe']});
 let addr='';web.stdout.on('data',b=>addr+=b);await waitFor(()=>addr.includes('\n'));addr=addr.trim();
 browser=spawn(chrome,['--headless','--disable-background-networking','--disable-default-apps','--disable-extensions','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+temp,'about:blank'],{stdio:'ignore'});
 const port=await waitFor(async()=>(await fs.readFile(path.join(temp,'DevToolsActivePort'),'utf8')).trim().split('\n')[0]);
 const pages=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 socket=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);await new Promise((res,rej)=>{socket.onopen=res;socket.onerror=rej});
 const pending=new Map();let serial=0;const exceptions=[],external=[];
 socket.onmessage=({data})=>{const m=JSON.parse(data);if(m.id&&pending.has(m.id)){const[resolve,reject]=pending.get(m.id);pending.delete(m.id);m.error?reject(Error(m.error.message)):resolve(m.result)}
 else if(m.method==='Runtime.exceptionThrown')exceptions.push(m.params.exceptionDetails.text);
 else if(m.method==='Network.requestWillBeSent'){const url=m.params.request.url;if(/^https?:/.test(url)&&new URL(url).hostname!=='127.0.0.1')external.push(url)}};
 const rpc=(method,params={})=>new Promise((resolve,reject)=>{const id=++serial;pending.set(id,[resolve,reject]);socket.send(JSON.stringify({id,method,params}))});
 const js=async expression=>(await rpc('Runtime.evaluate',{expression,returnByValue:true})).result.value;
 const viewport=(w,h)=>rpc('Emulation.setDeviceMetricsOverride',{width:w,height:h,deviceScaleFactor:1,mobile:w<500});
 const shot=async(name)=>{if(process.argv[2]){await fs.mkdir(process.argv[2],{recursive:true});const {data}=await rpc('Page.captureScreenshot',{format:'png'});await fs.writeFile(path.join(process.argv[2],name),Buffer.from(data,'base64'))}};
 await rpc('Runtime.enable');await rpc('Network.enable');await rpc('Page.enable');
 await viewport(1152,860);await rpc('Page.navigate',{url:addr});await waitFor(()=>js("!!document.querySelector('#example')"));
 await shot('studio.png');
 await js("document.querySelector('#reviewLimit').value='39';document.querySelector('#reviewLimit').dispatchEvent(new Event('input'))");
 assert.equal(await js("JSON.parse(document.querySelector('#policy').value).limits.review_per_100"),39);
 await js("document.querySelector('#example').click()");await waitFor(()=>js("document.querySelector('#result a')?.textContent==='Read the decision'"));
 await js("document.querySelector('#result a').click()");await waitFor(()=>js("!!document.querySelector('#simcost')"));
 assert.match(await js("document.querySelector('h1').innerText"),/switch yet/);
 assert.match(await js("document.querySelector('#sim').innerText"),/62.1.+less/);
 await js("document.querySelector('#simcost').value='12';document.querySelector('#simcost').dispatchEvent(new Event('input'))");
 assert.match(await js("document.querySelector('#sim').innerText"),/99.9.+more/);
 await shot('decision.png');await viewport(390,844);
 assert.equal(await js("document.documentElement.scrollWidth<=window.innerWidth"),true,'mobile document spills horizontally');
 await js("document.querySelector('[lang=zh-CN]').click()");await waitFor(()=>js("document.documentElement.lang==='zh-CN'"));
 assert.match(await js("document.querySelector('h1').innerText"),/证据还不够/);
 await rpc('Page.navigate',{url:addr});await waitFor(()=>js("!!document.querySelector('#data')"));
 const root=await rpc('DOM.getDocument'), input=await rpc('DOM.querySelector',{nodeId:root.root.nodeId,selector:'#data'});
 await rpc('DOM.setFileInputFiles',{nodeId:input.nodeId,files:[path.join(repo,'switchproof/sample/paired.csv.gz')]});
 await js("document.querySelector('#run').click()");await waitFor(()=>js("document.querySelector('#status').innerText==='MORE EVIDENCE'"));
 assert.equal(await js("document.documentElement.scrollWidth<=window.innerWidth"),true);
 // Run the complete 2.0 read-only decision flow using a genuine browser.
 const e2e=path.join(temp,'licensed-replay');
 execFileSync(python,['-m','switchproof','docket','example','--scenario','adverse','--out',e2e],{cwd:repo});
 const pins=JSON.parse(await fs.readFile(path.join(e2e,'pins.json'),'utf8'));
 const rootAddr=addr+'reader/';
 const key=async code=>{
  const num=code==='Tab'?9:code==='Space'?32:13;
  const native=process.platform==='darwin'?(code==='Tab'?48:code==='Space'?49:36):num;
  const key=code==='Space'?' ':code;
  const common={key,code,windowsVirtualKeyCode:num,nativeVirtualKeyCode:native};
  const text=code==='Tab'?'':code==='Space'?' ':'\r';
  await rpc('Input.dispatchKeyEvent',{type:'keyDown',...common,text,unmodifiedText:text});
  await rpc('Input.dispatchKeyEvent',{type:'keyUp',...common});
 };
 await viewport(1152,900);await rpc('Page.navigate',{url:rootAddr});
 await waitFor(()=>js("!!document.querySelector('#open-adverse')"));
 await shot('docket-reader.png');
 await key('Tab');assert.equal(await js('document.activeElement.classList.contains("skip")'),true,'first keyboard focus is a skip link');
 await key('Enter');await waitFor(()=>js("location.hash==='#main'"));
 await key('Tab');assert.equal(await js('document.activeElement.id'),'open-adverse');
 await key('Space');
 try {await waitFor(()=>js("document.querySelector('#result-status').innerText.startsWith('HOLD')"),6000)} catch(err) {
    throw Error("keyboard replay failed: "+JSON.stringify(await js("[document.activeElement.id,document.querySelector('#result-status').textContent]"))+" · "+exceptions.join(", "))
 }
 assert.equal(await js("document.activeElement.textContent"),"Read decision");
 await key('Enter');await waitFor(()=>js("document.querySelector('h1').innerText==='Do not promote.'"));
 assert.match(await js("document.querySelector('#move p').innerText"),/11.34.+26.33.+8.00/);
 assert.match(await js("document.body.innerText"),/168 late; 111 not supplied/);
 await shot('docket-adverse.png');
 await viewport(390,830);assert.equal(await js("document.documentElement.scrollWidth<=window.innerWidth"),true,'docket mobile document width');
 await shot('docket-mobile.png');
 await js("document.querySelector('a[href=review-zh]').click()");
 await waitFor(()=>js("document.documentElement.lang==='zh-CN'"));
 assert.match(await js("document.querySelector('h1').innerText"),/不要推广/);
 await rpc('Page.navigate',{url:rootAddr});await waitFor(()=>js("!!document.querySelector('#docket-file')"));
 const folder=await rpc('DOM.getDocument'), picker=await rpc('DOM.querySelector',{nodeId:folder.root.nodeId,selector:'#docket-file'});
 await rpc('DOM.setFileInputFiles',{nodeId:picker.nodeId,files:[path.join(e2e,'docket.zip')]});
 await js("document.querySelector('#anchor').value="+JSON.stringify(pins.anchor)+";document.querySelector('#head').value='0'.repeat(64);document.querySelector('#open-docket').click();");
 await waitFor(()=>js("document.querySelector('#result-status').innerText.includes('head differs')"));
 await js("document.querySelector('#head').value="+JSON.stringify(pins.head)+";document.querySelector('#open-docket').focus();");
 await key('Space');await waitFor(()=>js("document.querySelector('#result-status').innerText.includes('matched recorded history')"));
 await key('Enter');await waitFor(()=>js("document.querySelector('#proof')?.innerText.includes('Arithmetic was not replayed')"));
 await rpc('Page.navigate',{url:rootAddr});await waitFor(()=>js("!!document.querySelector('#open-clean')"));
 await js("document.querySelector('#open-clean').focus()");await key('Space');
 await waitFor(()=>js("document.querySelector('#result-status').innerText.includes('READY FOR CANARY')"));
 await key('Enter');await waitFor(()=>js("document.querySelector('h1').innerText.includes('Ready for a limited canary.')"));
 assert.match(await js("document.querySelector('#move').innerText"),/no authority.+real system|not identity proof/);
 await viewport(1152,900);await shot('docket-clean.png');
 assert.deepEqual(exceptions,[]);assert.deepEqual(external,[]);console.log('PASS: source Studio workflows, actual roster dossier import, bad pin, evidence-only replay, keyboard and focus, en/zh and responsive sizing; no external requests or JS exceptions.');
}finally{
 if(socket)socket.close();if(web)web.kill();if(browser)browser.kill();
 await pause(350);await fs.rm(temp,{recursive:true,force:true,maxRetries:6,retryDelay:200});
}
