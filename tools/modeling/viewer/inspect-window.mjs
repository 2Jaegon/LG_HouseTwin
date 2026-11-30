import fs from 'node:fs/promises';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const url=new URL('../../../models/lg/refrigerators/G646GBB341.AKOR/web/G646GBB341-closed.glb',import.meta.url);
const b=await fs.readFile(url);const g=await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');g.scene.updateMatrixWorld(true);
const ray=new THREE.Raycaster(new THREE.Vector3(.25,1.4,3),new THREE.Vector3(0,0,-1));
const unique=new Set();for(const h of ray.intersectObject(g.scene,true)){if(unique.has(h.object.name))continue;unique.add(h.object.name);const m=h.object.material;console.log(h.object.name,h.point.toArray(),m.name,m.opacity,m.transmission,m.color.toArray(),h.normal?.toArray());}
const pane=g.scene.getObjectByName('knockon_glass');console.log('pane vertices',pane.geometry.attributes.position.count,'transforms',pane.position.toArray(),pane.scale.toArray());
