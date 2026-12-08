// 조명 원본은 그대로 두고 줄/LED 프로파일 노드만 조절한다. 빛은 화면 연출이며 전기 검증이 아니다.
import * as THREE from '../vendor/three/three.module.min.js';

export function applyLightPose(root, model, light) {
  if(model.place==='pendant'){
    const row=light.row_rad || 0,c=Math.cos(row),s=Math.sin(row);
    for(const [i,names] of model.lamp_nodes.entries()){
      const lamp=names.lamp?root.getObjectByName(names.lamp):root,lp=light.lamps?.[i];
      if(!lamp)throw Error(`${model.key}: 등 묶음 노드가 없어요`);
      lamp.visible=!!lp && lp.anchor_y_mm!=null && lp.cord_mm!=null;
      if(!lamp.visible)continue;
      const cord=root.getObjectByName(names.cord),assembly=root.getObjectByName(names.shade_assembly);
      if(!cord||!assembly)throw Error(`${model.key}: 줄 또는 갓 노드가 없어요`);
      const dx=lp.anchor_xz[0]-light.center_xz[0],dz=lp.anchor_xz[1]-light.center_xz[1];
      lamp.position.set(dx*c+dz*s,lp.anchor_y_mm/1000,-dx*s+dz*c);
      cord.scale.set(1,lp.cord_mm/model.cord.ref_mm,1);
      assembly.position.y=-(model.above_cord_mm+lp.cord_mm)/1000;
    }
  }else{
    root.position.y=(light.position_y_mm || 0)/1000;
    if(model.place==='under_cabinet'){
      const length=light.length_mm || model.stretch.length_ref_mm,cap=model.stretch.cap_t_mm;
      for(const name of ['Profile','Emitter']){const part=root.getObjectByName(name);if(part)part.scale.x=(length-2*cap)/(model.stretch.length_ref_mm-2*cap);}
      for(const [i,name] of ['EndCap_1','EndCap_2'].entries()){const part=root.getObjectByName(name);if(part)part.position.x=(i?1:-1)*(length-cap)/2000;}
    }
  }
}

export function createLightLayer(scene,{loadModel,wake=()=>{},onError=()=>{}}={}){
  const group=new THREE.Group();group.name='ceiling-lights';scene.add(group);
  const items=new Map(),cache=new Map();let generation=0,selected=null,disposed=false,highlight=null;
  const clearHighlight=()=>{if(highlight){group.remove(highlight);highlight.geometry.dispose();highlight.material.dispose();highlight=null;}};
  const remove=id=>{const item=items.get(id);if(!item)return;group.remove(item.wrap);item.materials.forEach(m=>m.dispose());items.delete(id);};
  const mark=()=>{clearHighlight();const item=items.get(selected);if(item){highlight=new THREE.BoxHelper(item.wrap,0x7357aa);highlight.userData.lightId=selected;group.add(highlight);}};
  const load=url=>{if(!cache.has(url))cache.set(url,Promise.resolve().then(()=>loadModel(url)).catch(error=>{cache.delete(url);throw error;}));return cache.get(url);};
  const build=(asset,model,id)=>{
    const root=asset.scene.clone(true),wrap=new THREE.Group(),materials=[];
    wrap.name='light:'+id;wrap.userData.lightId=id;wrap.add(root);
    root.traverse(node=>{node.userData={...node.userData,lightId:id};if(node.isMesh){
      const clone=material=>{const m=material.clone();m.userData={...m.userData,originalEmission:m.emissiveIntensity};materials.push(m);return m;};
      node.material=Array.isArray(node.material)?node.material.map(clone):clone(node.material);
      node.castShadow=true;node.receiveShadow=true;
    }});
    return {root,wrap,materials,model};
  };
  return {
    group,
    async set(lights,modelCatalog){
      if(disposed)return;const mine=++generation,models=new Map((Array.isArray(modelCatalog)?modelCatalog:modelCatalog?.models || []).map(m=>[m.key,m]));
      const wanted=new Map((lights || []).map(l=>[l.light_id,l]));
      clearHighlight();for(const [id,item] of items)if(!wanted.has(id)||item.model.key!==wanted.get(id).model)remove(id);
      for(const light of lights || []){
        const model=models.get(light.model);if(!model)continue;
        let item=items.get(light.light_id);
        if(!item){try{const asset=await load(model.glb);if(disposed||mine!==generation)return;if(!asset?.scene)continue;item=build(asset,model,light.light_id);items.set(light.light_id,item);group.add(item.wrap);}catch(error){if(mine===generation)onError(error);continue;}}
        item.wrap.position.set(light.center_xz[0],0,light.center_xz[1]);item.wrap.rotation.y=-(light.row_rad || 0);
        item.wrap.visible=model.place==='pendant'?!!light.lamps?.length:light.position_y_mm!=null;
        applyLightPose(item.root,model,light);
        for(const material of item.materials)if(material.emissive)material.emissiveIntensity=light.on===false?0:material.userData.originalEmission;
      }
      if(mine===generation){mark();wake();}
    },
    select(id){selected=id;mark();wake();},
    pick(raycaster){for(const hit of raycaster.intersectObject(group,true)){let visible=true;for(let p=hit.object;p;p=p.parent)if(!p.visible){visible=false;break;}if(!visible)continue;let node=hit.object;while(node&&!node.userData?.lightId)node=node.parent;if(node?.userData?.lightId)return node.userData.lightId;}return null;},
    info(id){
      group.updateMatrixWorld(true);
      const one=key=>{const item=items.get(key);if(!item)return null;const bounds=new THREE.Box3().setFromObject(item.root);
        return {light_id:key,visible:item.wrap.visible,bounds_m:{min:bounds.min.toArray(),max:bounds.max.toArray()},lamps:(item.model.lamp_nodes || []).map(names=>{
          const cord=item.root.getObjectByName(names.cord),bottom=item.root.getObjectByName(names.bottom),box=new THREE.Box3().setFromObject(cord);
          return {cord_mm:(box.max.y-box.min.y)*1000,shade_bottom_mm:bottom?.getWorldPosition(new THREE.Vector3()).y*1000};
        })};};
      return id?one(id):[...items.keys()].map(one);
    },
    dispose(){if(disposed)return;disposed=true;++generation;clearHighlight();for(const id of [...items.keys()])remove(id);cache.clear();scene.remove(group);wake();},
  };
}
