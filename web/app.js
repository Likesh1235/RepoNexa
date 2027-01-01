'use strict';
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name="reponexa-token"]').content;
let lastState=null,lastLogKey='',lastHistoryKey='',timer=null,toastTimer=null;
const fields=['folder','remote','message','branch','name','email'];
const switches=['create','combine','merge','ignore'];
async function api(path,data=null){
 const options={headers:{'X-RepoNexa-Token':token}};
 if(data!==null){options.method='POST';options.headers['Content-Type']='application/json';options.body=JSON.stringify(data)}
 const response=await fetch('/api/'+path,options);const result=await response.json();
 if(!response.ok)throw new Error(result.error||'Request failed');return result;
}
function config(){return Object.fromEntries([...fields.map(k=>[k,$(k).value.trim()]),...switches.map(k=>[k,$(k).checked])])}
function toast(text){$('toast').textContent=text;$('toast').classList.remove('hidden');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.add('hidden'),4300)}
function alertForm(text){$('alert').textContent=text;$('alert').classList.toggle('hidden',!text)}
function busyButton(el,on){el.disabled=on;el.setAttribute('aria-busy',String(on))}
function show(view){
 if(view==='settings'){show('workspace');$('advanced').open=true;$('advanced').scrollIntoView({behavior:'smooth',block:'center'});return}
 document.querySelectorAll('.view').forEach(x=>x.classList.toggle('hidden',x.id!==view+'-view'));
 document.querySelectorAll('.nav-item[data-view]').forEach(x=>x.classList.toggle('active',x.dataset.view===view));
 $('crumb').textContent=({'workspace':'Push workspace','history':'Push history','guide':'Getting started'})[view]||'Push workspace';
 window.scrollTo({top:0,behavior:'smooth'});
}
document.querySelectorAll('[data-view]').forEach(el=>el.addEventListener('click',()=>show(el.dataset.view)));
document.querySelector('.brand').addEventListener('click',e=>{e.preventDefault();show('workspace')});
function theme(value){document.documentElement.dataset.theme=value;$('theme-icon').setAttribute('href',value==='dark'?'#i-sun':'#i-moon');try{localStorage.setItem('reponexa-theme',value)}catch{}}
try{if(localStorage.getItem('reponexa-theme')==='light')theme('light')}catch{}
$('theme').addEventListener('click',()=>theme(document.documentElement.dataset.theme==='dark'?'light':'dark'));
$('browse').addEventListener('click',async()=>{
 busyButton($('browse'),true);
 try{const result=await api('pick',{});if(result.folder){$('folder').value=result.folder;$('inspect-result').classList.add('hidden');alertForm('')}}
 catch(e){alertForm(e.message)}finally{busyButton($('browse'),false)}
});
$('set-identity').addEventListener('click',()=>{$('advanced').open=true;$('name').focus();});
$('use-github-identity').addEventListener('click',async()=>{
 busyButton($('use-github-identity'),true);alertForm('');
 try{const a=await api('github-identity',{});$('name').value=a.name;$('email').value=a.email;$('inspect-result').classList.add('hidden');toast('Identity filled for '+a.login+'. Verify this email in GitHub Settings before publishing.')}
 catch(e){alertForm(e.message)}finally{busyButton($('use-github-identity'),false)}
});
$('signin').addEventListener('click',async()=>{
 busyButton($('signin'),true);try{toast((await api('login',{})).message)}catch(e){toast(e.message)}finally{busyButton($('signin'),false)}
});
$('inspect').addEventListener('click',async()=>{
 alertForm('');
 if(!$('push-form').reportValidity())return;
 busyButton($('inspect'),true);
 try{
  const r=await api('inspect',config());const box=$('inspect-result');box.replaceChildren();
  const title=document.createElement('strong');title.textContent=r.initialized?'Git repository detected':'New local repository';box.append(title);
  const info=document.createElement('div');info.textContent=r.count+' '+r.scope+' · branch: '+r.branch;box.append(info);
  const attribution=document.createElement('p');const author=r.identity?.author;attribution.textContent=author?'Commit author: '+author.name+' <'+author.email+'> ('+r.identity.source+')':'Commit identity missing. Enter both fields in Advanced options.';box.append(attribution);
  if(r.warning){const warning=document.createElement('p');warning.textContent=r.warning;box.append(warning)}
  if(r.files.length){const list=document.createElement('ul');for(const f of r.files){const row=document.createElement('li');const tag=document.createElement('b');tag.textContent=f.status;const file=document.createElement('span');file.textContent=f.path;row.append(tag,file);list.append(row)}box.append(list)}
  box.classList.remove('hidden');toast('Local inspection complete. No changes made.');
 }catch(e){alertForm(e.message)}finally{busyButton($('inspect'),lastState?.busy??false)}
});
for(const id of ['folder','remote','name','email'])$(id).addEventListener('input',()=>{$('inspect-result').classList.add('hidden');alertForm('')});
$('push-form').addEventListener('submit',async e=>{
 e.preventDefault();alertForm('');busyButton($('push'),true);
 try{await api('push',config());await refresh()}
 catch(error){alertForm(error.message);busyButton($('push'),false)}
});
$('explain').addEventListener('click',async()=>{
 busyButton($('explain'),true);try{await api('explain',{});await refresh()}catch(e){toast(e.message);busyButton($('explain'),false)}
});
$('copy').addEventListener('click',async()=>{
 try{const text=(lastState?.logs||[]).map(l=>l.time+' '+l.text).join('\n')||'No activity yet.';await navigator.clipboard.writeText(text);toast('Activity log copied.')}
 catch(e){toast('Clipboard is unavailable. Select the log text manually.')}
});
function renderHistory(history){
 const key=JSON.stringify(history);if(key===lastHistoryKey)return;lastHistoryKey=key;
 $('nav-count').textContent=history.length;
 $('push-count').textContent=history.filter(x=>x.status==='success').length;
 if(!history.length)return;
 const box=$('history-list');box.replaceChildren();
 for(const h of history){
  const row=document.createElement('article');row.className='history-row';
  const time=document.createElement('span');time.textContent=h.time;
  const rep=document.createElement('strong');rep.textContent=h.repo.replace('https://github.com/','');const sub=document.createElement('small');sub.textContent='Branch: '+h.branch+(h.commit?' · '+h.commit:'');rep.append(sub);
  const result=document.createElement('span');result.className='result '+h.status;result.textContent=h.status==='success'?'Verified':'Stopped';
  const last=document.createElement('span');last.textContent=h.commit||'Not pushed';row.append(time,rep,result,last);box.append(row);
 }
}
function render(s){
 lastState=s;let status=s.status;let label={idle:'Ready',running:'Running',success:'Verified',error:'Stopped'}[status]||'Ready';
 const badge=$('run-badge');badge.className='status-pill '+status;badge.replaceChildren(document.createElement('i'),document.createTextNode(' '+label));
 for(const id of ['push','inspect','browse'])busyButton($(id),s.busy||s.ai_busy);
 fields.forEach(id=>$(id).disabled=s.busy);switches.forEach(id=>$(id).disabled=s.busy);
 busyButton($('explain'),!s.error||s.busy||s.ai_busy);
 $('progress-text').textContent=s.step+' of 5';
 $('progress-bar').style.width=(s.step/5*100)+'%';
 Array.from($('steps').children).forEach((li,index)=>{
  const n=index+1;const done=status==='success'||n<s.step;const active=n===s.step&&status==='running';const fail=status==='error'&&n===Math.max(1,s.step);
  li.className=done?'done':active?'active':fail?'failed':'';li.firstElementChild.textContent=done?'✓':fail?'!':n;
  li.lastElementChild.textContent=done?'Complete':active?'Running':fail?'Stopped':'Pending';
 });
 const key=JSON.stringify(s.logs);
 if(key!==lastLogKey&&s.logs.length){
  lastLogKey=key;const box=$('log');const near=box.scrollHeight-box.scrollTop-box.clientHeight<50;box.replaceChildren();
  for(const item of s.logs){const row=document.createElement('div');row.className='log-line'+(/stopped safely/i.test(item.text)?' error':/verified|push complete/i.test(item.text)?' success':'');const time=document.createElement('span');time.className='log-time';time.textContent=item.time;row.append(time,document.createTextNode(item.text));box.append(row)}
  box.scrollTop=near?box.scrollHeight:box.scrollTop;
 }
 const result=$('run-result');result.className='run-result '+(s.result?'success':s.error?'error':'hidden');
 result.textContent=s.result?'Remote verified · '+s.result.branch+' · '+s.result.commit.slice(0,12):s.error||'';
 const open=$('open-repo');const valid=s.result&&/^https:\/\/github\.com\//.test(s.result.repo);
 open.classList.toggle('disabled',!valid);open.setAttribute('aria-disabled',String(!valid));if(valid)open.href=s.result.repo;else open.removeAttribute('href');
 const ai=$('ai-output');ai.classList.toggle('hidden',!s.ai&&!s.ai_busy);ai.textContent=s.ai_busy?'Local model is analyzing the redacted error…':s.ai?s.ai.model+' · advisory only\n'+s.ai.text:'';
 renderHistory(s.history||[]);
}
async function refresh(){try{render(await api('state'))}catch(e){if(!lastState)alertForm('Unable to connect to the local RepoNexa engine. Reopen start.bat.');}}
async function init(){try{const t=await api('tools');$('git-value').textContent=t.git?'v'+t.version:'Not installed';$('git-detail').textContent=t.git?'Available on this computer':'Install Git for Windows';$('gh-value').textContent=t.gh?'Installed':'Not installed'}catch(e){$('git-value').textContent='Unavailable';$('gh-value').textContent='Unavailable'}await refresh();timer=setInterval(refresh,800)}
init();
