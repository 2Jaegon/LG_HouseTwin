-- 시드: 명세서(lg_n8n.md) §6 출처 + 2026-11-22 추가 조사분
set search_path = lgb, public;

insert into sources (id, url, kind, group_name, fetch_strategy, cadence, link_pattern, note) values
-- LGE.COM 허브 (상세 URL 자동 발견)
('lge_benefits_hub', 'https://www.lge.co.kr/benefits', 'HUB', 'LGECOM_HUB', 'RENDER', 'DAILY',
 '^https://www\.lge\.co\.kr/benefits/(exhibitions/detail-PE\d+|liveshow/detail-LE\d+)', '기획전·라이브 허브'),
('lge_live_hub', 'https://www.lge.co.kr/livecommerce', 'HUB', 'LGECOM_HUB', 'RENDER', 'DAILY',
 '^https://www\.lge\.co\.kr/(livecommerce/(livecommerce-WI\d+|\d{8}-[a-z]+)|benefits/liveshow/detail-LE\d+)$', '라이브 쇼핑 (상세: /livecommerce/livecommerce-WI…)'),
('lge_newsroom_hub', 'https://www.lge.co.kr/story/newsroom', 'NEWS', 'LGECOM_NEWS', 'RENDER', 'DAILY',
 '^https://www\.lge\.co\.kr/story/newsroom/\d+$', '대형 행사는 보도자료가 먼저 뜬다'),
('lge_winwin_hub', 'https://www.lge.co.kr/winwin/exhibitions', 'HUB', 'LGECOM_HUB', 'RENDER', 'WEEKLY',
 '^https://www\.lge\.co\.kr/benefits/exhibitions/detail-PE\d+', '비정기 이벤트(윈윈) 허브'),
('bs_event_hub', 'https://bestshop.lge.co.kr/event/list/all', 'HUB', 'BESTSHOP', 'RENDER', 'DAILY',
 '^https://bestshop\.lge\.co\.kr/event/detail/EV\d+$', '베스트샵 이벤트 목록 (LGE.COM 허브에도 EV 링크가 노출됨)'),
