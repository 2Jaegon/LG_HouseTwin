// 자체 loopback 정적 fixture만 사용한다. 사용자 API·저장소·브라우저에 접근하지 않는다.
// NODE_PATH=<Playwright node_modules> node tests/e2e/viewer_occlusion.js
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('playwright');
const repo=path.resolve(__dirname,'../..'),web=path.join(repo,'apps/web');
const output=path.resolve(repo,process.env.SHADOW_VIEWER_SOURCE?'work-shadow-proof-red':'work-shadow-proof');
const port=Number(process.env.SHADOW_TEST_PORT || 8016);assert([0,8016].includes(port),'격리 fixture 포트만 사용');
const alternate=process.env.SHADOW_VIEWER_SOURCE&&path.resolve(repo,process.env.SHADOW_VIEWER_SOURCE);
assert(!alternate||alternate.startsWith(repo+path.sep),'baseline 소스는 본인 작업트리 안에 있어야 함');
const fixtures=new Map();
function glbFixture(geometry,name,withObject){
  const position=Buffer.from(geometry.attributes.position.array.buffer),normal=Buffer.from(geometry.attributes.normal.array.buffer),index=Buffer.from(geometry.index.array.buffer);
  const binary=Buffer.concat([position,normal,index]),nodes=[{name:'floor',mesh:0,scale:[12,.02,12],translation:[0,-.01,0],extras:{kind:'floor'}},{name:'wall-delete',mesh:0,scale:[8,2.6,.1],translation:[0,1.3,-4],extras:{kind:'wall'}}];
  if(withObject)nodes.push({name:'scan',mesh:0,scale:[1.2,1.8,1.2],translation:[0,.9,0],extras:{kind:'object',category:'table'}});
  const doc={asset:{version:'2.0'},scene:0,scenes:[{name,nodes:nodes.map((_,i)=>i)}],nodes,meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1},indices:2,material:0}]}],materials:[{pbrMetallicRoughness:{baseColorFactor:[.8,.8,.8,1],metallicFactor:0,roughnessFactor:.8}}],buffers:[{byteLength:binary.length}],bufferViews:[{buffer:0,byteOffset:0,byteLength:position.length},{buffer:0,byteOffset:position.length,byteLength:normal.length},{buffer:0,byteOffset:position.length+normal.length,byteLength:index.length}],accessors:[{bufferView:0,componentType:5126,count:geometry.attributes.position.count,type:'VEC3',min:[-.5,-.5,-.5],max:[.5,.5,.5]},{bufferView:1,componentType:5126,count:geometry.attributes.normal.count,type:'VEC3'},{bufferView:2,componentType:5123,count:geometry.index.count,type:'SCALAR'}]};
  let json=Buffer.from(JSON.stringify(doc));json=Buffer.concat([json,Buffer.alloc((4-json.length%4)%4,32)]);const bin=Buffer.concat([binary,Buffer.alloc((4-binary.length%4)%4)]),header=Buffer.alloc(20),chunk=Buffer.alloc(8);header.writeUInt32LE(0x46546c67,0);header.writeUInt32LE(2,4);header.writeUInt32LE(28+json.length+bin.length,8);header.writeUInt32LE(json.length,12);header.writeUInt32LE(0x4e4f534a,16);chunk.writeUInt32LE(bin.length,0);chunk.writeUInt32LE(0x004e4942,4);return Buffer.concat([header,json,chunk,bin]);
}
const html=`<!doctype html><style>body{margin:0}#view{width:640px;height:480px}</style><div id="app"></div><div id="view"></div>
<script type="importmap">{"imports":{"three":"/vendor/three/three.module.min.js","three/addons/":"/vendor/three/addons/"}}</script><script type="module">
import * as THREE from 'three';import {makeViewer} from '/js/viewer.js';
window.viewer=makeViewer(document.querySelector('#view'));window.THREE=THREE;window.ready=true;
</script>`;
const server=http.createServer((req,res)=>{
  const pathname=new URL(req.url,'http://127.0.0.1').pathname;
  if(req.method!=='GET'){res.writeHead(405);res.end();return;}
  if(pathname==='/'){res.setHeader('content-type','text/html');res.end(html);return;}
  if(fixtures.has(pathname)){res.setHeader('content-type','model/gltf-binary');const send=()=>res.end(fixtures.get(pathname));if(pathname.includes('old'))setTimeout(send,200);else send();return;}
  if(['/models/products/index.json','/models/products/companions.json'].includes(pathname)){res.setHeader('content-type','application/json');res.end('{"models":{}}');return;}
  const file=path.resolve(web,'.'+decodeURIComponent(pathname));
  if(!file.startsWith(web+path.sep)){res.writeHead(403);res.end();return;}
  try{res.setHeader('content-type',/\.m?js$/.test(file)?'text/javascript':file.endsWith('.glb')?'model/gltf-binary':'application/octet-stream');res.end(fs.readFileSync(alternate&&pathname==='/js/viewer.js'?alternate:file));}catch{res.writeHead(404);res.end();}
});
(async()=>{
  const THREE=await import(require('node:url').pathToFileURL(path.join(web,'vendor/three/three.module.min.js')).href),cube=new THREE.BoxGeometry();
  fixtures.set('/fixture/room.glb',glbFixture(cube,'roomFixture',true));fixtures.set('/fixture/old.glb',glbFixture(cube,'oldFixture',true));fixtures.set('/fixture/new.glb',glbFixture(cube,'newFixture',false));cube.dispose();
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(port,'127.0.0.1',resolve);});let browser;
  try{
    browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||'chrome',headless:true,args:['--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader']});
    const page=await browser.newPage({viewport:{width:680,height:520},deviceScaleFactor:1});
    const errors=[];page.on('pageerror',e=>{errors.push(e.message);console.error('PAGE:',e.message);});
    page.on('console',m=>{if(m.type()==='error')console.error('CONSOLE:',m.text());});
    page.on('requestfailed',r=>console.error('REQUEST:',new URL(r.url()).pathname,r.failure()?.errorText));
    await page.coverage.startJSCoverage();await page.goto('http://127.0.0.1:'+server.address().port);await page.waitForFunction(()=>window.ready);
    const lightCatalog={models:[{...JSON.parse(fs.readFileSync(path.join(repo,'data/lights/pendants.json'))).models.find(m=>m.key==='dome1'),place:'pendant'},JSON.parse(fs.readFileSync(path.join(repo,'data/lights/fixtures.json'))).models.find(m=>m.key==='floor1')]};
    const result=await page.evaluate(async(lightCatalog)=>{
      const v=window.viewer,T=window.THREE,canvas=document.querySelector('#view canvas');
      const floor=new T.Mesh(new T.PlaneGeometry(12,12),new T.MeshStandardMaterial({color:0xf8f8f8,roughness:.9}));floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;v.scene.add(floor);
      v.setCamera({pos:[4,4,6],target:[0,.4,0]});
      const frame=()=>new Promise(requestAnimationFrame);
      const capture=()=>{const gl=canvas.getContext('webgl2')||canvas.getContext('webgl'),pixels=new Uint8Array(canvas.width*canvas.height*4);gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);return {pixels,png:canvas.toDataURL('image/png')};};
      for(let i=0;i<8;i++)await frame();const empty=capture();
      v.setPlacements([{placement_id:'shadow-caster',sku:'SHADOW_FIXTURE',center_xz:[0,0],size_m:[1.2,1.8,1.2],yaw_rad:Math.PI/2,verdict:'fit',hex:'#cccccc'}],null);
      for(let i=0;i<3;i++)await frame();const caster=capture();
      v.setLite(true);await frame();const before=v.renderInfo();v.setPlacements([],null);
      await frame();const immediate=capture(),after=v.renderInfo();
      v.setLite(false);await frame();const clean=capture();
      const diff=(a,b)=>{let pixels=0,max=0,sum=0;for(let i=0;i<a.length;i+=4){const delta=Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]));if(delta>4)pixels++;max=Math.max(max,delta);sum+=delta;}return {pixels,max,mean:sum/(a.length/4)};};
      const answer={width:canvas.width,height:canvas.height,occlusionBefore:before,occlusionAfter:after,immediateVsClean:diff(immediate.pixels,clean.pixels),casterVsEmpty:diff(caster.pixels,empty.pixels),beforePng:caster.png,afterPng:immediate.png,referencePng:clean.png,products:v.stats().products};
      await v.setCeilingLights([{light_id:'floor',model:'floor1',center_xz:[0,0],position_y_mm:0}],lightCatalog);await frame();
      v.setLite(true);await frame();await v.setCeilingLights([],lightCatalog);await frame();const lightRemoved=capture();v.setLite(false);await frame();const lightClean=capture();
      answer.lightDeletionVsClean=diff(lightRemoved.pixels,lightClean.pixels);
      const pendant=cord=>({light_id:'pendant',model:'dome1',center_xz:[0,0],row_rad:0,lamps:[{anchor_xz:[0,0],anchor_y_mm:2600,cord_mm:cord}]});
      await v.setCeilingLights([pendant(900)],lightCatalog);await frame();const lightBefore=v.renderInfo().occlusionFrames;
      await v.setCeilingLights([pendant(500)],lightCatalog);await frame();const lightChanged=v.renderInfo().occlusionFrames;
      await v.setCeilingLights([pendant(500)],lightCatalog);v.selectCeilingLight('pendant');await frame();answer.lightGeometryUpdates=lightChanged-lightBefore;answer.lightRepeatUpdates=v.renderInfo().occlusionFrames-lightChanged;
      await v.setCeilingLights([],lightCatalog);
      if(typeof v.setSceneVisibility==='function'){
        v.setObjects([{object_id:'scan',category:'table'}]);v.load('/fixture/room.glb');
        for(let i=0;i<120&&!v.scene.getObjectByName('scan');i++)await frame();
        const scan=v.scene.getObjectByName('scan');if(!scan)throw Error('scan fixture missing');
        v.setSceneVisibility({hidden_objects:['scan'],hidden_walls:['wall-delete']});await frame();
        if(scan.visible)throw Error('scan object stayed visible');
        await new Promise(resolve=>setTimeout(resolve,300));
        let hidden=true;v.scene.traverse(o=>{if(o.userData.objectId==='scan'&&o.visible)hidden=false;});
        if(!hidden)throw Error('late fitted furniture resurrected hidden object');answer.hiddenBeforeGlb=true;
        v.setSceneVisibility({});v.load('/fixture/old.glb');v.load('/fixture/new.glb');
        for(let i=0;i<120&&!v.scene.getObjectByName('newFixture');i++)await frame();
        await new Promise(resolve=>setTimeout(resolve,300));
        if(v.scene.getObjectByName('oldFixture'))throw Error('stale old scene resurrected furniture');answer.staleGlbIgnored=true;
      }
      v.load('/fixture/old.glb');v.dispose();await new Promise(resolve=>setTimeout(resolve,250));return answer;
    },lightCatalog);
    fs.mkdirSync(output,{recursive:true});
    for(const [key,file] of [['beforePng','before.png'],['afterPng','next-frame.png'],['referencePng','clean-reference.png']]){fs.writeFileSync(path.join(output,file),Buffer.from(result[key].split(',')[1],'base64'));delete result[key];}
    const coverage=await page.coverage.stopJSCoverage();fs.writeFileSync(path.join(output,'coverage.json'),JSON.stringify(coverage.filter(x=>x.url.includes('/js/viewer.js'))));
    fs.writeFileSync(path.join(output,'result.json'),JSON.stringify({baseline:!!alternate,errors,...result},null,2));console.log(JSON.stringify({baseline:!!alternate,errors,...result}));
    assert.equal(errors.length,0,'브라우저 예외');assert(result.casterVsEmpty.pixels>1000,'실제로 그린 가구/그림자가 있어야 함');
    assert.equal(result.products,0,'기하는 삭제되어야 함');assert(result.immediateVsClean.pixels<10,'삭제 다음 프레임에 그림자/GTAO 잔상이 남음');
    assert.equal(result.occlusionAfter.occlusionFrames,result.occlusionBefore.occlusionFrames+1,'기하 변경 다음 프레임에 한 번 갱신');
    assert(result.lightDeletionVsClean.pixels<10,'조명 삭제 뒤 그림자 잔상');assert.equal(result.lightGeometryUpdates,1,'조명 줄 길이 변경은 한 번 갱신');assert.equal(result.lightRepeatUpdates,0,'동일 조명과 선택 강조는 갱신하지 않음');
    console.log('PASS actual WebGL: removed geometry shadow matches a clean render on the next frame');
  }finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
})().catch(error=>{console.error(error);process.exitCode=1;});
