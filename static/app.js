const by=id=>document.getElementById(id)
const el=(tag,text,cls='')=>{const x=document.createElement(tag);x.textContent=text;x.className=cls;return x}
function sessionKey(){
 const id=Array.from(crypto.getRandomValues(new Uint8Array(24)),b=>b.toString(16).padStart(2,'0')).join('')
 try{return localStorage.rmSession ||= id}catch{return id}
}
const session=sessionKey()
const headers=()=>({'x-session':session,'x-code':by('code').value})
let cfg,mode='Demo',current,planned
function error(e){by('notice').textContent=e.message;by('notice').hidden=false;scrollTo(0,0)}
async function call(path,opts={}){
  const res=await fetch(path,{...opts,headers:{...headers(),...opts.headers}})
  if(!res.ok){const data=await res.json().catch(()=>({}));throw Error(typeof data.detail==='string'?data.detail:'Request failed. Check your inputs and retry.')}
  return res
}
async function post(path,data){
  return (await call(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})).json()
}
function show(id){
  document.querySelectorAll('section').forEach(s=>s.hidden=s.id!==id)
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.page===id))
  by('notice').hidden=true;scrollTo(0,0)
}
function home(){show('desk')}
function reset(){by('approval').hidden=true;by('notice').hidden=true}
function select(m){
  mode=m;reset()
  by('files').hidden=!['PDF','Hybrid'].includes(m)
  by('topic').readOnly=m==='Demo'
  if(m==='Demo')by('topic').value=cfg.sample
  else if(by('topic').value===cfg.sample)by('topic').value=''
  for(const b of by('modes').children)b.classList.toggle('active',b.textContent===m)
  by('help').textContent={
   Demo:'Offline rehearsal · Fixed question and illustrative notes. No model API calls.',
   Web:'Live · Queries go to Tavily and Gemini. Requires presenter code in Settings.',
   PDF:'1–3 text PDFs, up to 40 pages and 5 MB each. '+(cfg.pdfAI?'Enter your presenter code in Settings. Selected passages go to Gemini.':'Local extraction only.'),
   Hybrid:'Your question goes to Tavily and Gemini. Selected PDF passages go to Gemini. Use public documents only.'
  }[m]
}
function add(a){
 const row=el('div','','row')
 for(const key of ['role','query']){
  const input=el('input','');input.value=a[key];input.maxLength=key==='role'?60:280;input.placeholder=key;input.setAttribute('aria-label',key);row.append(input)
 }
 const del=el('button','Remove');del.onclick=()=>row.remove();row.append(del);by('team').append(row)
}
by('add').onclick=()=>{if(by('team').children.length<4)add({role:'Reviewer',query:planned.topic})}
by('topic').oninput=by('depth').onchange=reset
by('plan').onclick=async()=>{
 reset()
 const q={topic:by('topic').value.trim(),depth:by('depth').value,mode}
 if(q.topic.length<3)return error(Error('Enter a research question.'))
 if(!by('files').hidden&&!by('files').files.length)return error(Error('Choose a PDF first.'))
 by('plan').disabled=true;by('plan').textContent='Planning…'
 try{
   const team=await post('/plan',q)
   if(mode!==q.mode||by('topic').value.trim()!==q.topic||by('depth').value!==q.depth)return
   planned=q;by('team').replaceChildren();team.forEach(add)
   by('approval').hidden=false;by('approval').scrollIntoView({behavior:'smooth'})
 }catch(e){error(e)}finally{by('plan').disabled=false;by('plan').textContent='Review plan →'}
}
by('run').onclick=async()=>{
 const data=new FormData()
 Object.entries(planned).forEach(([k,v])=>data.append(k,v))
 const team=Array.from(by('team').children,row=>({role:row.children[0].value,query:row.children[1].value}))
 data.append('team',JSON.stringify(team))
 if(!by('files').hidden)for(const f of by('files').files)data.append('files',f)
 by('running').textContent=planned.topic;by('steps').replaceChildren();show('progress');by('run').disabled=true
 try{
  const res=await call('/research',{method:'POST',body:data})
  const reader=res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer=''
  while(true){
   const {value,done}=await reader.read()
   if(done)throw Error('Connection closed. Check History.')
   buffer+=value
   const chunks=buffer.split('\n\n');buffer=chunks.pop()
   for(const chunk of chunks){
    if(!chunk.startsWith('event:'))continue
    const [event,line]=chunk.split('\n'),d=JSON.parse(line.slice(6))
    if(event==='event: failure')throw Error(d)
    if(event==='event: done'){if(!by('progress').hidden)render(d);return}
    by('steps').append(el('div',d.stage+'  ·  '+d.message))
   }
  }
 }catch(e){home();error(e)}finally{by('run').disabled=false}
}
function render(d){
 current=d;show('result')
 by('tag').textContent=d.mode+' / '+d.depth+' / '+(d.generated?'AI review · verify independently':'Extracts only · no AI verification')
 by('title').textContent=d.topic;by('trace').replaceChildren()
 const trace=by('trace')
 const webCount=d.docs.filter(x=>x.url).length
 const pdfCount=d.mode==='Demo'?0:d.docs.length-webCount
 const parts=[]
 if(pdfCount)parts.push(pdfCount+' PDF passages')
 if(webCount)parts.push(webCount+' web excerpts')
 if(d.mode==='Demo')parts.push(d.docs.length+' example notes')
 trace.append(el('p','Sources used · '+parts.join(' + ')))
 for(const warning of d.warnings||[])trace.append(el('div',warning,'warn'))
 const info=el('details','');info.append(el('summary','Search details'))
 for(const item of d.queries||[])info.append(el('p',item.query+' — '+item.count+' web results'))
 info.append(el('p',Object.entries(d.stats).map(([k,v])=>k+' '+v).join(' · ')))
 trace.append(info)
 by('findings').replaceChildren();by('sources').replaceChildren();by('answers').replaceChildren()
 const supported=d.findings.filter(f=>['supported','extract'].includes(f.status))
 const uncertain=d.findings.filter(f=>!supported.includes(f))
 by('findings').append(el('h3',!d.generated?'Source excerpts':supported.length?'Answer':'No claim passed the citation check'))
 for(const f of [...supported,...uncertain]){
  if(f===uncertain[0])by('findings').append(el('h3','Needs review · unverified claims'))
  const a=el('article',''),s=el('small',({extract:'EXCERPT',supported:'MATCHED QUOTATION',insufficient:'INSUFFICIENT EVIDENCE',contradicted:'CONFLICT'})[f.status]||f.status)
  s.style.marginTop='0'
  if(['insufficient','contradicted'].includes(f.status))a.className='warn'
  a.append(s,el('div',f.text))
  if(f.quote)a.append(el('blockquote',f.quote))
  if(f.reason&&f.status!=='extract')a.append(el('p',f.reason))
  if(f.source){const link=el('a','['+f.source+'] '+d.docs[f.source-1].title+' ↗');link.href='#s'+f.source;link.onclick=()=>by('s'+f.source).open=true;a.append(link)}
  by('findings').append(a)
 }
 d.docs.forEach((doc,i)=>{
  const box=el('details','');box.id='s'+(i+1)
  box.append(el('summary','['+(i+1)+'] '+doc.title))
  if(doc.query)box.append(el('p','Tavily search · '+doc.query))
  if(doc.why)box.append(el('p',doc.why))
  box.append(el('blockquote',doc.text))
  if(/^https?:\/\//i.test(doc.url)){const a=el('a','Open source ↗');a.href=doc.url;a.target='_blank';a.rel='noopener noreferrer';box.append(a)}
  by('sources').append(box)
 })
}
window.onbeforeprint=()=>document.querySelectorAll('details').forEach(d=>d.open=true)
by('md').onclick=()=>{
 const a=el('a','');a.href=URL.createObjectURL(new Blob([current.report],{type:'text/markdown'}));a.download='ResearchMind.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
by('chat').onsubmit=async e=>{
 e.preventDefault()
 const topic=by('question').value,rid=current.id
 by('question').value='';const answer=el('p','Searching…');by('answers').append(el('b',topic),answer)
 try{answer.textContent=(await post('/reports/'+rid+'/ask',{topic})).answer}catch(e){answer.textContent=e.message}
}
async function historyList(){
 show('history')
 try{
 const list=await (await call('/history')).json()
 by('past').replaceChildren()
 if(!list.length)by('past').append(el('p','No saved reports yet.'))
 for(const d of list){
  const row=el('div','','between'),open=el('button',d.topic),del=el('button','Delete')
  open.onclick=async()=>{try{render(await (await call('/reports/'+d.id)).json())}catch(e){error(e)}}
  del.onclick=async()=>{try{await call('/reports/'+d.id,{method:'DELETE'});historyList()}catch(e){error(e)}}
  row.append(open,el('p',new Date(d.created*1000).toLocaleString()),del);by('past').append(row)
 }
 }catch(e){error(e)}
}
async function init(){
 cfg=await (await call('/health')).json()
 by('configtext').textContent=cfg.engine+' · '+(cfg.semantic?'FAISS + TF-IDF':'TF-IDF')+' · '+(cfg.web?cfg.model:'Web disabled · configure server secrets')
 for(const b of by('modes').children)b.onclick=()=>select(b.textContent)
 select('PDF');home()
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>b.dataset.page==='history'?historyList():show(b.dataset.page))
by('theme').onclick=()=>document.body.classList.toggle('light')
by('settings').onclick=()=>by('config').showModal()
init().catch(error)
