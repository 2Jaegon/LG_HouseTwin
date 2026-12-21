-- 시나리오 테스트: 빈 DB에 001_schema.sql + 002_seed.sql 적용 후 실행. 실패하면 assert 예외로 중단된다.
-- 11월: 하나카드 신규발급 캐시백(검토 후 승인) → 12월: 현대카드 신규발급 캐시백 (기간별 카드 순위가 바뀌는지)
set search_path = lgb, public;

do $$
declare r record; v_id bigint; v_tok uuid; n int;
begin
  -- 1) Discovery: 허브에서 URL 2개 발견, 다시 보면 inserted 0
  select * into r from enqueue_urls('[{"url":"https://www.lge.co.kr/benefits/exhibitions/detail-PE9","source_id":"lge_benefits_hub"},{"url":"https://www.lge.co.kr/benefits/exhibitions/detail-PE9","source_id":"lge_benefits_hub"}]');
  assert r.inserted = 1, 'enqueue insert';
  select * into r from enqueue_urls('[{"url":"https://www.lge.co.kr/benefits/exhibitions/detail-PE9","source_id":"lge_benefits_hub"}]');
  assert r.inserted = 0 and r.seen = 1, 'enqueue seen';

  -- 2) Claim: 동시 실행 안전, processing 으로 바뀜
  select count(*) into n from claim_queue(3);
  assert n = 3, 'claim 3';
  select count(*) into n from url_queue where status = 'processing';
  assert n = 3, 'processing 3';

  -- 3) 11월 카드 혜택 신규 → REVIEW 로 저장, 게시 뷰에는 아직 없음
  select * into r from save_extraction(jsonb_build_object(
    'url','https://www.lge.co.kr/benefits/card-discount','content_hash','h1','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object(
      'program_id','lge_card_hana_new','decision','REVIEW','reason','신규 혜택','title','하나카드 신규발급 캐시백',
      'category','PAYMENT','acquisition_type','DIRECT_ONLINE','valid_from','2026-11-01','valid_until','2026-11-30',
      'payload', jsonb_build_object('title','하나카드 신규발급 캐시백','landing_url','https://www.lge.co.kr/benefits/card-discount'),
      'rules', jsonb_build_object('card_offers', jsonb_build_array(jsonb_build_object('issuer','HANA','kind','CASHBACK','flat_amount',200000,'min_spend',1000000,'new_customer_only',true,'channel','LGE.COM'))),
      'evidence','[]'::jsonb))));
  v_id := r.version_id; v_tok := r.review_token;
  assert v_id is not null and r.decision = 'REVIEW', 'review row returned';
  select count(*) into n from published_benefits where program_id = 'lge_card_hana_new';
  assert n = 0, 'not published before review';
  select count(*) into n from card_offers_on('2026-11-22');
  assert n = 0, 'pending card offer hidden';

  -- 4) 잘못된 토큰은 거부, 올바른 토큰은 승인
  select * into r from apply_review(v_id, gen_random_uuid(), 'approve');
  assert not r.ok, 'bad token rejected';
  select * into r from apply_review(v_id, v_tok, 'approve');
  assert r.ok, 'approve ok';
  select * into r from apply_review(v_id, v_tok, 'approve');
  assert not r.ok, 'double approve blocked';
  assert (select review_status || '/' || status from benefit_versions where id = v_id) = 'APPROVED/ACTIVE', 'approved';
  -- (017) 게시 뷰는 원문 확인 시각이 신선하고 기간 안일 때만 → 방금 원문을 다시 읽은 것으로 두고 확인 (날짜와 무관하게)
  update benefit_versions set payload = payload || jsonb_build_object('verification', jsonb_build_object('seen_at', now()::text)),
         valid_until = (now() at time zone 'Asia/Seoul')::date + 1 where id = v_id;
  select count(*) into n from published_benefits where program_id = 'lge_card_hana_new';
  assert n = 1, 'published after approve';
  update benefit_versions set payload = payload - 'verification', valid_until = '2026-11-30' where id = v_id;
  select count(*) into n from published_benefits where program_id = 'lge_card_hana_new';
  assert n = 0, 'approved but never re-read from the page: not published';

  -- 5) 12월 현대카드 혜택: 자동 반영(AUTO) 가정
  perform save_extraction(jsonb_build_object(
    'url','https://www.lge.co.kr/benefits/card-discount','content_hash','h2','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object(
      'program_id','lge_card_hyundai_new','decision','AUTO','reason','테스트','title','현대카드 신규발급 캐시백',
      'category','PAYMENT','acquisition_type','DIRECT_ONLINE','valid_from','2026-12-01','valid_until','2026-12-31',
      'payload', jsonb_build_object('title','현대카드 신규발급 캐시백','landing_url','https://www.lge.co.kr/benefits/card-discount'),
      'rules', jsonb_build_object('card_offers', jsonb_build_array(jsonb_build_object('issuer','HYUNDAI','kind','CASHBACK','flat_amount',300000,'min_spend',1000000,'new_customer_only',true,'channel','LGE.COM'))),
      'evidence','[]'::jsonb))));

  -- 6) 날짜별 카드 혜택: 11/22 → 하나, 12/05 → 현대
  select offer->>'issuer' into r from card_offers_on('2026-11-22');
  assert (select string_agg(offer->>'issuer', ',') from card_offers_on('2026-11-22')) = 'HANA', 'nov = HANA';
  assert (select string_agg(offer->>'issuer', ',') from card_offers_on('2026-12-05')) = 'HYUNDAI', 'dec = HYUNDAI';

  -- 7) 같은 프로그램에 기간 연장 버전(AUTO) → 이전 버전은 EXPIRED, 날짜 조회는 새 버전 사용
  perform save_extraction(jsonb_build_object(
    'url','https://www.lge.co.kr/benefits/card-discount','content_hash','h3','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object(
      'program_id','lge_card_hana_new','decision','AUTO','reason','기간 연장','title','하나카드 신규발급 캐시백',
      'category','PAYMENT','acquisition_type','DIRECT_ONLINE','valid_from','2026-11-01','valid_until','2026-12-15',
      'payload', jsonb_build_object('title','하나카드 신규발급 캐시백','landing_url','https://www.lge.co.kr/benefits/card-discount'),
      'rules', jsonb_build_object('card_offers', jsonb_build_array(jsonb_build_object('issuer','HANA','kind','CASHBACK','flat_amount',200000,'min_spend',1000000,'new_customer_only',true,'channel','LGE.COM'))),
      'evidence','[]'::jsonb))));
  assert (select count(*) from benefit_versions where program_id = 'lge_card_hana_new' and status = 'EXPIRED') = 1, 'old version expired';
  assert (select valid_until from card_offers_on('2026-11-22')) = '2026-12-15', 'nov 22 uses the extended version';
  assert (select string_agg(offer->>'issuer', ',' order by offer->>'issuer') from card_offers_on('2026-12-05')) = 'HANA,HYUNDAI', 'dec 5 has both';

  -- 8) UNCHANGED 는 새 버전을 만들지 않음
  select count(*) into n from benefit_versions;
  perform save_extraction(jsonb_build_object('url','https://www.lge.co.kr/benefits/card-discount','content_hash','h3','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object('program_id','lge_card_hana_new','decision','UNCHANGED','title','하나카드 신규발급 캐시백','category','PAYMENT','acquisition_type','DIRECT_ONLINE'))));
  assert (select count(*) from benefit_versions) = n, 'unchanged adds nothing';

  -- 9) 링크 검사: 종료 문구 → 해당 landing_url 버전 비노출
  select count(*) into n from record_health('[{"url":"https://www.lge.co.kr/benefits/card-discount","http_status":200,"final_url":"https://www.lge.co.kr/benefits/card-discount","verdict":"ENDED","matched":"기획전이 종료되었습니다"}]');
  assert n = 1, 'health returns bad row';
  assert (select count(*) from published_benefits) = 0, 'ended page hidden';

  -- 10) apply_page_result: touch / fail 경로
  perform apply_page_result('{"action":"fail","url":"https://www.lge.co.kr/benefits/exhibitions/detail-PE9","error":"timeout"}');
  assert (select attempts from url_queue where url = 'https://www.lge.co.kr/benefits/exhibitions/detail-PE9') = 1, 'fail counted';
  perform apply_page_result('{"action":"touch","url":"https://www.lge.co.kr/benefits/exhibitions/detail-PE9","content_hash":"zz"}');
  assert (select status from url_queue where url = 'https://www.lge.co.kr/benefits/exhibitions/detail-PE9') = 'done', 'touch done';

  -- 11) 만료 스윕
  insert into benefit_programs (id, source_url, title, category, acquisition_type) values ('old', 'https://x', 'old', 'SINGLE', 'DIRECT_ONLINE');
  insert into benefit_versions (program_id, valid_until, payload, trust, content_hash, status, review_status)
  values ('old', '2026-01-01', '{}', 'OFFICIAL', 'x', 'ACTIVE', 'APPROVED');
  select * into r from sweep_expiry();
  assert r.expired >= 1, 'sweep expired';

  raise notice 'ALL SCENARIO ASSERTIONS PASSED';
