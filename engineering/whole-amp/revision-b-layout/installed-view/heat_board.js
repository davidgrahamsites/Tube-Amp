/* Draw the 0.5 mm temperature samples and separate 8 mm heat-flow averages in board coordinates. */
window.HeatDrawing=(()=>{
  "use strict";
  const {color,unit}=AmpUI;
  const limits={fixed:[70,110]};
  function range(s) {
    const top=Math.max(75,5*Math.ceil(s.field.peak/5));
    return limits[s.scale]||[70,top];
  }
  function raster(s){
    const {w,h}=s.field;
    const canvas=document.createElement("canvas");
    canvas.width=w;canvas.height=h;
    const c=canvas.getContext("2d");
    const img=c.createImageData(w,h);
    const [a,b]=range(s);
    const lut=Array.from({length:(b-a)*100+1},(_,i)=>color(.01*i/(b-a)));
    for(let i=0;i<s.grid.length;i++){
      const t=s.grid[i];
      if(t===65535)continue;
      const [r,g,b]=lut[Math.min(lut.length-1,Math.max(0,t-a*100))];
      const j=i*4;
      img.data[j]=r;img.data[j+1]=g;img.data[j+2]=b;img.data[j+3]=255;
    }
    c.putImageData(img,0,0);s.image=canvas;
  }
  function arrow(c,x,y,dx,dy,len,z){
    c.save();c.translate(x,y);c.rotate(Math.atan2(dy,dx));
    const end=len/2,tip=Math.min(1.58,len*.39);
    c.lineJoin=c.lineCap="round";
    c.beginPath();c.moveTo(-end,0);c.lineTo(end,0);
    c.lineTo(end-tip,tip*.70);c.moveTo(end,0);c.lineTo(end-tip,-tip*.70);
    c.lineWidth=2.6/z;c.strokeStyle="#0a1933cb";c.stroke();
    c.lineWidth=1.06/z;c.strokeStyle="#fff";c.stroke();c.restore();
  }
  function vectors(c,s,z) {
    const f=s.flow;
    if(!f||!f.peak_W||!s.arrows||z<1.14)return;
    f.rows.forEach(([u,v],i)=>{
      const t=Math.min(1,Math.hypot(u,v)/f.peak_W);
      if(t<.003)return;
      const a=(i%f.w)*8,b=Math.floor(i/f.w)*8;
      const w=Math.min(8,s.width-a),h=Math.min(8,s.height-b);
      const len=Math.min(w,h)*(.25+.54*Math.sqrt(t));
      const x=a+w/2,y=b+h/2;
      if(s.grid[Math.floor(2*y)*s.field.w+Math.floor(2*x)]===65535)return;
      if(len*z>=3)arrow(c,x,y,u,v,len,z);
    });
  }
  function badge(c,txt,x,y,z,w,h,accent){
    c.save();c.scale(1/z,1/z);c.font="600 12px system-ui";c.textBaseline="middle";
    const box=c.measureText(txt).width+16;
    const a=Math.max(1,Math.min(w*z-box,x*z+11)),b=y*z<25?y*z+8:y*z-27;
    c.fillStyle=accent?"#f8feff":"#0d2138";c.beginPath();c.roundRect(a,b,box,21,4);c.fill();
    c.fillStyle=accent?"#0c233b":"#f8feff";c.fillText(txt,a+8,b+10.5);c.restore();
  }
  function frame(c,box,z,main){
    const [x,y,a,b]=box;
    c.lineWidth=(main?4:1)/z;c.strokeStyle=main?"#071325":"#1126404a";c.strokeRect(x,y,a-x,b-y);
    if(main){c.lineWidth=1.8/z;c.strokeStyle="#fff";c.strokeRect(x,y,a-x,b-y)}
  }
  function paint(s,c,z){
    if(!s.image)return;
    c.imageSmoothingEnabled=false;
    c.drawImage(s.image,0,0,s.width,s.height);
    if(s.outlines)for(const part of Object.values(s.board.parts))frame(c,part.box,z,false);
    vectors(c,s,z);
    const part=s.board.parts[s.part];
    frame(c,part.box,z,true);
    for(const [px,py] of part.pins){
      c.beginPath();c.arc(px,py,Math.max(.45,2.55/z),0,2*Math.PI);
      c.lineWidth=1.2/z;c.strokeStyle="#001632";c.fillStyle="#fff";c.fill();c.stroke();
    }
    const [x,y]=s.field.xy;
    c.lineWidth=2/z;c.strokeStyle="#4f1023";c.fillStyle="#fff";
    c.beginPath();c.arc(x,y,4.4/z,0,2*Math.PI);c.fill();c.stroke();
    c.fillStyle="#c42a21";c.beginPath();c.arc(x,y,2.35/z,0,2*Math.PI);c.fill();
    const cx=(part.box[0]+part.box[2])/2,cy=(part.box[1]+part.box[3])/2;
    badge(c,s.part,cx,cy,z,s.width,s.height,true);
    if(Math.abs(cx-x)*z>107||Math.abs(cy-y)*z>43)badge(c,s.field.peak.toFixed(1)+" °C",x,y,z,s.width,s.height,false);
  }
  function nearest(s,x,y) {
    let dist=Infinity,best;
    for(const [name,item] of Object.entries(s.board.parts)) {
      const [a,b,r,t]=item.box;
      const stay=a<=x&&x<=r&&b<=y&&y<=t;
      for(const [px,py] of item.pins) {
        const d=Math.hypot(px-x,py-y);
        if(d<=4||stay){
          const score=d+(stay?0:2);
          if(score<dist){dist=score;best=name}
        }
      }
    }
    return best;
  }
  function inspect(s,x,y) {
    if(!s.image||x<0||y<0||x>=s.width||y>=s.height)return "Point inside the board to read a cell.";
    const t=s.grid[Math.floor(y*2)*s.field.w+Math.floor(x*2)];
    const pos="X "+x.toFixed(1)+"  Y "+y.toFixed(1)+" mm";
    if(t===65535)return pos+" · Opening or board edge";
    const i=Math.floor(y/8)*s.flow.w+Math.floor(x/8);
    const [e,v,n]=s.flow.rows[i],name=nearest(s,x,y);
    return [pos,(t/100).toFixed(2)+" °C",name||"",(e>=0?"Right ":"Left ")+unit(Math.abs(e),"W",3),
      (v>=0?"Down ":"Up ")+unit(Math.abs(v),"W",3),"Net out "+unit(n,"W",3)].filter(Boolean).join("  ·  ");
  }
  return {paint,raster,inspect,nearest,range};
})();
