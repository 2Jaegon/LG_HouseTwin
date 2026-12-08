// Host derivative only. Canonical Fusion/Blender/GLB files are never written.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
const args=process.argv.slice(2),value=key=>args[args.indexOf(key)+1];
if(!args.includes('--source')||!args.includes('--deps'))throw Error('--source and --deps are required');
const source=path.resolve(value('--source')),deps=path.resolve(value('--deps'));
const HERE=path.dirname(fileURLToPath(import.meta.url)),P=path.join(HERE,'payload');
const req=createRequire(path.join(deps,'package.json'));
const load=name=>import(pathToFileURL(req.resolve(name)).href);
const {NodeIO}=await load('@gltf-transform/core');
const {ALL_EXTENSIONS,EXTMeshoptCompression}=await load('@gltf-transform/extensions');
const {getBounds}=await load('@gltf-transform/functions');
const {MeshoptEncoder,MeshoptDecoder}=await load('meshoptimizer');
await Promise.all([MeshoptEncoder.ready,MeshoptDecoder.ready]);
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.encoder':MeshoptEncoder,'meshopt.decoder':MeshoptDecoder});
const sha=raw=>crypto.createHash('sha256').update(raw).digest('hex');
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const json=p=>read(path.join(P,p));
const manifest=read(path.join(HERE,'manifest.json')),registry=json('data/catalog/laundry_r6.json');
const index=json('apps/web/models/products/index.json'),handoff=json('apps/web/models/products/handoff.json');
const toPack=manifest.asset_model_skus||manifest.source_model_skus;
const previous=Object.fromEntries(toPack.map(sku=>[sku,'apps/web/models/products/'+index.models[sku].file]));
const output=[];
const imageHashes=doc=>doc.getRoot().listTextures().map(t=>({name:t.getName(),mime:t.getMimeType(),sha256:sha(t.getImage())}));
const matrixSnapshot=doc=>doc.getRoot().listNodes().map(n=>({name:n.getName(),matrix:Array.from(n.getMatrix())}));
const positions=doc=>doc.getRoot().listMeshes().flatMap(m=>m.listPrimitives().map(p=>Array.from(p.getAttribute('POSITION')?.getArray()||[])));
const materialSnapshot=doc=>doc.getRoot().listMaterials().map(m=>({name:m.getName(),base:m.getBaseColorFactor(),roughness:m.getRoughnessFactor(),metallic:m.getMetallicFactor(),alpha:m.getAlpha(),alphaMode:m.getAlphaMode(),doubleSided:m.getDoubleSided(),emissive:m.getEmissiveFactor()}));
function register(name,bytes,before=null){
 const dest=path.join(P,name);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest,bytes);
 const prior=manifest.files[name];manifest.files[name]={before_sha256:prior?.before_sha256??before,after_sha256:sha(bytes),bytes:bytes.length};
}
async function packOne(sku){
 const canonical=path.join(source,'models/lg/laundry',sku,'web',sku+'-interactive.glb');
 const contractPath=path.join(source,'models/lg/laundry',sku,'metadata/contract.json');
 const raw=fs.readFileSync(canonical),contract=read(contractPath);assert.equal(contract.sku,sku);assert.equal(raw.subarray(0,4).toString(),'glTF');
 const doc=await io.readBinary(raw),beforeImages=imageHashes(doc),beforeNodes=matrixSnapshot(doc),beforePositions=positions(doc),beforeBounds=getBounds(doc.getRoot().getDefaultScene());
 for(const a of doc.getRoot().listAnimations())a.dispose(); // the existing host drives explicit door nodes
 for(const m of doc.getRoot().listMaterials())if(['finish','glass'].includes(m.getName()))m.setName('laundry_r7_'+m.getName());
 const beforeMaterials=materialSnapshot(doc);
 doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({method:EXTMeshoptCompression.EncoderMethod.FILTER});
 const encoded=Buffer.from(await io.writeBinary(doc)),decoded=await io.readBinary(encoded);
 assert.deepEqual(imageHashes(decoded),beforeImages,sku+': embedded control-photo bytes changed');
 assert.deepEqual(matrixSnapshot(decoded),beforeNodes,sku+': node names/local transforms changed');
 assert.deepEqual(materialSnapshot(decoded),beforeMaterials,sku+': material parameters changed');
 const afterPositions=positions(decoded);assert.equal(afterPositions.length,beforePositions.length);
 let maximumPositionDelta=0;
 for(let j=0;j<beforePositions.length;j++){
  assert.equal(afterPositions[j].length,beforePositions[j].length);
  for(let k=0;k<beforePositions[j].length;k++)maximumPositionDelta=Math.max(maximumPositionDelta,Math.abs(beforePositions[j][k]-afterPositions[j][k]));
 }
 assert(maximumPositionDelta<.0001,sku+': decoded geometry changed beyond internal0.1mm criterion');
 const afterBounds=getBounds(decoded.getRoot().getDefaultScene());
 for(let axis=0;axis<3;axis++)assert(Math.abs(beforeBounds.min[axis]-afterBounds.min[axis])<.0001&&Math.abs(beforeBounds.max[axis]-afterBounds.max[axis])<.0001);
 const digest=sha(encoded),filename=sku+'-interactive-'+digest.slice(0,6)+'.glb',name='apps/web/models/products/'+filename;
 register(name,encoded);
 const bbox=Object.fromEntries(['w','h','d'].map((key,i)=>[key,Math.round((afterBounds.max[i]-afterBounds.min[i])*1000)]));
 index.models[sku]={...index.models[sku],file:filename,bbox_mm:bbox,asset_sha256:digest};
 handoff.models[sku]={...handoff.models[sku],revision:'LG-Laundry-R7 rear evidence correction',raw_sha256:sha(raw),raw_asset_origin:'models/lg/laundry/'+sku+'/web/'+sku+'-interactive.glb',r7_contract_sha256:sha(fs.readFileSync(contractPath))};
 registry.models[sku]={...registry.models[sku],raw_sha256:sha(raw),web_sha256:digest,raw_bytes:raw.length,web_bytes:encoded.length,asset_revision:'R7',rear_appearance:contract.rear_appearance||null};
 return {sku,canonical_sha256:sha(raw),host_sha256:digest,canonical_bytes:raw.length,host_bytes:encoded.length,all_embedded_images_byte_identical:true,node_names_and_local_transforms_identical:true,material_parameters_preserved:true,maximum_decoded_position_delta_mm:maximumPositionDelta*1000,canonical_animations_untouched:true,host_animations_removed_for_manual_rig:true,rear_appearance:contract.rear_appearance||null};
}
for(const sku of toPack){output.push(await packOne(sku));process.stdout.write('PACKED '+sku+'\n');}
for(const sku of toPack){
 const old=previous[sku],current='apps/web/models/products/'+index.models[sku].file;
 if(old!==current){delete manifest.files[old];const oldPath=path.resolve(P,old);assert(oldPath.startsWith(path.resolve(P)+path.sep));if(fs.existsSync(oldPath))fs.unlinkSync(oldPath);}
}
for(const [name,value] of [['data/catalog/laundry_r6.json',registry],['apps/web/models/products/index.json',index],['apps/web/models/products/handoff.json',handoff]])register(name,Buffer.from(JSON.stringify(value,null,1)+'\n'));
manifest.asset_encoding={method:'meshopt FILTER; no texture recompression',canonical_source_untouched:true,models:toPack.length,preserved_one_body_models:manifest.preserved_one_body_models||0,internal_export_criterion_mm:.1,manufacturer_tolerance:false};
fs.writeFileSync(path.join(HERE,'manifest.json'),JSON.stringify(manifest,null,2)+'\n');
fs.writeFileSync(path.join(HERE,'asset-conversion.json'),JSON.stringify({passed:true,all_requested_models:true,host_derivative_models:toPack.length,preserved_one_body_models:manifest.preserved_one_body_models||0,no_texture_recompression:true,canonical_files_written:0,records:output},null,2)+'\n');
process.stdout.write('ALL_REQUESTED_HOST_DERIVATIVES_VERIFIED_WITH_ORIGINAL_TEXTURE_BYTES\n');