end $$;

-- 11/23 추가 기능 (003~007): 예전 대기 버전 정리, 일괄 검토, 미룸·재시도, 상품 목록, 규칙 추정·안내 칸, 우선순위
do $$
declare r record; v1 bigint; v2 bigint; t2 uuid; n int; a int;
begin
  -- 우선순위: 카드 페이지는 1, 뉴스룸은 8 (삽입 트리거)
  perform enqueue_urls('[{"url":"https://www.lge.co.kr/benefits/card-discount/x1","source_id":"lge_benefits_hub"},{"url":"https://www.lge.co.kr/story/newsroom/999","source_id":"lge_benefits_hub"}]');
  assert (select priority from url_queue where url = 'https://www.lge.co.kr/benefits/card-discount/x1') = 1, 'priority card';
  assert (select priority from url_queue where url = 'https://www.lge.co.kr/story/newsroom/999') = 8, 'priority news';

  -- 같은 혜택의 새 버전이 들어오면 예전 검토 대기 버전은 '새 버전으로 대체'
  select version_id into v1 from save_extraction(jsonb_build_object('url','https://www.lge.co.kr/benefits/card-discount/x1','content_hash','a1','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object('program_id','t_prog','decision','REVIEW','reason','신규','title','T','category','SINGLE','acquisition_type','DIRECT_ONLINE',
      'payload', jsonb_build_object('title','T'),'rules','{}'::jsonb,'evidence','[]'::jsonb))));
  select version_id, review_token into v2, t2 from save_extraction(jsonb_build_object('url','https://www.lge.co.kr/benefits/card-discount/x1','content_hash','a2','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object('program_id','t_prog','decision','REVIEW','reason','변경','title','T2','category','SINGLE','acquisition_type','DIRECT_ONLINE',
      'payload', jsonb_build_object('title','T2'),'rules','{}'::jsonb,'evidence','[]'::jsonb))));
  assert (select review_status from benefit_versions where id = v1) = 'REJECTED', 'old pending superseded';
  assert (select review_status from benefit_versions where id = v2) = 'PENDING', 'new pending kept';

  -- 일괄 검토: 맞는 토큰만 처리
  select count(*) filter (where ok) into n from apply_review_bulk(jsonb_build_array(jsonb_build_object('v', v2, 't', t2), jsonb_build_object('v', v2, 't', gen_random_uuid())), 'approve');
  assert n = 1, 'bulk approve one';
  assert (select review_status from benefit_versions where id = v2) = 'APPROVED', 'bulk approved';

  -- 규칙 추정 대상 가전: 비어 있을 때만 채움 / 안내 칸 원문 저장
  perform apply_backfill('[{"program_id":"t_prog","eligible_products":["TV"],"eligible_products_note":"규칙 추정","eligible_products_source":"rule"}]');
  assert (select payload->'eligible_products' from benefit_versions where id = v2) = '["TV"]'::jsonb, 'backfill filled';
  perform apply_backfill('[{"program_id":"t_prog","eligible_products":["WASHER"],"eligible_products_note":"x","eligible_products_source":"rule"}]');
  assert (select payload->'eligible_products' from benefit_versions where id = v2) = '["TV"]'::jsonb, 'backfill does not overwrite';
  perform apply_targets('[{"program_id":"t_prog","target_text":["LG 그램 (90U)"],"target_families":["90U"]}]');
  assert (select payload->'target_families' from benefit_versions where id = v2) = '["90U"]'::jsonb, 'targets stored';

  -- 상품 목록: 페이지 단위로 통째 교체
  perform upsert_page_products('https://x/pe', '[{"model_code":"A1","product":"TV","selling_price":100},{"model_code":"B2","product":"TV"}]');
  perform upsert_page_products('https://x/pe', '[{"model_code":"A1","product":"TV","selling_price":90}]');
  assert (select count(*) from page_products where url = 'https://x/pe') = 1, 'products replaced';
  assert (select selling_price from page_products where url = 'https://x/pe' and model_code = 'A1') = 90, 'product updated';

  -- 미룸·재시도는 실패 횟수를 늘리지 않음, 실패는 늘림
  select attempts into a from url_queue where url = 'https://www.lge.co.kr/story/newsroom/999';
  perform apply_page_result('{"action":"retry","url":"https://www.lge.co.kr/story/newsroom/999","error":"connect ECONNREFUSED"}');
  perform apply_page_result('{"action":"defer","url":"https://www.lge.co.kr/story/newsroom/999","skip_reason":"daily_budget"}');
  assert (select attempts from url_queue where url = 'https://www.lge.co.kr/story/newsroom/999') = a, 'retry/defer not counted';
  assert (select next_fetch_at > now() from url_queue where url = 'https://www.lge.co.kr/story/newsroom/999'), 'rescheduled';
  perform apply_page_result('{"action":"fail","url":"https://www.lge.co.kr/story/newsroom/999","error":"HTTP 404"}');
  assert (select attempts from url_queue where url = 'https://www.lge.co.kr/story/newsroom/999') = a + 1, 'fail counted';

  -- 오늘 토큰 합계
  insert into crawl_runs (workflow, url, ok, detail) values ('extract', 'u', true, '{"usage":{"total_tokens":123}}');
  assert llm_tokens_today() >= 123, 'tokens today';

  raise notice 'ALL 11/23 SCENARIO ASSERTIONS PASSED';
end $$;

-- 008: 홍보 카드 상세 링크는 같은 출처로 대기열에 들어간다
do $$
begin
  perform enqueue_urls('[{"url":"https://www.lge.co.kr/benefits/affiliate-channel-t","source_id":"lge_benefits_hub"}]');
  perform apply_page_result('{"action":"touch","url":"https://www.lge.co.kr/benefits/affiliate-channel-t","content_hash":"h","detail_links":["https://www.lge.co.kr/benefits/exhibitions/detail-PE07777001"]}');
  assert (select source_id from url_queue where url = 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07777001') = 'lge_benefits_hub', 'detail link enqueued';
  assert (select priority from url_queue where url = 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07777001') = 2, 'detail link priority';
  raise notice 'ALL 008 SCENARIO ASSERTIONS PASSED';
end $$;

-- 009: 자동 등록
do $$
declare v bigint; old bigint;
begin
  perform save_extraction(jsonb_build_object('url','https://www.lge.co.kr/benefits/exhibitions/detail-PE07777001','content_hash','z1','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object('program_id','ap_prog','decision','AUTO','reason','x','title','A','category','SINGLE','acquisition_type','DIRECT_ONLINE','valid_until','2099-12-31',
      'payload', jsonb_build_object('title','A'),'rules','{}'::jsonb,'evidence','[]'::jsonb))));
  -- AUTO 결정은 save_extraction 이 행을 돌려주지 않으므로 직접 찾는다
  select id into old from benefit_versions where program_id = 'ap_prog' and status = 'ACTIVE';
  select version_id into v from save_extraction(jsonb_build_object('url','https://www.lge.co.kr/benefits/exhibitions/detail-PE07777001','content_hash','z2','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object('program_id','ap_prog','decision','REVIEW','reason','변경','title','A2','category','SINGLE','acquisition_type','DIRECT_ONLINE','valid_until','2099-12-31',
      'payload', jsonb_build_object('title','A2'),'rules','{}'::jsonb,'evidence','[]'::jsonb))));
  assert auto_publish(jsonb_build_array(jsonb_build_object('id', v, 'confidence', 'medium', 'reasons', '["대상 가전 규칙 추정"]'::jsonb))) = 1, 'auto publish';
  assert (select review_status || '/' || status from benefit_versions where id = v) = 'AUTO/ACTIVE', 'published';
  assert (select payload->>'confidence' from benefit_versions where id = v) = 'medium', 'confidence stored';
  assert (select status from benefit_versions where id = old) = 'EXPIRED', 'previous replaced';
  assert auto_publish(jsonb_build_array(jsonb_build_object('id', v, 'confidence', 'high'))) = 0, 'only pending';
  raise notice 'ALL 009 SCENARIO ASSERTIONS PASSED';
end $$;

