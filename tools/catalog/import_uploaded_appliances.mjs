// Run only this repository's trusted pipeline, never code from the handoff ZIPs.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createTools,packGlb,chooseThumbnail,thumbnailBytes,writeHashedModel,archiveUnusedModels,sha256,safeJoin} from './uploaded_appliance_packer.mjs';

const relative=s=>typeof s==='string'&&!path.isAbsolute(s)&&!s.includes(':')&&!s.split(/[\\/]/).includes('..');
export function validatePlan(plan){
  const seen=new Set(),used=new Set(),archives=new Set(plan.archives.map(a=>a.name));
  for(const model of plan.models){
    if(!/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(model.sku))throw Error('Unsafe canonical SKU');
    if(seen.has(model.sku))throw Error(`Duplicate canonical SKU: ${model.sku}`);seen.add(model.sku);
    for(const [key,entry] of [[model.source_key,model.index],[model.companion_source_key,model.companion]])if(key){
      const source=plan.glbs[key];if(!source)throw Error(`Unknown source: ${key}`);used.add(key);
      if(!entry||entry.variant&&!(source.variants||[]).includes(entry.variant))throw Error(`Unverified variant: ${model.sku}`);
      if(source.archive!==model.archive||source.pack!==model.pack)throw Error('Source pack mismatch');
    }
  }
  for(const [key,source] of Object.entries(plan.glbs)){
    if(!used.has(key))throw Error(`Unused source: ${key}`);
    if(!/^[a-f0-9]{64}$/.test(source.source_sha256))throw Error('Invalid source hash');
    if(!archives.has(source.archive)||![source.archive,source.pack,source.file].every(relative)||!source.file.endsWith('.glb'))throw Error('Unsafe source path');
  }
  return plan;
}
const readJson=file=>JSON.parse(fs.readFileSync(file,'utf8'));
const saveJson=(file,data)=>{fs.mkdirSync(path.dirname(file),{recursive:true});fs.writeFileSync(file,JSON.stringify(data,null,1)+'\n');};
const CATTOWER_AXIS_BASIS={state:'check',code:'axis_basis_review_required',front_axis:'+Z',
  front_evidence:'LG logo, dome status indicators and stool face +Z; source WEB-DEVELOPER-KO.md section 2 and official gallery agree',
  source_documents:['metadata/family.json','integration/WEB-DEVELOPER-KO.md'],
  source_centroids_mm:{Body_z:-152,Logo_z:-46.4636,Icons_z:28.5356,StoolTop_z:217.2},
  official_url:'https://www.lge.co.kr/product/air-purifier/as065cwha',
  official_photos:['https://www.lge.co.kr/kr/images/air-purifier/md10570830/gallery/large-m01.jpg','https://www.lge.co.kr/kr/images/air-purifier/md10570830/gallery/large-m04.jpg'],
  decision:'Preserve raw +Z working front and raw bbox. Official nominal W/D use a different measurement-axis basis. No rotation or scale correction.',checked_at:'2026-12-07'};
