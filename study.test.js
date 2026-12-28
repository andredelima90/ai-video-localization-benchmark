const test = require('node:test');
const assert = require('node:assert/strict');
const {scenes,criteria,newRound,reveal,samples,summarize}=require('./study');
test('synthetic dataset is a complete five by eight grid',()=>{
  assert.equal(samples.length,40);
  assert.equal(new Set(samples.map(r=>r.scene+'-'+r.locale)).size,40);
  for(const r of samples){
    assert.ok([0,1].includes(r.pick));
    assert.equal(r.ratings.length,2);
    for(const scores of r.ratings){
      assert.equal(scores.length,scenes[r.scene].audioOnly?3:4);
      assert.ok(scores.every(x=>Number.isInteger(x)&&x>=1&&x<=5));
    }
  }
});
test('narration is excluded from sync and each pair has equal weight',()=>{
  assert.equal(summarize(samples,3).n,32);
  assert.deepEqual(summarize(samples.filter(r=>r.scene===4),3).scores,[null,null]);
  const rows=[{ratings:[[5,5,5],[2,2,2]],pick:1},{ratings:[[1,1,1,1],[4,4,4,4]],pick:1}];
  assert.deepEqual(summarize(rows),{n:2,scores:[3,3],picks:[0,2]});
});
for (const scene of scenes) for(const coin of [0,.9]){
  test(scene.name+' / shuffle '+coin,()=>{
    const r=newRound(scene,()=>coin);
    assert.equal(reveal(r),null);
    r.pick=1;
    r.scores.forEach((s,i)=>criteria.slice(0,3).forEach(key=>s[key]=i+1));
    if(!scene.audioOnly){
      assert.equal(reveal(r),null);
      r.scores[0]['Lip sync']='N/A';
      r.scores[1]['Lip sync']=5;
    }
    const out=reveal(r);
    assert.equal(out[1].method,coin===0?'Modular':'End-to-end');
    assert.equal(out[1].chosen,true);
    assert.equal(out[1].scores.Translation,2);
    assert.equal(out[0].scores.Translation,1);
    r.scores[0].Translation=6;
    assert.equal(reveal(r),null);
  });
}
