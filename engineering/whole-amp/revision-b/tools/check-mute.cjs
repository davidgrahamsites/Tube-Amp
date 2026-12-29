// Synthetic timing only. No simulated series is saved as a measured trace.
'use strict'
const m=require('../control/mute-record.js')
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
function run(options={}){
  const meta={id:'EXAMPLE ONLY',independent:true,controls:true,fault:'both',dt:.5,dfloor:.6,vA:3,vB:3,
    rA:1000,rB:1000,pA:10,pB:10,cA:12,cB:12,ia:.055,ib:.055,ua:.02,ub:.02,
    reserveA:2.16,reserveB:2.16,resIA:147,resIB:147,...options.meta}
  const lines=[m.columns.join(',')]
  for(let i=0;i<=2000;i++){
    const t=i/10, gate=i<1770?16.25390-(t-20)*.004:18
    const row=[t,+(i>=200 && i<1770),+(i<(options.off||500)),+(i<(options.run||510)),+(i>=(options.arm||1850)),
        i<550?meta.vA:.01*Math.sign(meta.vA),i<(options.b||650)?meta.vB:.01*Math.sign(meta.vB),['gateA','both'].includes(meta.fault)?gate:18,
        ['gateB','both'].includes(meta.fault)?gate+(meta.fault==='both'?.10:0):18]
    if(options.mutate)options.mutate(row,i)
    lines.push(row.join(','))
  }
  return m.audit(lines.join('\n'),meta)
}
const cases=[]
function check(label,options,expected){
  let result,reason
  try{result=run(options)}catch(e){reason=String(e.message)}
  const actual=result?result.within_timing_and_clamp_limits:'invalid'
  assert.equal(actual,expected,label+' '+reason)
  cases.push({label,actual,reason})
}
for(const sign of [1,-1])
  for(const fault of ['both','gateA','gateB','wireA','wireB'])
    check(fault+' '+sign,{meta:{vA:3*sign,vB:3*sign,fault}},true)
for(const [n,opt,status] of [
  ['healthy wire rail dropped',{meta:{fault:'wireA'},mutate:(r,i)=>{if(i===420)r[7]=12}},'invalid'],
  ['second rail stayed up',{mutate:r=>{r[8]=18}},'invalid'],
  ['unknown reserve',{meta:{resIA:''}},'invalid'],
  ['PLAY draws too much',{mutate:(r,i)=>{if(i<200)r[5]=2.79}},'invalid'],
  ['arm during fault',{arm:1760},'invalid'],
  ['zero floor room',{b:1454},false],
  ['late B',{b:1510},false],
  ['early permission',{off:170},'invalid'],
  ['early run',{run:150},'invalid'],
  ['permission exact limit',{off:1195,run:1196,mutate:r=>{if(r[0]<121) r[5]=r[6]=3}},true],
  ['late permission including error',{off:1196,run:1197,mutate:r=>{if(r[0]<121)r[5]=r[6]=3}},false],
  ['failed B',{b:1950},'invalid'],
  ['latch failure',{mutate:(r,i)=>{if(i===770)r[3]=1}},'invalid'],
  ['failed hold',{mutate:(r,i)=>{if(i===770)r[6]=1}},'invalid'],
  ['touching under 10 us',{arm:750},'invalid'],
  ['uncertain current',{meta:{ia:.62}},'invalid'],
  ['uncertain clamp',{meta:{ub:.50}},'invalid'],
  ['no source error',{meta:{dt:0}},'invalid'],
  ['no pretrigger',{mutate:r=>{r[7]=15}},'invalid'],
  ['time reversal',{mutate:(r,i)=>{if(i===510)r[0]=-1}},'invalid'],
  ['missing samples',{mutate:(r,i)=>{if(i>=510)r[0]+=.3}},'invalid'],
  ['bad digital level',{mutate:(r,i)=>{if(i===11)r[2]=3}},'invalid'],
  ['no fresh ARM',{arm:3000},'invalid'],
  ['mixed polarity',{meta:{vA:-3}},'invalid'],
  ['shared path',{meta:{independent:false}},'invalid'],
  ['missing controls',{meta:{controls:false}},'invalid'],
  ['missing case ID',{meta:{id:''}},'invalid'],
  ['missing probe voltage',{mutate:(r,i)=>{if(i===200)r[5]=''}},'invalid'],
  ['burden spike',{mutate:(r,i)=>{if(i===900)r[6]=.40},meta:{cB:1200}},'invalid'],
])check(n,opt,status)
assert.throws(()=>m.audit('',{}))
fs.writeFileSync(path.join(__dirname,'../evidence/mute-trace.json'),JSON.stringify({
  synthetic:true,hardware_verified:false,examples:cases.length,example:run(),checks:cases},null,2)+'\n')
console.log('checked',cases.length,'and empty input')
