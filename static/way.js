'use strict';
const by = id => document.getElementById(id);
function node(tag,text,cls) {
  const el=document.createElement(tag);
  if(text!==undefined) el.textContent=text;
  if(cls) el.className=cls;
  return el;
}
function table(titles,rows) {
  const frame=node('div',undefined,'scroll'), el=node('table');
  const head=el.createTHead().insertRow();
  titles.forEach(t=>head.append(node('th',t)));
  const body=el.createTBody();
  rows.forEach(row=>{
    const tr=body.insertRow();
    row.forEach(value=>tr.insertCell().append(value));
  });
  frame.append(el);
  return frame;
}
let files=[], batch=null, ticket=null;
function choose(next) {
  files=Array.from(next);
  by('picked').replaceChildren(...files.map((file,i)=>{
    const tag=node('button',file.name+'  ×','tag');
    tag.type='button';
    tag.setAttribute('aria-label','Remove '+file.name);
    tag.onclick=()=>choose(files.filter((f,j)=>i!==j));
    return tag;
  }));
  by('notice').textContent=files.length>10?'Select at most ten files.':'';
}
const format=n=>Number(n.toFixed(2)).toLocaleString('en-GB');
function delta(n) {return (n>0?'+':'')+format(n)}
function render(){
  const rows=batch.rows, base=rows[Number(by('baseline').value)];
  const labels=['Version','Source','Work'];
  if(base.lengths) labels.push('Words','Mean');
  if(base.words) labels.push('Landmarks lost');
  if(base.starts) labels.push('Top start');
  const matrix=rows.map(r=>{
    const same=r===base;
    const data=[node('b',r.name),node('span',r.state,'pill '+r.state),
      r.ms===null?'—':format(r.ms)+' ms'];
    if(r.lengths) data.push(r.lengths.total+(same?'':' ('+delta(r.lengths.total-base.lengths.total)+')'),
      format(r.lengths.mean));
    if(r.words) {
      const lost=base.places.filter(k=>!r.places.includes(k));
      data.push(same?'Baseline':node('span',lost.join(', ')||'None',lost.length?'lost':'safe'));
    }
    if(r.starts) data.push(r.starts[0][0]+' × '+r.starts[0][1]);
    return data;
  });
  by('edits').replaceChildren(table(labels,matrix));
  by('profiles').replaceChildren(...rows.map((r,i)=>{
    const d=node('details',undefined,'sheet detail');
    d.open=i===Number(by('baseline').value);
    d.append(node('summary',r.name+'  ·  '+format(r.size)+' bytes'));
    if(r.places) d.append(node('p','Landmarks found · '+(r.places.join(', ')||'None on the watchlist')));
    if(r.lengths){
      const a=r.lengths;
      const stats=node('div',undefined,'stats');
      [[a.n,'Sentences'],[a.total,'Words'],[a.mean,'Mean'],[a.median,'Median'],[a.sd,'Std. deviation']]
        .forEach(([n,title])=>{const v=node('div');v.append(node('strong',format(n)),title);stats.append(v)});
      d.append(stats);
    }
    const group=node('div',undefined,'rank');
    for(const [key,title] of [['words','Word use · top 50'],['starts','Starts · top 30'],['bins','Length in words']]){
      if(!r[key]) continue;
      const col=node('div');col.append(node('h3',title));
      if(!r[key].length) col.append('No ranked terms');
      const high=r[key].reduce((m,[t,n])=>Math.max(m,n),1);
      r[key].forEach(([term,n])=>{
        const line=node('div',undefined,'frequency');
        const meter=node('meter');meter.max=high;meter.value=n;
        meter.setAttribute('aria-label',String(term));
        line.append(node('span',String(term)),meter,String(n));col.append(line);
      });
      group.append(col);
    }
    d.append(group,node('code','SHA-256 · '+r.digest));
    return d;
  }));
}
async function request(url,config) {
  const r=await fetch(url,config);
  if(!r.headers.get('content-type')?.includes('application/json')) throw Error('Server unavailable. Try again shortly.');
  const result=await r.json();
  if(!r.ok) throw Error(result.error);
  return result;
}
if(by('upload')){
  by('files').onchange=e=>{choose([...files,...e.target.files]);e.target.value=''};
  by('samples').onclick=async()=>{
    try{
      const {samples}=await request('/examples');
      choose(samples.map(s=>new File([s.text],s.name,{type:'text/plain'})));
    }catch(e){by('notice').textContent=e.message}
  };
  by('baseline').onchange=render;
  by('upload').onsubmit=async e=>{
    e.preventDefault();
    const data=new FormData(e.target);
    if(!files.length||files.length>10||!data.has('metric')){
      by('notice').textContent='Choose 1–10 drafts and at least one check.';return;
    }
    by('results').hidden=true;
    by('notice').textContent='Checking the index and comparing drafts…';
    by('go').disabled=true;
    files.forEach(f=>data.append('drafts',f));
    try{
      batch=await request('/compare',{method:'POST',body:data});
      ticket=batch.ticket||ticket;
      by('baseline').replaceChildren(...batch.rows.map((r,i)=>new Option(r.name,i)));
      by('time').textContent='Server time · '+format(batch.elapsed)+' ms';
      by('notice').textContent='';
      by('publish').hidden=!ticket;
      by('msg').textContent=ticket?'New text ready for publication.':'No new text to publish.';
      render();
      by('results').hidden=false;
      by('results').focus({preventScroll:true});
      by('results').scrollIntoView();
    }catch(err){by('notice').textContent=err.message}
    finally{by('go').disabled=false}
  };
  by('publish').onclick=async()=>{
    by('publish').disabled=true;
    by('msg').textContent='Updating the reporting database…';
    try{
      const result=await request('/publish',{method:'POST',body:new URLSearchParams({ticket})});
      by('msg').textContent='Added '+result.added+' · '+result.total+' unique texts published.';
      ticket=null;
      by('publish').hidden=true;
    }catch(err){by('msg').textContent=err.message}
    finally{by('publish').disabled=false}
  };
}
