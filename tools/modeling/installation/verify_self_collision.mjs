import assert from 'node:assert/strict';import * as T from '../viewer/node_modules/three/build/three.module.js';
import {meshTranslationContact,meshCrossing} from './self-collision.mjs';
const fixed=new T.Mesh(new T.BoxGeometry(1,1,1)),moving=new T.Mesh(new T.BoxGeometry(1,1,1));moving.position.x=-2;fixed.updateMatrixWorld(true);moving.updateMatrixWorld(true);
assert.equal(meshCrossing(moving,fixed),null);const hit=meshTranslationContact(moving,fixed,new T.Vector3(4,0,0));assert(hit);assert(Math.abs(hit.contact_fraction-.25)<1e-7,'Analytic first contact');
assert.equal(meshTranslationContact(moving,fixed,new T.Vector3(0,4,0)),null,'Disjoint swept path');
assert.equal(meshTranslationContact(moving,fixed,new T.Vector3(-4,0,0)),null,'Moving away');
moving.position.set(-.75,.1,.08);moving.updateMatrixWorld(true);assert(meshCrossing(moving,fixed),'Non-coplanar strict surfaces cross');
const parent=new T.Group();parent.position.set(7,3,-5);parent.rotation.y=.7;moving.position.set(-2,0,0);parent.add(moving,fixed);parent.updateMatrixWorld(true);const delta=new T.Vector3(4,0,0).applyQuaternion(parent.quaternion),transformed=meshTranslationContact(moving,fixed,delta);assert(Math.abs(transformed.contact_fraction-.25)<1e-7,'World placement invariance');
// Coplanar triangles need in-plane separating axes, not only face normals.
const geometry=points=>{const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(points.flat(),3));return g;};
const a=new T.Mesh(geometry([[0,0,0],[1,0,0],[0,1,0]])),b=new T.Mesh(geometry([[2,0,0],[3,0,0],[2,1,0]]));a.updateMatrixWorld(true);b.updateMatrixWorld(true);assert.equal(meshTranslationContact(a,b,new T.Vector3(0,1,0)),null);const coplanar=meshTranslationContact(a,b,new T.Vector3(2,0,0));assert(coplanar&&Math.abs(coplanar.contact_fraction-.5)<1e-7);
console.log('SELF_COLLISION_MATH_PASS 7');
