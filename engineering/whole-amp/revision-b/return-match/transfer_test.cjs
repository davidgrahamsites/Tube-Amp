/* Cross-check each result in the calculator against the independent complex admittance calculation. */
const path=require('node:path');
const assert=require('node:assert/strict');
const fs=require('node:fs');
global.window=globalThis;
require('../evidence/pair-reader.js');
require('./transfer.js');
const data=window.returnPairs;
const tests=JSON.parse(fs.readFileSync(path.resolve(process.argv[2]),'utf-8'));
assert(!data.hardware_verified&&!data.release);
let error=0;
for(const row of tests){
  const z=window.estimatePairs(data.terms,row.legs,row.calibrate);
  assert(z);
  for(const k of ['low','high','guard','common'])error=Math.max(error,Math.abs(z[k]-row[k]));
  for(let i=0;i<18;i++)error=Math.max(error,Math.abs(z.levels[i]-row.levels[i]));
  for(const [q,r]of [[1,0],[3,2]]){
    assert(data.terms[q].id.split('-')[2]==='1'&&data.terms[r].id.split('-')[2]==='0');
  }
}
assert(error<1e-9,error);
for(const legs of [[0,6.5,680,680],[NaN,6.5,680,680],[7.81,6.5,680,680],[6.5,6.5,680,749],[6.5,6.5,680]]){
  assert.equal(window.estimatePairs(data.terms,legs,true),null);
}
console.log('transfer_test.cjs',tests.length*18,'levels',error,'largest error');
