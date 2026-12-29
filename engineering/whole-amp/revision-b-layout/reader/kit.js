/* Read only the locally verified inventory and mating list. */
'use strict';
(()=>{
  const d=window.B1_KIT,ui=id=>document.getElementById(id),boards={main:'Main',power:'Power and Control',reverb:'Reverb'};
  const text=x=>String(x||'').replace(/[<>&"']/g,ch=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'})[ch]);
  const loc=(b,r,n=1)=>'<a href="index.html?board='+b+'&amp;part='+encodeURIComponent(r)+'">'+text(r)+'</a>'+(n>1?' × '+n:'');
  function tab(h,rows){return '<div class="wrap"><table><thead><tr>'+h.map(k=>'<th>'+k+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
  function update(){
    const b=ui('board').value,type=ui('scope').value,search=ui('query').value.trim().toUpperCase();
    const items=d.entries.flatMap(r=>{
      if((type==='missing'&&r.mainland)||(type==='linked'&&!r.mainland))return [];
      let here=r.locations.filter(([t,k,role])=>(!b||t===b)&&(type!=='mating'||role!=='placed'));
      if(!here.length||![r.mpn,r.maker,r.code,...here.flat()].some(x=>String(x).toUpperCase().includes(search)))return [];
      const count=role=>here.reduce((n,item)=>n+(item[2]===role?item[4]:0),0);
      return [{...r,locations:here,board_pcs:count('placed'),mate_pcs:count('mate'),crimps:count('crimp')}]
    });
    const n=items.reduce((n,r)=>n+r.board_pcs+r.mate_pcs+r.crimps,0);
    ui('howmany').textContent=items.length+' of '+d.entries.length+' identities · '+n+' pieces in view';
    const rows=items.map(r=>{
      const place=r.locations.map(([t,k,role,v,n])=>loc(t,k,n)).join(' · ');
      let name='<b>'+text(r.mpn)+'</b><br>'+text(r.maker)+(r.code?' · '+text(r.code):'');
      let label=r.mainland?'China catalog':'Search in China';
      let path='<a target="_blank" rel="noopener noreferrer" href="'+text(r.mainland||r.search)+'">'+label+'</a>';
      if(!r.mainland&&r.code)path+='<br><small>Code for search only</small>';
      return [name,r.board_pcs,r.mate_pcs,r.crimps,place,path]
    });
    ui('catalog').innerHTML=rows.length?tab(['Manufacturer number','PCB','Mate','Crimp','References','Source'],rows):'<p>No matching part.</p>'
  }
  function plug(){
    const r=d.plugs.find(p=>p.ref===ui('plug').value);
    let pairs=r.same_family_peers.map(k=>'<button data-peer="'+k+'">'+text(k)+'</button>').join(' ');
    ui('connections').innerHTML='<h3>'+text(r.ref)+' · '+text(boards[r.board])+'</h3><p>'+text(r.role)+' · '+loc(r.board,r.ref)+'</p>'+
      '<p>Header <b>'+text(r.header)+'</b> · Mate <b>'+text(r.mate)+'</b>'+(r.contacts?' · '+r.contacts+' × '+text(r.terminal):' · Screw terminal')+'</p>'+
      (r.ref==='J1109'?'<p class="hold">Hold J1109. Check <a href="fit.html">plug access and insulation</a> first.</p>':'')+
      tab(['Position','Net','Other end'],r.positions.map(p=>[p.number,text(p.net||'Leave empty'),text(p.far)]))+
      (pairs?'<p>Compare the other headers in this family.</p><div class="peers">'+pairs+'</div>':'<p>No other header in this family on the three boards.</p>')
  }
  ui('plug').replaceChildren(...d.plugs.map(q=>new Option(q.ref+' · '+q.key,q.ref)));
  const wanted=new URLSearchParams(location.search).get('plug');
  ui('plug').value=d.plugs.some(q=>q.ref===wanted)?wanted:'J1001';
  for(let k of ['scope','board'])ui(k).addEventListener('change',update);
  ui('query').addEventListener('input',update);
  ui('plug').addEventListener('change',plug);
  ui('connections').addEventListener('click',e=>{
    if(e.target.dataset.peer){ui('plug').value=e.target.dataset.peer;plug()}
  });
  const query=new URLSearchParams(location.search);
  if(query.has('q'))ui('query').value=query.get('q');
  if(boards[query.get('board')])ui('board').value=query.get('board');
  update();plug()
})();