-- 010: 검증 통과만 게시, 실패하면 내림
do $$
declare v bigint;
begin
  select version_id into v from save_extraction(jsonb_build_object('url','https://www.lge.co.kr/benefits/exhibitions/detail-PE08888001','content_hash','q1','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object('program_id','vf_prog','decision','REVIEW','reason','검증 대기','title','V','category','SINGLE','acquisition_type','DIRECT_ONLINE','valid_until','2099-12-31',
      'payload', jsonb_build_object('title','V'),'rules','{}'::jsonb,'evidence','[]'::jsonb))));
  perform apply_verification('[{"program_id":"vf_prog","verification":{"verified":true,"checks":[]}}]');
  assert (select review_status || '/' || status from benefit_versions where id = v) = 'AUTO/ACTIVE', 'verified published';
  perform apply_verification('[{"program_id":"vf_prog","verification":{"verified":false,"checks":[{"name":"기간","ok":false,"detail":"종료일 지남"}]}}]');
  assert (select review_status || '/' || status from benefit_versions where id = v) = 'PENDING/NEEDS_REVIEW', 'unverified withdrawn';
  assert (select review_reason from benefit_versions where id = v) like '검증 대기: 기간%', 'reason stored';
  update benefit_versions set review_status = 'APPROVED', status = 'ACTIVE' where id = v;
  perform apply_verification('[{"program_id":"vf_prog","verification":{"verified":false,"checks":[]}}]');
  assert (select review_status from benefit_versions where id = v) = 'APPROVED', 'human approval kept';
  raise notice 'ALL 010 SCENARIO ASSERTIONS PASSED';
end $$;

-- 011: 대상 가전은 확정값만
do $$
declare v bigint;
begin
  select version_id into v from save_extraction(jsonb_build_object('url','https://www.lge.co.kr/benefits/exhibitions/detail-PE09999001','content_hash','r1','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(jsonb_build_object('program_id','ng_prog','decision','REVIEW','reason','검증 대기','title','N','category','SINGLE','acquisition_type','DIRECT_ONLINE','valid_until','2099-12-31',
      'payload', jsonb_build_object('title','N','eligible_products','["WASHER"]'::jsonb,'eligible_products_source','rule'),'rules','{}'::jsonb,'evidence','[]'::jsonb))));
  perform apply_verification('[{"program_id":"ng_prog","verification":{"verified":false,"checks":[]}}]');
  assert not ((select payload from benefit_versions where id = v) ? 'eligible_products'), 'rule guess removed';
  perform apply_verification('[{"program_id":"ng_prog","verification":{"verified":true,"checks":[],"target_basis":"기획전 상품 목록","target_products":["TV","OTHER"]}}]');
  assert (select payload->'eligible_products' from benefit_versions where id = v) = '["TV"]'::jsonb, 'confirmed target set';
  assert (select payload->>'eligible_products_source' from benefit_versions where id = v) = 'verified', 'source verified';
  raise notice 'ALL 011 SCENARIO ASSERTIONS PASSED';
end $$;

-- 012: 규칙으로 읽은 카드 혜택은 어떤 결과(touch·defer 포함)에서도 저장, 상시 혜택은 24시간 안에 원문 재확인 없으면 내림
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07777001'; v bigint;
  item jsonb := jsonb_build_object('program_id','card_rule_x','decision','AUTO','reason','검증 통과: 자동 게시(규칙 추출)','title','카드 결제일 할인 7%',
    'category','PAYMENT','acquisition_type','DIRECT_ONLINE','valid_until',null,
    'payload', jsonb_build_object('title','카드 결제일 할인 7%','parsed_by','rule','verification', jsonb_build_object('verified',true,'seen_at', now()::text)),
    'rules','{}'::jsonb,'evidence','[]'::jsonb);
  ver jsonb := jsonb_build_array(jsonb_build_object('program_id','card_rule_x','verification', jsonb_build_object('verified',true,'checks','[]'::jsonb,'seen_at', now()::text)));
begin
  insert into url_queue (url, source_id, next_fetch_at) values (u, (select id from sources order by id limit 1), now() + interval '14 days') on conflict (url) do nothing;
  perform * from apply_page_result(jsonb_build_object('action','touch','url',u,'content_hash','c1','rule_items', jsonb_build_array(item),'verify', ver));
  select id into v from benefit_versions where program_id = 'card_rule_x';
  assert (select review_status || '/' || status from benefit_versions where id = v) = 'AUTO/ACTIVE', 'rule item saved on touch';
  assert (select source_url from benefit_programs where id = 'card_rule_x') = u, 'program linked to page';
  assert (select next_fetch_at from url_queue where url = u) <= now() + interval '20 hours', 'page with always-on benefit refetched within 20h';
  perform * from apply_page_result(jsonb_build_object('action','defer','url',u,'trust','OFFICIAL','rule_items', jsonb_build_array(item || '{"decision":"UNCHANGED"}'::jsonb),'verify', ver));
  assert (select count(*) from benefit_versions where program_id = 'card_rule_x') = 1, 'unchanged adds no version';
  -- defer·retry·fail 결과에는 content_hash·trust 가 없을 수 있다 → 그래도 저장
  perform * from apply_page_result(jsonb_build_object('action','defer','url',u,'rule_items', jsonb_build_array(item || '{"program_id":"card_rule_y","decision":"REVIEW"}'::jsonb)));
  perform * from apply_page_result(jsonb_build_object('action','fail','url',u,'error','x','rule_items', jsonb_build_array(item || '{"program_id":"card_rule_z","decision":"REVIEW"}'::jsonb)));
  assert (select count(*) from benefit_versions where program_id in ('card_rule_y','card_rule_z')) = 2, 'saved without hash/trust';
  update benefit_versions set payload = jsonb_set(payload, '{verification,seen_at}', to_jsonb((now() - interval '25 hours')::text)) where id = v;
  perform sweep_expiry();
  assert (select review_status || '/' || status from benefit_versions where id = v) = 'PENDING/NEEDS_REVIEW', 'stale always-on withdrawn';
  assert (select review_reason from benefit_versions where id = v) like '%24시간%', 'reason says 24h';
  raise notice 'ALL 012 SCENARIO ASSERTIONS PASSED';
end $$;

-- 013: 사람 확인 라벨 (맞음/틀림) → 정확도
do $$
declare v bigint;
begin
  select id into v from benefit_versions where program_id = 'card_rule_x' order by id desc limit 1;
  assert (select ok from add_qa_label(v, 'correct', null)), 'label saved';
  assert not (select ok from add_qa_label(v, 'maybe', null)), 'bad label refused';
  assert not (select ok from add_qa_label(-1, 'wrong', null)), 'unknown version refused';
  perform add_qa_label(v, 'wrong', '한도가 다름');
  assert (select label from qa_latest where version_id = v) = 'wrong', 'latest label wins';
  assert (select note from qa_latest where version_id = v) = '한도가 다름', 'note kept';
  raise notice 'ALL 013 SCENARIO ASSERTIONS PASSED';
end $$;

-- 014: 상품 상세 번들 짝 제품 저장 + 번들 할인 모델의 상세 페이지 대기열 등록
do $$
declare ex text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE06666001'; pdp text := 'https://www.lge.co.kr/refrigerators/d646mee021';
begin
  insert into url_queue (url, source_id) values (ex, (select id from sources order by id limit 1)) on conflict (url) do nothing;
  perform * from apply_page_result(jsonb_build_object('action','touch','url',ex,'content_hash','e1',
    'products', jsonb_build_array(jsonb_build_object('model_code','D646MEE021','selling_price',3170000,'bundle_discount_amount',634000,'flags', jsonb_build_object('url','/refrigerators/d646mee021')),
                                  jsonb_build_object('model_code','A1','selling_price',100,'bundle_discount_amount',0,'flags', jsonb_build_object('url','/tvs/a1')))));
  assert (select source_id from url_queue where url = pdp) = 'lge_pdp', 'pdp of bundle model queued';
  assert not exists (select 1 from url_queue where url = 'https://www.lge.co.kr/tvs/a1'), 'no pdp for models without bundle discount';
  perform * from apply_page_result(jsonb_build_object('action','touch','url',pdp,'content_hash','p1','bundle_pairs', jsonb_build_array(
    jsonb_build_object('main_model','D646MEE021','main_discount',317000,'main_quote','317,000원번들할인 적용됨','partner_model','Z386MEE221','partner_discount',250800,'partner_price',1839200,'partner_quote','250,800원번들할인 적용됨','url',pdp))));
  assert (select main_discount + partner_discount from bundle_pairs where main_model = 'D646MEE021' and partner_model = 'Z386MEE221') = 567800, 'pair saved';
  -- 다시 읽었는데 짝이 사라졌으면 지운다
  perform * from apply_page_result(jsonb_build_object('action','touch','url',pdp,'content_hash','p2','bundle_pairs','[]'::jsonb));
  assert not exists (select 1 from bundle_pairs where url = pdp), 'pairs replaced per page';
  raise notice 'ALL 014 SCENARIO ASSERTIONS PASSED';
