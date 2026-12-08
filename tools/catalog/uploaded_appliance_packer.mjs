// Trusted packing primitives. Uploaded scripts are never imported or executed.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';

export const sha256=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
export function glbJson(bytes){
  if(bytes.toString('ascii',0,4)!=='glTF'||bytes.readUInt32LE(4)!==2||bytes.readUInt32LE(8)!==bytes.length)throw Error('Invalid GLB');
  return JSON.parse(bytes.toString('utf8',20,20+bytes.readUInt32LE(12)));
}
export async function createTools(deps){
  const req=createRequire(path.join(path.resolve(deps),'package.json'));
  const load=name=>import(pathToFileURL(req.resolve(name)).href);
  const [{NodeIO},{ALL_EXTENSIONS,EXTMeshoptCompression},{getBounds},{MeshoptEncoder,MeshoptDecoder},{default:sharp}]=await Promise.all(
    ['@gltf-transform/core','@gltf-transform/extensions','@gltf-transform/functions','meshoptimizer','sharp'].map(load));
  await Promise.all([MeshoptEncoder.ready,MeshoptDecoder.ready]);
  return {io:new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.encoder':MeshoptEncoder,'meshopt.decoder':MeshoptDecoder}),
    EXTMeshoptCompression,getBounds,sharp,extensions:new Set(ALL_EXTENSIONS.map(c=>c.EXTENSION_NAME))};
}
function semantics(doc){
  const root=doc.getRoot(),nodes=root.listNodes();
  return {nodes:nodes.map(n=>({name:n.getName(),t:n.getTranslation(),r:n.getRotation(),s:n.getScale(),
    children:n.listChildren().map(c=>nodes.indexOf(c)),extras:n.getExtras()})),
    primitives:root.listMeshes().map(m=>m.listPrimitives().map(p=>({mode:p.getMode(),material:p.getMaterial()?.getName(),
      variants:p.getExtension('KHR_materials_variants')?.listMappings().map(v=>({material:v.getMaterial()?.getName(),variants:v.listVariants().map(v=>v.getName())}))}))),
    animations:root.listAnimations().map(a=>({name:a.getName(),channels:a.listChannels().map(c=>({node:nodes.indexOf(c.getTargetNode()),path:c.getTargetPath(),interpolation:c.getSampler().getInterpolation()}))})),
    materials:root.listMaterials().map(m=>({name:m.getName(),color:m.getBaseColorFactor(),metal:m.getMetallicFactor(),rough:m.getRoughnessFactor()}))};
}
export async function packGlb(raw,tools){
  const json=glbJson(raw);
  if([...(json.buffers||[]),...(json.images||[])].some(x=>x.uri&&!x.uri.startsWith('data:')))throw Error('External resource rejected');
  for(const ext of json.extensionsUsed||[])if(!tools.extensions.has(ext))throw Error(`Unsupported extension: ${ext}`);
  const doc=await tools.io.readBinary(new Uint8Array(raw));
  for(const m of doc.getRoot().listMaterials())if(['glass','finish'].includes(m.getName()))m.setName(`handoff_${m.getName()}`);
  const before=semantics(doc),scene=doc.getRoot().listScenes()[0],bounds=tools.getBounds(scene);
  doc.createExtension(tools.EXTMeshoptCompression).setRequired(true).setEncoderOptions({method:tools.EXTMeshoptCompression.EncoderMethod.FILTER});
  const bytes=Buffer.from(await tools.io.writeBinary(doc)),after=await tools.io.readBinary(new Uint8Array(bytes));
  if(JSON.stringify(before)!==JSON.stringify(semantics(after)))throw Error('Packing changed node/material/variant/animation semantics');
  const actual=tools.getBounds(after.getRoot().listScenes()[0]);
  for(const k of ['min','max'])for(let i=0;i<3;i++)if(Math.abs(bounds[k][i]-actual[k][i])>1e-6)throw Error('Packing changed product bounds');
  const outJson=glbJson(bytes),variants=j=>(j.extensions?.KHR_materials_variants?.variants||[]).map(v=>v.name);
  if(JSON.stringify(variants(json))!==JSON.stringify(variants(outJson)))throw Error('Packing changed variants');
  for(const ext of json.extensionsUsed||[])if(!outJson.extensionsUsed.includes(ext))throw Error(`Packing lost extension: ${ext}`);
  return {bytes,raw_sha256:sha256(raw),output_sha256:sha256(bytes),bbox_mm:{w:(actual.max[0]-actual.min[0])*1000,
    h:(actual.max[1]-actual.min[1])*1000,d:(actual.max[2]-actual.min[2])*1000,y0:actual.min[1]*1000,
    cx:(actual.min[0]+actual.max[0])*500,cz:(actual.min[2]+actual.max[2])*500}};
}
export function safeJoin(root,relative){
  if(path.isAbsolute(relative)||relative.split(/[\\/]/).includes('..'))throw Error('Path must stay relative inside root');
  const base=fs.realpathSync(root),target=path.resolve(base,relative);
  let existing=target;while(!fs.existsSync(existing))existing=path.dirname(existing);
  const real=fs.realpathSync(existing);
  if(real!==base&&!real.startsWith(base+path.sep))throw Error('Path outside root');
  return target;
}
export function writeHashedModel(dir,stem,bytes){
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]*$/.test(stem))throw Error('Unsafe model stem');
  const name=`${stem}-${sha256(bytes).slice(0,6)}.glb`,target=safeJoin(dir,name);
  if(fs.existsSync(target)){if(!fs.readFileSync(target).equals(bytes))throw Error(`Hash filename collision: ${name}`);}
  else fs.writeFileSync(target,bytes,{flag:'wx'});
  return name;
}
export function chooseThumbnail(model){
  const images=(model.images||[]).filter(f=>!/(?:compare|logo|dimension|score|sheet)/i.test(f)&&/\.(?:png|jpe?g|webp)$/i.test(f));
  const prefixes=[model.incoming_sku,model.metadata?.output,model.metadata?.family_id].filter(Boolean).map(s=>s.toLowerCase());
  for(const prefix of prefixes){
    const matching=images.filter(f=>path.posix.basename(f).toLowerCase().startsWith(prefix+'-'));
    for(const view of [/oblique|threequarter|three-quarter|3quarter/i,/front/i]){const match=matching.filter(f=>view.test(f)).sort()[0];if(match)return match;}
  }
  return null;
}
export async function thumbnailBytes(image,tools){
  return tools.sharp(image,{limitInputPixels:100_000_000}).trim().resize(360,360,{fit:'contain',background:'#ffffff'}).flatten({background:'#ffffff'}).webp({quality:82}).toBuffer();
}
export function archiveUnusedModels(root,modelsRelative,archiveRelative,used){
  const models=safeJoin(root,modelsRelative),archive=safeJoin(root,archiveRelative);
  for(const f of used)if(path.basename(f)!==f||!fs.existsSync(safeJoin(models,f)))throw Error(`Missing used model: ${f}`);
  const pending=fs.readdirSync(models).filter(f=>f.endsWith('.glb')&&!used.has(f)).sort().map(file=>{
    const source=safeJoin(models,file),sha=sha256(fs.readFileSync(source)),dest=fs.existsSync(archive)?safeJoin(archive,file):path.join(archive,file);
    if(fs.existsSync(dest)&&sha256(fs.readFileSync(dest))!==sha)throw Error(`Archive collision: ${file}`);
    return {source,dest,file,sha};
  });
  fs.mkdirSync(archive,{recursive:true});
  for(const x of pending){if(!fs.existsSync(x.dest))fs.copyFileSync(x.source,x.dest,fs.constants.COPYFILE_EXCL);fs.unlinkSync(x.source);}
  return pending.map(x=>({file:x.file,sha256:x.sha,archive_file:path.posix.join(archiveRelative.replaceAll('\\','/'),x.file)}));
}
