/* Read the local part table and show each result with both limits. */
(()=>{
  'use strict';
  const data=window.returnPairs, get=id=>document.getElementById(id);
  if(data.release || data.hardware_verified || data.terms.length!==18)throw Error('Invalid source record');
  const labels=['lp','ln','cp','cn'];
  function preset(vals){
    labels.forEach((id,i)=>get(id).value=vals[i]);
    update()
  }
  const fixed=(x,n=3)=>x.toFixed(n).replace('-','−');
  const margin=x=>(x>0?'+':'')+fixed(x*1000,1)+' mV';
  function update(){
    const v=labels.map(key=>get(key).valueAsNumber),cal=get('fit').checked;
    const t=window.estimatePairs(data.terms,v,cal);
    get('feedback').hidden=Boolean(t);
    get('reading').hidden=!t;
    if(!t){get('results').replaceChildren();return}
    const alternate=window.estimatePairs(data.terms,[v[0],v[1],v[3],v[2]],cal);
    get('band').textContent=fixed(t.low)+' to '+fixed(t.high)+' V peak';
    get('margin').textContent=margin(t.guard);
    get('common').textContent=fixed(100*t.common,4)+'%';
    get('margin').dataset.fail=String(t.guard<0);
    get('mean').textContent=fixed((v[0]+v[1])/2,4)+' µH · '+fixed((v[2]+v[3])/2,2)+' nF';
    get('choice').textContent=t.misses?t.misses+' of 18 estimates outside the voltage limits.':'All 18 estimates inside the voltage limits.';
    get('cross').textContent='Swapping the capacitors gives '+margin(alternate.guard)+' and '+fixed(alternate.common*100,4)+'% common mode.';
    const frag=document.createDocumentFragment();
    for(let i=0;i<t.rows.length;i+=2){
      const a=t.rows[i],b=t.rows[i+1],tr=document.createElement('tr');
      const [pf,ohms]=a.key.split('-');
      const z=Math.min(a.margin,b.margin);
      for(const text of [pf,ohms,fixed(a.V),fixed(b.V),margin(z)]){
        const td=document.createElement('td');td.textContent=text;tr.append(td)
      }
      tr.dataset.fail=String(z<0);
      frag.append(tr);
    }
    get('results').replaceChildren(frag)
  }
  for(const id of [...labels,'fit'])get(id).addEventListener('input',update);
  for(const el of document.querySelectorAll('button[data-preset]'))el.addEventListener('click',()=>preset(el.dataset.preset.split(',').map(Number)));
  get('exchange').addEventListener('click',()=>{const p=get('cp'),n=get('cn');[p.value,n.value]=[n.value,p.value];update()});
  update()
})();
