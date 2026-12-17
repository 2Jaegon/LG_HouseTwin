import test from 'node:test';
import assert from 'node:assert/strict';
import {body,fitsFloor,floorsFrom,sweep,moveThrough,wallLines} from '../../apps/web/js/collide.js';

const sq=[[[0,0],[4,0],[4,4],[0,4]]];
const b=(x=2,z=2,w=.6,d=.6,yaw=Math.PI/2,id='a')=>({id,xz:[x,z],w,d,yaw,y0:0,y1:1});
const close=(a,b)=>assert.ok(Math.abs(a-b)<2e-5,`${a} != ${b}`);

test('중심이 안쪽이어도 회전 본체와 모델의 표시 외곽이 밖이면 거부',()=>{
  assert.equal(fitsFloor([b(3.8)],[0,0],sq),false);
  assert.equal(fitsFloor([b(.4,.4,.6,.6,Math.PI/4)],[0,0],sq),false);
  assert.equal(fitsFloor([b(.3,.3)],[0,0],sq),true);
  const p={placement_id:'x',center_xz:[3.6,2],yaw_rad:Math.PI/2,size_m:[.6,1,.6],env_m:{right:.2}};
  assert.equal(fitsFloor([body(p)],[0,0],sq),false);
});

test('꼭짓점 사이의 좁은 오목부와 여러 방 바닥 사이 내부 빈 곳을 검사',()=>{
  const notch=[[[0,0],[4,0],[4,4],[2.01,4],[2.01,1],[1.99,1],[1.99,4],[0,4]]];
  assert.equal(fitsFloor([b(2,2,2,.5)],[0,0],notch),false);
  const ring=[[[0,0],[4,0],[4,1.9],[0,1.9]],[[0,2.1],[4,2.1],[4,4],[0,4]],
    [[0,0],[1.9,0],[1.9,4],[0,4]],[[2.1,0],[4,0],[4,4],[2.1,4]]];
  assert.equal(fitsFloor([b(2,2,2,2)],[0,0],ring),false);
  const adjacent=[[[0,0],[2,0],[2,4],[0,4]],[[2,0],[4,0],[4,4],[2,4]]];
  assert.equal(fitsFloor([b()],[0,0],adjacent),true);
});

test('그룹 모두가 같은 이동량으로 첫 도면 경계에서 멈춤',()=>{
  const ms=[b(1,2,.6,.6,Math.PI/2,'a'),b(3,2,.6,.6,Math.PI/2,'b')];
  const r=sweep(ms,[9,0],[],{floors:sq});
  close(r.delta[0],.7);assert.equal(r.hit,'__floor__');assert.equal(r.by,'b');
  assert.equal(fitsFloor(ms,r.delta,sq),true);
});

test('밖에 남아 있던 가구는 복귀 후 다른 방으로 바깥 틈을 건너뛰지 않음',()=>{
  const floors=[[[0,0],[2,0],[2,4],[0,4]],[[3,0],[6,0],[6,4],[3,4]]];
  close(sweep([b(-.5)],[5,0],[],{floors}).delta[0],2.2);
  assert.deepEqual(sweep([b(4.5)],[.5,0],[],{floors:sq}).delta,[0,0]);
  assert.deepEqual(sweep([b(4.5)],[-1,0],[],{floors:sq}).delta,[-1,0]);
});

test('실측 바닥 우선, 없으면 실제 벽을 따르며 오목부를 감싸는 네모로 바꾸지 않음',()=>{
  const p=[[0,0],[4,0],[4,4],[2.01,4],[2.01,1],[1.99,1],[1.99,4],[0,4]];
  const walls=p.map((start,i)=>({wall_id:String(i),start,end:p[(i+1)%p.length]}));
  assert.equal(fitsFloor([b(2,2,2,.5)],[0,0],floorsFrom({walls})),false);
  assert.deepEqual(floorsFrom({floor:p}),[p]);
  assert.deepEqual(floorsFrom({floors:sq,floor:p}),sq);
  assert.deepEqual(floorsFrom({}),[]);
});

test('벽 끝이 1 mm 안쪽으로 어긋나도 그 방을 바닥에서 빼지 않음 (벽 옮긴 뒤)',()=>{
  const seg=(a,b)=>({wall_id:`${a}-${b}`,start:a,end:b});
  const walls=[seg([0,0],[2,0]),seg([2,0],[2,4]),seg([2,4],[0,4]),seg([0,4],[0,0]),
    seg([2.0004,0],[4,0]),seg([4,0],[4,4]),seg([4,4],[2.0004,4])];
  assert.equal(fitsFloor([b(3,2)],[0,0],floorsFrom({walls})),true);
});

test('문으로 뚫린 외벽을 넘어도 도면 밖이면 넘어가기를 하지 않음',()=>{
  const walls=[{wall_id:'w',start:[4,0],end:[4,4],thickness_m:.1}];
  const r=moveThrough([b()],[7,0],[7,0],[],wallLines(walls),{floors:sq});
  close(r.delta[0],1.7);assert.equal(r.hit,'__floor__');
});
