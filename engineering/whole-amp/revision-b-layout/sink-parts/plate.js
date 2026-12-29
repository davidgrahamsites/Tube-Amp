/* Present only the computed 2.5 mm trials. No interpolation. */
(() => {
  'use strict';
  const node=id=>document.getElementById(id);
  const names=['U4','U5','U6','U7'];
  const style=node('plate'), tap=node('tap'), heat=node('transfer');
  const show=(key,value)=>{node(key).textContent=value};
  function paint(){
    const model=window.thermalParts[style.value][heat.value];
    const set=model.taps[tap.value];
    node('size').src='evidence/'+style.value+'.svg';
    node('expand').href=node('size').src;
    node('size').alt=style.options[style.selectedIndex].text+' trial. The original tab axes pass over the proposed metal.';
    show('peak',set.hot+' at '+set.peak_C.toFixed(2)+' °C');
    show('faults',set.over+' of '+set.n+' cases above 97 °C');
    show('where','Row '+set.index+' at '+set.line_V+' V');
    show('terms',model.pair_K_W.map(k=>k.toFixed(3)).join(' / ')+' K/W');
    show('decision',model.under_primary_ceilings?'All three are below the upper limits.':'One or more limits exceeded.');
    show('margin',Math.abs(97-set.peak_C).toFixed(2)+' K '+(set.peak_C>97?'above':'below')+' the junction limit');
    node('grade').classList.toggle('over',set.over>0);
    node('bars').replaceChildren(...names.map(name=>{
      const value=set.row_C[name], strip=document.createElement('div');
      const part=document.createElement('span'),base=document.createElement('div'),fill=document.createElement('b'),temp=document.createElement('strong');
      part.textContent=name;
      base.className='rail';
      fill.style.width=(100*(value-70)/40)+'%';
      if(value>97)fill.className='hot';
      temp.textContent=value.toFixed(2)+' °C';
      base.append(fill);strip.append(part,base,temp);return strip
    }));
  }
  function pick(){
    const previous=heat.value;
    const list=Object.keys(window.thermalParts[style.value]).sort((a,b)=>Number(a)-Number(b));
    heat.replaceChildren(...list.map(key=>new Option(key+' W/(m²·K)',key)));
    heat.value=list.includes(previous)?previous:'12';
    paint();
  }
  style.addEventListener('change',pick);
  tap.addEventListener('change',paint);
  heat.addEventListener('change',paint);
  pick();
})();
