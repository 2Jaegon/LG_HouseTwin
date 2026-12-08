"""Exact-SKU field-dependent hose assessment. No invented maximum length."""
from rules import route_length, route_anchored

def field_route_rows(model, site):
    policy = model.get('route_policy', {})
    if policy.get('status') != 'verified' or policy.get('sku') != model.get('sku'):
        return []
    if policy.get('mode') != 'installer_field_assessment':
        return []
    rows = []
    for key in policy['segments']:
        route = site.get('routes', {}).get(key, {})
        assessment = route.get('installer_assessment', {})
        length = route_length(route.get('points_mm'))
        current = (route.get('confirmed') is True and length is not None
                   and route.get('pose_revision') == site.get('pose_revision', 0)
                   and route_anchored(policy['segments'][key], route, site))
        documented = (assessment.get('kind') == 'site_verified'
                      and bool(assessment.get('record_id'))
                      and bool(assessment.get('checked_at'))
                      and assessment.get('points_mm') == route.get('points_mm')
                      and assessment.get('pose_revision') == site.get('pose_revision', 0)
                      and assessment.get('water_pressure_checked') is True
                      and assessment.get('drain_layout_checked') is True)
        decision = assessment.get('acceptable') if current and documented else None
        rows.append(dict(id=key+':installer_assessment', group='급수·배수 경로',
                         actual=dict(length_mm=length, assessment=assessment),
                         official='수압·배수 구조를 설치기사가 현장에서 확인; 고정 최대 길이 미제시',
                         verdict='fit' if decision is True else 'no_fit' if decision is False else 'unknown',
                         remaining='현재 배치의 연결점·실제 호스 경로와 수압·배수 구조에 대한 기사 확인 기록 필요',
                         measurement_point=policy['segments'][key]['datum'], unit='mm', source=policy))
    return rows
