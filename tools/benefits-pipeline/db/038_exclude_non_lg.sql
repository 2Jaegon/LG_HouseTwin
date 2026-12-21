-- 038: LG전자와 무관한 혜택 제외 (12/03, 멱등)
--  PE00903004 '소상공인 지원사업 혜택 한눈에 보기'의 '소상공인 경영안정 바우처'는 정부 지원 사업으로, 원문에
--  '본 혜택은 LG전자와 무관' 이라고 적혀 있다. LG 가전 혜택이 아니므로 수집에서 뺀다 (사용자 확인 12/03).
--  · 다시 읽어도 게시되지 않게 블랙리스트 패턴 추가 (제목·요약·조건에 맞으면 REJECTED)
--  · 이미 저장된 버전은 모두 REJECTED — 게시 뷰는 REJECTED 가 아닌 버전 중 최신을 고르므로 옛 버전까지 내린다
set search_path = lgb, public;

insert into blacklist_patterns (pattern, reason) values
('경영\s*안정\s*바우처', '소상공인 경영안정 바우처 — 정부 지원 사업, 원문에 ''본 혜택은 LG전자와 무관'' (12/03 제외)')
on conflict (pattern) do nothing;

update benefit_versions set status = 'REJECTED'
 where program_id = 'lgb_pe00903004_sosangongin_gyeongjeong_anjeong_baucher'
   and status <> 'REJECTED';
