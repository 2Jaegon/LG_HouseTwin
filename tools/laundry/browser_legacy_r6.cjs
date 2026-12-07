/* Reuse the R5 actual-editor regression without overwriting its historical evidence. */
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'browser_stacking_r5.cjs'),'utf8');
const old="OUT=path.join(R,'docs/laundry/stacking-r5/web-qa')";
if(source.split(old).length!==2)throw Error('R5 QA output anchor changed');
new Function('require','__dirname','process',source.replace(old,"OUT=path.join(R,'docs/laundry/expansion-60/batch-01/editor-legacy')"))(require,__dirname,process);
