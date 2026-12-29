// Read a local CSV and export one analysis. Leave the original data untouched.
(function(){
'use strict'
const form=document.querySelector('#record')
const display=document.querySelector('#reading')
const save=document.querySelector('#export')
const message=document.querySelector('#message')
let receipt=null,version=0
function clear(){
  version++
  display.replaceChildren()
  save.disabled=true
  receipt=null
  message.textContent='Waiting for a complete record.'
  message.dataset.state=''
}
function line(part,name,value){
  const entry=document.createElement('p')
  const caption=document.createElement('strong')
  caption.textContent=name+'  '
  entry.append(caption,document.createTextNode(value))
  part.appendChild(entry)
}
form.addEventListener('input',clear)
form.addEventListener('change',clear)
form.addEventListener('reset',clear)
form.addEventListener('submit',async event=>{
  event.preventDefault()
  clear()
  const ticket=version, values=Object.fromEntries(new FormData(form))
  try{
    values.controls=form.elements.controls.checked
    values.independent=form.elements.independent.checked
    const trace=values.trace
    if (!trace || !trace.size) throw Error('Choose the synchronized CSV.')
    const source=await trace.text()
    if (version!==ticket) return
    const r=muteRecord.audit(source,values)
    const format=x=>x.toFixed(4)
    const time=x=>format(x)+' µs'
    message.dataset.state=r.within_timing_and_clamp_limits?'within':'hold'
    message.textContent=r.within_timing_and_clamp_limits?'Within the timing and clamp limits for this record only.':'Hold. This record missed a timing or clamp limit.'
    line(display,'Record',r.capture+' · '+r.fault+' · '+r.samples+' samples')
    line(display,'Permission drop',time(r.elapsed_us)+' from the fault. Upper bound '+time(r.elapsed_upper_us)+'.')
    line(display,'RUN low',time(r.run_low_us)+' on the recorded timebase.')
    if (r.floor_us!==null)line(display,'First floor crossing',time(r.floor_us))
    for (const b of r.sides) {
      line(display,'Branch '+b.side,'Clamp at '+time(b.start_us)+'. Held for '+time(b.duration_us)+'. First sample at least '+format(b.start_current_lower_mA)+' mA and at most '+format(b.start_abs_voltage_upper_V)+' V.'+
       (b.floor_room_us===null?'':' Time left after uncertainty '+time(b.floor_room_us)+'.'))
    }
    line(display,'Scope',r.scope)
    receipt={...r,source_filename:trace.name,source_bytes:trace.size,manual_controls_confirmed:true,
      channel_isolation_and_timebase_confirmed:true,approved_for_power:false}
    save.disabled=false
  }catch(e){
    if (version!==ticket)return
    message.dataset.state='hold'
    message.textContent='Hold. '+e.message
  }
})
save.addEventListener('click',()=>{
  if (!receipt)return
  const url=URL.createObjectURL(new Blob([JSON.stringify(receipt,null,2)+'\n'],{type:'application/json'}))
  const a=document.createElement('a')
  a.href=url
  a.download='mute-'+receipt.capture.replace(/[^a-zA-Z0-9_-]/g,'-').slice(0,70)+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),5000)
})
clear()
})()