end $$;

-- 015: 틀림 라벨의 오류 유형
do $$
declare v bigint;
begin
  select id into v from benefit_versions where program_id = 'card_rule_x' order by id desc limit 1;
  assert (select ok from add_qa_label(v, 'wrong', '한도 다름', 'amount')), 'typed label saved';
  assert (select error_type from qa_latest where version_id = v) = 'amount', 'type kept';
  assert not (select ok from add_qa_label(v, 'wrong', null, 'nonsense')), 'bad type refused';
  perform add_qa_label(v, 'wrong', null, null);
  assert (select error_type from qa_latest where version_id = v) = 'other', 'wrong without type is other';
  assert (select ok from add_qa_label(v, 'correct', null)), 'correct needs no type';
  raise notice 'ALL 015 SCENARIO ASSERTIONS PASSED';
end $$;

-- 016: 본품 번들가 저장
do $$
declare pdp text := 'https://www.lge.co.kr/kimchi-refrigerators/z386mee221';
begin
  perform save_bundle_pairs(pdp, jsonb_build_array(jsonb_build_object('main_model','Z386MEE221','main_price',1776500,'main_discount',313500,'main_quote','313,500원번들할인 적용됨',
    'partner_model','D646MEE021','partner_price',2599400,'partner_discount',570600,'partner_quote','570,600원번들할인 적용됨')));
  assert (select main_price + partner_price from bundle_pairs where main_model = 'Z386MEE221' and partner_model = 'D646MEE021') = 4375900, 'bundle prices kept';
  raise notice 'ALL 016 SCENARIO ASSERTIONS PASSED';
end $$;

-- 017: 수집 신뢰성 — 새 분류(PROMOTION) 저장, 프로그램 분류 동기화, 게시 뷰 신선도(원문 확인 시각), 게시 페이지 우선 수집, 수집 상태
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07017001'; u2 text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07017002';
  v bigint; h jsonb;
  item jsonb := jsonb_build_object('program_id','promo_017','decision','AUTO','reason','검증 통과','title','회원 쿠폰','category','PROMOTION','acquisition_type','DIRECT_ONLINE',
    'valid_until', to_char(now() + interval '10 days', 'YYYY-MM-DD'),
    'payload', jsonb_build_object('title','회원 쿠폰','category','PROMOTION','verification', jsonb_build_object('verified',true,'seen_at', now()::text)),
    'rules','{}'::jsonb,'evidence','[]'::jsonb);
begin
  insert into url_queue (url, source_id) values (u, (select id from sources order by id limit 1)), (u2, (select id from sources order by id limit 1)) on conflict (url) do nothing;
  -- 1) 새 혜택이 PROMOTION 이어도 저장된다 (예전엔 분류 제약에 걸려 페이지 저장 전체가 실패)
  perform * from apply_page_result(jsonb_build_object('action','save','url',u,'content_hash','h1','trust','OFFICIAL','page_status','ACTIVE','items', jsonb_build_array(item)));
  assert (select category from benefit_programs where id = 'promo_017') = 'PROMOTION', 'promotion program saved';
  select id into v from benefit_versions where program_id = 'promo_017' order by id desc limit 1;
  assert exists (select 1 from published_benefits where version_id = v and category = 'PROMOTION'), 'fresh dated benefit published';
  -- 2) 분류가 바뀐 새 버전이 오면 프로그램 분류도 따라간다
  perform * from apply_page_result(jsonb_build_object('action','save','url',u,'content_hash','h2','trust','OFFICIAL','page_status','ACTIVE',
    'items', jsonb_build_array(item || jsonb_build_object('category','SINGLE','payload', (item->'payload') || '{"category":"SINGLE","title":"회원 쿠폰 2"}'::jsonb))));
  assert (select category from benefit_programs where id = 'promo_017') = 'SINGLE', 'program category follows latest version';
  select id into v from benefit_versions where program_id = 'promo_017' order by id desc limit 1;
  -- 3) 게시 뷰는 원문 확인이 오래된 혜택을 내보내지 않는다 (종료일 있음: 48시간, 상시: 24시간) — 파이프라인이 멈춰도 안전
  update benefit_versions set payload = jsonb_set(payload, '{verification,seen_at}', to_jsonb((now() - interval '49 hours')::text)) where id = v;
  assert not exists (select 1 from published_benefits where version_id = v), 'stale dated benefit hidden by view';
  update benefit_versions set payload = jsonb_set(payload, '{verification,seen_at}', to_jsonb((now() - interval '47 hours')::text)) where id = v;
  assert exists (select 1 from published_benefits where version_id = v and seen_at is not null), 'dated benefit within 48h shown with seen_at';
  update benefit_versions set valid_until = (now() at time zone 'Asia/Seoul')::date - 1 where id = v;
  assert not exists (select 1 from published_benefits where version_id = v), 'ended benefit hidden even before sweep';
  update benefit_versions set valid_until = (now() at time zone 'Asia/Seoul')::date + 10 where id = v;
  -- 4) 만료 처리: 종료일 있는 혜택도 48시간 넘게 원문 확인이 없으면 내린다
  update benefit_versions set payload = jsonb_set(payload, '{verification,seen_at}', to_jsonb((now() - interval '49 hours')::text)) where id = v;
  perform sweep_expiry();
  assert (select review_status || '/' || status from benefit_versions where id = v) = 'PENDING/NEEDS_REVIEW', 'stale dated withdrawn by sweep';
  assert (select review_reason from benefit_versions where id = v) like '%48시간%', 'reason says 48h';
  -- 5) 게시 중이거나 '원문 일치'로 내린 혜택이 있는 페이지는 20시간 안에 다시 수집
  update benefit_versions set review_status = 'AUTO', status = 'ACTIVE', payload = jsonb_set(payload, '{verification,seen_at}', to_jsonb(now()::text)) where id = v;
  update url_queue set last_fetched_at = now(), next_fetch_at = now() + interval '14 days' where url = u;
  perform sweep_expiry();
  assert (select next_fetch_at from url_queue where url = u) <= now() + interval '20 hours', 'published page refetched within 20h';
  update benefit_versions set review_status = 'PENDING', status = 'NEEDS_REVIEW', review_reason = '검증 대기: 원문 일치(근거 인용이 지금 페이지에 없음)' where id = v;
  update url_queue set next_fetch_at = now() + interval '14 days' where url = u;
  perform sweep_expiry();
  assert (select next_fetch_at from url_queue where url = u) <= now() + interval '20 hours', 'page withdrawn by quote check refetched within 20h';
  update benefit_versions set review_status = 'AUTO', status = 'ACTIVE' where id = v;
  -- 6) 같은 우선순위면 게시 혜택이 있는 페이지를 먼저 가져간다 (LLM 예산이 그 페이지에 먼저 쓰이게)
  update url_queue set next_fetch_at = now() + interval '30 days' where status <> 'processing';
  update url_queue set status = 'done', attempts = 0, priority = 2, next_fetch_at = now() - interval '1 minute' where url = u;
  update url_queue set status = 'done', attempts = 0, priority = 2, next_fetch_at = now() - interval '2 minutes' where url = u2;
  assert (select url from claim_queue(1)) = u, 'published page claimed first';
  update url_queue set status = 'done', locked_at = null where url in (u, u2);
  -- 7) 수집 상태 요약 (Slack 없이도 현황 페이지·외부 API 에서 확인)
  update url_queue set attempts = 5, status = 'error' where url = u2;
  h := collection_health();
  assert h ? 'last_success_at' and h ? 'errors_24h' and h ? 'overdue_pages' and h ? 'deferred_pages' and h ? 'tokens_today' and h ? 'published', 'health keys';
  assert (h->>'stuck_pages')::int >= 1, 'abandoned page counted as stuck';
  assert h->>'status' = 'warn', 'stuck page makes status warn';
  raise notice 'ALL 017 SCENARIO ASSERTIONS PASSED';
end $$;

