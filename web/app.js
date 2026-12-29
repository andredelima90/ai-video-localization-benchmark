const view = document.querySelector('#view');
let current = 1, round = newRound(scenes[current]), shown = false;
const letters = ['A','B'];
const sceneLabels = scenes.map(scene => scene.name);
const options = (items,selected)=>items.map((name,i)=>
  `<option value="${i}" ${selected===i?'selected':''}>${name}</option>`).join('');
const toggle = (text,key,value,active)=>`<button data-${key}="${value}" aria-pressed="${active}">${text}</button>`;

// Original scene illustrations. Both alternatives share the same cover to avoid visual cues.
function poster(i) {
  const tracks = [1,2,3,1,1][current];
  const diagram = Array.from({length:tracks},(_,line)=>{
    const y = 22 + (line+.5)*118/tracks;
    const waveform = Array.from({length:108},(_,j)=>{
      const phase=j+current*17+line*31;
      const voiced=tracks===1||Math.floor(j/19)%tracks===line;
      const amplitude=voiced?2+(42/tracks)*Math.abs(Math.cos(phase*.17)*Math.sin(phase*1.77)):1;
      return `M${78+j*4} ${y-amplitude}v${2*amplitude}`;
    }).join('');
    return `<text x="16" y="${y+4}">CH 0${line+1}</text><path d="${waveform}" stroke="#54717c" stroke-width="2"/>`;
  }).join('');
  return `<div class="poster"><svg viewBox="0 0 530 154" aria-hidden="true">${diagram}</svg><span class="tag">Version ${letters[i]}</span><span class="still">Illustration</span>
    <button class="play" disabled aria-label="Playback unavailable">▶</button></div>`;
}
function card(i) {
  const result = shown ? reveal(round)[i] : null;
  const rows=criteria.map((key,k)=>{
    const values = k===3?[1,2,3,4,5,'N/A']:[1,2,3,4,5];
    const score=round.scores[i][key];
    return `<div class="row"><span>${key}</span><div class="scale" role="group" aria-label="${letters[i]} ${key}">${k===3&&round.scene.audioOnly?'N/A · Narration':shown?score:values.map(v=>toggle(v,'score',k+'-'+v,v===score)).join('')}</div></div>`;
  }).join('');
  return `<article class="card" data-index="${i}">${poster(i)}<div class="ratings">
    ${shown?`<h3 class="active">${result.method} ${result.chosen?' · Your pick':''}</h3><p>${result.method==='Modular'?'Independently configurable stages':'End-to-end video translation'}</p>`:''}
    ${rows}${shown?'':`<button class="pick" data-pick="${i}" aria-pressed="${round.pick===i}">Prefer ${letters[i]}</button>`}</div></article>`;
}
function review() {
  view.innerHTML=`<div class="row title"><h2>Blind review instrument</h2><span class="muted">Sample scores only · 1 poor to 5 excellent</span></div>
    <div class="choices">${sceneLabels.map((name,i)=>toggle(name,'scene',i,i===current)).join('')}</div>
    <div class="note"><b>Playback disabled.</b> Both waveforms are illustrations. Try the controls with sample scores. Your selections stay in memory and never change the synthetic dataset.</div>
    <div class="grid">${card(0)}${card(1)}</div>
    <div class="actions"><p id="hint" role="status"></p><button data-reset>Shuffle & reset</button>
    ${shown?'<button class="primary" data-results>See synthetic example →</button>':'<button class="primary" data-reveal disabled>Reveal methods</button>'}</div>
    <section class="panel"><small>${shown?'Diagnostic follow-up':'What to check'}</small><p>${shown?round.scene.finding:round.scene.check}</p></section>`;
  hint();
}
function hint(){
  const ready=!!reveal(round);
  document.querySelector('#hint').textContent=shown?'Methods revealed · Sample round only':ready?'Ready to reveal.':'Score both versions and choose a favorite.';
  if(!shown) document.querySelector('[data-reveal]').disabled=!ready;
}
function route(){
  const key=['pipeline','discussion','review'].includes(location.hash.slice(1))?location.hash.slice(1):'results';
  document.querySelectorAll('nav a').forEach(a=>a.hash==='#'+key?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
  ({review,pipeline,results,discussion})[key]();
  window.scrollTo(0,0);
}
view.onchange=e=>{if(e.target.tagName==='SELECT'){results(+e.target.value);view.querySelector('select').focus()}};
view.onclick=e=>{
  const b=e.target.closest('button');
  if(!b||b.disabled)return;
  const d=b.dataset;
  if('scene' in d||'reset' in d){
    if('scene' in d && +d.scene===current)return;
    current=+(d.scene??current);round=newRound(scenes[current]);shown=false;review();
    view.querySelector('scene' in d?'[data-scene="'+current+'"]':'[data-reset]').focus({preventScroll:true});
  }else if('score' in d){
    const [k,v]=d.score.split('-');
    round.scores[b.closest('article').dataset.index][criteria[k]]=Number(v)||v;
    for(const button of b.parentNode.children)button.setAttribute('aria-pressed',button===b);
    hint();
  }else if('pick' in d){
    round.pick=+d.pick;
    view.querySelectorAll('[data-pick]').forEach(x=>x.setAttribute('aria-pressed',x===b));hint();
  }else if('reveal' in d && reveal(round)){shown=true;review();view.querySelector('[data-results]').focus({preventScroll:true})}
  else if('step' in d){selectNode(+d.step)}
  else if('results' in d)location.hash='results';
};
window.onhashchange=route;
route();
