#pragma once

namespace esphome::sd_music {

// The whole web page: no outside files, so it works with no internet.
static const char WEB_PAGE[] = R"HTML(<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>boomlet32</title>
<style>
body{font:16px system-ui,sans-serif;margin:0;background:#f4f1e8;color:#222}
main{max-width:640px;margin:0 auto;padding:12px}
h1{font-size:20px;margin:8px 0}h2{font-size:16px;margin:18px 0 6px}
.box{background:#fff;border-radius:10px;padding:10px;margin:8px 0;box-shadow:0 1px 2px #0002}
button{font:inherit;padding:8px 12px;border:0;border-radius:8px;background:#147a70;color:#fff;margin:2px}
button.plain{background:#ddd;color:#222}button.bad{background:#b3382c}
.row{display:flex;align-items:center;gap:6px;padding:6px 0;border-top:1px solid #eee}
.row:first-child{border-top:0}.name{flex:1;overflow-wrap:anywhere}.dir{font-weight:600;cursor:pointer}
.small{color:#666;font-size:13px}#crumbs span{cursor:pointer;color:#147a70}
progress{width:100%}
</style></head><body><main>
<h1>boomlet32</h1>
<div class="box"><div id="status" class="small">Loading</div>
<button onclick="cmd('prev')">Previous</button><button onclick="cmd('play')">Play</button>
<button onclick="cmd('pause')">Pause</button><button onclick="cmd('stop')">Stop</button>
<button onclick="cmd('next')">Next</button>
<button class="plain" onclick="cmd('voldown')">Quieter</button><button class="plain" onclick="cmd('volup')">Louder</button>
</div>
<h2>Music on the card</h2>
<div class="box"><div id="crumbs"></div><div id="list"></div>
<div style="margin-top:8px"><button id="playhere" onclick="playHere()">Play this folder</button>
<button class="plain" onclick="newFolder()">New folder</button>
<button class="plain" onclick="document.getElementById('pick').click()">Add files</button>
<input id="pick" type="file" multiple accept="audio/*,.mp3,.flac,.wav,.ogg,.opus" hidden onchange="upload(this.files)">
</div><div id="up" class="small"></div></div>
<h2>Cards</h2>
<div class="box"><div id="lastcard" class="small"></div><div id="cards"></div></div>
<h2>Player</h2>
<div class="box"><div id="fw" class="small"></div>
<div id="pwbox" hidden><button class="plain" onclick="newPassword()">Change the password</button></div>
<div><button class="plain" onclick="document.getElementById('fwpick').click()">Update the firmware</button>
<input id="fwpick" type="file" accept=".bin" hidden onchange="firmware(this.files[0])"></div>
<div id="fwup" class="small"></div></div>
</main><script>
let here='/',st={cards:{}};
const enc=p=>p.split('/').map(encodeURIComponent).join('/');
const join=(a,b)=>(a==='/'?'':a)+'/'+b;
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e};
async function post(url){const r=await fetch(url,{method:'POST'});if(!r.ok)alert(await r.text());return r.ok}
async function cmd(c){await post('/api/cmd?c='+c);setTimeout(status,400)}
async function playHere(){await post('/api/play?path='+encodeURIComponent(here));setTimeout(status,600)}
function size(n){return n>1048576?(n/1048576).toFixed(1)+' MB':Math.ceil(n/1024)+' kB'}
async function list(){
  const c=document.getElementById('crumbs');c.textContent='';
  let path='/';const home=el('span','Card');home.onclick=()=>{here='/';list()};c.append(home);
  for(const part of here.split('/').filter(Boolean)){path=join(path,part);const p=path;
    c.append(' / ');const s=el('span',part);s.onclick=()=>{here=p;list()};c.append(s)}
  const box=document.getElementById('list');box.textContent='';
  const r=await fetch('/api/list?path='+encodeURIComponent(here));
  if(!r.ok){box.append(el('div',await r.text(),'small'));return}
  const items=await r.json();
  if(!items.length)box.append(el('div','Empty folder','small'));
  for(const it of items){const row=el('div',null,'row');const full=join(here,it.name);
    const n=el('span',it.dir?it.name+' /':it.name,'name'+(it.dir?' dir':''));
    if(it.dir)n.onclick=()=>{here=full;list()};row.append(n);
    if(!it.dir)row.append(el('span',size(it.size),'small'));
    const d=el('button','Delete','bad');d.onclick=async()=>{
      if(!confirm('Delete '+it.name+(it.dir?' and everything in it?':'?')))return;
      const x=await fetch('/file'+enc(full),{method:'DELETE'});if(!x.ok)alert(await x.text());list()};
    row.append(d);box.append(row)}
}
async function newFolder(){const n=prompt('Folder name');if(!n)return;
  if(await post('/api/mkdir?path='+encodeURIComponent(join(here,n.replaceAll('/','-')))))list()}
function send(file,to,note){return new Promise(done=>{const x=new XMLHttpRequest();
  x.open('PUT','/file'+enc(to));x.upload.onprogress=e=>{note.value=e.loaded;note.max=e.total};
  x.onload=()=>done(x.status===200?'':x.responseText);x.onerror=()=>done('Connection lost');x.send(file)})}
async function upload(files){const up=document.getElementById('up');const dest=here;
  for(const f of files){up.textContent='';up.append(el('div','Sending '+f.name));const bar=el('progress');up.append(bar);
    const err=await send(f,join(dest,f.name),bar);if(err){alert(f.name+': '+err);break}}
  up.textContent='';document.getElementById('pick').value='';list();status()}
async function setCard(uid,folder){
  if(await post('/api/card?uid='+encodeURIComponent(uid)+'&folder='+encodeURIComponent(folder)))status()}
async function newPassword(){const p=prompt('New password for this page and for the player\'s own Wi-Fi network (8 to 32 characters). The network takes it at the next restart.');
  if(!p)return;const r=await fetch('/api/password',{method:'POST',body:p});
  alert(r.ok?'Changed. The browser will now ask for the new password.':await r.text());if(r.ok)location.reload()}
function firmware(file){if(!file)return;const up=document.getElementById('fwup');
  if(!confirm('Update the player with '+file.name+'? It restarts when done.')){document.getElementById('fwpick').value='';return}
  up.textContent='';up.append(el('div','Sending '+file.name));const bar=el('progress');up.append(bar);
  const x=new XMLHttpRequest();x.open('PUT','/firmware');
  x.upload.onprogress=e=>{bar.value=e.loaded;bar.max=e.total};
  x.onload=()=>{up.textContent=x.status===200?'Updated. The player is restarting; reload this page in half a minute.':x.responseText};
  x.onerror=()=>{up.textContent='Connection lost. Nothing was changed.'};x.send(file);document.getElementById('fwpick').value=''}
async function status(){
  let r;try{r=await fetch('/api/status')}catch(e){return}
  st=await r.json();
  document.getElementById('status').textContent=st.mounted?
    (st.state==='idle'?'Stopped':(st.state==='paused'?'Paused: ':'Playing: ')+st.folder+
      (st.track?' / '+st.track+' (track '+st.track_number+' of '+st.track_count+', '+
        Math.floor(st.elapsed_s/60)+':'+String(st.elapsed_s%60).padStart(2,'0')+')':''))+
    '. Volume '+st.volume+'%. Card space: '+st.free_mb+' MB free of '+st.total_mb+' MB.':
    'No microSD card found. Fit a FAT32 card and restart the player.';
  document.getElementById('fw').textContent='Firmware '+st.firmware+', built '+st.built;
  document.getElementById('pwbox').hidden=!st.can_change_password;
  const lc=document.getElementById('lastcard');lc.textContent='';
  if(st.last_card){lc.append('Last card scanned: '+st.last_card+' ');
    const b=el('button','Use it for this folder');b.onclick=()=>setCard(st.last_card,here);lc.append(b)}
  else lc.textContent='Scan a card on the player, then open the folder it should play and assign it here.';
  const box=document.getElementById('cards');box.textContent='';
  for(const [uid,folder] of Object.entries(st.cards)){const row=el('div',null,'row');
    row.append(el('span',uid+' plays '+folder,'name'));
    const d=el('button','Forget','plain');d.onclick=()=>setCard(uid,'');row.append(d);box.append(row)}
}
list();status();setInterval(status,3000);
</script></body></html>)HTML";

}  // namespace esphome::sd_music