function officialDims(model,catalog){
  const meta=model.metadata||{},direct=meta.official_spec?.body_mm||meta.product_dims_mm;
  if(direct&&['w','h','d'].every(k=>Number.isFinite(direct[k])))return direct;
  const tv=meta.product_dims_mm?.[(meta.install_type||'').includes('스탠드')?'with_stand':'without_stand'];
  return tv&&['w','h','d'].every(k=>Number.isFinite(tv[k]))?tv:catalog[model.sku]?.product_dims_mm;
}
export async function importPlan({plan,inputsDir,repo,deps,stage,apply=false}){
  validatePlan(plan);repo=fs.realpathSync(repo);fs.mkdirSync(stage,{recursive:true});
  const modelRel='apps/web/models/products',imgRel='apps/web/img/products',modelDir=safeJoin(repo,modelRel);
  const previousActiveBytes=fs.readdirSync(modelDir).filter(f=>f.endsWith('.glb')).reduce((n,f)=>n+fs.statSync(safeJoin(modelDir,f)).size,0);
  const index=readJson(path.join(modelDir,'index.json')),handoff=readJson(path.join(modelDir,'handoff.json')),companions=readJson(path.join(modelDir,'companions.json'));
  const catalogData=readJson(path.join(repo,'data/catalog/products.json'));
  const catalog=Object.fromEntries((Array.isArray(catalogData)?catalogData:catalogData.products).map(p=>[p.sku,p]));
  // Baseline prevents applying a plan to a different checkout or changed shared binary.
  for(const [file,hash] of Object.entries(plan.baseline?.old_models||{})){
    if(sha256(fs.readFileSync(safeJoin(modelDir,file)))!==hash)throw Error(`Baseline model changed: ${file}`);
  }
  const tools=await createTools(deps),inputs=readJson(path.join(inputsDir,'inputs.json')),packed=new Map(),files=[];
  for(const [key,source] of Object.entries(plan.glbs)){
    const raw=fs.readFileSync(safeJoin(inputsDir,inputs.glbs[key]));
    if(sha256(raw)!==source.source_sha256)throw Error(`Raw source hash changed: ${key}`);
    const result=await packGlb(raw,tools);
    for(const axis of ['w','h','d','y0','cx','cz'])if(Math.abs(result.bbox_mm[axis]-source.bbox_mm[axis])>.15)throw Error(`Source bbox changed: ${key} ${axis}`);
    const name=writeHashedModel(stage,path.posix.basename(source.file,'.glb'),result.bytes);
    packed.set(key,{...result,name});files.push({source_key:key,archive:source.archive,pack:source.pack,raw_sha256:result.raw_sha256,output_file:name,output_sha256:result.output_sha256});
    console.log('packed',name,raw.length,'->',result.bytes.length);
  }
  const records=[],notes=[];
  for(const model of plan.models){
    const data=packed.get(model.source_key),meta=model.metadata||{},old=handoff.models[model.sku]||{};
    index.models[model.sku]={...model.index,file:data.name};
    const info={package_id:old.package_id||(model.category==='cooktop'?'HouseTwin-LG-Induction-v01':path.posix.basename(model.pack,'.zip')),
      family_id:meta.family_id||old.family_id||model.incoming_sku,handoff_sku:model.index.variant||meta.full_code||model.incoming_sku,
      color:meta.color||meta.color_label||old.color||null,datum:model.category==='cooktop'?'countertop_contact_plane_center':'floor_center',
      y0_mm:Math.round(data.bbox_mm.y0*1000)/1000,revision:`uploaded-appliances-2026-12-07 ${path.posix.basename(model.pack)}`};
    const official=officialDims(model,catalog);
    if(official&&['w','h','d'].every(k=>Number.isFinite(official[k]))){
      const delta=Object.fromEntries(['w','h','d'].map(k=>[k,Math.round((data.bbox_mm[k]-official[k])*100)/100]));
      if(Object.values(delta).some(n=>Math.abs(n)>10)){
        info.size_comparison={official_body_mm:{w:official.w,h:official.h,d:official.d},model_bbox_mm:Object.fromEntries(['w','h','d'].map(k=>[k,Math.round(data.bbox_mm[k]*100)/100])),
          delta_mm:delta,source_url:meta.official_url||catalog[model.sku]?.source_url,source_checked_at:meta.checked_at,raw_sha256:data.raw_sha256,
          review_status:model.sku==='AS065CWHA'?'axis_basis_review_required':'model_envelope_difference',model_notes:meta.notes||[]};
        info.size_note=`전달 GLB 축 기준 외형과 공식 본체 치수 차이(mm): W ${delta.w}, H ${delta.h}, D ${delta.d}. ${model.sku==='AS065CWHA'?'공식 W/D 측정축과 앱의 로고·스툴 정면(+Z) 축이 달라 현장 규격·배치 방향 확인 필요. ':''}모델 축소·회전 없이 전달 외형 보존. ${info.size_comparison.source_url}`;
        info.model_review={state:'check',code:'uploaded_model_envelope',label:'첨부 3D 외형과 공식 제품 치수의 기준 차이를 확인해 주세요',
          official_dims_mm:info.size_comparison.official_body_mm,model_bbox_mm:info.size_comparison.model_bbox_mm,delta_mm:delta,
          source_url:info.size_comparison.source_url,raw_sha256:data.raw_sha256};
        if(model.sku==='AS065CWHA')Object.assign(info.model_review,{axis_basis_review_required:true,axis_basis:CATTOWER_AXIS_BASIS});
        notes.push({sku:model.sku,...info.size_comparison});
      }
    }
    handoff.models[model.sku]=info;
    if(model.companion_source_key)companions.models[model.sku]={...model.companion,file:packed.get(model.companion_source_key).name};
    const image=chooseThumbnail(model),thumbRel=`${imgRel}/${model.sku}.webp`;
    if(!image)throw Error(`No matching uploaded thumbnail: ${model.sku}`);
    const imageKey=[model.archive,model.pack,image].join('::');
    const thumb=await thumbnailBytes(fs.readFileSync(safeJoin(inputsDir,inputs.images[imageKey])),tools);
    fs.writeFileSync(path.join(stage,`${model.sku}.webp`),thumb);
    records.push({app_sku:model.sku,incoming_sku:model.incoming_sku,archive:model.archive,pack:model.pack,source_key:model.source_key,
      raw_sha256:data.raw_sha256,output_file:data.name,output_sha256:data.output_sha256,variant:model.index.variant||null,
      thumbnail_file:thumbRel,thumbnail_sha256:sha256(thumb),thumbnail_source:image,
      ...(model.sku==='AS065CWHA'?{axis_basis:CATTOWER_AXIS_BASIS}:{})});
  }
  const manifest={schema_version:1,batch_date:'2026-12-07',archives:plan.archives,pipeline:{method:'FILTER',preserved:'source TRS/hierarchy/geometry/animations/variants',
    material_rename:{glass:'handoff_glass',finish:'handoff_finish'},dependencies:readJson(new URL('./model-import-deps/package.json',import.meta.url)).dependencies},models:records,files,archived_models:[]};
  saveJson(path.join(stage,'index.json'),index);saveJson(path.join(stage,'handoff.json'),handoff);saveJson(path.join(stage,'companions.json'),companions);
  saveJson(path.join(stage,'size-comparisons.json'),notes);
  if(apply){
    for(const data of packed.values())writeHashedModel(modelDir,path.basename(data.name).replace(/-[a-f0-9]{6}\.glb$/,''),data.bytes);
    for(const model of plan.models)fs.copyFileSync(path.join(stage,`${model.sku}.webp`),safeJoin(repo,`${imgRel}/${model.sku}.webp`));
    const used=new Set([...Object.values(index.models),...Object.values(companions.models)].map(e=>e.file));
    manifest.archived_models=archiveUnusedModels(repo,modelRel,'archive/superseded-models-2026-12-07',used);
    const activeBytes=[...used].reduce((n,f)=>n+fs.statSync(safeJoin(modelDir,f)).size,0),newBytes=[...packed.values()].reduce((n,d)=>n+d.bytes.length,0);
    manifest.budget={previous_active_bytes:previousActiveBytes,new_files_bytes:newBytes,
      archived_bytes:manifest.archived_models.reduce((n,x)=>n+fs.statSync(safeJoin(repo,x.archive_file)).size,0),
      retained_bytes:activeBytes-newBytes,active_bytes:activeBytes};
    for(const [file,data] of [['index.json',index],['handoff.json',handoff],['companions.json',companions]])saveJson(path.join(modelDir,file),data);
    saveJson(safeJoin(repo,'data/models/uploaded-appliances-2026-12-07.json'),manifest);
  }
  saveJson(path.join(stage,'manifest.json'),manifest);return manifest;
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const args=process.argv.slice(2),arg=k=>{const i=args.indexOf(k);if(i<0||!args[i+1])throw Error(`Required ${k}`);return path.resolve(args[i+1]);};
  const result=await importPlan({plan:readJson(arg('--plan')),inputsDir:arg('--inputs'),repo:arg('--repo'),deps:arg('--deps'),stage:arg('--stage'),apply:args.includes('--apply')});
  console.log(JSON.stringify({models:result.models.length,files:result.files.length,archived:result.archived_models.length,applied:args.includes('--apply')}));
}
