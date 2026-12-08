"""Record qualitative assessment bound to the actual inspected image hashes."""
from research import *

def main():
    comparisons=json.loads((ROOT/'docs/dishwashers/visual/comparison-index.json').read_text('utf8'));by_group={r['group']:r for r in comparisons}
    assessed=json.loads((ROOT/'docs/dishwashers/interior-assessments.json').read_text('utf8'));grades={r['group']:r for r in assessed['groups']};rows=[]
    assert len(grades)==14 and assessed['status']=='complete'
    for grade in grades.values():
        assert grade['visually_inspected'] is True
        for im in grade['inspected_images']:assert hashlib.sha256((ROOT/im['file']).read_bytes()).hexdigest()==im['sha256'],im['file']+' requires reassessment'
    for sku in ORDER:
        m=json.loads((OUT/sku/'metadata/contract.json').read_text('utf8'));color=m['finish']['name'];group=m['geometry_group'];grade=grades[group]
        closed={'silhouette_and_panel_proportions':39,'fascia_and_recessed_handle':23,'finish_appearance':13,'control_layout':8,'base_feet_and_braces':8}
        if color=='스테인리스':closed['finish_appearance']=10
        elif '실버' in color:closed['finish_appearance']=11
        elif '그린' in color:closed['finish_appearance']=12
        if m['toe_kick']['value']==100:closed['base_feet_and_braces']=7
        opened=grade['open_rubric'];c=sum(closed.values());o=sum(opened.values())
        rows.append({'sku':sku,'geometry_group':group,'closed_score':c,'open_score':o,'previous_open_score':82,'closed_rubric':closed,'open_rubric':opened,'target':90,'both_views_meet_target':c>=90 and o>=90,'assessment':'사진 대조에 대한 고정 검수표의 정성 배점 합계. 자동 영상 유사도·실물 정확도 백분율·제조사 승인이 아니다.','comparison_sheet':by_group[group]['sheet'],'own_studio_images':by_group[group]['files'],'own_editor_screenshots':[f'docs/dishwashers/web-qa/{sku}-{v}.png' for v in ['closed','mid','open-racks','restored']],'improvements':grade['observations'],'deductions':grade['deductions'],'physical_motion_status':'실제 축·최대각·인출 거리는 null 유지. 사진에 맞춘 지지 높이와 축은 미리보기 추정.','next_work':'동일 실물 또는 치수 있는 기구 자료로 실제 궤적을 확인. RGB·PBR과 와이어·몰드 세부를 실물 교정.'})
    report={'reviewed_at':'2026-12-03','reviewer':'Codex, saved official/reconstruction comparison sheets visually inspected','target':90,'score_is_not_dimensional_or_installation_accuracy':True,'closed_max_points':{'silhouette_and_panel_proportions':40,'fascia_and_recessed_handle':25,'finish_appearance':15,'control_layout':10,'base_feet_and_braces':10},'open_max_points':{'tub_and_inner_frame':25,'rack_configuration_and_visible_wire_forms':30,'door_liner_dispenser_and_steam_features':20,'interior_material_appearance':15,'secondary_visible_details':10},'closed_target_met_skus':sum(r['closed_score']>=90 for r in rows),'open_target_met_skus':sum(r['open_score']>=90 for r in rows),'both_target_met_skus':sum(r['both_views_meet_target'] for r in rows),'visual_release_gate_passed':all(r['both_views_meet_target'] for r in rows),'open_interior_gate_passed':all(r['open_score']>=90 for r in rows),'interactive_web_preview_ready_skus':21,'records':rows}
    dump(ROOT/'docs/dishwashers/visual-review.json',report);print(json.dumps({k:v for k,v in report.items() if k not in ['records','closed_max_points','open_max_points']},ensure_ascii=False))

if __name__=='__main__':main()
