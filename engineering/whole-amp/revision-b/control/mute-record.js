// Evaluate one synchronized low-voltage record. Do not infer a passing pair from a shared node.
(function (global) {
'use strict'
const columns = ['us','fault','permission','run','arm','a_V','b_V','gateA_V','gateB_V']
function number(input, name) {
  if (input == null || !/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(String(input).trim())) throw Error('Check '+name)
  const x=Number(input)
  if (!Number.isFinite(x)) throw Error('Check '+name)
  return x
}
function parse(text) {
  const lines=text.replace(/^\ufeff/,'').trim().split(/\r?\n/)
  if (lines.shift()!==columns.join(',')) throw Error('Use the exact column names and order from the template.')
  if (lines.length<51) throw Error('A longer record is required.')
  return lines.map((l,i)=>{
    const fields=l.split(',')
    if (fields.length!==columns.length) throw Error('Check the column count on line '+(i+2))
    const row=fields.map((x,k)=>number(x,columns[k]+' on line '+(i+2)))
    if (!row.slice(1,5).every(x=>x===0||x===1)) throw Error('Use 0 or 1 for all digital channels.')
    return row
  })
}
function audit(text,meta) {
  const rows=parse(text)
  const cfg={}
  for (const key of ['dt','dfloor','vA','vB','rA','rB','pA','pB','cA','cB','ia','ib','ua','ub','reserveA','reserveB','resIA','resIB']) {
    cfg[key]=number(meta[key],key)
    if (key==='vA'||key==='vB') {
      if (Math.abs(Math.abs(cfg[key])-3)>.1) throw Error('Check the signed test source.')
    } else if (cfg[key]<=0) throw Error('Enter a positive value for '+key)
  }
  if (Math.sign(cfg.vA)!==Math.sign(cfg.vB)) throw Error('Use the same test polarity on both branches.')
  if ([cfg.rA,cfg.rB].some(r=>r<980||r>1020)) throw Error('Check the 1 kΩ feed readings.')
  if ([cfg.pA,cfg.pB].some(r=>r<1)) throw Error('Check the probe resistance in MΩ.')
  if (!meta.id || !String(meta.id).trim()) throw Error('Enter a unique capture ID.')
  if (!['wireA','wireB','gateA','gateB','both'].includes(meta.fault)) throw Error('Choose the fault.')
  if (meta.independent!==true || meta.controls!==true) throw Error('Verify separate branches, calibrated timing and the four control states first.')
  const t=rows.map(z=>z[0])
  let gap=0
  for(let i=1;i<t.length;i++){
    const d=t[i]-t[i-1]
    if (!(d>0&&d<=.20000001)) throw Error('Check time order or a sample gap over 0.2 µs.')
    gap=Math.max(gap,d)
  }
  function first(predicate,start=0){
    for(let i=start;i<rows.length;i++) if (predicate(rows[i])) return i
    throw Error('A required timing edge is missing.')
  }
  const gate=meta.fault.startsWith('gate')||meta.fault==='both'
  function affected(z){return meta.fault==='both'?Math.min(z[7],z[8]):z[meta.fault==='gateA'?7:8]}
  const origin=gate?first(z=>affected(z)<=16.25391390734555):first(z=>z[1]===1)
  const permission=first(z=>z[2]===0)
  const run=first(z=>z[3]===0)
  const arm=first(z=>z[4]===1)
  const floor=gate?first(z=>affected(z)<=15.75):null
  if (origin<1||t[origin]-t[0]<10||permission<origin||run<origin||arm<=Math.max(run,permission)) throw Error('Check pretrigger, clear and fresh ARM order.')
  if (gate && (floor<=origin||floor>arm)) throw Error('Record the falling supply all the way to its floor before the new ARM request.')
  if (rows.slice(0,origin).some(r=>Math.min(r[7],r[8])<=16.25391390734555)) throw Error('Check both PLAY supplies before the fault.')
  if (!gate && rows.slice(origin,arm).some(r=>Math.min(r[7],r[8])<=16.25391390734555)) throw Error('For a wire test keep both rails healthy.')
  if (gate && meta.fault!=='both' && rows.slice(origin,arm).some(r=>r[meta.fault==='gateA'?8:7]<=16.25391390734555)) throw Error('Select both rails if both fell.')
  if (meta.fault==='both' && [7,8].some(k=>!rows.slice(origin,arm).some(r=>r[k]<=15.75))) throw Error('Check both falling rails.')
  if (rows[arm][1]!==0 || Math.min(rows[arm][7],rows[arm][8])<=16.25391390734555) throw Error('Clear the fault and restore both rails before a fresh ARM.')
  if (cfg.dt<gap-1e-8||cfg.dfloor<gap-1e-8) throw Error('Include at least one sample interval in each timing error.')
  if (rows.slice(permission,arm).some(z=>z[2])||rows.slice(run,arm).some(z=>z[3])) throw Error('Permission or RUN returned before ARM.')
  const elapsed=t[permission]-t[origin]
  const elapsedUpper=elapsed+cfg.dt
  const sides=[]
  for(const side of ['A','B']){
    const k=side==='A'?5:6
    const feed=cfg['v'+side],r=cfg['r'+side],probe=cfg['p'+side],cap=cfg['c'+side]
    const ui=cfg['i'+side.toLowerCase()],uv=cfg['u'+side.toLowerCase()]
    const rate=i=>Math.abs((rows[i][k]-rows[i-1][k])/(t[i]-t[i-1]))
    const bounds=(i)=>{
      const v=rows[i][k]
      const displacement=cap*.001*Math.max(rate(i),i+1<rows.length?rate(i+1):rate(i))
      const current=Math.sign(feed)*(1000*(feed-v)/r-v/(1000*probe))
      return [current-displacement-ui,Math.abs(v)+uv,Math.abs(current)+displacement+ui]
    }
    const good=i=>{const [a,v]=bounds(i);return a>=2.4 && v<=.50}
    if (rows.slice(0,origin).some((z,i)=>Math.abs(z[k]-feed)>.26 || (i<origin-1 && bounds(Math.max(i,1))[2]>=.25))) throw Error('Check the PLAY control before the fault on '+side)
    // A long enough first closure followed by reopening fails even if the clamp closes again.
    let start=null,qualified=false
    for (let i=origin;i<arm;i++) {
      if (good(i)) {
        if (start===null) start=i
        if (t[i]-t[start]-cfg.dt>=10-1e-9) qualified=true
      } else {
        if (qualified) throw Error('Branch '+side+' reopened before ARM.')
        start=null
      }
    }
    if (!qualified||start===null) throw Error('Missing a sustained 10 µs clamp on '+side)
    if (start+1<run) throw Error('Branch '+side+' closed before RUN cleared. Check signal alignment.')
    const room=gate?t[floor]-t[start]-cfg.dfloor:null
    const [low,high]=bounds(start)
    sides.push({side,start_us:t[start],duration_us:t[arm-1]-t[start],start_current_lower_mA:low,
       start_abs_voltage_upper_V:high,reserve_V:cfg['reserve'+side],reserve_mA:cfg['resI'+side],floor_room_us:room})
  }
  const meets=elapsedUpper<=100+1e-9 && sides.every(x=>x.floor_room_us===null||x.floor_room_us>1e-9)
  return {capture:String(meta.id),fault:meta.fault,samples:rows.length,origin_us:t[origin],permission_us:t[permission],
    elapsed_us:elapsed,elapsed_upper_us:elapsedUpper,run_low_us:t[run],fresh_arm_us:t[arm],
    inputs:cfg,floor_us:gate?t[floor]:null,max_interval_us:gap,sides,within_timing_and_clamp_limits:meets,
    scope:'One low-voltage timing record. Check the probe limits, reserve current, both polarities and repeated faults separately.'}
}
const api={columns,audit}
if(typeof module==='object' && module.exports) module.exports=api
else global.muteRecord=api
})(globalThis)
