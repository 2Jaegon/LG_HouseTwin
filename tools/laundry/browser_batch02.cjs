/* Each exact SKU gets a durable editor receipt. Resume only when tool, inputs and binaries match. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),cp=require('node:child_process'),assert=require('node:assert/strict');
const R=path.resolve(__dirname,'../..'),Q=path.join(R,'docs/laundry/expansion-60/batch-02/editor');
const SKUS=['RD25VSR','RD25ESER','RD25TSR','RD20WNR','RD21GSGR','RD25GSGR','RD20GNGR','RD20KNR','RD25ASR','RD25ISR','RD25IS'];
const hash=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const inputNames=['browser_expansion_r6.cjs','laundry-controls.js','laundry-field-survey.js','laundry_service.py','field_installation.py'];
const toolHashes=Object.fromEntries(inputNames.map(n=>[n,hash(path.join(__dirname,n))]));
const rows=[];fs.mkdirSync(Q,{recursive:true});
for(const sku of SKUS){
 const out=path.join(Q,sku),file=path.join(out,'results.json'),keyfile=path.join(out,'verified-inputs.json');
 const key={toolHashes,contract:hash(path.join(R,'models/lg/laundry',sku,'metadata/contract.json')),assets:Object.fromEntries(['interactive','closed','open'].map(k=>[k,hash(path.join(R,'models/lg/laundry',sku,'web',sku+'-'+k+'.glb'))]))};
 let valid=false;
 if(fs.existsSync(keyfile)&&fs.existsSync(file))valid=JSON.stringify(JSON.parse(fs.readFileSync(keyfile,'utf8')))===JSON.stringify(key)&&JSON.parse(fs.readFileSync(file,'utf8')).passed;
 if(!valid){
  const env={...process.env,LAUNDRY_QA_SKUS:JSON.stringify([sku]),LAUNDRY_QA_OUTPUT:path.relative(R,out)};
  const result=cp.spawnSync(process.execPath,[path.join(__dirname,'browser_expansion_r6.cjs')],{cwd:R,env,encoding:'utf8',timeout:240000});
  fs.mkdirSync(out,{recursive:true});fs.writeFileSync(path.join(out,'run.log'),(result.stdout||'')+(result.stderr||''));
  assert.equal(result.status,0,sku+' editor failed: '+result.stderr);fs.writeFileSync(keyfile,JSON.stringify(key,null,2)+'\n');
 }
 const result=JSON.parse(fs.readFileSync(file,'utf8'));assert.equal(result.rows.length,1);assert.deepEqual(result.rows[0].asset_sha256,key.assets);rows.push({...result.rows[0],receipt:path.relative(R,file)});
 fs.writeFileSync(path.join(Q,'working-results.json'),JSON.stringify({passed:rows.length===SKUS.length,receipt_checkpoint:true,release_approval:false,completed:rows.length,total:SKUS.length,rows},null,2)+'\n');console.log('BATCH02_EDITOR_RECEIPT',sku,valid?'reused matching inputs':'fresh');
}
fs.writeFileSync(path.join(Q,'results.json'),JSON.stringify({passed:true,actual_development_editor:true,isolated_copy:true,synthetic_projects:true,rows,errors:[],appearance_scoring_is_separate:true,field_installation_approval:false},null,2)+'\n');
