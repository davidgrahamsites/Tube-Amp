// Map drawing roles and related views separately from the 3D controls.
const names={
 RV10:['R1 shaft drawing','Family drawing'],
 B3B:['Header dimensions','Current JST sheet'],
 LRS50:['Case 239A'],LRS:['Case 240A'],
 MATR0206:['Model ID','Core family','Catalog image','Five tabs','Three tabs'],
 CLIP:['Retainer photos','Tube drawing','Socket drawing'],
 TANK:['Case dimensions','Front photo','Bottom photo'],
 CA10:['Panel drawing','Eight-stage model'],
 LP1K:['Product dimensions','Mounting drawing'],
 FX:['Cabinet record'],EXP:['Maker STEP','Product drawing'],
 V12:['Tube drawing','Socket drawing'],V56:['Tube drawing','Socket drawing'],
 RC96:['Current dimensions'],RC109:['Earlier drawing'],JET:['Frame drawing']
};
const review={
 MATR0206:'casework',FX:'casework',CONV:'casework',IRM:'pilots',MGJ:'pilots',F215:'pilots',HSA:'screen',
 CLIP:'retainers',V56:'retainers',LP1K:'devices',CA10:'devices',RC96:'drivers',RC109:'drivers',JET:'drivers',SPK:'drivers'
};
function put(host,title,url,external=false){
 const a=document.createElement('a');a.textContent=title;a.href=url;
 if(external){a.target='_blank';a.rel='noopener';}
 host.append(a);
}
export function guides(host,spec){
 const key=spec.key;
 host.replaceChildren();
 spec.sources.forEach((url,i)=>put(host,names[key]?.[i]||'Drawing record',url,true));
 if(review[key])put(host,'Dimensions and limits ↗','../fit.html#'+review[key]);
 if(key==='RV10')put(host,'Open RV1 on Panel P1','index.html#panel/RV1');
 if(key==='B3B')put(host,'Open J902 on Panel P1','index.html#panel/J902');
 if(key==='LRS50')put(host,'Show the 75 W trial','#LRS');
 if(key==='LRS')put(host,'Show the earlier 50 W case','#LRS50');
 if(['RV10','B3B','LRS','LRS50','KNOB'].includes(key))put(host,'Compare the two versions','../coverage.html#changed');
 if(key==='V56')put(host,'Show trial clip','#CLIP');
 if(key==='CLIP')put(host,'Inspect socket','#V56');
 if(key==='RC96')put(host,'Show 109.2 mm depth','#RC109');
 if(key==='RC109')put(host,'Show 96.5 mm depth','#RC96');
}
