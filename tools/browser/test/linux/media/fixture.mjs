import https from 'node:https';
import { readFileSync } from 'node:fs';

const page = `<!doctype html><html><head><title>Synthetic browser fixture</title></head><body>
<h1>Synthetic browser fixture</h1>
<p id="visible">VISIBLE_MARKER_ALPHA</p>
<input type="hidden" value="HIDDEN_MARKER_ALPHA">
<script type="application/json">{"marker":"EMBEDDED_MARKER_ALPHA","syntheticSecret":"SYNTHETIC_SECRET_ALPHA"}</script>
<script type="application/ld+json">{"author":{"name":"Guest"},"authorization":"PRIVATE","auth":"PRIVATE","token":"PRIVATE"}</script>
<nav><a href="/next">Next page</a> <a href="/redirect">Redirect to beta</a></nav>
<form id="fixture-form"><label>Test input <input name="test"></label><button type="submit">Submit</button></form>
<button id="update" type="button">Update marker</button>
<section id="acc-panel"><p>Verify your email</p><button id="token-tab">Design tokens</button>
<label>Quantity <input type="number" value="12"></label>
<textarea aria-label="Draft">Existing draft</textarea><input type="password" value="PRIVATE_FIELD">
<div contenteditable="true" aria-label="Editor">Editor text</div></section>
<label>Choose a local test file <input id="file" type="file"></label>
<output id="status">Ready</output>
<div id="rows"><button>First</button><button>Second</button></div>
<button id="prepend">Insert row</button>
<label><input type="checkbox" id="flag">Flag item</label>
<label>Colour<select id="colour"><option value="g">Green</option><option value="b">Blue</option></select></label>
<button id="long">Slow button</button>
<div id="box" style="height:65px;overflow:auto"><div style="height:300px">Scroll area</div>End</div>
<script>
const originalFetch=window.fetch, originalXHR=window.XMLHttpRequest, originalSend=XMLHttpRequest.prototype.send, originalOpen=XMLHttpRequest.prototype.open;
const resultDisplay=document.querySelector('#status');
window.addEventListener('DOMContentLoaded',()=>{
let unsolicitedDOMChange=false;
const editor=document.querySelector('[contenteditable]');
const rows=document.querySelector('#rows');
let editing=false;
function inspect(records, expectedRow, expectedStatus) {
  for(const record of records) {
    if(record.type==='childList') {
      const added=record.addedNodes;
      if(expectedStatus && record.target===resultDisplay && added.length===1 && added[0]===expectedStatus) continue;
      if(expectedRow && record.target===rows && added.length===1 && added[0]===expectedRow && !record.removedNodes.length) continue;
      if(editing && record.target===editor && [...added,...record.removedNodes].every(node=>node.nodeType===Node.TEXT_NODE || node.nodeName==='BR')) continue;
    }
    if(editing && record.type==='characterData' && record.target.parentNode===editor) continue;
    unsolicitedDOMChange=true;
  }
}
const observer=new MutationObserver(records=>inspect(records));
observer.observe(document.documentElement,{subtree:true,childList:true,attributes:true,characterData:true});
function updateStatus(value, expectedRow) {
  const status=document.createTextNode(value);
  resultDisplay.replaceChildren(status);
  inspect(observer.takeRecords(),expectedRow,status);
  report();
}
function report(){
  inspect(observer.takeRecords());
  originalFetch.call(window,'/report',{method:'POST',body:JSON.stringify({unsolicitedDOMChange,fetchReplaced:window.fetch!==originalFetch,xhrReplaced:window.XMLHttpRequest!==originalXHR||XMLHttpRequest.prototype.send!==originalSend||XMLHttpRequest.prototype.open!==originalOpen,fileSelected:resultDisplay.textContent==='FILE_SELECTED',inputMatches:document.querySelector('input[name=test]').value==='sample'})});
}
document.querySelector('#long').onclick=()=>{const end=performance.now()+1100;while(performance.now()<end){}updateStatus('Finished')};
let reportedScroll = false;
function displayOffset() {
  if (!reportedScroll && document.querySelector('#box').scrollTop === 100) {
    reportedScroll = true;
    updateStatus('Scrolled');
  }
}
document.querySelector('#box').onscroll=displayOffset;
setInterval(displayOffset, 500);
document.querySelector('#colour').onchange=e=>updateStatus(e.target.value);
editor.onbeforeinput=()=>{
  inspect(observer.takeRecords());
  editing=true;
  setTimeout(()=>{editing=false},0);
};
editor.oninput=()=>{
  editing=true;
  inspect(observer.takeRecords());
  editing=false;
  updateStatus('Edited');
};
document.querySelector('#update').onclick=()=>updateStatus('BUTTON_UPDATED');
document.querySelector('#fixture-form').onsubmit=e=>{e.preventDefault();updateStatus('FORM_SUBMITTED')};
document.querySelector('#file').onchange=()=>updateStatus('FILE_SELECTED');
rows.onclick=e=>updateStatus(e.target.innerText);
document.querySelector('#prepend').onclick=()=>{
  const button=document.createElement('button');
  button.textContent='New';
  rows.prepend(button);
  updateStatus('Inserted',button);
};
originalFetch.call(window,'/data.json').then(r=>r.json()).then(report);
setInterval(report,2000);
});
</script></body></html>`;
https.createServer({key:readFileSync('key.pem'),cert:readFileSync('cert.pem')},(req,res)=>{
  const host=req.headers.host;
  if(!['alpha.test','beta.test'].includes(host))return res.writeHead(421).end();
  res.setHeader('Cache-Control','no-store');
  if(req.url==='/report'){
    let data='';
    req.on('data',chunk=>{if(data.length<2048)data+=chunk});
    req.on('end',()=>{console.log(data);res.writeHead(204).end()});
    return;
  }
  console.log(host,req.url.slice(0,45));
  if(req.url==='/fixed')return res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><body style="margin:0;height:0"><div style="position:fixed;top:0"><button>Visible fixed</button></div></body>');
  if(req.url==='/redirect')return res.writeHead(302,{Location:'https://beta.test/'}).end();
  if(req.url==='/bounce')return res.writeHead(302,{Location:'https://beta.test/transit'}).end();
  if(req.url==='/transit')return res.writeHead(200,{'Content-Type':'text/html'}).end('<img src="/slow"><script>setTimeout(()=>location.replace("https://alpha.test/returned"),250)</script>');
  if(req.url==='/slow')return setTimeout(()=>res.writeHead(204).end(),10000);
  if(req.url==='/data.json')return res.writeHead(200,{'Content-Type':'application/json'}).end('{"marker":"FETCHED_JSON_MARKER"}');
  if(req.url==='/favicon.ico')return res.writeHead(404).end();
  res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Set-Cookie':'fixture_cookie=HTTPONLY_COOKIE_MARKER; HttpOnly; Secure; SameSite=Strict; Path=/'}).end(page);
}).listen(443,'127.0.0.1',()=>console.log('listening'));
