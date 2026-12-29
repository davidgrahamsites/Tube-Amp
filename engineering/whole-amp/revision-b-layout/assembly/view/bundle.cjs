// Keep the offline engine separate from the Renegade controls. No downloads or package installs.
const esbuild=require('esbuild'),path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const mod=path.resolve(__dirname),out=path.join(mod,'..','evidence');
const replace=process.argv.includes('--save');
assert.equal(esbuild.version,'0.25.11');
const pkg=path.join(path.dirname(require.resolve('three')),'..','package.json');
assert.equal(JSON.parse(fs.readFileSync(pkg,'utf8')).version,'0.180.0');
for(const [source,name,library] of [['render-kit.js','three.js',true],['entry.js','viewer.js',false]]){
 const config={
   entryPoints:[path.join(mod,source)],outfile:path.join(out,name),target:['safari16','chrome112'],
   // Escape shader line breaks while preserving their text and the inline copyright notices.
   supported:{'template-literal':false},minify:true,legalComments:'inline',charset:'utf8',
   bundle:true,format:'iife',write:false,metafile:true,
   nodePaths:[path.resolve(pkg,'..','..')],...(library?{globalName:'RenegadeViewerKit'}:{})
 };
 const build=esbuild.buildSync(config);
 const deps=Object.keys(build.metafile.inputs);
 assert.equal(deps.some(a=>a.includes('node_modules/three/')),library);
 const product=build.outputFiles[0];
 if(replace)fs.writeFileSync(product.path,product.contents);
 assert.equal(fs.readFileSync(product.path,'utf8'),product.text);
 console.log(name,product.contents.length,'bytes',deps.length,'modules');
}
