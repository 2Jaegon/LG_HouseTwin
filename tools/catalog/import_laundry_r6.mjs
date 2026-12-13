// 기존 import_laundry_handoff.mjs의 NodeIO·meshopt 이관을 R6 56개로 확장한다.
// node tools/catalog/import_laundry_r6.mjs <prepare의 source-dir> --deps <외부 node_modules의 부모>
// 제공된 스크립트는 실행하지 않으며, 닫힌 interactive의 크기/축/노드 변환을 보존한다.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
const args=process.argv.slice(2),source=args[0],deps=args[args.indexOf('--deps')+1];
if(!source||!args.includes('--deps')||!deps)throw Error('source-dir와 --deps가 필요해요');
const req=createRequire(path.join(path.resolve(deps),'package.json'));
const load=name=>import(pathToFileURL(req.resolve(name)).href);
const {NodeIO}=await load('@gltf-transform/core');
const {ALL_EXTENSIONS,EXTMeshoptCompression}=await load('@gltf-transform/extensions');
const {dedup,textureCompress,getBounds}=await load('@gltf-transform/functions');
const {MeshoptEncoder,MeshoptDecoder}=await load('meshoptimizer');
const sharp=(await load('sharp')).default;
await Promise.all([MeshoptEncoder.ready,MeshoptDecoder.ready]);
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const OUT=path.join(ROOT,'apps/web/models/products'),IMG=path.join(ROOT,'apps/web/img/products');
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
const save=(file,data)=>fs.writeFileSync(file,JSON.stringify(data,null,1)+'\n');
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const registry=read(path.join(ROOT,'data/catalog/laundry_r6.json'));
const index=read(path.join(OUT,'index.json')),handoff=read(path.join(OUT,'handoff.json'));
const lineup=read(path.join(ROOT,'data/catalog/lineup.json'));
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.encoder':MeshoptEncoder,'meshopt.decoder':MeshoptDecoder});
fs.mkdirSync(path.join(OUT,'rigs'),{recursive:true});fs.mkdirSync(IMG,{recursive:true});

