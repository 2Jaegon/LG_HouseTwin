import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {moveRange,outward,movedWalls} from '../../apps/web/js/wallmove.js';

// 지예: 벽을 고르기만 했는데 둘레에 이상한 범위가 같이 보였다. 옮길 수 있는 범위 띠는 옮기는 동안만 보인다.
const source=fs.readFileSync(new URL('../../apps/web/js/remodel.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const W=(wall_id,start,end)=>({wall_id,start,end,thickness_m:0.2,scanned:{height_m:2.4}});
const walls=[W('w1',[0,0],[4,0]),W('w2',[4,0],[4,3]),W('w3',[4,3],[0,3]),W('w4',[0,3],[0,0]),W('w5',[0,3],[0,4.5]),W('w6',[4,3],[4,4.5]),W('w7',[0,4.5],[4,4.5])];
function showMove(d){
  const calls=[];
  const scope={room:{walls,openings:[]},wallMove:{id:'w3',d,stop:null},viewer:{setTape(){},setWallPreview:(p)=>calls.push(p)},
    wallById:(id)=>walls.find((w)=>w.wall_id===id),moveRange,outward,movedWalls,document:{getElementById:()=>null},pv:null,mm:String,moveNote:()=>''};
  const begin=source.indexOf('  const showMove = '),end=source.indexOf('\n  };',begin)+5;
  vm.runInNewContext('('+source.slice(begin+'  const showMove = '.length,end).trim().replace(/;$/,'')+')',scope)();
  return calls.at(-1);
}
test('벽을 고르기만 하면 범위 띠가 없다',()=>{
  assert.equal(showMove(0)?.band ?? null,null);
});
test('옮기는 동안은 범위 띠가 보인다',()=>{
  const p=showMove(0.5);
  assert.equal(p.band.max,1.5); // 새시 줄까지 (지예 12-16: 원래 바깥 벽 너머로 가지 않게)
});

// 지예: 벽 높이를 바꿔도 3D가 그대로였다. 높이는 scanned.height_m에 적히는데 3D를 다시 그릴지 정하는 키에 없었다.
test('벽 높이·두께가 바뀌면 3D를 다시 그린다',()=>{
  const line=source.split('\n').find((l)=>l.includes('const sceneKey = '));
  assert.match(line,/room\.walls\.map\(\(w\) => \[[^\]]*w\.scanned\?\.height_m/);
  assert.match(line,/room\.walls\.map\(\(w\) => \[[^\]]*w\.thickness_m/);
});