-- 018: 수집 상태 알림 — 상태가 바뀔 때(정상↔확인 필요)와 확인 필요가 6시간 넘게 이어질 때만 알림 1건
do $$
declare n int;
begin
  delete from health_alert_state;
  update url_queue set attempts = 0, status = 'done' where attempts >= 5;
  update url_queue set next_fetch_at = now() + interval '1 day' where next_fetch_at < now() - interval '6 hours';
  assert (select count(*) from health_alert()) = 0, 'first check ok: no alert';
  assert (select count(*) from health_alert()) = 0, 'still ok: no alert';
  update url_queue set attempts = 5, status = 'error' where url = (select url from url_queue order by url limit 1);
  assert (select alert_status || '/' || prev_status from health_alert()) = 'warn/ok', 'ok -> warn alerts once';
  assert (select count(*) from health_alert()) = 0, 'warn again within 6h: no repeat';
  update health_alert_state set alerted_at = now() - interval '7 hours';
  assert (select alert_status || '/' || prev_status from health_alert()) = 'warn/warn', 'still warn after 6h: reminder';
  update url_queue set attempts = 0, status = 'done' where attempts >= 5;
  select count(*) into n from health_alert() where alert_status = 'ok' and prev_status = 'warn' and health ? 'stuck_pages';
  assert n = 1, 'recovery alerts once with health';
  raise notice 'ALL 018 SCENARIO ASSERTIONS PASSED';
end $$;

-- 019: 예산으로 미룬(defer) 페이지는 last_fetched_at 이 그대로라, 20시간 재수집 규칙이 매 실행마다 다시 가져가게 만들면 안 된다
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07019001';
  item jsonb := jsonb_build_object('program_id','defer_019','decision','AUTO','reason','검증 통과','title','쿠폰','category','SINGLE','acquisition_type','DIRECT_ONLINE',
    'valid_until', to_char(now() + interval '10 days', 'YYYY-MM-DD'),
    'payload', jsonb_build_object('title','쿠폰','category','SINGLE','verification', jsonb_build_object('verified',true,'seen_at', now()::text)),
    'rules','{}'::jsonb,'evidence','[]'::jsonb);
begin
  insert into url_queue (url, source_id) values (u, (select id from sources order by id limit 1)) on conflict (url) do nothing;
  perform * from apply_page_result(jsonb_build_object('action','save','url',u,'content_hash','h1','trust','OFFICIAL','page_status','ACTIVE','items', jsonb_build_array(item)));
  update url_queue set last_fetched_at = now() - interval '2 days' where url = u;   -- 이틀 전 마지막 추출
  perform * from apply_page_result(jsonb_build_object('action','defer','url',u,'content_hash','h2','trust','OFFICIAL'));  -- 방금 렌더했지만 예산으로 미룸
  perform sweep_expiry();
  assert (select next_fetch_at from url_queue where url = u) > now() + interval '1 hour', 'deferred page not re-claimed right away';
  raise notice 'ALL 019 SCENARIO ASSERTIONS PASSED';
end $$;

-- 020: 규칙·지시가 바뀌면 저장 데이터에도 자동 반영 — 다시 읽을 때 계산한 규칙 경고 저장, LLM 추출 지시 버전 저장·전달
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07020001'; v bigint;
  item jsonb := jsonb_build_object('program_id','ver_020','decision','REVIEW','reason','검증 대기','title','쿠폰','category','SINGLE','acquisition_type','DIRECT_ONLINE',
    'valid_until', to_char(now() + interval '10 days', 'YYYY-MM-DD'),
    'payload', jsonb_build_object('title','쿠폰','category','SINGLE','lint_warnings', jsonb_build_array('대상 가전이 비어 있음')),
    'rules','{}'::jsonb,'evidence','[]'::jsonb);
begin
  insert into url_queue (url, source_id) values (u, (select id from sources order by id limit 1)) on conflict (url) do nothing;
  perform * from apply_page_result(jsonb_build_object('action','save','url',u,'content_hash','h1','trust','OFFICIAL','page_status','ACTIVE',
    'usage', jsonb_build_object('total_tokens', 1000), 'extract_version', 'v1', 'items', jsonb_build_array(item)));
  assert (select extract_version from url_queue where url = u) = 'v1', 'extract version saved';
  update url_queue set status = 'done', next_fetch_at = now() + interval '30 days' where status <> 'processing';
  update url_queue set next_fetch_at = now() - interval '1 minute' where url = u;
  assert (select extract_version from claim_queue(1)) = 'v1', 'claim returns extract version';
  -- 다시 읽을 때 지금 규칙으로 계산한 경고를 저장 (대상 확정 뒤 '대상 가전이 비어 있음' 이 사라짐)
  perform apply_verification(jsonb_build_array(jsonb_build_object('program_id','ver_020','lint_warnings','[]'::jsonb,
    'verification', jsonb_build_object('verified', false, 'checks', '[]'::jsonb))));
  select id into v from benefit_versions where program_id = 'ver_020' order by id desc limit 1;
  assert (select payload->'lint_warnings' from benefit_versions where id = v) = '[]'::jsonb, 'relinted warnings saved';
  -- 경고를 안 보내면(예전 결과) 그대로 둔다
  perform apply_verification(jsonb_build_array(jsonb_build_object('program_id','ver_020','verification', jsonb_build_object('verified', false, 'checks', '[]'::jsonb))));
  assert (select payload->'lint_warnings' from benefit_versions where id = v) = '[]'::jsonb, 'warnings kept when not sent';
  update url_queue set status = 'done', locked_at = null where url = u;
  raise notice 'ALL 020 SCENARIO ASSERTIONS PASSED';
end $$;

-- 021: LLM 크레딧 소진은 페이지 실패가 아니다 — 미룸(attempts 그대로) + 수집 상태 '확인 필요'(llm_billing)
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07021001';
begin
  update url_queue set attempts = 0, status = 'done' where attempts >= 5;
  update url_queue set next_fetch_at = now() + interval '1 day' where next_fetch_at < now() - interval '6 hours';
  insert into url_queue (url, source_id) values (u, (select id from sources order by id limit 1)) on conflict (url) do nothing;
  perform * from apply_page_result(jsonb_build_object('action','defer','url',u,'skip_reason','llm_billing','error','LLM: credit_balance_exhausted'));
  assert (select attempts from url_queue where url = u) = 0, 'billing error not counted as page failure';
  assert (select next_fetch_at from url_queue where url = u) > now(), 'deferred';
  assert (collection_health()->>'llm_billing')::boolean, 'billing problem flagged';
  assert collection_health()->>'status' = 'warn', 'billing problem makes status warn';
  -- 크레딧을 채워 다음 LLM 추출이 되면 풀린다
  perform * from apply_page_result(jsonb_build_object('action','touch','url',u,'content_hash','h','usage', jsonb_build_object('total_tokens', 10)));
  assert not (collection_health()->>'llm_billing')::boolean, 'cleared after a successful LLM call';
  raise notice 'ALL 021 SCENARIO ASSERTIONS PASSED';
end $$;

-- 022: 발견 결과 기록 — 발견 0건·허브 실패·30시간 넘게 안 돎은 수집 상태 '확인 필요'
do $$
begin
  update url_queue set attempts = 0, status = 'done' where attempts >= 5;
  update url_queue set next_fetch_at = now() + interval '1 day' where next_fetch_at < now() - interval '6 hours';
  perform * from apply_page_result(jsonb_build_object('action','touch','url',(select url from url_queue order by url limit 1),'content_hash','h','usage', jsonb_build_object('total_tokens', 10)));
  assert collection_health()->>'status' = 'ok', 'precondition ok';
  perform log_discovery(jsonb_build_object('hubs',5,'found',0,'failed','[]'::jsonb,'empty_hubs', jsonb_build_array('lge_newsroom_hub'),'inserted',0,'seen',0,'disappeared',0));
  assert collection_health()->>'discover_problem' = 'no_links', 'zero links flagged';
  assert collection_health()->>'status' = 'warn', 'zero links makes status warn';
  assert (select not ok from crawl_runs where workflow = 'discover' order by id desc limit 1), 'zero-link discovery logged as failure';
  perform log_discovery(jsonb_build_object('hubs',5,'found',60,'failed', jsonb_build_array('bs_event_hub: status 500'),'empty_hubs','[]'::jsonb));
  assert collection_health()->>'discover_problem' = 'hub_failed', 'failed hub flagged';
  perform log_discovery(jsonb_build_object('hubs',5,'found',69,'failed','[]'::jsonb,'empty_hubs','[]'::jsonb,'inserted',3,'seen',66,'disappeared',0));
  assert collection_health()->>'discover_problem' is null and collection_health()->>'status' = 'ok', 'healthy discovery ok';
  assert (collection_health()->>'discover_found')::int = 69, 'found count exposed';
  update crawl_runs set created_at = now() - interval '31 hours' where id = (select max(id) from crawl_runs where workflow = 'discover');
  assert collection_health()->>'discover_problem' = 'stale', 'no discovery for 30h flagged';
  delete from crawl_runs where workflow = 'discover';
  raise notice 'ALL 022 SCENARIO ASSERTIONS PASSED';
end $$;

