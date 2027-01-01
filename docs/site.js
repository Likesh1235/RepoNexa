'use strict';
const steps=[...document.querySelectorAll('#steps li')],bar=document.getElementById('bar'),status=document.getElementById('status'),log=document.getElementById('log'),run=document.getElementById('run'),reset=document.getElementById('reset'),scenario=document.getElementById('scenario');
let session=0;
const events=['Repository and sample identity validated.','Sample file scan complete.','Sample commit created; remote refs compared.','Simulated push accepted.','Sample remote commit matches local commit.'];
function append(text,kind=''){const p=document.createElement('p');p.className=kind;p.textContent='› '+text;log.append(p);log.scrollTop=log.scrollHeight}
function clean(){session++;steps.forEach((li,i)=>{li.className='';li.firstElementChild.textContent=i+1;li.lastElementChild.textContent='Pending'});bar.style.width='0%';status.textContent='Ready';status.className='pill';log.replaceChildren();append('Ready for a sample scenario.');run.disabled=false;scenario.disabled=false}
reset.addEventListener('click',clean);
run.addEventListener('click',async()=>{
 clean();const id=++session;const chosen=scenario.value;run.disabled=true;scenario.disabled=true;status.textContent='Running';status.className='pill running';log.replaceChildren();append('Simulation started. No real Git commands or account access.');
 for(let i=0;i<steps.length;i++){
  if(id!==session)return;const li=steps[i];li.className='active';li.lastElementChild.textContent='Running';await new Promise(r=>setTimeout(r,450));if(id!==session)return;
  const problem=(chosen==='secret'&&i===1)||(chosen==='conflict'&&i===2);
  if(problem){li.className='failed';li.firstElementChild.textContent='!';li.lastElementChild.textContent='Stopped';status.textContent='Stopped safely';status.className='pill error';append(chosen==='secret'?'Potential credential in sample configuration. Push blocked.':'Sample merge conflict detected. Integration aborted, local work preserved.','error');run.disabled=false;scenario.disabled=false;return}
  if(chosen==='remote'&&i===2){append('Compatible remote changes safely integrated.','ok')}
  li.className='done';li.firstElementChild.textContent='✓';li.lastElementChild.textContent='Complete';bar.style.width=((i+1)*20)+'%';append(events[i],'ok');
 }
 if(id!==session)return;status.textContent='Demo verified';status.className='pill success';append('Simulation completed! Download RepoNexa for a real GitHub push.','ok');run.disabled=false;scenario.disabled=false;
});
