// 카탈로그 직접 배치만 쓰는 트랜잭션. 프로젝트는 commit에서 한 번만 변경한다.
export const FLOOR_PROMPT='바닥이 보이도록 화면을 돌리거나 배치할 바닥을 선택해 주세요';
export const blocksPlacement = check => check?.can_place === false ||
  (check?.verdict === 'no_fit' && !(check.cabinet_id && check.can_place === true));
const copy=value=>value==null?value:structuredClone(value);
export function createPlacementDraft({check,commit,commitAuto=null,onChange=()=>{}}) {
  let current=null,generation=0,revision=0,pending=null;
  const notify=()=>onChange(copy(current));
  const same=(g,r)=>current && generation===g && revision===r;
  const api={
    state:()=>copy(current),
    begin(item) {
      if(pending?.phase==='commit') throw new Error('배치를 저장하고 있어요. 잠시만 기다려 주세요');
      generation++;revision++;
      current={...copy(item),pose:item.origin?{center_xz:[...item.origin.xz],yaw_rad:Math.PI/2}:null,
        base_m:item.origin?.point?.[1] || 0,surface:null,moved:false,checked:null,saving:false,committing:false,error:item.origin?null:FLOOR_PROMPT,token:generation};
      notify();return api.state();
    },
    // 서버가 찾은 자리(auto-spot). 그사이 옮겼거나 다른 모델을 골랐으면 버린다
    suggest(spot,token=current?.token) {
      if(!current || token!==generation || current.moved || pending || !spot?.found)return false;
      revision++;
      current={...current,pose:{center_xz:[...spot.pose.center_xz],yaw_rad:spot.pose.yaw_rad},base_m:spot.base_m || 0,surface:copy(spot.surface) || null,
        checked:{verdict:spot.verdict,reasons:copy(spot.reasons) || [],size_m:spot.size_m},auto:copy(spot),error:null};
      notify();return true;
    },
    update(patch) {
      if(!current || pending?.phase==='commit')return;
      revision++;
      const pose=patch.center_xz || current.pose ? {center_xz:[...(patch.center_xz || current.pose.center_xz)],yaw_rad:patch.yaw_rad ?? current.pose?.yaw_rad ?? Math.PI/2}:null;
      current={...current,...copy(patch),pose,moved:true,checked:null,error:null,saving:false,auto:null};delete current.center_xz;delete current.yaw_rad;
      notify();return api.state();
    },
    rotate(degrees) {
      if(current?.pose)api.update({yaw_rad:current.pose.yaw_rad+degrees*Math.PI/180});
    },
    async validate() {
      if(!current?.pose || current.auto)return null; // 안 옮긴 자동 자리: 서버 판정 그대로 (장 칸·조리대 위는 엄격 검사로는 겹침)
      const g=generation,r=revision,s=copy(current),result=await check(s);
      if(same(g,r)){current.checked=result;notify();return result;}return null;
    },
    confirm() {
      if(pending?.generation===generation)return pending.promise;
      const g=generation,r=revision,s=copy(current);
      const task={generation:g,phase:'check',promise:null};
      task.promise=(async()=>{
        if(!s?.pose)throw new Error(FLOOR_PROMPT);
        if(s.auto && commitAuto){
          task.phase='commit';if(current){current.committing=true;notify();}
          const saved=await commitAuto(s);
          if(generation===g){current=null;generation++;notify();}return saved;
        }
        const missingSurface=s.requiredSurface && s.surface?.kind!==s.requiredSurface;
        if(current){current.saving=true;notify();}
        const result=await check(s);
        if(!same(g,r))throw new Error('배치 미리보기가 바뀌었어요. 현재 모델을 확인해 주세요');
        if(missingSurface && !result?.cabinet_id) throw new Error('이 제품에 필요한 설치면을 먼저 선택해 주세요');
        current.checked=result;
        if(blocksPlacement(result)) throw new Error(result.reasons?.find(x=>x.verdict==='no_fit' || x.code==='overlap')?.label || result.reason || '이 위치에는 배치할 수 없어요');
        task.phase='commit';current.committing=true;notify();
        const body={sku:s.sku,center_xz:s.pose.center_xz,yaw_rad:s.pose.yaw_rad,base_m:s.base_m || 0,snap:false,slot:false,strict:true,
          ...(s.size_override?{size_m:s.size_override}:{}),...(s.surface?{installation_surface:s.surface}:{}),...(s.color?{color:s.color}:{})};
        const saved=await commit(body,s,result);
        if(generation===g){current=null;generation++;notify();}return saved;
      })().catch(error=>{
        if(same(g,r)){current.error=error.message;current.saving=false;current.committing=false;notify();}throw error;
      }).finally(()=>{if(pending===task)pending=null;});
      pending=task;return task.promise;
    },
    cancel() {
      if(pending?.phase==='commit')return false;
      generation++;revision++;current=null;notify();return true;
    },
  };
  return api;
}
