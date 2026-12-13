// 서비스 워커: 화면 파일과 three.js는 캐시에서 먼저, API는 항상 서버에서 받는다.
const VERSION = "lgb-shell-v306"; // v306: 영역 고정(글이 길어져도 옆 버튼 크기 그대로: 목록 탭 한 줄, 도구줄 글 버튼 묶음, 타일 이름 두 줄 칸, 저장 상태 칸) / v305: 끌어 잡은 가구가 마우스에서 점점 멀어지던 것(누른 점 높이 평면을 따라감), 이동 버튼으로 들면 커서가 물건 가운데 / v304: 발코니 확장에서 옆 벽이 옆 발코니 벽 자리에서 토막 나 있으면 양옆 발코니 줄에서 막히던 것 (벽 끝이 옆 벽 줄을 따라 계속 감), 다 덮지 않는 새시 줄에서는 합친다고 안내하지 않음 / v302: 걸어 보기에서 문이 열릴 때 뒤쪽 손잡이가 문짝에서 떨어져 떠 있던 것 (벽이 두꺼운 문), 좁거나 넓은 문의 문짝이 문틀 턱에 파고들던 것, 양개문 손잡이가 찌그러지던 것 / v300: 맞춤장 추가 부품·검사 공간(팀원 키트 1단계, 개발용 데모: 서버에서 켠 곳에서만 장 패널에 보임) / v293: 배치안을 처음에 2~3개만(주 추천·설비 유지안·수납 우선안) 보이고 '더 보기'로 펼침, 카드에 계산값·권장보다 좁은 곳 안내·바뀌는 것, 안이 없으면 함께 걸린 조건, 공사 범위·먼저 볼 것을 배치안 계산에 반영 / v289: 하우니와 설계하기 (주방 탭 버튼·LG 가전 탭·하우니 칩에서 같은 창: 왼쪽 설계 패널·오른쪽 하우니 대화, 채팅으로 말하면 왼쪽이 바뀜), LG 가전 카드의 설계에 담기·수량과 맞춤가구 설계 버튼 제거 / v286: 기존 문 8종·중앙 미확정 배치·드래그 가장자리 이동 / v285: 가구·가전을 들고 옮길 때 마우스를 늦게 따라오던 것 (냉장고 유리 투과가 매 장 장면을 한 번 더 그림) / v284: 소품 탭의 조명 종류를 접기 대신 분류 버튼(전체·펜던트·바닥 스탠드…·커튼·인테리어 소품)으로 골라 보기 / v283: 벽지·바닥 칠할 곳에서 다른 영역이 대부분 덮은 큰 영역(도면 방 이름으로 미리 만든 발코니·주방·거실 묶음 등)은 뺌, 트인 칸 도면 이름은 이어 붙이지 않고 하나로 / v282: 창·문·벽 길이는 양 끝 슬라이더(원래 크기 반투명), 벽 고치기에서 고른 벽이 마우스를 따라오지 않게, 벽은 벽 고치기를 켰을 때만 고름 / v281: LG 가전 탭 설계 칸을 두 줄 띠로(비교 기준 칩·편집 / 담은 가전·맞춤가구 설계), 설계 버튼은 가전을 담아 저장된 뒤에만 빨강 / v280: 최신 jaegon 합침 + 창 전용 이중 커튼(curtain.js·curtain3d.js) 달기·속겉 여닫기·겉 색, 편집기 검수 반영(손볼 커튼 목록, 같은 간섭 문장 묶기) / v279: 벽 옮기기는 집 안 나란한 벽을 지나 바깥벽에서만 멈춤, 벽을 고른 뒤 옮길 벽·바닥을 누르면 그리로(올리면 미리 보기), 벽 카드 겹친 글 지움 / v278: 영역을 닫아도 영역 그리기를 이어 가고 고른 영역은 용도 칩으로 바로 바꿈(고르기·옮기기는 손 모양), 벽지·바닥은 그린 영역 단위로 칠함(영역에 닿은 벽면, 영역 바닥), 붙박이장·발코니 밖 좁은 띠는 방으로 안 잡음 / v277: 걸어 보기에서 채광·와이파이·동선을 켜면 왼쪽 큰 도면이 사라지던 것 (정보 칸과 접기 단추는 도면 칸 안 아래로) / v276: 편집기 3D에서 어느 탭이든 빈 바닥을 누르면 그 자리 영역(없으면 방) 테두리와 이름을 보여 줌, 다시 누르기·빈 곳·Esc로 지움 / v275: 영역·설비 창을 영역·배수·급수·콘센트(·기존 가전) 탭으로 나누고 영역 용도를 드롭다운 대신 늘 보이는 칩으로, 영역 종류에 식당·방·드레스룸·욕실·세탁실 추가, 벽지 칠할 방은 정한 영역 이름으로 종류별(침실 1·2·3) 묶음 / v274: 방문을 열 때 문짝·손잡이가 문틀에서 떨어져 돌던 것 (경첩 축을 손잡이 끝이 아니라 문짝 판 모서리로) / v273: 왼쪽 제품 패널을 접으면 3D가 화면 아래로 밀려 내려가던 것 (빈 머리 줄이 화면을 차지), 가전 바꾸기 목록도 같은 문제 / v272: 벽 고치기는 3D 그대로(평면도는 카드에서 바꿔 고치기), 나란한 다른 벽을 누르면 그 줄까지 옮기기 / v270: 누른 버튼에 처리 중 표시·두 번 눌림 막기, 배치하기 자리 찾는 중 알림 / v269: 벽 카드에 단면 그림 + 슬라이더·mm 칸 (벽 높이, 고른 창·문 폭·높이·창 아래·자리) / v268: 벽을 고르기만 하면 바닥 범위 띠를 안 그리고 옮기는 동안만, 벽 높이를 바꾸면 3D를 다시 그림 / v267: 몇 cm 어긋나 겹친 스캔·도면 벽이 서로 막아 거의 못 옮기던 것 / v266: 벽 고치기에서 누른 벽 하나만 잡히게(이어진 벽까지 잡히던 것), 발코니 안쪽 벽이 새시를 지나 집 밖으로 나가 사라지던 것(새시 줄에서 멈춤), 큰 창이 달린 벽은 창을 잡아도 끌리게 / v265: 평면도에서 영역으로 정한 자리의 도면 방 이름은 영역 이름이 대신하고(영역을 지우면 다시 나옴), 영역 이름은 가구 그림 위에 흰 테두리로 / v264: 가구·수납처럼 목록이 긴 탭에서 왼쪽 탭 줄이 접혀 다른 탭을 못 누르던 것 / v263: 편집기 왼쪽 탭 줄(전체·LG 가전·가구…)이 가구·수납 등에서는 1 px로 눌리고 LG 가전에서는 목록을 내리면 상단 바 뒤로 올라가 안 보이던 것, 하우니 설계안 미리 보기 중 말풍선이 '이 안 적용'·'그만 보기'를 덮던 것 / v262: 스캔 식탁이 밑에 넣은 의자에 막혀 안 움직이던 것(식탁·의자는 서로 지나감), Ctrl+D·Ctrl+C/V로 하나 더 놓기, 뺀 제품 상세 창 닫기 / v261: 창·문을 3D에서 누른 채 끌면 벽을 따라 옮겨지고(구멍도 같이), 고른 창·문은 방향키로 10 cm·Shift 1 cm / v260: 벽 옮기기를 3D에서 끄는 동안 벽·문·창이 실제로 따라오고 옆 벽은 늘고 줄며, 바닥에 옮길 수 있는 범위 띠, 끝에 닿으면 거기서 멈춤 / v259: 편집기 3D가 가만히 있을 때 다시 그리기를 쉼(메인 스레드 42% → 8%), 방향키·R로 옮기고 돌리면 바로 움직임 / v258: 첫 화면 주방 사진을 오른쪽 액자에서 다시 화면 전체 뒷배경으로 / v257: 하우니 설계안 적용을 묻는 사이 미리 보기가 닫혀도 고른 안으로 적용 / v256: 최신 jaegon 합침 + 하우니 주방+거실 설계안 카드·지금 것 고치기·패널 머리 집 스타일·추천 배치 창을 하우니로·가구원 수 한 목록 (이 브랜치 v251~v255) / v252: 3D로 만들기를 누르면 화면이 편지로 접혀 작업대로 날아가 펼쳐지고, 도면·이름판·편지 겉면에 LG 로고 / v251: 화면 다시 그리기(편집기 머리 한 줄·틈 없는 작업대·흰 도구 막대·밑줄 탭·큰 제품 사진, 첫 화면 사진 액자와 샘플 줄) / v250: 화면 전체 다듬기(폰 편집기 도구줄 두 줄·저장 버튼 레드·비활성 버튼 글씨 진하게·10.5px 글씨 12px·모델 비교 표시 회색·초점 테두리 잉크·누를 자리 40px) / v249: 도면에 맞추기에서 비슷한 자리가 여럿이면 후보 번호로 고르기, 도면에서 스캔한 곳을 짚어 그 둘레만 다시 찾기 / v248: 벽지 탭에서 고른 방, 영역·설비 창에서 고른 영역을 같은 것 다시 누르기·빈 곳 누르기·Esc로 풀기, 고른 영역은 도면에서 진하게 / v247: 도면 벽 확인에서 원래 문(미닫이 포함) 자리에 문을 넣으면 빠지기만 하던 것 → 새 문으로 바뀜 / v246: 도면 벽 확인 화면에도 확장·높이(벽 옮기기·새시까지·높이·이 벽에 창·창 종류와 크기), 편집기 3D에서 벽을 누르면 벽 카드, 창 크기 막대에 '이 벽 옮기기·높이' / v245: 라이다 스캔에서 나온 수납장·싱크대·식탁 같은 가구도 크기 조절(mm 입력)과 끝 손잡이로 폭·깊이·높이를 바꿈, 되돌리기·원래대로 / v244: 편집기 확장(벽 옮기기로 발코니 확장, 새시까지 밀면 합치기), 벽 높이, 벽에 창 넣기, 창 종류(고정·통창, 미닫이 2짝·4짝)와 창 아래 높이, 넓은 화면 3D에서 확장 카드. v243: 원래 문·창 자리에 문·창·벽을 새로 놓으면 새 것이 그 자리를 차지(원래 것은 바뀜, 되돌리면 복구), 창 아래 벽이 문 자리를 메우던 것 / v242: 방 벽 편집기에서 세트 칩을 맨 위로 올리고 주방용 자동 채우기·하부/상부 문구를 뺌 / v241: 저장·Ctrl+S 뒤에 '저장 안 된 변경 있음'이 다음 자동 저장까지 남던 것. v240: 설비 핀(콘센트·급수·배수)이 가전에 가려져도 흐린 공과 이름표로 보이게, 2D 평면도에도 핀 표시. v239: 욕실 개수대를 세면대 3D 모델로, 영역 지우기를 되돌리면 같이 빠진 제품도 복구. v238: 천장 조명 적용 뒤 '같은 조명 하나 더 놓기'(기존 버튼은 '이 조명 옮기기'), 조명이 많으면 보는 자리 가까운 것부터 비춤. v237: 벽면 맞춤가구를 침실·현관·세탁실·거실로 넓힘 (영역이 있는 빈 벽에 그 방 세트를 미리 놓고 '세트' 칩으로 바꾸기, 옷봉·신발장·가전 칸 3D). v234: 영역 점 찍기가 벽 끝·벽·앞 점과 수평·수직·10 cm 격자에 붙음(Alt로 자유롭게), 붙을 자리 미리보기, 영역·설비 도구 줄 한 줄로. v232: 스캔 가구 패널 안내를 지금 동작(끌거나 '이동'으로 옮기기)에 맞춤, 뒤에 벽이 없는 가전을 골라도 자리 실측 조회가 오류를 남기지 않게. v231: 가전 없이 벽 재기에서 고른 벽 앞 자리(빈 벽감·벽 구간)도 실측, 자리를 넓히면 가전을 가운데로, 자리 실측 칸에 지금 값과 칸 아래 안내. v230: 놓은 가전 자리(벽감·벽 구간)를 줄자로 잰 폭·높이·깊이로 그 자리 벽만 바꾸고 다시 판정. v229: 화면 이동 후 늦은 추천 응답과 제거된 DOM 갱신 차단. v228: 천장 조명이 실제로 바닥·벽을 비추고, 펜던트·매입등을 끌면 천장 면을 따라 움직임. v227: 유민 님 대안 추천(불가·조건부 제품을 같은 자리에 바꿔 놓기)과 LG 설치가이드 이격 합침, 이격 자료 없는 제품은 설치 여유 확인 필요로, 넓은 화면은 불가·조건부 제품을 고르면 대안 추천 카드. v226: 영역·설비 창 되돌리기(Ctrl+Z)와 확대·축소·옮겨 보기. v225: 최신 방문 신청·편집기 관성·설비 핀·문 전체 토글 통합. v223: 가구원·영역 비교와 R7, v2가구·글씨·포커스 최신 통합. v222: 12px 아래 글 키우기, 24px 아래 누를 자리 넓히기, 걸어 보기 줄 흐린 글 진하게, 체크박스 LG 빨강, 터치 화면 누를 자리 36~40px·입력 칸 16px. v221: 폰 편집기 3D 높이 확보(아래 서랍 낮추기·다른 벽 알림 납작하게·하우니 자리 비우기), 추천 기준 접기, 제품 카드 아래 두 줄 정리, 빈 구매·설치 창 짧게. v220: 화면 글 줄이기(올리기 안내·설문·추천 기준·하우니 인사·도면 맞춤 알림·맞춤가구 설계 창), 가구원 수 unknown 대신 모름, 영역 목록 왼쪽 맞춤. v219: 가구·수납 탭에 v2 가구·거실 참고 가구(사진 참고, furniture2.js) 분류·크기 고르기와 문 열기. v218: 파일 메뉴를 펼침 버튼으로(포커스 밖이면 닫힘), 문 열기·색 창 열고 닫을 때 키보드 포커스 유지, 미리보기 표시 12px. v217: 파일 버튼 ⋯ 메뉴로 접기, 구매·설치 카드 접기, 문 열기·색·크기·상세 패널을 3D 오른쪽에, 문 열어 보기·검사 치수 글 줄이기. v216: 영역 그리기·처음 만들 때 영역·설비 찍기·배치하기 영역 알림. v215: 걸어 보기 마우스 고정(Esc로 풀기), 창 유리 뒤 그림 없애고 맑은 유리로. v214: 주방 사진 레퍼런스 마감 무늬(cabinetfinish.js)와 최신 jaegon 합침. v213: 최신 도면 치수줄과 통합. v212: 목록 가전 직접 선택·적층·조명·도면 경계·즉시 그림자 갱신. v211: 앞 단계 가전 모델·수량 확정 후 맞춤가구 설계. v210: 화면 전체 그림자 줄이기, 도면 다른 벽 알림 정리(폰에서 하우니가 글을 가리던 것). v209: 미닫이 문짝이 옆 벽 끝을 지나지 않게, 걸어 보기에서 두꺼운 벽의 문도 문 폭 그대로. v208: 문 여는 쪽(안팎·경첩) 뒤집기. v207: 벽 고치기 도구에 라인 아이콘, 확대·축소를 도면 위 떠 있는 버튼으로. v206: 벽 고치기에서 벽을 누르면 커다란 검은 초점 테두리가 뜨던 것. v205: 평면도 벽 끝을 3D와 같은 자리에서 끊기, 천장까지 닿는 스캔 장·벽에 건 장은 민문 장. v204: 벽 고치기 다시 열기·벽에 문·창 넣고 빼기. v203: 기사 화면 벽 표 mm·벽 이름, 도면 대조표 누적 거리를 벽 이름으로. v202: 평면도 벽 이름·길이 표기와 치수 재기 창. v201: 가구 끌기 벽 넘어가기·문 자리 통과. v200: 도면 벽 확인 화면·설문 중 3D 미리 그리기 / v236: 영역·설비 창에서 핀·영역·보유 가전을 고치고 지운 것까지 모두 되돌리기, 다시 그려도 오른쪽 목록 스크롤 유지, 욕실 개수대는 세면대로 표시. v234: 영역 점 찍기가 벽 끝·벽·앞 점과 수평·수직·10 cm 격자에 붙음(Alt로 자유롭게), 붙을 자리 미리보기, 영역·설비 도구 줄 한 줄로. v232: 스캔 가구 패널 안내를 지금 동작(끌거나 '이동'으로 옮기기)에 맞춤, 뒤에 벽이 없는 가전을 골라도 자리 실측 조회가 오류를 남기지 않게. v231: 가전 없이 벽 재기에서 고른 벽 앞 자리(빈 벽감·벽 구간)도 실측, 자리를 넓히면 가전을 가운데로, 자리 실측 칸에 지금 값과 칸 아래 안내. v230: 놓은 가전 자리(벽감·벽 구간)를 줄자로 잰 폭·높이·깊이로 그 자리 벽만 바꾸고 다시 판정. v229: 화면 이동 후 늦은 추천 응답과 제거된 DOM 갱신 차단. v228: 천장 조명이 실제로 바닥·벽을 비추고, 펜던트·매입등을 끌면 천장 면을 따라 움직임. v227: 유민 님 대안 추천(불가·조건부 제품을 같은 자리에 바꿔 놓기)과 LG 설치가이드 이격 합침, 이격 자료 없는 제품은 설치 여유 확인 필요로, 넓은 화면은 불가·조건부 제품을 고르면 대안 추천 카드. v226: 영역·설비 창 되돌리기(Ctrl+Z)와 확대·축소·옮겨 보기. v225: 최신 방문 신청·편집기 관성·설비 핀·문 전체 토글 통합. v223: 가구원·영역 비교와 R7, v2가구·글씨·포커스 최신 통합. v222: 12px 아래 글 키우기, 24px 아래 누를 자리 넓히기, 걸어 보기 줄 흐린 글 진하게, 체크박스 LG 빨강, 터치 화면 누를 자리 36~40px·입력 칸 16px. v221: 폰 편집기 3D 높이 확보(아래 서랍 낮추기·다른 벽 알림 납작하게·하우니 자리 비우기), 추천 기준 접기, 제품 카드 아래 두 줄 정리, 빈 구매·설치 창 짧게. v220: 화면 글 줄이기(올리기 안내·설문·추천 기준·하우니 인사·도면 맞춤 알림·맞춤가구 설계 창), 가구원 수 unknown 대신 모름, 영역 목록 왼쪽 맞춤. v219: 가구·수납 탭에 v2 가구·거실 참고 가구(사진 참고, furniture2.js) 분류·크기 고르기와 문 열기. v218: 파일 메뉴를 펼침 버튼으로(포커스 밖이면 닫힘), 문 열기·색 창 열고 닫을 때 키보드 포커스 유지, 미리보기 표시 12px. v217: 파일 버튼 ⋯ 메뉴로 접기, 구매·설치 카드 접기, 문 열기·색·크기·상세 패널을 3D 오른쪽에, 문 열어 보기·검사 치수 글 줄이기. v216: 영역 그리기·처음 만들 때 영역·설비 찍기·배치하기 영역 알림. v215: 걸어 보기 마우스 고정(Esc로 풀기), 창 유리 뒤 그림 없애고 맑은 유리로. v214: 주방 사진 레퍼런스 마감 무늬(cabinetfinish.js)와 최신 jaegon 합침. v213: 최신 도면 치수줄과 통합. v212: 목록 가전 직접 선택·적층·조명·도면 경계·즉시 그림자 갱신. v211: 앞 단계 가전 모델·수량 확정 후 맞춤가구 설계. v210: 화면 전체 그림자 줄이기, 도면 다른 벽 알림 정리(폰에서 하우니가 글을 가리던 것). v209: 미닫이 문짝이 옆 벽 끝을 지나지 않게, 걸어 보기에서 두꺼운 벽의 문도 문 폭 그대로. v208: 문 여는 쪽(안팎·경첩) 뒤집기. v207: 벽 고치기 도구에 라인 아이콘, 확대·축소를 도면 위 떠 있는 버튼으로. v206: 벽 고치기에서 벽을 누르면 커다란 검은 초점 테두리가 뜨던 것. v205: 평면도 벽 끝을 3D와 같은 자리에서 끊기, 천장까지 닿는 스캔 장·벽에 건 장은 민문 장. v204: 벽 고치기 다시 열기·벽에 문·창 넣고 빼기. v203: 기사 화면 벽 표 mm·벽 이름, 도면 대조표 누적 거리를 벽 이름으로. v202: 평면도 벽 이름·길이 표기와 치수 재기 창. v201: 가구 끌기 벽 넘어가기·문 자리 통과. v200: 도면 벽 확인 화면·설문 중 3D 미리 그리기
const SHELL = [
  "./js/homepanelview.js",
  "./js/doors.js", "./js/doors-state.js", "./js/doorfit.js", "./js/door3d.js",
  "./js/edgepan.js", "./js/previeworigin.js", "./js/placementdraft.js",
  "./js/glass.js",
  "./js/comparisonbrief.js",
  "./js/pendant.js", "./js/pendant3d.js", "./js/curtain.js", "./js/curtain3d.js", "./js/laundrypanel.js", "./js/rigs/laundry-r6-models.js",
  "./js/visit.js", "./js/wallnames.js", "./js/measureview.js",
  "./js/panelstate.js", "./js/kitchenrecommendations.js", "./js/dininghint3d.js",
  "./js/referencegallery.js", "./js/referenceinterior3d.js", "./js/palettepicker.js",
  "./js/kitchensite.js", "./js/ceiling.js", "./js/sitemeasure.js",
  "./js/planclient.js", "./js/alternatives.js", "./js/wallspan.js", "./js/kitchenarea.js", "./js/kitchenarea3d.js", "./js/benefit.js", "./js/benefits.js", "./js/sunlight.js",
  "./", "./index.html", "./config.js", "./style.css", "./studio.css", "./polish.css", "./home.css", "./doors.css", "./make.css", "./redesign.css", "./app.js", "./manifest.webmanifest",
  "./js/core.js", "./js/viewer.js", "./js/viewerstart.js", "./js/room3d.js", "./js/plan.js", "./js/pages.js", "./js/remodel.js", "./js/install.js", "./js/finishes.js", "./js/account.js", "./js/authview.js", "./js/prefs.js", "./js/josa.js", "./js/options.js", "./js/filters.js", "./js/measure.js", "./js/guide.js", "./js/tour.js", "./js/combos.js", "./js/hauni.js", "./js/kitchenplan.js", "./js/designplan.js", "./js/people.js", "./js/snap.js", "./js/collide.js", "./js/boxselect.js", "./js/gapnote.js", "./js/energy.js", "./js/surface.js", "./js/cabinet.js", "./js/cabinet3d.js", "./js/cabaddons.js", "./js/glass.js", "./js/cabinetfinish.js", "./js/kitchen.js", "./js/wallrun.js", "./js/homecombos.js", "./js/planflow.js", "./js/designdraft.js", "./js/areadesign.js", "./js/applianceentry.js", "./js/catalogsections.js", "./js/appliancepicker.js", "./js/dimsbasis.js", "./js/wallbuild.js", "./js/baycard.js", "./js/hoodcard.js", "./js/planfit.js", "./js/planmath.js", "./js/planmatch.js", "./js/plandiff.js", "./js/loadfail.js", "./js/homeinfo.js", "./js/areas.js", "./js/makeflow.js", "./js/wallcheck.js", "./js/walledit.js", "./js/wallmove.js", "./js/wallsection.js", "./js/sceneready.js", "./js/makegauge.js", "./js/makescene.js", "./js/letterfold.js", "./vendor/anatomy/iso-kit.js", "./js/rigs/handoff.js", "./js/rigs/g646.js", "./js/rigs/g646-kinematics.mjs", "./js/rigs/m876.js", "./js/rigs/p606.js", "./js/rigs/a202.js", "./js/rigs/b053.js", "./js/rigs/b053-b053w14.js", "./js/rigs/b103.js", "./js/rigs/t876.js", "./js/rigs/d646.js", "./js/rigs/g031.js", "./js/rigs/selected.js", "./js/rigs/dishwasher.js", "./js/rigs/laundry.js", "./js/rigs/kimchi.js", "./js/rigs/kimchi-controller.js", "./js/rigs/oven.js", "./js/rigs/parts.js", "./js/doorpanel.js", "./js/furniture2.js", "./js/rigs/furniture2.js",
  "./icons/icon-192.png", "./icons/icon-512.png", "./icons/icon.svg",
  "./vendor/fonts/PretendardVariable.woff2", "./img/hero-kitchen.webp", "./img/hero-kitchen-m.webp", "./img/lg-logo.svg", "./img/lg-mark.svg",
  "./vendor/three/three.module.min.js",
  "./vendor/three/addons/loaders/GLTFLoader.js", "./vendor/meshopt/meshopt_decoder.module.js",
  "./vendor/three/addons/controls/OrbitControls.js",
  "./vendor/three/addons/controls/PointerLockControls.js", "./js/walk.js", "./js/walker.js", "./js/stops.js", "./js/furncolors.js", "./js/camkeys.js", "./js/framegate.js", "./js/cutaway.js", "./js/wallsnap.js", "./js/symbols.js", "./js/rotring.js", "./js/surfmove.js", "./js/wallmount.js", "./js/slot.js", "./js/stretch.js", "./js/repeat.js",
  "./js/wifi/materials.js", "./js/wifi/propagation.js", "./js/wifi/palette.js", "./js/wifi/scene.js", "./js/wifi/client.js", "./js/wifi/worker.js", "./js/wifi/heat3d.js", "./js/wifi/contours.js", "./js/wifi/ui.js",
  "./vendor/three/addons/utils/SkeletonUtils.js", "./models/devices/router.glb", "./models/people/walker.glb",
  "./vendor/three/addons/environments/RoomEnvironment.js",
  "./models/products/index.json", "./models/furniture/index.json", "./models/furniture2/catalog.json",
  "./vendor/three/addons/utils/BufferGeometryUtils.js",
  // 후처리 (GTAO 접촉 그림자 + 톤 매핑)
  "./vendor/three/addons/postprocessing/EffectComposer.js",
  "./vendor/three/addons/postprocessing/Pass.js",
  "./vendor/three/addons/postprocessing/RenderPass.js",
  "./vendor/three/addons/postprocessing/ShaderPass.js",
  "./vendor/three/addons/postprocessing/MaskPass.js",
  "./vendor/three/addons/postprocessing/OutputPass.js",
  "./vendor/three/addons/postprocessing/GTAOPass.js",
  "./vendor/three/addons/shaders/CopyShader.js",
  "./vendor/three/addons/shaders/OutputShader.js",
  "./vendor/three/addons/shaders/GTAOShader.js",
  "./vendor/three/addons/shaders/PoissonDenoiseShader.js",
  "./vendor/three/addons/math/SimplexNoise.js",
];

