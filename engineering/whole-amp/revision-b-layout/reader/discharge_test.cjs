/* Check the revised pad temperatures and navigation against the previous board. */
const assert=require('node:assert/strict');

async function remember(page){
  await page.addInitScript(()=>{
    let current;
    Object.defineProperty(window,'reviewSet',{
      configurable:true,
      get(){return current},
      set(doc){if(!current)window.basisSet=doc;current=doc}
    });
  });
}

async function compare(page){
  await page.evaluate(()=>{
    const a=window.basisSet,b=window.reviewSet;
    const get=id=>document.getElementById(id),name=get('ref').value;
    const signal=get('load').value,board=get('board').value;
    const group=Object.keys(b.boards[board].parts);
    const signed=n=>Math.abs(n)<.0005?'0.000':(n>0?'+':'−')+Math.abs(n).toFixed(3);
    if(a.boards.power.hash===b.boards.power.hash||!group.includes(name))throw Error('Board identity');
    if(board==='power'&&!get('boardfile').href.endsWith('discharge-review/power/PowerControl_B.kicad_pcb'))throw Error('Board path');
    for(const mode of ['target','shielded']){
      const row=x=>x.records.find(v=>v.mode===mode&&v.signal===signal&&v.fields);
      const p=row(a),q=row(b),t=(r,k)=>r.lands[k].peak_C;
      const delta=k=>t(q,k)-t(p,k);
      const test=(id,text)=>{
        const actual=get(mode+'-'+id).textContent;
        if(actual!==text)throw Error([signal,mode,board,id,text,actual].join(' '));
      };
      test('from',t(p,name).toFixed(2)+' °C');
      test('to',t(q,name).toFixed(2)+' °C');
      test('diff',signed(delta(name))+' °C');
      test('copper',signed((q.copper[board]-p.copper[board])*1000)+' mW');
      for(const side of ['rise','drop']){
        const target=(side==='rise'?Math.max:Math.min)(...group.map(delta));
        const best=group.find(k=>delta(k)===target);
        test(side,best+'  '+signed(target)+' °C');
      }
    }
  });
}

async function jump(page,ready){
  const id=await page.inputValue('#load');
  const side=await page.inputValue('#face');
  for(const tag of ['C30','C29','R501','R546','D510','D511']){
    await page.locator('[data-pin="'+tag+'"]').click();
    await ready('power',id,side);
    assert.equal(await page.inputValue('#ref'),tag);
    assert(await page.isChecked('#zoom'));
    await compare(page);
  }
  for(const key of ['target-rise','target-drop','shielded-rise','shielded-drop']){
    const part=(await page.innerText('#'+key)).split(/\s/)[0];
    await page.click('#'+key);
    assert.equal(await page.inputValue('#ref'),part);
    await compare(page);
  }
}
module.exports={remember,compare,jump};
