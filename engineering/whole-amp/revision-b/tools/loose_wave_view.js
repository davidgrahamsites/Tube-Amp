/* Separate local CSV viewer. Do not write worksheet fields or declare hardware results. */
(function () {
  "use strict";
  const el=id=>document.getElementById(id);
  const chart=el("wave-chart"), file=el("wave-file"), mode=el("wave-mode");
  const note=el("wave-note"), body=el("wave-rows"), info=el("wave-info");
  let run=0;
  function clear() {
    run++;
    body.replaceChildren();
    el("wave-panel").hidden=true;
    chart.replaceChildren();
    note.textContent="Select one saved capture.";
    info.textContent="";
    file.value="";
  }
  function row(name,value,main=false) {
    const tr=document.createElement("tr");
    if (main) tr.className="wave-main";
    const cell=document.createElement("th");
    cell.scope="row";
    cell.textContent=name;
    tr.append(cell);
    const td=document.createElement("td");
    td.textContent=value;
    tr.append(td);
    body.append(tr);
  }
  function draw(data,key) {
    const {points,stride,ms}=data;
    const colors=["","#215891","#a04117","#5d427e"];
    const largest=Math.max(...points.flatMap(p=>p.slice(1).map(Math.abs)))||1;
    function add(tag,props,value="") {
      const q=document.createElementNS("http://www.w3.org/2000/svg",tag);
      for (const [a,b] of Object.entries(props))q.setAttribute(a,b);
      q.textContent=value;
      chart.append(q);
    }
    const unit=key==="input"?1000:1;
    const top=(unit*largest).toPrecision(4);
    add("title",{},key==="input"?"Input in millivolts":"Simultaneous channels and difference in volts");
    for (let k=0;k<3;k++) {
      const y=k*92+22;
      add("line",{x1:104,y1:y,x2:642,y2:y,stroke:k===1?"#8b9ba7":"#cfd8df"});
      add("text",{x:98,y:y+6,"text-anchor":"end"},[top,"0","−"+top][k]);
    }
    add("text",{x:104,y:236},"0");
    add("text",{x:92,y:144,"text-anchor":"end"},key==="input"?"mV":"V");
    add("text",{x:642,y:236,"text-anchor":"end"},ms+" ms");
    for (const i of key==="input"?[1]:[1,2,3]) {
      const pts=points.map(p=>(104+538*p[0]/ms).toFixed(2)+","+(114-92*p[i]/largest).toFixed(2)).join(" ");
      add("polyline",{points:pts,fill:"none",stroke:colors[i],"stroke-width":i===3?3:2,
          "stroke-dasharray":i===2?"8 4":i===3?"3 3":"none"});
    }
    const labels=key==="input"?"CH1":"CH1 solid. CH2 dashed. CH1 minus CH2 dotted.";
    info.textContent=labels+" First "+ms+" ms. "+(stride>1?"The plot shows every "+stride+" samples. ":"")+"The table uses all samples.";
  }
  function show(text,key,label) {
    try {
      const r=looseWave.analyze(text,key);
      const preview=looseWave.preview(text,key);
      const mv=key==="input"||key==="pair";
      const unit=v=>v!==0&&Math.abs(v)<1.e-9?(v<0?"−1 nV to 0":"0 to 1 nV"):(mv?1000*v:v).toPrecision(7)+(mv?" mV":" V");
      row("Samples",r.samples+" in "+r.cycles+" cycles at 1 kHz");
      row("Sample rate",r.rate_Hz.toLocaleString("en-US",{maximumSignificantDigits:7})+" samples/s");
      row("CH1 RMS",unit(r.ch1_rms_V));
      if (key!=="input") row("CH2 RMS",unit(r.ch2_rms_V));
      row(key==="input"?"Input RMS":key==="pair"?"Pair residual RMS":"P minus B RMS",unit(r.rms_V),true);
      row("Mean",unit(r.mean_V));
      row("AC RMS",unit(r.ac_rms_V));
      row("1 kHz RMS",unit(r.fundamental_rms_V));
      row("Other AC RMS",unit(r.other_rms_V));
      row("Lowest and highest",unit(r.minimum_V)+" to "+unit(r.maximum_V));
      draw(preview,key);
      el("wave-panel").hidden=false;
      note.textContent=label+" Verify the capture and reading limits. No worksheet value changed.";
    } catch (e) {
      clear();
      note.textContent="Hold. "+e.message;
    }
  }
  file.addEventListener("change",async()=>{
    const source=file.files[0];
    const key=mode.value;
    clear();
    if (!source)return;
    const id=run;
    if (source.size>16*1024*1024) {
      note.textContent="Hold. Use a whole-cycle extract under 16 MiB. Keep the original file.";
      return;
    }
    try {
      const txt=await source.text();
      if (id===run)show(txt,key,source.name+".");
    } catch {
      if (id===run)note.textContent="Hold. The file could not be read.";
    }
  });
  el("wave-clear").addEventListener("click",clear);
  mode.addEventListener("change",clear);
  el("wave-practice").addEventListener("click",()=>{
    clear();
    mode.value="loaded";
    const lines=["time_s,ch1_V,ch2_V"];
    for (let i=0;i<600;i++) {
      const v=.79*Math.SQRT2*Math.sin(2*Math.PI*i/100);
      lines.push([i/100000,v,-v].join(","));
    }
    show(lines.join("\n"),"loaded","Practice only. Both channels read 0.79 V RMS. Their opposite signals give 1.58 V RMS across the pair.");
  });
})();
