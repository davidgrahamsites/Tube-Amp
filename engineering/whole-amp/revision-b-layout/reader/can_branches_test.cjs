/* Replay the Python surface, conductor, split and leakage results in the offline calculator. */
const assert=require('node:assert/strict');
const path=require('node:path');
const {canBranches}=require('./can_branches');
const discharge=process.argv[2]==='--discharge';
global.window={};
require(discharge?path.resolve(__dirname,'../can-performance/evidence/case-inputs.js'):process.argv[2]?path.resolve(process.argv[2]):path.resolve(__dirname,'../evidence/reservoir-inputs.js'));
const d=global.window.reservoirInputs, data=Object.values(d.groups);
assert.equal(d.pilot,Boolean(process.argv[2])&&!discharge);
assert.equal(data.length,d.pilot?48:96);
assert(!d.release&&!d.hardware_verified);
let count=0,err=0,over=0;
function near(a,b){
  assert.ok(Math.abs(a-b)<1e-7,a+' differs from '+b);
  err=Math.max(err,Math.abs(a-b));
}
for(const r of data){
  const x=r.model;
  for(const [key,g]of Object.entries(d.paths)){
    for(const form of d.forms){
      let high=-Infinity, failures=0;
      const expected=r.checks[form][key];
      for(const a of d.lead)for(const b of d.lead)for(const s of [.4,.5,.6])for(const esr of d.ESR){
        const reading=canBranches(x,esr,s,[a,b],g,form);
        const max=Math.max(...reading.map(q=>q.case_C));
        if(max>=d.reference_C)failures++;
        high=Math.max(high,max);
        count++;
      }
      near(high,expected.max_C);assert.equal(failures,expected.over);over+=failures;
      const trial=canBranches(x,expected.esr_ohm,expected.C29_fraction,expected.lead_K_W,g,form);
      for(const [j,item]of trial.entries())for(const k of ['case_C','pad_C','current_A','air_W','lead_W','heat_W'])near(item[k],expected[k][j]);
    }
  }
  for(const id of [0,1,2]){
    const test=id===2?r.joint:r.separate[id];
    for(const [j,f]of test.entries()){
      const q=id===2?[f,f]:id===0?[f,1]:[1,f];
      let high=-Infinity;
      for(const a of d.lead)for(const b of d.lead)for(const s of [.4,.5,.6]){
        if(id===2 && a!==b)continue;
        const result=canBranches(x,d.ESR.at(-1),s,[a,b],q,'rated_test_current');
        high=Math.max(high,...result.map(t=>t.case_C));
      }
      assert.equal(high>=d.reference_C,j===0);
    }
  }
}
assert.equal(count,data.length*810);
assert.throws(()=>canBranches(data[0].model,.5,.4,[5,5],[0,1],'bad'));
assert.throws(()=>canBranches(data[0].model,.5,.4,[5,5],[.5,1],'bad'));
console.log('can_branches_test.cjs',count,'heat pairs',over,'at reference or higher',err,'maximum difference');