// 실제 GLB 삼각형의 고정 3/4 직교 투영. 공식 사진이나 제조사 설치 도면으로 취급하지 않는다.
async function thumbnail(scene,file){
  const right=[.949,0,-.316],up=[-.06,.982,-.18],view=[.31,.19,.93],light=[-.4,.7,.6],triangles=[];
  const dot=(a,b)=>a.reduce((n,x,i)=>n+x*b[i],0);
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const sub=(a,b)=>a.map((x,i)=>x-b[i]);
  scene.traverse(node=>{
    const mesh=node.getMesh();if(!mesh)return;
    const matrix=node.getWorldMatrix();
    const world=p=>[matrix[0]*p[0]+matrix[4]*p[1]+matrix[8]*p[2]+matrix[12],matrix[1]*p[0]+matrix[5]*p[1]+matrix[9]*p[2]+matrix[13],matrix[2]*p[0]+matrix[6]*p[1]+matrix[10]*p[2]+matrix[14]];
    for(const primitive of mesh.listPrimitives()){
      if(primitive.getMode()!==4)continue;
      const pos=primitive.getAttribute('POSITION');if(!pos)continue;
      const ind=primitive.getIndices()?.getArray(),count=ind?.length||pos.getCount();
      const color=primitive.getMaterial()?.getBaseColorFactor()||[.7,.7,.7,1];
      for(let i=0;i+2<count;i+=3){
        const points=[0,1,2].map(n=>world(pos.getElement(ind?ind[i+n]:i+n,[])));
        const normal=cross(sub(points[1],points[0]),sub(points[2],points[0])),length=Math.hypot(...normal);
        if(length<1e-12||dot(normal,view)<0)continue;
        const shade=.58+.42*Math.max(0,dot(normal,light)/length);
        const fill=color.slice(0,3).map(c=>Math.round(255*Math.pow(Math.max(0,Math.min(1,c*shade)),1/2.2)));
        triangles.push({points:points.map(p=>[dot(p,right),-dot(p,up)]),depth:points.reduce((n,p)=>n+dot(p,view)/3,0),fill,opacity:Math.max(.25,color[3])});
      }
    }
  });
  if(!triangles.length)throw Error('썸네일을 만들 실제 삼각형이 없음');
  const extent=triangles.reduce((b,t)=>{for(const p of t.points){b[0]=Math.min(b[0],p[0]);b[1]=Math.max(b[1],p[0]);b[2]=Math.min(b[2],p[1]);b[3]=Math.max(b[3],p[1]);}return b;},[Infinity,-Infinity,Infinity,-Infinity]);
  const [minX,maxX,minY,maxY]=extent,scale=330/Math.max(maxX-minX,maxY-minY);
  const project=p=>[(180+(p[0]-(minX+maxX)/2)*scale).toFixed(2),(180+(p[1]-(minY+maxY)/2)*scale).toFixed(2)].join(',');
  const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="360" height="360"><rect width="360" height="360" fill="white"/>${triangles.sort((a,b)=>a.depth-b.depth).map(t=>`<polygon points="${t.points.map(project).join(' ')}" fill="rgb(${t.fill})" fill-opacity="${t.opacity}"/>`).join('')}</svg>`;
  await sharp(Buffer.from(svg)).webp({quality:86}).toFile(file);
}

let bytesBefore=0,bytesAfter=0,rendered=0;
for(const [sku,row] of Object.entries(registry.models)){
  if(!/^[A-Z0-9]+$/.test(sku)||row.interactive_glb!==`models/lg/laundry/${sku}/web/${sku}-interactive.glb`)throw Error('허용하지 않는 asset 경로');
  const raw=fs.readFileSync(path.join(source,row.interactive_glb));
  if(sha(raw)!==row.raw_sha256)throw Error(`${sku}: 원본 hash 불일치`);
  const doc=await io.readBinary(raw),scene=doc.getRoot().getDefaultScene();
  if(!scene)throw Error(`${sku}: scene 없음`);
  const original=getBounds(scene);
  const hinges={};
  const doors=row.category==='wash_tower'?row.motion.preview.doors:[{node:row.motion.door_node,angle_deg:row.motion.preview.angle_deg}];
  const nodes=new Set(doc.getRoot().listNodes().map(n=>n.getName()));
  for(const door of doors){
    if(!nodes.has(door.node)||!Number.isFinite(door.angle_deg))throw Error(`${sku}: 문 사양 불일치`);
    hinges[door.node]={min_deg:0,max_deg:door.angle_deg,official_max_deg:null};
  }
  const thumbnailFile=path.join(IMG,sku+'.webp'),preserved=fs.existsSync(thumbnailFile);
  if(!preserved){await thumbnail(scene,thumbnailFile);rendered++;}
  for(const animation of doc.getRoot().listAnimations())animation.dispose();
  for(const material of doc.getRoot().listMaterials())if(['glass','finish'].includes(material.getName()))material.setName('handoff_'+material.getName());
  await doc.transform(dedup({propertyTypes:['Accessor','Texture']}),textureCompress({encoder:sharp,targetFormat:'webp',resize:[1024,1024]}));
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({method:EXTMeshoptCompression.EncoderMethod.FILTER});
  const encoded=Buffer.from(await io.writeBinary(doc)),hash=sha(encoded),file=`${sku}-interactive-${hash.slice(0,6)}.glb`;
  const checked=await io.readBinary(encoded),bounds=getBounds(checked.getRoot().getDefaultScene());
  for(let i=0;i<3;i++)if(Math.abs(bounds.min[i]-original.min[i])>.0001||Math.abs(bounds.max[i]-original.max[i])>.0001)throw Error(`${sku}: 압축 후 외곽 변화`);
  fs.writeFileSync(path.join(OUT,file),encoded);
  const bbox=Object.fromEntries(['w','h','d'].map((axis,i)=>[axis,Math.round((bounds.max[i]-bounds.min[i])*1000)]));
  index.models[sku]={file,layout:'handoff',bbox_mm:bbox,rig:`rigs/${sku}.json`,asset_sha256:hash};
  save(path.join(OUT,'rigs',sku+'.json'),{sku:row.full_sales_code,package_id:registry.revision,geometry_group:row.geometry_group,hinges,axis:'-Y',direction:row.motion.direction,
    physical_collision_eligible:false,evidence:'해당 공식 사진에 맞춘 표시 추정이며 최대 문 각도·실제 스윕 검증이 아니다.'});
  const official=row.dimensions_mm,delta=Object.fromEntries([['w','width'],['h','height'],['d','depth']].map(([key,axis])=>[key,bbox[key]-official[axis]]));
  const info={package_id:registry.revision,family_id:row.geometry_group,handoff_sku:row.full_sales_code,color:row.finish?.name,
    datum:'floor_center',y0_mm:0,revision:registry.revision+' '+row.geometry_group,raw_sha256:row.raw_sha256,
    archive_sha256:row.archive_sha256,source_url:row.source.url,source_checked_at:row.source.checked_at,
    thumbnail_source:preserved?'preserved_existing':'interactive_glb_render'};
  if(Object.values(delta).some(value=>value>3))info.model_review={state:'check',code:'uploaded_model_envelope',label:'모델 표현 외형 검토 필요',
    official_dims_mm:{w:official.width,h:official.height,d:official.depth},model_bbox_mm:bbox,delta_mm:delta,source_url:row.source.url,raw_sha256:row.raw_sha256};
  handoff.models[sku]=info;
  if(row.purchase_eligible)lineup.models[sku]={...(lineup.models[sku]||{}),family_id:registry.revision+':'+row.geometry_group,handoff_sku:row.full_sales_code};
  else delete lineup.models[sku];
  bytesBefore+=raw.length;bytesAfter+=encoded.length;
  console.log(sku,Math.round(raw.length/1024)+'→'+Math.round(encoded.length/1024)+'KB',JSON.stringify(bbox),preserved?'기존 이미지':'model render');
}
save(path.join(OUT,'index.json'),index);save(path.join(OUT,'handoff.json'),handoff);save(path.join(ROOT,'data/catalog/lineup.json'),lineup);
const list=Object.keys(registry.models);
fs.writeFileSync(path.join(ROOT,'apps/web/js/rigs/laundry-r6-models.js'),'// R6의 실제56 SKU. 워시타워는 각각 하나의 제품이다.\nexport const LAUNDRY_R6_SKUS=Object.freeze('+JSON.stringify(list)+');\n');
console.log(JSON.stringify({models:list.length,decoded_checks:list.length,original_mb:bytesBefore/1e6,packed_mb:bytesAfter/1e6,rendered_thumbnails:rendered}));