self.addEventListener("install", (e) => {
  // 브라우저 HTTP 캐시에 남은 옛 파일을 넣지 않게 서버에서 새로 받는다
  // 제품 사진·모델은 1,000개가 넘어서 미리 받지 않고, 한 번 본 것만 아래 fetch에서 캐시해 둔다
  e.waitUntil(caches.open(VERSION)
    .then((c) => Promise.allSettled(SHELL.map((u) => c.add(new Request(u, { cache: "reload" })))))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  if (url.pathname.startsWith("/api/")) return; // 스캔·판정 데이터는 캐시하지 않음 (API가 다른 주소에 있어도)
  // 화면 파일: 네트워크 먼저 받아 캐시를 갱신하고, 끊기면 캐시로
  // 같은 서버 파일은 매번 서버에 바뀌었는지 묻는다(no-cache): 앱을 고친 뒤 옛 CSS·JS가 남지 않게
  // 제품 사진(img/products/<sku>.webp)·모델(models/products/*.glb), v2 가구 모델·썸네일(models/furniture2/…): 캐시에 있으면 바로 (오프라인 시연)
  if (url.origin === location.origin && (/\/(img|models)\/products\/[^/]+\.(webp|glb)$/.test(url.pathname) || /\/models\/furniture2\/(models\/[^/]+|previews)\/[^/]+\.(webp|glb)$/.test(url.pathname))) {
    e.respondWith(caches.open(VERSION).then((c) => c.match(e.request).then((hit) => hit || fetch(e.request).then((res) => {
      if (res.ok) c.put(e.request, res.clone());
      return res;
    }))));
    return;
  }
  const same = url.origin === location.origin && e.request.mode !== "navigate";
  e.respondWith(
    fetch(same ? new Request(e.request, { cache: "no-cache" }) : e.request)
      .then((res) => {
        if (res.ok && (url.origin === location.origin || url.hostname.endsWith("gstatic.com") || url.hostname.endsWith("googleapis.com"))) {
          const copy = res.clone();
          caches.open(VERSION).then((c) => c.put(e.request, copy));
        }
        return res;
      })
      .catch(() => caches.match(e.request).then((hit) => hit || caches.match("./index.html"))),
  );
});
