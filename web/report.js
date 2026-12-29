// All displayed values are computed from the synthetic fixtures in study.js.
function cells([a,b]){
  if(a===null||b===null)return '<td colspan="3">Not applicable</td>';
  const delta=a-b;
  return `<td>${a.toFixed(2)}</td><td>${b.toFixed(2)}</td><td>${delta>0?'+':''}${delta.toFixed(2)}</td>`;
}
function table(title,columns,body){
  return `<div class="scroll" role="region" aria-label="${title}" tabindex="0"><table><caption>${title}</caption><thead><tr>${columns.map(c=>'<th scope="col">'+c+'</th>').join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function results(filter=0){
  const pairs=filter?samples.filter(r=>r.scene===filter-1):samples;
  const headers=['Scene','Pairs','Modular','End-to-end','Δ score','Modular picks','End-to-end picks'];
  function row(name,rows,k=null,total=false){
    const {n,scores,picks}=summarize(rows,k);
    return `<tr class="${total?'total':''}"><th scope="row">${name}</th><td>${n}</td>${cells(scores)}${k===null?'<td>'+picks.join('</td><td>')+'</td>':''}</tr>`;
  }
  const rows=scenes.map((scene,i)=>filter&&filter!==i+1?'':row(scene.name,pairs.filter(r=>r.scene===i))).join('');
  const detail=criteria.map((name,k)=>row(name,pairs,k)).join('');
  view.innerHTML=`<div class="row title"><h2>01 &nbsp; Worked example</h2><select aria-label="Filter by scene">${options(['All scenes',...sceneLabels],filter)}</select></div>
  <p class="caption">Synthetic ratings on a 1–5 scale. Δ = modular minus end-to-end, calculated before rounding. No human responses or vendor measurements are included.</p>
  ${table('Table 1. Simulated scores and preferences',headers,rows+(filter?'':row('All scenes',pairs,null,true)))}
  <p class="caption chart">${pairs.length} simulated pairs · One fictional preference per pair. A favorite can differ from the version with the higher mean.</p>
  <div class="grid"><div>${table('Table 2. Synthetic scores by criterion',['Criterion',...headers.slice(1,5)],detail)}</div>
  <aside><small>How to read the example</small><h3>${filter?scenes[filter-1].name:'Separate the score from the diagnosis'}</h3>
  <p>${filter?scenes[filter-1].finding:'A low sync score might reflect the wrong face, a late line or a poor mouth match. Inspect the scene before attributing the problem to a model. The simulated differences demonstrate the calculation only.'}</p>
  <a href="#discussion">Explore proposed experiments →</a></aside></div>
  <details><summary>Table 3. Synthetic language groups · current selection</summary>
  ${table('Illustrative language codes',['Group',...headers.slice(1)],languageSlots.filter(Boolean).map(code=>row(code,pairs.filter(r=>r.locale===code))).join(''))}
  <p>Eight fictional groups illustrate a design with fourteen target languages. Six slots have no examples and contribute no scores.</p></details>
  <h3>Scoring protocol</h3><p>Average the applicable criteria for each version, then give each pair equal weight. Omit lip sync for narration. The example uses deterministic integer ratings and separately assigned preferences. It cannot establish which workflow performs better.</p>`;
}
function discussion(){
  view.innerHTML=`<h2>03 &nbsp; Failure analysis and proposed experiments</h2>
  <p class="lede">A modular design makes it possible to vary a single stage while holding the rest of the workflow fixed. Each experiment below starts from a hypothetical failure.</p>
  ${table('Table 4. Test plan · no experimental outcomes',['Component','Failure to investigate','Controlled change','Evaluation'],[
    ['Text localization','A literal translation sounds unnatural or exceeds its speech window.','Test a locale-specific translation skill with a glossary and timing constraints. Keep the voice and sync settings fixed.','Native reviewer scores, terminology errors and lines that exceed their time budget.'],
    ['Speaker identification','A voice changes across turns or the wrong face moves.','Compare audio-only diarization with a face and speaker map. Test voice casting separately.','Voice fit, identity changes and wrong-face events per turn.'],
    ['Agent orchestration','A render passes the duration check despite late lines or missed turns.','Compare a manual workflow with an agent that checks each stage, retries failed turns and escalates ambiguous cases.','Human minutes, retries and cost per accepted minute at a fixed quality threshold.']
  ].map(row=>'<tr>'+row.map((v,i)=>i?'<td>'+v+'</td>':'<th scope="row">'+v+'</th>').join('')+'</tr>').join(''))}
  <h3>Designing a real comparison</h3><p>Use authorized clips, several sources per scene type and balanced language panels. Randomize presentation order, log model versions and measure variation across reviewers before drawing conclusions.</p>
  <h3>Evaluation design and localization architecture</h3><p><strong>André de Lima · Applied AI engineering</strong></p><p>I designed this portfolio framework around blind comparisons and four quality criteria. I mapped multimodal failure modes to diagnostic checks and proposed a modular architecture for testing changes to localization, voice assignment and synchronization.</p>`;
}
const nodes=[
  [10,166,'Source video','English master','video','Start from the original picture and audio. Preserve a reference timeline for all branches.'],
  [212,24,'Separate audio','Voice and ambience','audio','Split speech from music and ambience. Check the background for residual dialogue before reusing it.'],
  [212,166,'Transcribe','Timed speech','audio','Extract words, speaker turns and timestamps. A speaker label alone cannot locate a face.'],
  [212,308,'Speaker map','Faces and turns','text','Match speaker identities to visible faces and off-screen turns. Verify ambiguous and overlapping lines manually.'],
  [421,75,'Assign voices','Per speaker','audio','Choose an authorized voice for each speaker. Compare its identity across turns before synthesis.'],
  [421,258,'Adapt script','Timed translation','text','Preserve meaning and names within each speech window. Check local phrasing with native reviewers.'],
  [632,166,'Synthesize','Speech per line','audio','Generate one performance per line. Keep overlapping speakers on separate tracks.'],
  [837,70,'Level audio','Dialogue track','audio','Normalize perceived loudness across turns before mixing the background.'],
  [837,266,'Lip sync','Face alignment','video','Apply the leveled voice to the original picture using face positions by turn. Inspect occlusions. Skip invisible mouths.'],
  [1040,266,'Final edit','Picture + mix','video','Recombine the synchronized footage with the preserved background. Verify timing, speech leakage and loudness before review.']
];
function selectNode(i){
  view.querySelectorAll('[data-step]').forEach(el=>el.setAttribute('aria-pressed',+el.dataset.step===i));
  const n=nodes[i];
  view.querySelector('#explain').innerHTML=`<small>Node ${i+1} of 10 · ${n[4]}</small><h3>${n[2]} · ${n[3]}</h3><p>${n[5]}</p>`;
}
function pipeline(){
  const edges=[
    ['M160 197 C190 197 182 55 210 55'],['M160 197H210'],['M160 197 C190 197 182 339 210 339'],
    ['M362 55 C394 55 390 106 419 106','voice',389,72],
    ['M362 197 C392 197 390 278 419 278','time',384,218],
    ['M362 339 C387 339 375 118 419 118','map',394,158],
    ['M362 339 C392 339 390 302 419 302','map',395,334],
    ['M571 106 C603 106 600 185 630 185','voices',602,145],
    ['M571 289 C606 289 601 208 630 208','lines',602,254],
    ['M782 197 C817 197 797 101 835 101','clips',810,155],
    ['M912 132V264','track',912,191],['M987 297H1038'],
    ['M287 24V8H1115V264','background',745,10]
  ];
  view.innerHTML=`<h2>02 &nbsp; Two speakers on screen</h2>
  <p class="caption">Figure 1. Simplified modular localization workflow · Select a node to inspect its role. Scroll horizontally on small screens.</p>
  <div class="scroll" tabindex="0" role="region" aria-label="Interactive workflow"><div class="diagram">
  <svg width="1200" height="385" aria-hidden="true"><defs><marker id="tip" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#617481"/></marker></defs>
  ${edges.map(([d])=>`<path d="${d}" stroke="#617481" fill="none" stroke-width="1.5" marker-end="url(#tip)"/>`).join('')}
  ${edges.filter(e=>e[1]).map(([,label,x,y])=>`<text x="${x}" y="${y+3}" text-anchor="middle">${label}</text>`).join('')}</svg>
  ${nodes.map(([x,y,label,model,type],i)=>`<button data-step="${i}" class="${type}">${label}<span>${model}</span></button>`).join('')}</div></div>
  <p class="key"><span class="video">Video</span><span class="audio">Audio</span><span class="text">Text and mapping</span></p>
  <aside id="explain" aria-live="polite"></aside>
  <p class="caption">This proposed architecture illustrates data dependencies. The sync stage also uses the source picture and face map. Narration skips facial alignment.</p>
  <h3>Comparison condition</h3><p>An end-to-end system handles a complete dub in a single workflow. To isolate lip sync, feed the same audio and picture to two alignment methods and randomize the outputs for review.</p>`;
  // Set individual CSS properties without enabling inline styles in the CSP.
  view.querySelectorAll('[data-step]').forEach((button,i)=>{
    const [x,y]=nodes[i];
    button.style.left=x+'px';
    button.style.top=y+'px';
  });
  selectNode(0);
}
