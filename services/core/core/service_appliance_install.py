"""모델별 설치 실측을 기존 배치·설치 답변 저장 경로에 연결한다."""
from __future__ import annotations

import hashlib
import json
import math

from recommender.appliance_site import evaluate_appliance_site, load_site_conditions
from recommender.fit import Verdict, worst
from recommender.pose import Pose
from recommender.tv_installation import determine_mode, evaluate_tv_installation


def site_signature(room, project, placement):
    """판정값·색상·카메라는 빼고 실측이 의존하는 현재 공간·적층만 지문으로 남긴다."""
    scene = project.get('scene_state') or {}
    fields = ('placement_id', 'sku', 'center_xz', 'yaw_rad', 'size_m', 'base_m', 'on', 'in_cab',
              'stack_on', 'stack_kit', 'installation_surface', 'cab', 'env_m', 'drop_m')
    shape = lambda p: {k: p.get(k) for k in fields if k in p}
    data = {'target': shape(placement), 'placements': sorted((shape(p) for p in scene.get('placements', [])), key=lambda p: p.get('placement_id', '')),
            'room': room.model_dump(mode='json'), 'hidden': {k: sorted(scene.get(k) or []) for k in ('hidden_objects', 'hidden_walls', 'hidden_openings')},
            'pins': (scene.get('home') or {}).get('pins') or [], 'ceiling': scene.get('ceiling')}
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def merged_feasibility(previous, placement, report):
    if not report.get('supported'):
        return previous
    own = {c['type'] for c in report['checks']}
    checks = [c for c in previous['checks'] if c['type'] not in own and not c['type'].startswith('appliance_site_')] + report['checks']
    if placement.get('verdict') == 'no_fit' or any(c['status'] == 'no_fit' for c in checks):
        verdict, action = '부적격', '다른 자리나 제품을 선택해 주세요'
    elif placement.get('verdict') == 'unknown' or any(c['status'] == 'unknown' for c in checks):
        verdict, action = '판정 불가', '부족한 공간 치수를 다시 측정해 주세요'
    elif any(c['status'] in ('pending', 'conditional') for c in checks):
        verdict, action = '확인 필요', '미확인 설비와 설치 조건을 기사와 확인해 주세요'
    else:
        verdict, action = '사전 적격', '현장 최종 설치 확인을 받아 주세요'
    order = ('no_fit', 'unknown', 'pending', 'conditional')
    first = next((c for st in order for c in checks if c['status'] == st), None)
    return {**previous, 'verdict': verdict, 'reason': first['note'] if first else previous['reason'],
            'next_action': action, 'checks': checks, 'final_approval': False,
            'open': [c for c in checks if c['status'] in ('pending', 'conditional', 'unknown')]}