-- 023: 게시 혜택이 있는 페이지는 마지막 렌더부터 6시간 안에 다시 확인 (사이트 변경이 고객 데이터에 늦게 반영되지 않게)
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07023001';
  item jsonb := jsonb_build_object('program_id','fresh_023','decision','AUTO','reason','검증 통과','title','쿠폰','category','SINGLE','acquisition_type','DIRECT_ONLINE',
    'valid_until', to_char(now() + interval '10 days', 'YYYY-MM-DD'),
    'payload', jsonb_build_object('title','쿠폰','category','SINGLE','verification', jsonb_build_object('verified',true,'seen_at', now()::text)),
    'rules','{}'::jsonb,'evidence','[]'::jsonb);
begin
  insert into url_queue (url, source_id) values (u, (select id from sources order by id limit 1)) on conflict (url) do nothing;
  perform * from apply_page_result(jsonb_build_object('action','save','url',u,'content_hash','h1','trust','OFFICIAL','page_status','ACTIVE','items', jsonb_build_array(item)));
  update crawl_runs set created_at = now() - interval '7 hours' where url = u;
  update url_queue set last_fetched_at = now() - interval '7 hours', next_fetch_at = now() + interval '13 hours' where url = u;
  perform sweep_expiry();
  assert (select next_fetch_at from url_queue where url = u) <= now() - interval '50 minutes', 'published page re-checked 6h after last render';
  update url_queue set next_fetch_at = now() + interval '1 day' where url = u;
  raise notice 'ALL 023 SCENARIO ASSERTIONS PASSED';
end $$;

-- 024: 다시 읽을 때 제목에만 있던 값을 원문으로 확인해 채우면(filled) 저장된 혜택에도 값·근거를 넣는다
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE07024001'; v bigint;
  item jsonb := jsonb_build_object('program_id','fill_024','decision','REVIEW','reason','검증 대기','title','포토리뷰 3만P 증정','category','PROMOTION','acquisition_type','DIRECT_ONLINE',
    'valid_until', to_char(now() + interval '10 days', 'YYYY-MM-DD'),
    'payload', jsonb_build_object('title','포토리뷰 3만P 증정','category','PROMOTION','max_benefit_amount', null),
    'rules','{}'::jsonb,'evidence', jsonb_build_array(jsonb_build_object('field','valid_until','quote','11.30','ok',true)));
begin
  insert into url_queue (url, source_id) values (u, (select id from sources order by id limit 1)) on conflict (url) do nothing;
  perform * from apply_page_result(jsonb_build_object('action','save','url',u,'content_hash','h1','trust','OFFICIAL','page_status','ACTIVE','items', jsonb_build_array(item)));
  perform apply_verification(jsonb_build_array(jsonb_build_object('program_id','fill_024',
    'verification', jsonb_build_object('verified', false, 'checks', '[]'::jsonb),
    'filled', jsonb_build_object('fields', jsonb_build_object('max_benefit_amount', 30000),
                                 'evidence', jsonb_build_array(jsonb_build_object('field','max_benefit_amount','value',30000,'quote','최대 3만P','ok',true,'source','title'))))));
  select id into v from benefit_versions where program_id = 'fill_024' order by id desc limit 1;
  assert (select (payload->>'max_benefit_amount')::int from benefit_versions where id = v) = 30000, 'filled value saved';
  assert (select count(*) from benefit_versions, jsonb_array_elements(evidence) e where id = v and e->>'field' = 'max_benefit_amount' and e->>'quote' = '최대 3만P') = 1, 'filled evidence saved';
  assert (select count(*) from benefit_versions, jsonb_array_elements(evidence) e where id = v and e->>'field' = 'valid_until') = 1, 'other evidence kept';
  raise notice 'ALL 024 SCENARIO ASSERTIONS PASSED';
end $$;

-- 025: 발견이 실패한 허브만 15분 뒤 다시 시도 (최대 3번, 성공하면 멈춤)
do $$
begin
  delete from crawl_runs where workflow = 'discover';
  assert (select count(*) from retry_hubs()) = 0, 'no discovery yet: nothing to retry';
  perform log_discovery(jsonb_build_object('hubs',5,'found',30,'failed', jsonb_build_array('lge_live_hub: status undefined','bs_event_hub: {"message":"socket hang up"}'),'empty_hubs', jsonb_build_array('lge_newsroom_hub')));
  assert (select array_agg(id order by id) from retry_hubs()) = array['bs_event_hub','lge_live_hub','lge_newsroom_hub'], 'failed and empty hubs retried';
  perform log_discovery(jsonb_build_object('retry',true,'hubs',3,'found',10,'failed', jsonb_build_array('lge_live_hub: status 500'),'empty_hubs','[]'::jsonb));
  assert (select array_agg(id) from retry_hubs()) = array['lge_live_hub'], 'only still-failing hub retried';
  perform log_discovery(jsonb_build_object('retry',true,'hubs',1,'found',0,'failed', jsonb_build_array('lge_live_hub: status 500'),'empty_hubs','[]'::jsonb));
  perform log_discovery(jsonb_build_object('retry',true,'hubs',1,'found',0,'failed', jsonb_build_array('lge_live_hub: status 500'),'empty_hubs','[]'::jsonb));
  assert (select count(*) from retry_hubs()) = 0, 'gives up after 3 retries';
  perform log_discovery(jsonb_build_object('hubs',5,'found',60,'failed', jsonb_build_array('lge_live_hub: status 500'),'empty_hubs','[]'::jsonb));
  assert (select count(*) from retry_hubs()) = 1, 'new scheduled run resets retry count';
  perform log_discovery(jsonb_build_object('retry',true,'hubs',1,'found',12,'failed','[]'::jsonb,'empty_hubs','[]'::jsonb));
  assert (select count(*) from retry_hubs()) = 0, 'successful retry stops retries';
  delete from crawl_runs where workflow = 'discover';
  raise notice 'ALL 025 SCENARIO ASSERTIONS PASSED';
end $$;

-- 026: 이벤트 상세(EV) 링크도 발견, 월·반월 출처는 매월 1일 02시(KST) 이후 한 번 다시 읽음 (카드·결제 혜택이 월초에 바뀜)
do $$
declare card text := (select url from sources where id = 'lge_card');
  weekly text := (select url from sources where id = 'lge_affiliate_channel');
  ms timestamptz := date_trunc('month', now() at time zone 'Asia/Seoul') at time zone 'Asia/Seoul';
begin
  assert 'https://www.lge.co.kr/benefits/event/detail-EV00008791' ~ (select link_pattern from sources where id = 'lge_benefits_hub'), 'event detail links discovered';
  assert 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00360001' ~ (select link_pattern from sources where id = 'lge_benefits_hub'), 'exhibition links still discovered';
  insert into url_queue (url, source_id, status) values (card, 'lge_card', 'done'), (weekly, 'lge_affiliate_channel', 'done') on conflict (url) do nothing;
  update url_queue set last_fetched_at = ms - interval '3 days', next_fetch_at = now() + interval '10 days' where url in (card, weekly);
  perform sweep_expiry();
  if now() >= ms + interval '2 hours' then
    assert (select next_fetch_at <= now() from url_queue where url = card), 'monthly source re-read after month start';
  else
    raise notice '026: 월초 2시간 안이라 재수집 확인은 건너뜀';
  end if;
  assert (select next_fetch_at > now() + interval '9 days' from url_queue where url = weekly), 'weekly source untouched';
  update url_queue set last_fetched_at = now(), next_fetch_at = now() + interval '10 days' where url = card;
  perform sweep_expiry();
  assert (select next_fetch_at > now() + interval '9 days' from url_queue where url = card), 'only once per month';
  raise notice 'ALL 026 SCENARIO ASSERTIONS PASSED';
end $$;

-- 027: 이미지 판독문 저장 → 다음 수집 때 claim_queue 가 돌려준다
do $$
declare u text := 'https://bestshop.lge.co.kr/event/detail/EV02700001'; r record;
begin
  insert into url_queue (url, source_id) values (u, 'bs_event_hub') on conflict (url) do nothing;
  perform with_image_text(jsonb_build_object('url', u, 'image_text', '최대 30만원 할인 쿠폰', 'image_hash', 'img1'));
  assert (select image_text = '최대 30만원 할인 쿠폰' and image_hash = 'img1' from url_queue where url = u), 'transcript saved';
  perform with_image_text(jsonb_build_object('url', u, 'action', 'touch'));
  assert (select image_hash = 'img1' from url_queue where url = u), 'results without image_hash keep the saved transcript';
  update url_queue set status = 'pending', next_fetch_at = now() - interval '1 minute', priority = -100 where url = u;
  select * into r from claim_queue(50) c where c.url = u;
  assert r.image_text = '최대 30만원 할인 쿠폰' and r.image_hash = 'img1', 'claim_queue returns the transcript';
  delete from url_queue where url = u;
  raise notice 'ALL 027 SCENARIO ASSERTIONS PASSED';
