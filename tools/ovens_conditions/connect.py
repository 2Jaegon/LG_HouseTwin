"""Apply this revision's narrowly scoped integration once, without editing other appliances."""
from common import *
def replace(p,a,b):
 s=p.read_text('utf8');assert a in s,(str(p),a[:60]);p.write_text(s.replace(a,b),'utf8')
def main():
 p=R/'tools/ovens/oven-controls.js'
 if "from './oven-conditions.js'" not in p.read_text('utf8'):
  replace(p,"import {esc,guard} from './core.js';","import {esc,guard} from './core.js';\nimport {mountConditionInputs,collectConditionInputs,conditionSummary,conditionDetail} from './oven-conditions.js';")
  replace(p,'<h3>설치 판정: ${esc(data.result.label)}</h3>','${conditionSummary(data.result)}<h3>설치 판정: ${esc(data.result.label)}</h3>')
  replace(p,'${esc(c.next_action)}</p></details>','${esc(c.next_action)}</p>${conditionDetail(c)}</details>')
  replace(p,"const pos=document.createElement('div');","guideForm.dataset.ovenSku=placement.sku;mountConditionInputs(guideForm,data);\n  const pos=document.createElement('div');")
  replace(p,'await save(undefined,next);delete form.dataset.dirty;','Object.assign(next,collectConditionInputs(form,next));await save(undefined,next);delete form.dataset.dirty;')
 p=R/'tools/ovens/setup_editor.py';marker="(OVER/'js/oven-conditions.js').write_bytes((R/'tools/ovens/oven-conditions.js').read_bytes())"
 if marker not in p.read_text('utf8'):replace(p,"(OVER/'js/oven-planner.js').write_bytes((R/'tools/ovens/oven-planner.js').read_bytes())","(OVER/'js/oven-planner.js').write_bytes((R/'tools/ovens/oven-planner.js').read_bytes())\n "+marker)
 for name in ['installation.py','space.py']:
  p=R/'tools/ovens'/name;s=p.read_text('utf8');s=s.replace("['measured','drawing','synthetic_fixture']","['measured','drawing','field_confirmed','synthetic_fixture']").replace("['measured','scan','drawing','synthetic_fixture']","['measured','scan','drawing','field_confirmed','synthetic_fixture']");p.write_text(s,'utf8')
 p=R/'tools/ovens/oven-conditions.js';s=p.read_text('utf8').replace("'家具장 치수 수정'.replace('家具','가구')","'가구장 치수 수정'").replace('確認 필요','확인 필요').replace(".replace('確認','확인')",'');p.write_text(s,'utf8')
 print('OVEN_CONDITION_UI_CONNECTED')
if __name__=='__main__':main()
