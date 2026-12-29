/* Present a bounded lead-pair estimate and the matching simulated operating points. */
(() => {
  'use strict';
  const data=window.heaterData;
  const el=id=>document.getElementById(id);
  const ids=['distance','area','finish','hot','joint'];
  const n=id=>el(id).valueAsNumber;
  function draw(){
    const c=heaterEstimate(data,n('distance'),Number(el('area').value),el('finish').value,n('hot'),n('joint'));
    el('pair-values').hidden=!c;
    const caption=el('verdict');
    if(!c){
      caption.textContent='Enter a value in each stated range.';
      caption.className='over';
      return;
    }
    const over=c.spare < -1e-9;
    caption.className=over?'over':'under';
    caption.textContent=over?'Over the wiring limit by '+(-c.spare).toFixed(3)+' mΩ':
      'Wiring margin '+Math.max(0,c.spare).toFixed(3)+' mΩ';
    const k=100/Math.max(24,c.path);
    el('cu').style.width=(c.copper*k)+'%';
    el('term').style.width=(n('joint')*k)+'%';
    el('cut').style.left=(data.limit*k)+'%';
    el('copper').textContent=c.copper.toFixed(3)+' mΩ';
    el('series').textContent=c.path.toFixed(3)+' mΩ';
    el('limit-length').textContent=c.available?c.limitLength.toFixed(3)+' m':'No length fits';
    el('socket').textContent=c.voltage.toFixed(4)+' V';
    el('reserve').textContent=c.margin.toFixed(2)+' mV';
    el('hot-loss').textContent=(c.loss*1000).toFixed(1)+' mW';
    el('warning').textContent=c.margin<0?'The low-line trial also misses 5.67 V.':
      (over?'A voltage above 5.67 V does not clear the wiring limit.':'Check the hot joints and rated insulation separately.');
  }
  for(const id of ids)el(id).addEventListener('input',draw);
  const table=el('profiles');
  for(const [path,line,mode,steps,direct,power,inserted,bypass,low,high] of data.profiles) {
    const row=table.insertRow();
    const a=document.createElement('a');a.href='evidence/'+path;a.textContent=line+' V · '+mode+' · '+steps;
    row.insertCell().append(a);
    for(const s of [direct.toFixed(4),power.toFixed(3),inserted&&bypass?'Either':inserted?'Inserted':'Bypassed',low.toFixed(4),high.toFixed(4)]) row.insertCell().textContent=s;
  }
  draw();
})();
