import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.localStorage??={getItem:()=>null,setItem(){},removeItem(){}};
globalThis.window??=globalThis;globalThis.location??={hash:'',origin:'http://localhost',search:''};
globalThis.document??={getElementById:()=>null,querySelector:()=>null,addEventListener(){}};
const view=await import('../../apps/web/js/homepanelview.js').catch(()=>({}));
const {purposeChips}=await import('../../apps/web/js/homeinfo.js');
const {PURPOSE,zoneName,kindOf}=await import('../../apps/web/js/areas.js');
const {planView}=await import('../../apps/web/js/plan.js');
const {wallNames,wallTitle}=await import('../../apps/web/js/wallnames.js');
const get=name=>{assert.equal(typeof view[name],'function',name);return view[name];};
const wall=(id,start,end)=>({wall_id:id,start,end,thickness_m:.1,scanned:{length_m:Math.hypot(end[0]-start[0],end[1]-start[1])}});
const room={walls:[wall('top',[0,0],[4.819,0]),wall('right',[4.819,0],[4.819,4]),wall('bottom',[4.819,4],[0,4]),wall('left',[0,4],[0,0])],objects:[],openings:[],labels:[{text:'식당',at:[2,2]}]};
const zone={zone_id:'old-dining',purpose:'dining',name:'식당',polygon_m:[[.2,.2],[3,.2],[3,3],[.2,3]]};
const draw=opts=>{const svg={setAttribute(){},innerHTML:''};const pv=planView(svg,room,opts);return{html:svg.innerHTML,pv};};

test('영역·설비 용도 칩에서만 식당을 빼고 나머지 11개 선택지와 내부 타입은 유지한다',()=>{
  const html=purposeChips('dining'),keys=[...html.matchAll(/data-purpose="([^"]+)"/g)].map(m=>m[1]);
  assert.deepEqual(keys,Object.keys(PURPOSE).filter(k=>k!=='dining'));assert.equal(keys.length,11);
  assert.doesNotMatch(html,/식당|data-purpose="dining"|aria-pressed="true"/);
  assert.equal(PURPOSE.dining,'식당');assert.equal(kindOf('dining'),'kitchen');
});

test('기존 식당 자동 이름만 화면에서 영역으로 보이고 사용자 이름·원본 용도·다각형은 보존한다',()=>{
  const name=get('panelZoneName'),before=structuredClone(zone);
  for(const raw of [undefined,'','dining','식당'])assert.equal(name({...zone,name:raw}),'영역');
  assert.equal(name({...zone,name:'식당 2'}),'영역 2');
  assert.equal(name({...zone,name:'가족 식사 공간'}),'가족 식사 공간');
  assert.equal(name({...zone,name:'손님 식당'}),'손님 식당');
  assert.equal(name({purpose:'kitchen',name:'식당'}),'식당','직접 붙인 이름을 임의로 바꾸지 않는다');
  assert.equal(zoneName(zone),'식당');assert.deepEqual(zone,before);
});

test('자동 이름의 입력 표시와 플레이스홀더가 바뀌어도 읽거나 같은 값으로 닫을 때 저장 패치를 만들지 않는다',()=>{
  const input=get('panelZoneInput'),patch=get('panelZoneNamePatch'),purpose=get('panelPurpose');
  assert.equal(input(zone),'영역');assert.equal(purpose('dining'),'영역');assert.equal(purpose('kitchen'),'주방');
  assert.equal(patch(zone,'영역'),null);assert.equal(patch({...zone,name:'dining'},''),null);
  assert.deepEqual(patch(zone,'사용자가 적은 이름'),{name:'사용자가 적은 이름'});
  assert.deepEqual(patch(zone,''),{name:'dining'});
});

test('영역·설비 평면도에서 식당 벽 접두어만 빼고 4,819mm와 원래 벽·영역 데이터는 보존한다',()=>{
  const format=get('panelAutoLabel'),name=get('panelZoneName'),before=JSON.stringify({room,zone});
  assert.equal(wallTitle(format('식당 위쪽 바깥벽','wall'),4.819),'위쪽 바깥벽 (4,819)');
  const normal=draw({zones:[zone]}),shown=draw({zones:[{...zone,name:name(zone)}],labelText:format});
  assert.match(normal.html,/식당 위쪽 바깥벽/);assert.doesNotMatch(shown.html,/식당/);
  assert.match(shown.html,/위쪽 바깥벽/);assert.match(shown.html,/4,819/);assert.match(shown.html,/>영역<\/text>/);
  assert.doesNotMatch(shown.pv.tip('top'),/식당/);assert.match(shown.pv.tip('top'),/4,819/);
  assert.equal(JSON.stringify({room,zone}),before);assert.equal(wallNames(room).top.name,'식당 위쪽 바깥벽');
  assert.match(draw({zones:[zone]}).html,/식당 위쪽 바깥벽/,'다른 화면의 기본 렌더링은 그대로');
});

test('영역이 없는 기존 프로젝트의 도면 방 이름도 이 화면에서만 영역으로 표시한다',()=>{
  const format=get('panelAutoLabel');
  const normal=draw({}),shown=draw({labelText:format});
  assert.match(normal.html,/>식당<\/text>/);assert.doesNotMatch(shown.html,/식당/);assert.match(shown.html,/>영역<\/text>/);
  assert.equal(format('주방 위쪽 바깥벽','wall'),'주방 위쪽 바깥벽');
  assert.equal(format('식당 2 오른쪽 바깥벽','wall'),'오른쪽 바깥벽');
  assert.equal(format('거실·식당 사이 벽','wall'),'거실·영역 사이 벽');
});
