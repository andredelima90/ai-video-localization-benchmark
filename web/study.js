// Fictional test cases. Each row describes a review question and a diagnostic check.
const scenes = [
  ['Single presenter','Check whether pauses align with gestures.','Compare two sync passes using the same voice track.'],
  ['Two speakers','Check who speaks when faces overlap.','Inspect speaker assignment before changing the synthesized voice.'],
  ['Three characters','Listen for missing voices in simultaneous dialogue.','Inspect each overlapping turn before mixing the tracks.'],
  ['Expressive presenter','Check for unnatural stress and shifts in identity.','Vary the delivery while keeping the script and timing fixed.'],
  ['Narration','Check phrasing and the balance between speech and music.','Rate intelligibility separately from background level.']
].map(([name,check,finding],i)=>({name,check,finding,audioOnly:i===4}));

// Synthetic fixtures only. Ratings and favorites are generated independently.
const languageSlots = Array.from({length:14}, (_,i) =>
  i < 8 ? 'L' + String(i+1).padStart(2,'0') : null
);
const samples = scenes.flatMap((scene,i)=>languageSlots.flatMap((locale,j)=>{
  if (locale === null) return [];
  const ratings=[0,1].map(m=>Array.from({length:scene.audioOnly?3:4},(_,k)=>{
    const baseline=2+((i*3+j*2+k+j*k)%3);
    const offset=(i+j*3+k*2+m*(i+2))%5;
    return baseline+(offset===0?1:offset===1?-1:0);
  }));
  return {scene:i,locale,ratings,pick:(i*3+j*5)%11<5?0:1};
}));
function summarize(rows,criterion=null){
  const pairs=rows.filter(r=>criterion===null||r.ratings.every(v=>v[criterion]!==undefined));
  const mean=xs=>xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:null;
  const scores=[0,1].map(m=>mean(pairs.map(r=>criterion===null?mean(r.ratings[m]):r.ratings[m][criterion])));
  return {n:pairs.length,scores,picks:[0,1].map(m=>pairs.filter(r=>r.pick===m).length)};
}
const criteria = ['Translation','Intonation','Voice fit','Lip sync'];
function newRound(scene, random = Math.random) {
  const order = ['Modular','End-to-end'];
  if (random() < .5) order.reverse();
  return {scene, order, scores:[{},{}], pick:null};
}
function reveal(round) {
  const required = criteria.slice(0,round.scene.audioOnly ? 3 : 4);
  if (![0,1].includes(round.pick)) return null;
  for (const scores of round.scores) {
    if (!required.every(key => [1,2,3,4,5].includes(scores[key]) ||
        (key === 'Lip sync' && scores[key] === 'N/A'))) return null;
  }
  return round.order.map((method,i)=>({method, scores:{...round.scores[i]}, chosen:round.pick===i}));
}
if (typeof module !== 'undefined') module.exports = { scenes, criteria, newRound, reveal, samples, summarize };
