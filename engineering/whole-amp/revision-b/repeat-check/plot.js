/* Read only the six current columns of each stored study row. No power controls. */
(() => {
  const select = document.getElementById("trace");
  const figure = document.getElementById("plot");
  const text = document.getElementById("trace-note");
  const NS = "http://www.w3.org/2000/svg";
  function draw(parent, element, attrs, words) {
    const node = document.createElementNS(NS, element);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (words !== undefined) node.textContent = words;
    parent.append(node);
    return node;
  }
  function display() {
    const row = document.getElementById(select.value);
    const [a,b,c,d,slow,fast] = row.dataset.sample.split(" ").map(Number);
    const samples = [a,b,c,d];
    const floor = Math.floor(Math.min(264,...samples)-2);
    const ceiling = Math.ceil(Math.max(264,...samples)+2);
    const x = [78,246,414,662];
    const y = value => 230-198*(value-floor)/(ceiling-floor);
    const s = document.createElementNS(NS,"svg");
    s.setAttribute("viewBox","0 0 756 288");
    s.setAttribute("role","img");
    s.setAttribute("aria-label","Opening currents in milliamperes for "+select.selectedOptions[0].textContent);
    for (let i=0;i<5;i++) {
      const v=floor+i*(ceiling-floor)/4;
      draw(s,"line",{x1:56,x2:730,y1:y(v),y2:y(v),stroke:"#d7e3ed"});
      draw(s,"text",{x:47,y:y(v)+5,"text-anchor":"end"},v.toFixed(1));
    }
    draw(s,"text",{x:47,y:16,"text-anchor":"end"},"mA");
    draw(s,"line",{x1:56,x2:730,y1:y(264),y2:y(264),stroke:"#b84624","stroke-width":2,"stroke-dasharray":"8 5"});
    draw(s,"polyline",{points:samples.slice(0,3).map((v,i)=>x[i]+","+y(v)).join(" "),stroke:"#185584",fill:"none","stroke-width":3});
    draw(s,"line",{x1:535,x2:535,y1:20,y2:245,stroke:"#a2bbd1","stroke-dasharray":"3 4"});
    samples.forEach((v,i)=>{
      const color=v>=264?"#983314":"#174c76";
      draw(s,"circle",{cx:x[i],cy:y(v),r:6,fill:color,stroke:"#fff","stroke-width":2});
      const dy=v>=264?-14:23;
      draw(s,"text",{x:x[i],y:y(v)+dy,fill:color,class:"mark","text-anchor":"middle"},v.toFixed(4));
      draw(s,"text",{x:x[i],y:270,"text-anchor":"middle"},["First","Second","Third","Fixed point"][i]);
    });
    figure.replaceChildren(s);
    text.textContent="Third opening margin "+(264-c).toFixed(4)+" mA. Fixed opening margin "+
      (264-d).toFixed(4)+" mA. Repeated slow peak "+slow.toFixed(4)+" mA. Fast peak "+fast.toFixed(4)+" mA.";
    for(const old of document.querySelectorAll("tr.choice"))old.classList.remove("choice");
    row.classList.add("choice");
    document.getElementById("selected-case").href="#"+row.id;
  }
  select.addEventListener("change",display);
  display();
})();