class ApplianceInstallMixin:
    def _appliance_site_supported(self, sku):
        # Unknown TV hardware still needs an explicit mode/official review, never a generic approval.
        return sku in load_site_conditions()['models'] or any(p.sku == sku and p.category == 'tv' for p in self.catalog.products)

    def _appliance_site_review(self, room, p, placement):
        if not self._appliance_site_supported(placement.get('sku')):
            return {'supported': False}
        ident = placement.get('placement_id')
        stored = (p.get('install_answers') or {}).get(ident) or {}
        signature = site_signature(room, p, placement)
        answers = {k: v for k, v in stored.items() if v.get('geometry_signature') == signature}
        prod = self.catalog.get(placement['sku'])
        if prod.category == 'tv':
            # Known SKU mode cannot be changed by a customer answer; unknown variants stay pending.
            mode = determine_mode(prod) or (answers.get('tv_installation_mode') or {}).get('value')
            result = evaluate_tv_installation(prod.sku, mode=mode, answers=answers)
            return {**result, 'answers_current': all(k in answers for k in stored),
                    'answer_current': {k: k in answers for k in stored}}
        placements = (p.get('scene_state') or {}).get('placements') or []
        upper = placement if placement.get('stack_on') else next((x for x in placements if x.get('stack_on') == ident), None)
        facts = {}
        if upper:
            lower = next((x for x in placements if x.get('placement_id') == upper.get('stack_on')), {})
            facts = {'mode': 'stacked', 'lower': lower.get('sku'), 'upper': upper.get('sku'),
                     'kit': (answers.get('installation_kit') or {}).get('value') or upper.get('stack_kit')}
        gaps = self._gaps(room, p, prod, Pose(tuple(placement['center_xz']), placement.get('yaw_rad', 0)), ident,
                          placement.get('base_m') or 0, support_id=placement.get('on'), include_front=False)
        profile = load_site_conditions()['models'][prod.sku]
        if profile.get('guidance', {}).get('wall_distance_mm') is not None:
            from recommender.gaps import nearest_wall_distance
            scene = p.get('scene_state') or {}
            distance = nearest_wall_distance(room, placement['center_xz'], placement.get('yaw_rad', 0),
                placement['size_m'], placement.get('base_m') or 0,
                hidden_walls=scene.get('hidden_walls') or [], hidden_openings=scene.get('hidden_openings') or [],
                placements=placements, hidden_placements=scene.get('hidden_objects') or [])
            facts.update(wall_distance_mm=distance['mm'], wall_distance_complete=distance['complete'])
        result = evaluate_appliance_site(prod.sku, base_m=placement.get('base_m'),
                    clearance_mm={k: v.get('mm') for k, v in gaps.items()}, answers=answers, facts=facts)
        return {**result, 'answers_current': all(k in answers for k in stored),
                'answer_current': {k: k in answers for k in stored}}

    @staticmethod
    def _site_reasons(report):
        def reason(check):
            out = {'code': 'appliance_site_' + check['type'], 'label': check['note'], 'verdict': 'no_fit',
                   'ref': check['type'], 'source': check.get('source')}
            actual, required = check.get('input'), check.get('required')
            numeric = lambda n: isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n)
            if check.get('unit') == 'mm' and numeric(actual) and numeric(required):
                bound = '최소' if check.get('operator') == '>=' else '최대' if check.get('operator') == '<=' else '필요'
                out['label'] += f' (현재 {actual:g} mm / {bound} {required:g} mm)'
                out.update(have_mm=actual, need_mm=required)
                if check.get('operator') == '>=':
                    out['short_mm'] = max(0, required - actual)
            return out

        out = [reason(c) for c in report['checks'] if c['status'] == 'no_fit']
        if report.get('unknowns'):
            out.append({'code': 'appliance_site_pending', 'label': '모델별 설치 실측·설비 조건 확인 필요',
                        'verdict': 'conditional', 'ref': None})
        return out

    def _placement_checks(self, room, p, prod, result, exclude=None):
        motion_codes = {'lid_open_height', 'lid_path_unknown', 'open_envelope', 'open_path_unknown',
                        'open_geometry_unknown'}
        checks = [
            {**r, 'status': 'blocked' if r['verdict'] == 'no_fit' else 'check', 'detail': r['label']}
            for r in result.reasons if r['code'].startswith('appliance_site_') or r['code'] in motion_codes
        ]
        if prod.category != 'cooktop' or not result.size_m or not result.on:
            return checks
        from recommender import cooktop_install as ci

        current = next((x for x in p['scene_state']['placements'] if x['placement_id'] == exclude), {})
        pose = result.pose
        same_place = current.get('sku') == prod.sku and current.get('on') == result.on and (
            math.dist(current['center_xz'], pose.center_xz) < 1e-6
            and abs(math.remainder(current['yaw_rad'] - pose.yaw_rad, math.tau)) < 1e-6
            and abs((current.get('base_m') or 0) - result.base_m) < 1e-6
        )
        candidate = {**(current if same_place else {}), 'placement_id': exclude, 'sku': prod.sku,
                     'center_xz': pose.center_xz, 'yaw_rad': pose.yaw_rad, 'size_m': result.size_m, 'base_m': result.base_m}
        saved = p['scene_state'].get('cooktops', {}).get(exclude, {}).get('review') if same_place else None
        review = saved or ci.review(prod.sku, ci.rules_for(prod.sku), self._cook_setup(candidate),
                                    self._cook_geom(room, p, candidate), None)
        for section in review['sections']:
            for item in section['items']:
                if item['verdict'] not in (ci.FAIL, ci.CHECK) or not item['counts']:
                    continue
                have, need = item['used_mm'], item['official_mm']
                detail = item['reason']
                if have is None and item.get('official'):
                    detail += f" (공식 기준 {item['official']})"
                checks.append({'code': f"cooktop_{item['code']}", 'label': item['label'],
                               'status': 'blocked' if item['verdict'] == ci.FAIL else 'check',
                               'detail': detail, 'source': item['source'],
                               'have_mm': have, 'need_mm': need,
                               'short_mm': max(0, need - have) if have is not None and need is not None else None})
        return checks

    def _appliance_site_pose(self, room, p, prod, result, exclude=None):
        if not self._appliance_site_supported(prod.sku):
            return result
        current = next((x for x in p['scene_state'].get('placements', []) if x.get('placement_id') == exclude), {})
        candidate = {**current, 'placement_id': exclude or '__site_preview__', 'sku': prod.sku,
                     'center_xz': list(result.pose.center_xz), 'yaw_rad': result.pose.yaw_rad,
                     'size_m': list(result.size_m or ()), 'base_m': result.base_m, 'on': result.on}
        report = self._appliance_site_review(room, p, candidate)
        reasons = self._site_reasons(report)
        result.reasons.extend(reasons)
        result.verdict = worst([result.verdict, *(Verdict(r['verdict']) for r in reasons)])
        return result

    def _appliance_site_sync(self, room, p):
        for placement in p['scene_state'].get('placements', []):
            if not self._appliance_site_supported(placement.get('sku')):
                continue
            report = self._appliance_site_review(room, p, placement)
            old = placement.get('reasons') or []
            remaining = [r for r in old if not r.get('code', '').startswith('appliance_site_')]
            base = worst(Verdict(r['verdict']) for r in remaining) if remaining else (
                Verdict.FIT if any(r.get('code', '').startswith('appliance_site_') for r in old) else Verdict(placement.get('verdict') or 'unknown'))
            placement['reasons'] = remaining + self._site_reasons(report)
            placement['verdict'] = worst([base, *(Verdict(r['verdict']) for r in placement['reasons'])]).value

    def _site_answer_value(self, room, p, placement, key, value, confirmed):
        """검증을 먼저 끝내므로 잘못된 새 답은 기존 선택·실측을 지우지 않는다."""
        from .service import Invalid
        report = self._appliance_site_review(room, p, placement)
        if not report.get('supported'):
            if isinstance(value, str):
                try:
                    value = float(value)
                except ValueError as e:
                    raise Invalid('측정값은 숫자로 입력해 주세요') from e
            return value, report
        question = next((q for q in report['questions'] if q['type'] == key), None)
        if question:
            kind = question['input_type']
            if kind == 'select' and value is not None and value not in [o['value'] for o in question.get('options', [])]:
                raise Invalid('이 모델에서 지원하는 설치 방식·방향을 선택해 주세요')
            if kind == 'number' and value is not None:
                try:
                    value = float(value)
                except (ValueError, TypeError) as e:
                    raise Invalid('측정값은 숫자로 입력해 주세요') from e
                if not math.isfinite(value) or value < 0:
                    raise Invalid('유한한 0 이상의 측정값을 입력해 주세요')
            if kind == 'text' and value is not None and (not isinstance(value, str) or not 1 <= len(value.strip()) <= 120):
                raise Invalid('키트 모델명을 120자 이내로 입력해 주세요')
            if kind == 'confirmed' and value is not None:
                raise Invalid('현장 확인 답변에서 예·아니요를 선택해 주세요')
        elif any(c['type'] == key for c in report['checks']):
            raise Invalid('계산된 공간이나 미확인 공식 기준은 체크로 확정할 수 없어요')
        elif isinstance(value, str):
            try:
                value = float(value)
            except ValueError as e:
                raise Invalid('측정값은 숫자로 입력해 주세요') from e
        return value, report