end $$;

-- 028: claim_queue 가 stored_products 를 반환하고, apply_verification 이 '중복' 항목을 REJECTED 정리한다
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE02800001'; r record;
begin
  insert into url_queue (url, source_id, status, next_fetch_at, priority)
  values (u, 'lge_benefits_hub', 'pending', now() - interval '1 minute', -100)
  on conflict (url) do update set status = 'pending', next_fetch_at = now() - interval '1 minute', priority = -100;
  insert into page_products (url, model_code, display_name, category, product, seen_at)
  values (u, 'M028TEST1', 'LG 냉장고 테스트', 'refrigerators', 'REFRIGERATOR', now())
  on conflict (url, model_code) do update set seen_at = now();
  select * into r from claim_queue(50) c where c.url = u;
  assert jsonb_array_length(r.stored_products) = 1, 'claim_queue returns stored_products';

  insert into benefit_programs (id, source_url, title, category, acquisition_type)
  values ('dup_028', u, '중복 테스트', 'PAYMENT', 'DIRECT_ONLINE') on conflict (id) do nothing;
  insert into benefit_versions (program_id, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('dup_028', '{"title":"중복 테스트"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h28', 'NEEDS_REVIEW', 'PENDING');
  perform apply_verification(jsonb_build_array(jsonb_build_object(
    'program_id', 'dup_028',
    'verification', jsonb_build_object('verified', false, 'checks', jsonb_build_array(jsonb_build_object('name', '중복', 'ok', false, 'detail', '규칙으로 읽은 같은 카드 혜택으로 대체')))
  )));
  assert (select status = 'REJECTED' and review_status = 'REJECTED' from benefit_versions where program_id = 'dup_028' order by id desc limit 1),
    'duplicate replaced benefit auto-rejected';
  delete from benefit_versions where program_id = 'dup_028';
  delete from benefit_programs where id = 'dup_028';
  delete from page_products where url = u;
  delete from url_queue where url = u;
  raise notice 'ALL 028 SCENARIO ASSERTIONS PASSED';
end $$;

-- 029: sweep_expiry 가 종료일 지난 NEEDS_REVIEW 를 만료시키고, collection_health().waiting_verification 은 최신 버전만 센다
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE02900001'; prev_w int;
begin
  prev_w := (collection_health()->>'waiting_verification')::int;
  insert into benefit_programs (id, source_url, title, category, acquisition_type)
  values ('exp_029', u, '만료 대기 테스트', 'PROMOTION', 'DIRECT_ONLINE') on conflict (id) do nothing;
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('exp_029', '2020-01-01', '{"title":"만료 대기 테스트"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h29a', 'NEEDS_REVIEW', 'PENDING');
  assert (collection_health()->>'waiting_verification')::int = prev_w + 1, 'waiting counts active NEEDS_REVIEW';
  -- 최신 버전이 ACTIVE 로 바뀌면 옛 NEEDS_REVIEW 가 남아 있어도 waiting_verification 에 포함되지 않는다
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('exp_029', '2099-12-31', '{"title":"만료 대기 테스트"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h29b', 'ACTIVE', 'AUTO');
  assert (collection_health()->>'waiting_verification')::int = prev_w, 'waiting ignores ghost older pending versions';
  update benefit_versions set valid_until = '2020-01-01', status = 'NEEDS_REVIEW', review_status = 'PENDING'
   where program_id = 'exp_029' and content_hash = 'h29b';
  perform sweep_expiry();
  assert (select status = 'EXPIRED' from benefit_versions where program_id = 'exp_029' and content_hash = 'h29b'), 'sweep_expiry expires past NEEDS_REVIEW';
  delete from benefit_versions where program_id = 'exp_029';
  delete from benefit_programs where id = 'exp_029';
  raise notice 'ALL 029 SCENARIO ASSERTIONS PASSED';
end $$;

-- 030: apply_self_verification 이 NEEDS_REVIEW 항목을 APPROVE / REJECT / EXPIRE 로 전환한다
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE03000001';
  v_app bigint; v_rej bigint; v_exp bigint; res jsonb;
begin
  insert into benefit_programs (id, source_url, title, category, acquisition_type) values
    ('sv_app', u, '자체검증 승인', 'PAYMENT', 'DIRECT_ONLINE'),
    ('sv_rej', u, '자체검증 제외', 'PROMOTION', 'DIRECT_ONLINE'),
    ('sv_exp', u, '자체검증 만료', 'PROMOTION', 'DIRECT_ONLINE')
  on conflict (id) do nothing;
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_app', '2099-12-31', '{"title":"자체검증 승인","trap_warnings":["기존주의"]}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h30a', 'NEEDS_REVIEW', 'PENDING')
  returning id into v_app;
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_rej', '2099-12-31', '{"title":"자체검증 제외"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h30b', 'NEEDS_REVIEW', 'PENDING')
  returning id into v_rej;
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_exp', '2020-01-01', '{"title":"자체검증 만료"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h30c', 'NEEDS_REVIEW', 'PENDING')
  returning id into v_exp;

  res := apply_self_verification(jsonb_build_array(
    jsonb_build_object('version_id', v_app, 'program_id', 'sv_app', 'action', 'APPROVE', 'reason', '자체검증 통과(세부 조건 안내 병기)', 'self_verified', true, 'cautions', jsonb_build_array('확인 필요: 카드사 약관'), 'target_products', jsonb_build_array('TV'), 'target_basis', '자체검증(공식 페이지 명시 대상)'),
    jsonb_build_object('version_id', v_rej, 'program_id', 'sv_rej', 'action', 'REJECT', 'reason', '자체검증 제외: 할인 값 없음'),
    jsonb_build_object('version_id', v_exp, 'program_id', 'sv_exp', 'action', 'EXPIRE', 'reason', '자체검증 만료: 종료일 지남')
  ));
  assert (res->>'approved')::int = 1 and (res->>'rejected')::int = 1 and (res->>'expired')::int = 1, 'counts match';
  assert (select status = 'ACTIVE' and review_status = 'AUTO' and (payload->'verification'->>'self_verified')::boolean
             and payload->'trap_warnings' @> '["확인 필요: 카드사 약관"]'::jsonb and payload->'eligible_products' = '["TV"]'::jsonb
            from benefit_versions where id = v_app), 'approved payload updated';
  assert (select status = 'REJECTED' and review_status = 'REJECTED' from benefit_versions where id = v_rej), 'rejected row updated';
  assert (select status = 'EXPIRED' from benefit_versions where id = v_exp), 'expired row updated';

  delete from benefit_versions where program_id in ('sv_app', 'sv_rej', 'sv_exp');
  delete from benefit_programs where id in ('sv_app', 'sv_rej', 'sv_exp');
  raise notice 'ALL 030 SCENARIO ASSERTIONS PASSED';
end $$;

-- 031: apply_self_verification REJECT 시 같은 program_id 의 과거 NEEDS_REVIEW 를 함께 정리하고 ACTIVE 는 유지한다
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE03100001';
  v_old bigint; v_new bigint; res jsonb;
begin
  insert into benefit_programs (id, source_url, title, category, acquisition_type) values
    ('sv_031_rej', u, '중복 대기 정리', 'PAYMENT', 'DIRECT_ONLINE'),
    ('sv_031_act', u, '활성 유지', 'PAYMENT', 'DIRECT_ONLINE')
  on conflict (id) do nothing;
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_031_rej', '2099-12-31', '{"title":"과거 대기"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h31a', 'NEEDS_REVIEW', 'PENDING')
  returning id into v_old;
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_031_rej', '2099-12-31', '{"title":"최신 대기"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h31b', 'NEEDS_REVIEW', 'PENDING')
  returning id into v_new;
  insert into benefit_versions (program_id, valid_until, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_031_act', '2099-12-31', '{"title":"활성 유지"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h31c', 'ACTIVE', 'AUTO');

  res := apply_self_verification(jsonb_build_array(
    jsonb_build_object('version_id', v_new, 'program_id', 'sv_031_rej', 'action', 'REJECT', 'reason', '자체검증 제외: 구조화 할인·조건 값 누락')
  ));
  assert (res->>'rejected')::int = 1, 'rejected count is 1';
  assert (select status = 'REJECTED' from benefit_versions where id = v_new), 'latest NEEDS_REVIEW rejected';
  assert (select status = 'REJECTED' from benefit_versions where id = v_old), 'older NEEDS_REVIEW cleaned up';
  assert (select status = 'ACTIVE' from benefit_versions where program_id = 'sv_031_act'), 'other ACTIVE preserved';

  delete from benefit_versions where program_id in ('sv_031_rej', 'sv_031_act');
  delete from benefit_programs where id in ('sv_031_rej', 'sv_031_act');
  raise notice 'ALL 031 SCENARIO ASSERTIONS PASSED';
end $$;

-- 033: with_page_title 은 결과의 페이지 제목을 대기열에 남기고 결과를 그대로 돌려준다 (빈 제목은 기존 값 유지)
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE03300001';
declare res jsonb;
begin
  insert into url_queue (url) values (u) on conflict (url) do nothing;
  res := with_page_title(jsonb_build_object('url', u, 'page_title', 'LG 모니터 통합 기획전', 'action', 'touch'));
  assert res->>'action' = 'touch', 'returns input unchanged';
  assert (select page_title = 'LG 모니터 통합 기획전' from url_queue where url = u), 'title stored';
  perform with_page_title(jsonb_build_object('url', u, 'page_title', ''));
  assert (select page_title = 'LG 모니터 통합 기획전' from url_queue where url = u), 'empty title keeps old';
  delete from url_queue where url = u;
  raise notice 'ALL 033 SCENARIO ASSERTIONS PASSED';
end $$;

-- 034: 더 새 버전이 있는 옛 검증 대기는 정리, 다시 확인한 날짜는 날짜 칸에도
do $$
declare u text := 'https://www.lge.co.kr/benefits/exhibitions/detail-PE03400001';
declare v_old bigint; v_new bigint; v_d bigint;
begin
  insert into benefit_programs (id, source_url, title, category, acquisition_type) values
    ('sv_034_old', u, '이름 바뀐 혜택', 'PAYMENT', 'DIRECT_ONLINE'),
    ('sv_034_date', u, '날짜 되살림', 'PROMOTION', 'DIRECT_ONLINE')
  on conflict (id) do nothing;
  insert into benefit_versions (program_id, payload, rules, evidence, trust, content_hash, status, review_status, created_at)
  values ('sv_034_old', '{"title":"옛 대기"}'::jsonb, '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h34a', 'NEEDS_REVIEW', 'PENDING', now() - interval '2 days')
  returning id into v_old;
  insert into benefit_versions (program_id, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_034_old', jsonb_build_object('title', '새 게시', 'verification', jsonb_build_object('seen_at', now())), '{}'::jsonb, '[]'::jsonb, 'OFFICIAL', 'h34b', 'ACTIVE', 'AUTO')
  returning id into v_new;
  insert into benefit_versions (program_id, payload, rules, evidence, trust, content_hash, status, review_status)
  values ('sv_034_date', '{"title":"포토리뷰 3만P"}'::jsonb, '{}'::jsonb,
          '[{"field":"valid_until","value":"2099-12-31","quote":"x","ok":false,"why":"quote_not_in_page"}]'::jsonb, 'OFFICIAL', 'h34c', 'NEEDS_REVIEW', 'PENDING')
  returning id into v_d;

  perform sweep_expiry();
  assert (select status = 'REJECTED' and review_reason = '새 버전으로 대체' from benefit_versions where id = v_old), 'older pending retired';
  assert (select status = 'ACTIVE' from benefit_versions where id = v_new), 'newer active kept';
  assert (select status = 'NEEDS_REVIEW' from benefit_versions where id = v_d), 'latest pending kept';

  perform apply_verification(jsonb_build_array(jsonb_build_object('program_id', 'sv_034_date',
    'verification', jsonb_build_object('verified', false, 'checks', '[]'::jsonb),
    'filled', jsonb_build_object('fields', jsonb_build_object('valid_until', '2099-12-31'),
                                 'evidence', jsonb_build_array(jsonb_build_object('field', 'valid_until', 'value', '2099-12-31', 'quote', '12월 31일까지', 'ok', true, 'why', 'page_line'))))));
  assert (select valid_until = '2099-12-31'::date and payload->>'valid_until' = '2099-12-31' from benefit_versions where id = v_d), 'date column restored';
  assert (select (evidence->0->>'ok')::boolean from benefit_versions where id = v_d), 'evidence replaced';

  delete from benefit_versions where program_id in ('sv_034_old', 'sv_034_date');
  delete from benefit_programs where id in ('sv_034_old', 'sv_034_date');
  raise notice 'ALL 034 SCENARIO ASSERTIONS PASSED';
end $$;

-- 035: 최신 상품 정보는 가격이 있는 최근(3일 안) 줄을 먼저 — 기획전 상품 카드(가격 없음)가 가격 줄을 덮지 않게 (12/02 G646GBB021 판매가·쿠폰 빈칸)
do $$
begin
  insert into page_products (url, model_code, display_name, product, selling_price, coupon_amount, last_benefit_price, seen_at)
    values ('https://www.lge.co.kr/category/refrigerators', 'SV035MODEL', 'LG 냉장고', 'REFRIGERATOR', 3015000, 100000, 2800000, now() - interval '5 hours');
  insert into page_products (url, model_code, product, seen_at)
    values ('https://www.lge.co.kr/benefits/exhibitions/detail-PE03500001', 'SV035MODEL', 'REFRIGERATOR', now());
  assert (select selling_price = 3015000 and coupon_amount = 100000 and display_name = 'LG 냉장고' from products_latest where model_code = 'SV035MODEL'), 'priced row preferred';
  -- 가격 줄이 3일보다 오래됐으면 가장 최근 줄 (옛 가격을 내보내지 않음)
  update page_products set seen_at = now() - interval '4 days' where model_code = 'SV035MODEL' and selling_price is not null;
  assert (select selling_price is null from products_latest where model_code = 'SV035MODEL'), 'stale price not used';
  delete from page_products where model_code = 'SV035MODEL';
  raise notice 'ALL 035 SCENARIO ASSERTIONS PASSED';
end $$;

-- 036: 상품 상세(번들 짝 제품)는 매일 다시 읽는다 — 번들이 끝나도 6일간 남던 문제 (12/02 T876MQQ041)
do $$
begin
  assert (select cadence = 'DAILY' from sources where id = 'lge_pdp'), 'pdp daily';
  assert next_fetch_for('lge_pdp') < now() + interval '1 day', 'pdp next fetch within a day';
  raise notice 'ALL 036 SCENARIO ASSERTIONS PASSED';
end $$;

-- 037: 상품 상세 '구매 혜택 안내'의 모델별 결제 혜택 저장 (12/02 — 저가 모델엔 결제일 할인 없음 등 모델마다 다름)
do $$
declare u text := 'https://www.lge.co.kr/monitors/scn22u401a';
begin
  insert into page_products (url, model_code, display_name, selling_price, flags)
  values ('https://www.lge.co.kr/category/monitors', 'SCN22U401A', 'scenario monitor', 138000, '{"url": "/monitors/scn22u401a"}')
  on conflict do nothing;
  insert into url_queue (url, source_id, status) values (u, 'lge_pdp', 'processing') on conflict (url) do nothing;
  perform apply_page_result(jsonb_build_object('action', 'touch', 'url', u, 'content_hash', 'h1', 'skip_reason', 'product_page', 'bundle_pairs', '[]'::jsonb,
    'payment_benefits', '[{"kind":"무이자 할부","card":"신한카드","benefit":"12개월 무이자 카드 할부"},{"kind":"간편결제","card":"카카오페이","benefit":"8% 즉시할인"}]'::jsonb));
  assert (select jsonb_array_length(rows) = 2 and url = u from model_payment_benefits where model_code = 'SCN22U401A'), 'payment benefits saved for the page model';
  -- 결제 혜택 칸 없이 온 결과(구조를 못 읽음)는 저장값을 지우지 않는다
  perform apply_page_result(jsonb_build_object('action', 'touch', 'url', u, 'content_hash', 'h2', 'skip_reason', 'product_page', 'bundle_pairs', '[]'::jsonb));
  assert (select jsonb_array_length(rows) = 2 from model_payment_benefits where model_code = 'SCN22U401A'), 'kept when not read';
  -- 빈 목록이면 '표시된 결제 혜택 없음'으로 바꾼다
  perform apply_page_result(jsonb_build_object('action', 'touch', 'url', u, 'content_hash', 'h3', 'skip_reason', 'product_page', 'bundle_pairs', '[]'::jsonb, 'payment_benefits', '[]'::jsonb));
  assert (select jsonb_array_length(rows) = 0 from model_payment_benefits where model_code = 'SCN22U401A'), 'emptied';
  raise notice 'ALL 037 SCENARIO ASSERTIONS PASSED';
end $$;
