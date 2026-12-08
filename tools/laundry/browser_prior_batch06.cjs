/* Additional unobstructed front/open captures of the five already-released traditional washers. */
const fs=require('node:fs'),path=require('node:path');
let source=fs.readFileSync(path.join(__dirname,'browser_batch05.cjs'),'utf8');
const output="OUT=path.join(R,'docs/laundry/expansion-60/batch-05/editor')",pose='center_xz:[1,0],yaw_rad:0,snap:false';
if(source.split(output).length!==2||source.split(pose).length!==2)throw Error('Prior QA fixture anchors changed');
source=source.replace(output,"OUT=path.join(R,'docs/laundry/expansion-60/batch-06/editor-prior')").replace(pose,'center_xz:[0,-1.6],yaw_rad:0,snap:false');
new Function('require','__dirname','process',source)(require,__dirname,process);
