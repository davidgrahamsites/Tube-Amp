/* Show a static comparison. Colored parts identify a branch, not a temperature. */
(()=>{
  'use strict';
  const d=window.speakerFixture,by=id=>document.getElementById(id);
  const picks=['group','corner','mode','source'].map(by);
  const tag=(name,attrs)=>{
    const s=document.createElementNS('http://www.w3.org/2000/svg',name);
    for(const [k,v]of Object.entries(attrs))s.setAttribute(k,v);
    return s
  };
  function diagram(q){
    const m=q.parallel,n=q.series,dx=768/n,stage=by('wire');
    const h=m*40;
    const col='#0a4563',accent='#bd3f24',muted='#788ca2';
    stage.setAttribute('viewBox','0 0 860 '+(h+36));
    const line=(x1,y1,x2,y2,stroke=col,w=3)=>tag('line',{'stroke-width':w,stroke,x1,y1,x2,y2,'stroke-linecap':'round'});
    const rows=[line(46,38,46,h-2),line(814,38,814,h-2),line(15,h/2+18,46,h/2+18),line(814,h/2+18,845,h/2+18)];
    for(let x of [15,845])rows.push(tag('circle',{cx:x,cy:h/2+18,r:8,fill:'#f7fbfe',stroke:col,'stroke-width':4}));
    for(let j=0;j<m;j++){
      const y=j*40+38,open=!j&&q.state==='open',short=!j&&q.state==='short';
      const stroke=open?muted:col;
      rows.push(line(46,y,814,y,stroke,2.5));
      for(const x of [46,814])rows.push(tag('circle',{cx:x,cy:y,r:5,fill:col}));
      for(let k=0;k<n;k++){
        const x=46+dx*(k+.5),failure=(open||short)&&k===0;
        const highlight=k===(short?1:0)&&j===(q.state==='open'?1:0);
        rows.push(tag('rect',{x:x-31,y:y-10,width:62,height:20,rx:5,
          fill:highlight?'#ffe0c7':open?'#ebeff4':'#b6ddf0',stroke:highlight||failure?accent:stroke,'stroke-width':3}));
        if(failure){
          if(short)rows.push(line(x-38,y,x-38,y-17,accent),line(x-38,y-17,x+38,y-17,accent),line(x+38,y-17,x+38,y,accent));
          else rows.push(line(x-13,y-12,x+13,y+12,accent,4),line(x+13,y-12,x-13,y+12,accent,4))
        }else if(highlight)rows.push(tag('circle',{cx:x,cy:y,r:6,fill:accent}));
      }
    }
    stage.replaceChildren(...rows)
  }
  function update(){
    const [count,state,drift,level]=picks.map(s=>s.value);
    const w=level==='trial'?d.screen_W:d.reference_W;
    const q=d.comparisons.find(c=>c.held_W===w&&c.count===+count&&c.state===state&&c.drift_fraction===+drift);
    if(!q)throw Error('Missing fixture record');
    diagram(q);
    const word={intact:'All strings connected',short:'One part shorted',open:'One string open'}[state];
    const key=q.parallel+' strings × '+q.series+' parts · '+word;
    by('caption').textContent=key;
    by('wire').setAttribute('aria-label',key);
    by('ohms').textContent=q.nominal_ohm.toFixed(3)+' Ω nominal · '+q.min_ohm.toFixed(3)+' to '+q.max_ohm.toFixed(3)+' Ω';
    by('atw').textContent='At '+w.toFixed(3)+' W total';
    by('atv').textContent='At '+q.held_V.toFixed(3)+' V RMS';
    by('wheat').textContent=q.held_W_part_W.toFixed(3)+' W';
    by('vheat').textContent=q.held_V_part_W.toFixed(3)+' W';
    by('volt').textContent=q.held_W_part_V.toFixed(3)+' V RMS';
    by('volt2').textContent=q.held_V_part_V.toFixed(3)+' V RMS';
    by('amps').textContent=q.held_W_current_max_A.toFixed(3)+' A RMS';
    by('amps2').textContent=q.held_V_current_max_A.toFixed(3)+' A RMS';
    by('total').textContent=q.held_V_total_max_W.toFixed(3)+' W';
    by('bank-power').textContent=w.toFixed(3)+' W';
    by('alert').textContent=state!=='intact'?'Reject the faulted load. The load resistance has changed.':q.count===24?'Keep the 24-part fixture below its 26 W total limit.':'Check impedance, heat and insulation on the assembled load. No test rating has been assigned.';
    by('bank').dataset.state=[count,state,drift,level].join('/');
  }
  for(const s of picks)s.addEventListener('change',update);
  update()
})();