-- LGE.COM 고정 상세
('lge_card', 'https://www.lge.co.kr/benefits/card-discount', 'DETAIL', 'LGECOM_CARD', 'RENDER', 'SEMIMONTHLY', null, '카드·간편결제 (매월 1·15일)'),
('lge_card_shinhan', 'https://www.lge.co.kr/benefits/card-discount/lgeshinhancard', 'DETAIL', 'LGECOM_CARD', 'RENDER', 'SEMIMONTHLY', null, 'LGE.COM 신한카드'),
('lge_sub_benefits', 'https://www.lge.co.kr/care-solutions/rentalService-benefits', 'DETAIL', 'LGECOM_SUB', 'RENDER', 'MONTHLY', null, '구독 혜택'),
('lge_sub_cards', 'https://www.lge.co.kr/care-solutions/rentalService-benefits?rental-scrvice=cards', 'DETAIL', 'LGECOM_SUB', 'RENDER', 'MONTHLY', null, '구독 제휴카드(우리카드 장기할부 포함)'),
('lge_sub_faq8', 'https://www.lge.co.kr/story/user-guide/care-solutions-faq8', 'DETAIL', 'LGECOM_SUB', 'RENDER', 'MONTHLY', null, '구독 제휴카드 가이드'),
('lge_sub_faq4', 'https://www.lge.co.kr/story/user-guide/care-solutions-faq4', 'DETAIL', 'LGECOM_SUB', 'RENDER', 'MONTHLY', null, '포인트 차감 가이드'),
('lge_multi_products', 'https://www.lge.co.kr/benefits/exhibitions/multiple-products', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'DAILY', null, '다품목 혜택 상세'),
('lge_affiliate_channel', 'https://www.lge.co.kr/benefits/affiliate-channel', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'WEEKLY', null, '제휴 채널 혜택'),
('lge_membership', 'https://www.lge.co.kr/benefits/newMembership', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'MONTHLY', null, '멤버십 등급'),
('lge_multi', 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00343001', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'DAILY', null, '다품목'),
('lge_bundle', 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00869002', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'DAILY', null, '번들'),
('lge_timedeal', 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00385001', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'DAILY', null, '타임딜'),
('lge_welcome', 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00554004', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'WEEKLY', null, '신규회원'),
('lge_student', 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00518001', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'WEEKLY', null, '학생'),
('lge_biz', 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00601004', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'WEEKLY', null, '사업자몰'),
('lge_smallbiz', 'https://www.lge.co.kr/benefits/exhibitions/detail-PE00903004', 'DETAIL', 'GOV', 'RENDER', 'WEEKLY', null, '소상공인'),
('lge_employee', 'https://www.lge.co.kr/employee-alliance/registration-info', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'MONTHLY', null, '복지몰 인증 안내(로그인 전 영역만)'),
('lge_smart_cashback', 'https://www.lge.co.kr/support/mobile-sw-update-SW20260827571002', 'DETAIL', 'GOV', 'RENDER', 'WEEKLY', null, '한전×LG 스마트가전 캐시백'),
('lge_ewaste', 'https://www.lge.co.kr/support/solutions-20154994604245', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'MONTHLY', null, '폐가전 무상수거'),
('homestyle_combo', 'https://homestyle.lge.co.kr/exhibition/detail?exhibitionId=2510000167', 'DETAIL', 'LGECOM_HUB', 'RENDER', 'DAILY', null, '가전+홈스타일'),
-- 베스트샵
('bs_fullpayment', 'https://bestshop.lge.co.kr/benefit/paymentDiscount/fullpayment', 'DETAIL', 'BESTSHOP', 'RENDER', 'SEMIMONTHLY', null, '일시불 카드'),
('bs_bestlife', 'https://bestshop.lge.co.kr/benefit/paymentDiscount/bestlife/subscribe', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, '교원 상조'),
('bs_wedding', 'https://bestshop.lge.co.kr/benefit/affiliateDiscount/wedding-moving', 'DETAIL', 'BESTSHOP', 'RENDER', 'SEMIMONTHLY', null, '웨딩/이사'),
('bs_eventhall', 'https://bestshop.lge.co.kr/shop/eventHall', 'DETAIL', 'BESTSHOP', 'RENDER', 'WEEKLY', null, '이벤트홀'),
('bs_insight_wedding', 'https://bestshop.lge.co.kr/story/insight/detail/IN10036000', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_all', 'https://bestshop.lge.co.kr/story/insight/detail/IN10008000', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_move', 'https://bestshop.lge.co.kr/story/insight/detail/IN10007002', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_objet', 'https://bestshop.lge.co.kr/story/insight/detail/IN10007001', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_military', 'https://bestshop.lge.co.kr/story/insight/detail/IN10005002', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_points', 'https://bestshop.lge.co.kr/story/insight/detail/IN10005000', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_outlet', 'https://bestshop.lge.co.kr/story/insight/detail/IN10017000', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_sub', 'https://bestshop.lge.co.kr/story/insight/detail/IN10003000', 'DETAIL', 'BESTSHOP', 'RENDER', 'MONTHLY', null, null),
('bs_insight_kepco', 'https://bestshop.lge.co.kr/story/insight/detail/IN10024001', 'DETAIL', 'GOV', 'RENDER', 'WEEKLY', null, '한전 환급'),
-- 정부/제휴
('gov_bokjiro', 'https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId=WLF00005444&wlfareInfoReldBztpCd=01', 'GOV', 'GOV', 'RENDER', 'WEEKLY', null, '예산 소진 키워드 우선'),
('lge_news_efficiency', 'https://www.lge.co.kr/story/newsroom/235579', 'GOV', 'GOV', 'RENDER', 'WEEKLY', null, null),
('partner_umobile', 'https://www.uplusumobile.com/product/subscribe/lge', 'PARTNER', 'PARTNER', 'RENDER', 'WEEKLY', null, null),
('partner_gmarket', 'https://rpp.gmarket.co.kr/?exhib=36166', 'PARTNER', 'PARTNER', 'RENDER', 'WEEKLY', null, null),
('card_shinhan_bestshop', 'https://www.shinhancard.com/pconts/html/card/apply/credit/1188463_2207.html', 'PARTNER', 'CARD_ISSUER', 'RENDER', 'MONTHLY', null, '베스트샵 PLUS 신한카드 상품')
on conflict (id) do nothing;

-- 고정 상세 소스는 큐에 바로 넣는다
insert into url_queue (url, source_id, priority)
select url, id, case when cadence = 'SEMIMONTHLY' then 2 else 5 end from sources where kind <> 'HUB' and kind <> 'NEWS'
on conflict (url) do nothing;

-- 시즌 캘린더 (매년 갱신)
insert into campaign_calendar (name, start_date, end_date) values
('코리아세일페스타·그랜드 페스티벌·블프', '2026-10-29', '2026-11-30'),
('연말 정부사업 마감', '2026-12-01', '2026-12-31'),
('설 빅세일 (날짜 확인 후 수정)', '2027-01-25', '2027-02-14'),
('신학기·에어컨 얼리버드', '2027-02-15', '2027-03-31'),
('봄 혼수·E-순환', '2027-04-01', '2027-05-31');

insert into blacklist_patterns (pattern, reason) values
('으뜸효율\s*(가전)?\s*10\s*%', '2025년 전 국민 으뜸효율 10% 환급 — 종료된 사업'),
('전\s*국민\s*1등급\s*10\s*%\s*환급', '2025년 전 국민 환급 — 종료된 사업')
on conflict (pattern) do nothing;

-- 카드 상품 마스터 (연회비는 카드사 페이지에서 확인 후 채운다; null = 미확인)
insert into card_products (id, issuer, name, annual_fee_domestic, annual_fee_intl, is_check_card, apply_url, source_url, last_verified_at) values
('shinhan_lgecom', 'SHINHAN', 'LGE.COM 신한카드', 25000, 28000, false,
 'https://www.lge.co.kr/benefits/card-discount/lgeshinhancard', 'https://www.lge.co.kr/benefits/card-discount/lgeshinhancard', '2026-11-22'),
('shinhan_bestshop_plus', 'SHINHAN', 'New LG전자 베스트샵 PLUS 신한카드', null, null, false,
 'https://www.shinhancard.com/pconts/html/card/apply/credit/1188463_2207.html', 'https://www.shinhancard.com/pconts/html/card/apply/credit/1188463_2207.html', null),
('shinhan_subscare', 'SHINHAN', 'LG전자 The 구독케어 신한카드', null, null, false,
 'https://www.lge.co.kr/care-solutions/rentalService-benefits?rental-scrvice=cards', 'https://www.lge.co.kr/story/user-guide/care-solutions-faq8', null),
('woori_lge', 'WOORI', 'LG전자 우리카드', null, null, false,
 'https://www.lge.co.kr/care-solutions/rentalService-benefits?rental-scrvice=cards', 'https://www.lge.co.kr/care-solutions/rentalService-benefits?rental-scrvice=cards', null)
on conflict (id) do nothing;
