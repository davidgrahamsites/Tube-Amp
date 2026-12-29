/* Shift the issued T05-B vectors from sheet millimeters into the local board view. */
(() => {
 "use strict";
 const d=window.T05B, e=window.T05_HEAT;
 if (!d||!e||d.board!==e.board||d.revision!==e.revision) throw Error("Different board and heat calculation");
 const xy=path=>path.replace(/(-?\d+\.\d+),(-?\d+\.\d+)/g,(_,x,y)=>(+x-90).toFixed(5)+","+(+y-65).toFixed(5));
 const shifted={
   board:d.board,layers:d.layers,edge:xy(d.edge),
   parts:Object.fromEntries(Object.entries(d.parts).map(([name,r])=>[name,[r.value,r.center[0]-90,r.center[1]-65]])),
   tracks:d.tracks.map(([net,x,y,a,b,w])=>[net,0,x-90,y-65,a-90,b-65,w]),
   vias:d.vias.map(([net,x,y,r,h])=>[net,x-90,y-65,r,h]),
   holes:d.holes.map(([,x,y,r])=>[x-90,y-65,r]),
   zones:d.zones.map(([net,k,path])=>[net,k,xy(path)]),
   pads:Object.entries(d.pads).map(([ref,[net,l,x,y,path]])=>[net,ref,l,x-90,y-65,xy(path)])
 };
 if (shifted.parts.U2[1]!==64||shifted.parts.U2[2]!==32||
     shifted.pads.length!==145||shifted.tracks.length!==204||shifted.vias.length!==63||
     shifted.zones.length!==3||!shifted.edge.startsWith("M0.00000,2.00000")) throw Error("T05-B geometry mismatch");
 window.T05_BOARD=shifted;
})();
