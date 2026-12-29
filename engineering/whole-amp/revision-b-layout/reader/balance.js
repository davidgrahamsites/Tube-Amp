/* Show where the modeled heat enters and leaves. Internal transfers never add to the watt total. */
'use strict';
window.B1budget=(()=>{
  let active='',tools;
  const labels={main:'Main',power:'Power and Control',reverb:'Reverb',device_air:'Parts directly to air'};
  function name(k){
    let [item,side]=k.split('.');
    return (labels[item]||item)+(side?' · '+(side==='rear'?'back':side):'')
  }
  function tab(labels,rows,caption){
    return '<div class="meter-table"><table><caption>'+caption+'</caption><thead><tr>'+labels.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+
      rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
  }
  function transfer(sent,units){
    return Object.entries(sent).map(([path,row])=>{
      const [a,b]=path.split(' to ');
      return [name(a)+' → '+name(b),units(row.forward_W),units(row.reverse_W),units(Math.abs(row.net_W))+
        (row.net_W>=0?' →':' ←')]
    })
  }
  function connect(q){tools=q}
  function make(key,r,board,shift){
    const {ui,boards,quantity:fmt,clean}=tools,token=[key,board,shift].join('/');
    if(active===token)return;
    active=token;
    const dest=ui('thermal-balance');
    const stack=dict=>Object.entries(dict).map(([k,v],i)=>{
      let pct=r.loss?100*v/r.loss:0;
      return '<div class="flow-leg"><span>'+clean(name(k))+'</span><div><span style="width:'+pct.toFixed(5)+'%"></span></div><b>'+fmt(v)+'</b></div>'
    }).join('');
    const output=Object.values(r.rejected).reduce((s,x)=>s+x,0);
    let items=Object.fromEntries(Object.entries(r.totals).map(([k,v])=>[k,v.parts+v.copper]));
    let cu=Object.values(r.totals).reduce((s,x)=>s+x.copper,0),x=r.input;
    const title=r.fault?'Fault only · '+r.fault.active:r.title;
    let html='<h2 id="watts">Heat balance</h2><p><b>'+clean(title)+'</b> · '+fmt(r.loss)+' modeled on the three boards. The copper accounts for '+fmt(cu)+'.</p>';
    const info=[];
    if(!r.fault&&x.output_W!==undefined){
      info.push('The 1 kHz speaker output is '+fmt(x.output_W)+'.');
      info.push('The auxiliary supply uses the '+(x.mode==='idle'?'light':'expansion')+' load.');
      info.push('Use '+(x.contact_ohm*1000).toFixed(1)+' mΩ per modeled contact and '+x.cap_ohm.toFixed(2)+' Ω for each reservoir capacitor in this trial.')
    }
    if(r.fault)info.push('Omit the rest of the amplifier. The external R234 load of '+fmt(r.fault.R234_W)+' is outside the map.');
    if(shift)info.push('Shift all thermal boundaries together by '+shift+' K. Hold the stored watts and heat transfer fixed.');
    html+='<p>'+info.join(' ')+'</p>';
    html+='<div class="balance-grid"><section><h3>Heat generated · '+fmt(r.loss)+'</h3>'+stack(items)+'</section><section><h3>Heat rejected · '+fmt(output)+'</h3>'+stack(r.rejected)+'</section></div>';
    const foil=r.flow[board],boardName=labels[board];
    const w=boards[board].layers;
    const names=['Path','Forward','Reverse','Net'];
    let layers=foil.gap_to_next_foil.map((f,j)=>[w[j]+' → '+w[j+1],fmt(f.forward_W),fmt(f.reverse_W),fmt(Math.abs(f.net_W))+(f.net_W<0?' ←':' →')]);
    let paths=tab(names,layers,boardName+' · through the stack');
    paths+=tab(names,transfer(r.links.contacts,fmt),'Lead, tab and heat sink paths');
    paths+=tab(names,transfer(r.links.radiation,fmt),'Radiation between facing surfaces');
    const rail=fmt(foil.peak_W);
    html+='<p>On '+boardName+', the largest lateral heat vector is '+rail+' for an 8 mm square. The arrows combine every layer. The board selection changes the first table.</p><details><summary>Trace heat between layers and parts</summary><p>Forward follows the named arrow. Reverse flows the other way in a different area. Net is the difference. Internal transfers cancel in the total above.</p>'+paths+'</details>';
    const refs=Object.entries(boards[board].parts).filter(([k])=>r.parts[k]);
    const hot=refs.filter(([k])=>r.parts[k].W!==null).sort(([a],[b])=>r.parts[b].W-r.parts[a].W);
    const open=refs.filter(([k])=>['open','excluded'].includes(r.parts[k].type));
    const pick=k=>'<a href="#inspection" data-seek="'+clean(k)+'">'+clean(k)+'</a>';
    let refRows=hot.map(([k,v])=>[pick(k),clean(v.sheet||v.value),fmt(r.parts[k].W),(r.parts[k].peak_C+shift).toFixed(1)+' °C',clean(r.parts[k].note)]);
    html+='<details><summary>Compare '+boardName+' parts by dissipation</summary>'+tab(['Part','Circuit or value','Loss','Hottest pad','Basis'],refRows,boardName+' · sorted by modeled watts')+'</details>';
    if(open.length)html+='<details><summary>'+open.length+(r.fault?' excluded in the fault test':' open loss values on this board')+'</summary><p>'+open.map(([k])=>pick(k)).join(' · ')+'</p><p>Use the one-part view to check sensitivity. A blank heat source still receives heat from nearby parts.</p></details>';
    if(r.external){
      const list=Object.entries(r.external);
      const heat=list.filter(([k,v])=>v.type!=='delivered'&&v.W!==null).sort((a,b)=>b[1].W-a[1].W);
      const rest=list.filter(([k,v])=>v.type==='delivered'||v.W===null);
      let rows=[...heat,...rest].map(([k,v])=>[clean(k),fmt(v.W),clean(v.type),clean(v.note)]);
      html+='<details><summary>Review the off-board loads</summary><p>Keep the load power separate from chassis heat. These values include equivalent circuits. Confirm their physical locations and remove any overlap before combining them. No off-board temperature follows from this table.</p>'+tab(['Load','Power','Method','Scope'],rows,'External components and test load')+'</details>'
    }
    dest.innerHTML=html;
    dest.onclick=e=>{
      const ref=e.target.closest('[data-seek]')?.dataset.seek;
      if(!ref)return;
      tools.choose(ref,'',true)
    }
  }
  return {connect,make}
})();
