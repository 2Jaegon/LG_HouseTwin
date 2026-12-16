"""기획 문서 장표 그림 만들기: CAM 상세 3장, 고객 대표 페르소나 3장, 서비스 정의서 1장.

내용은 이 파일의 표에 있고, HTML을 만든 뒤 Edge 헤드리스로 2배 크기 PNG를 찍는다.
페르소나 사진은 ../persona_P1.jpg(또는 .png)처럼 넣어 두면 들어가고, 없으면 빈 원으로 나온다.
실행: python build_cards.py  (Windows, Microsoft Edge 필요)
아이콘: Microsoft Fluent Emoji 3D (MIT, icons/LICENSE_fluentui-emoji.txt)
"""
import html
import subprocess
from pathlib import Path

SRC = Path(__file__).resolve().parent
OUT = SRC.parent
EDGE = Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
WRITER = {'고객': '고객 글', '업체': '업체 글', '정보': '정보 글'}
SRC_NAME = {'dc': '디시인사이드', 'cafe': '네이버 카페', 'blog': '네이버 블로그', 'tistory': '티스토리', 'yt': '유튜브'}

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: 1280px; font-family: 'Noto Sans KR', 'Malgun Gothic', sans-serif; color: #1d1d1f; background: #fff;
       -webkit-font-smoothing: antialiased; word-break: keep-all; }
.wrap { padding: 36px 48px 40px; }
.pill { display: inline-block; background: #a50034; color: #fff; font-size: 15px; font-weight: 600; padding: 6px 16px;
        border-radius: 10px; }
.center { text-align: center; }
h1 { font-size: 34px; font-weight: 800; letter-spacing: -0.5px; margin: 14px 0 6px; }
h1 em { font-style: normal; color: #a50034; }
.sub { font-size: 15px; color: #6e6e73; }
.voices { display: grid; grid-template-columns: 1fr 236px 1fr; gap: 14px; align-items: start; margin-top: 24px; }
.bubble { background: #fff; border: 1.5px solid #e3e3e8; border-radius: 18px; padding: 16px 20px 14px;
          box-shadow: 0 4px 14px rgba(0,0,0,0.04); }
.bubble.r { margin-top: 26px; }
.bubble h4 { font-size: 13px; color: #a50034; font-weight: 700; margin-bottom: 6px; }
.bubble p { font-size: 13.5px; line-height: 1.55; margin: 5px 0; color: #3a3a3c; }
.bubble p span { color: #8e8e93; font-size: 12px; white-space: nowrap; }
.emojis { position: relative; height: 236px; margin-top: 40px; }
.emojis img { position: absolute; }
.tables { display: grid; grid-template-columns: 1fr 1fr; gap: 26px; margin-top: 24px; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
th { width: 118px; background: #f5f5f7; font-weight: 700; text-align: center; padding: 10px 8px; border-bottom: 1.5px solid #fff; }
td { padding: 10px 14px; line-height: 1.55; border-bottom: 1px solid #e3e3e8; }
tr:first-child td, tr:first-child th { border-top: 2px solid #a50034; }
td ul { padding-left: 16px; } td li { margin: 2px 0; }
tr.key th { background: #a50034; color: #fff; } tr.key td { font-weight: 700; color: #1d1d1f; background: #fbf0f3; }
.note { font-size: 11.5px; color: #8e8e93; margin-top: 10px; }
/* 페르소나 */
.about { position: relative; display: grid; grid-template-columns: 1fr 230px 1fr; align-items: center; margin-top: 26px;
         background: #f5f5f7; border-radius: 20px; height: 196px; }
.about .a { text-align: right; padding-right: 26px; font-size: 14.5px; line-height: 1.7; }
.about .g { padding-left: 26px; font-size: 14.5px; line-height: 1.6; }
.about b { display: block; color: #a50034; font-size: 15px; margin-bottom: 2px; }
.photo { justify-self: center; width: 216px; height: 216px; border-radius: 50%; overflow: hidden; border: 6px solid #fff;
         box-shadow: 0 6px 20px rgba(0,0,0,0.12); background: #e5e5ea; display: flex; align-items: center; justify-content: center;
         color: #8e8e93; font-size: 14px; }
.photo img { width: 100%; height: 100%; object-fit: cover; }
.pgrid { display: grid; grid-template-columns: 1fr 1.25fr 1fr; gap: 14px 18px; margin-top: 40px; }
.pgrid .h { text-align: center; font-weight: 700; font-size: 17px; padding: 10px; border-top: 2px solid #a50034;
            border-bottom: 2px solid #a50034; }
.pgrid .h.sol { background: #a50034; color: #fff; }
.pgrid .c { border-radius: 14px; padding: 18px 20px; font-size: 14.5px; line-height: 1.6; display: flex; align-items: center;
            justify-content: center; text-align: center; min-height: 92px; }
.pgrid .d { background: #f5f5f7; } .pgrid .p { background: #fff; color: #3a3a3c; }
.pgrid .s { background: #fbf0f3; color: #a50034; font-weight: 700; border: 1px solid #f0d3dc; }
.pgrid .s small { display: block; font-weight: 500; font-size: 12px; color: #6e6e73; margin-top: 4px; }
/* 서비스 정의서 */
.svc { display: grid; grid-template-columns: 520px 1fr; gap: 20px 36px; margin-top: 8px; }
.sec { display: grid; grid-template-columns: 140px 1fr; gap: 14px; margin-bottom: 22px; }
.sec .t { color: #a50034; font-size: 19px; font-weight: 700; border-left: 3px solid #a50034; padding-left: 10px; height: 26px; line-height: 26px; }
.sec .b { font-size: 14px; line-height: 1.75; }
.sec .b.big { font-size: 19px; font-weight: 700; line-height: 1.5; }
.sec ul { list-style: none; } .sec li::before { content: '• '; color: #a50034; }
.shot { width: 520px; border-radius: 14px; overflow: hidden; box-shadow: 0 6px 20px rgba(0,0,0,0.12); }
.shot img { width: 100%; display: block; }
.tags { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 20px; }
.tags span { border: 1.5px solid #d9a3b4; color: #a50034; background: #fbf0f3; border-radius: 22px; text-align: center;
             padding: 9px 0; font-weight: 700; font-size: 14.5px; }
.tgt { display: grid; grid-template-columns: 1fr; gap: 2px; }
"""

E = lambda s: html.escape(s, quote=False)


def page(body, h):
    return (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>{CSS} body{{height:{h}px;overflow:hidden}}</style>'
            f'</head><body>{body}</body></html>')


def bullets(items):
    return '<ul>' + ''.join(f'<li>{E(x)}</li>' for x in items) + '</ul>'


# ---------------------------------------------------------------- CAM 상세
CAM = [
    dict(
        id='A1-0', file='CAM_A1-0', title='우리 집 <em>어디에 둘지, 들어갈지</em> 묻는 고객',
        sub='에어컨 언급 글 제외 기회영역 1위 · 589건 · 디시인사이드 74% · 네이버 카페 12% · 유튜브 13%',
        lh='자리·치수를 묻는 고객 글', rh='배치를 묻는 고객 글',
        left=[('LG세탁기24k 건조기21k세트 세탁 다용도실에 들어가나요?', 'cafe', '고객'),
              ('냉장고장 높이가 187cm이던데 삼성전자에서는 여유 공간 포함 필요 높이가 190cm라고 하더라구요', 'cafe', '고객'),
              ('공간 폭이 90cm야 저기다 로봇청소기 설치 가능할까?', 'dc', '고객'),
              ('수납장 깊이가 40cm인걸 주문했어요.ㅠㅠ', 'cafe', '고객')],
        right=[('주방 공간이 좁은데 정수기 배치 어디에할까?', 'dc', '고객'),
               ('냉장고 배치가 너무 어려움…', 'dc', '고객'),
               ('입주 가구가전배치 고민중', 'dc', '고객'),
               ('원래쓰던 냉장고 안 들어가서', 'dc', '고객'),
               ('스타일러 어디다두고사용하세요? 드레스룸엔 옷넣기에도 좁아서 거실이나 안방생각하고있는데', 'cafe', '고객')],
        emoji=['thinking_face', 'person_raising_hand', 'television', 'couch_and_lamp', 'straight_ruler'],
        needs=['사기 전에 우리 집 이 자리에 가전이 들어가는지 알고 싶다.',
               '냉장고·TV·건조기를 어디에 두어야 동선과 분위기가 맞는지 비교하고 싶다.'],
        pains=['폭·높이는 재지만 이격·여유 공간 기준을 몰라 커뮤니티에 치수와 사진을 올려 묻는다.',
               '답이 사람마다 달라 감으로 정하고, 산 뒤에야 안 들어가는 것을 안다.',
               '여러 가전을 함께 놓은 모습을 미리 볼 방법이 없다.'],
        action='냉장고·TV·건조기 등을 사거나 옮기기 전에 자리 치수와 사진을 올려 "들어가나요, 어디에 둘까요"를 묻는다.',
        keywords='냉장고, 티비, 건조기, 공간, 배치, 사다',
        artifact='줄자로 잰 자리 치수, 방·주방 사진, 커뮤니티 질문 글',
        sentiment='감성 0.20 (전체 평균 0.67) · 만족도 0.2 / 10 · 기회점수 19.8 (1위)',
        insight='고객은 "어떤 제품이 좋은가"보다 "우리 집 이 자리에 맞는가"를 묻는다. 치수를 재고도 판단 기준을 몰라 답을 못 얻는다. '
                '자리 치수와 제품 설치 기준을 바로 견줘 주는 도구가 필요하다.'),
    dict(
        id='A2-2', file='CAM_A2-2', title='<em>빌트인 가전 자리</em>를 만들려고 주방을 고치는 고객',
        sub='에어컨 언급 글 제외 기회영역 3위 · 564건 · 네이버 블로그 87% (대부분 시공 업체 글)',
        lh='고객의 요청 (업체 글에 옮겨 적힌 것 포함)', rh='시공 업체가 본 현장',
        left=[('가지고 있는 인덕션 사이즈가 커서, 싱크대 상판 리폼을 해야할 것 같다고 하네요~가능할까요~?', 'blog', '업체'),
              ('여기를 조금 손보면 60cm 식기세척기가 들어갈까요?', 'tistory', '업체'),
              ('오래 써온 가스오븐을 없애고 그 자리 하부 수납장을 넣고 싶어요.', 'blog', '업체'),
              ('이사를 가려고 인덕션 쓰던것을 가스렌지로 바꾸려고 하는데 대리석 뒤쪽 공간이 남아서 복원을 하려고 합니다.', 'blog', '고객')],
        right=[('기존 하부장을 그대로 두면 식기세척기 폭과 깊이가 맞지 않아 설치가 불가능한 구조였습니다.', 'blog', '업체'),
               ('아파트마다 타공사이즈가 조금씩 달라 설치를 못하고 계셨습니다.', 'blog', '업체'),
               ('새로 이사 가는 집에는 식세기 자리가 아예 없고 배관도 새로 뽑아야 해서', 'blog', '업체'),
               ('이사 후 싱크대 타공 사이즈가 맞지 않아 설치가 어려운 상황이 자주 발생합니다.', 'blog', '업체')],
        emoji=['mechanic', 'cooking', 'carpentry_saw', 'toolbox', 'electric_plug'],
        needs=['식기세척기·인덕션·오븐이 지금 하부장·상판에 들어가는지 공사 전에 알고 싶다.',
               '이사할 때 옛 집 타공·장을 어떻게 되돌리고, 새 집에서 무엇을 고칠지 미리 정하고 싶다.'],
        pains=['하부장 폭·깊이, 상판 타공 크기가 제품과 달라 설치가 막힌다.',
               '맞는지 보려면 업체가 현장에 와야 하고, 안 맞으면 철거·리폼 비용이 든다.',
               '이사하면 같은 제품도 새 집 타공·배관이 달라 다시 공사한다.'],
        action='빌트인 가전을 넣거나 빼려고 업체를 불러 하부장 철거, 상판 타공·복원, 장 리폼을 맡긴다.',
        keywords='철거, 싱크대, 상판, 하부장, 식기세척기, 인덕션, 오븐, 리폼',
        artifact='싱크대 상판 타공 구멍, 식기세척기장·오븐장, 제품 설치 도면',
        sentiment='감성 0.88 (전체 평균 0.67) · 만족도 5.5 / 10 · 기회점수 13.6 (3위)',
        insight='빌트인 설치를 막는 것은 가전이 아니라 가구다. 하부장 안쪽 치수·상판 타공·배관 위치를 제품 설치 기준과 미리 견주면 '
                '업체 방문 전에 공사 여부와 고칠 곳을 정할 수 있다.'),
    dict(
        id='A2-0', file='CAM_A2-0', title='리모델링하며 <em>가전·가구 배치</em>를 다시 짜는 고객',
        sub='에어컨 언급 글 제외 기회영역 4위 · 537건 · 네이버 블로그 61% · 티스토리 36%',
        lh='고객·정보 글', rh='시공 업체 글',
        left=[('중요한 가구들은 인테리어 완료 1~2주전 대략적으로 사이즈 측정해서', 'blog', '고객'),
              ('키친핏 냉장고장을 제작하기 위해서', 'blog', '고객'),
              ('직원분들이 집사이즈와 거실사이즈 가구들을 샅샅히 물어보시며 내 니즈를 끌어내주시고', 'blog', '고객'),
              ('이사를 얼마전에 했는데 건조기가 있는 곳이 공간이 협소해서', 'tistory', '정보')],
        right=[('최신형 키친핏 냉장고를 빌트인으로 배치하기 위해서는', 'blog', '업체'),
               ('콘센트를 몇 개 늘릴지 정하기 전에 사용할 제품과 가구 배치를 한 장에 정리해 보세요.', 'tistory', '업체'),
               ('기존에 사용하시던 대형 양문형 프리스탠딩 냉장고와 김치냉장고', 'blog', '업체'),
               ('콘센트 작업이 가능하는지 문의주셔서 건조기 용량을 확인하고 설치해 드렸습니다!', 'cafe', '업체')],
        emoji=['building_construction', 'triangular_ruler', 'couch_and_lamp', 'television', 'electric_plug'],
        needs=['가구를 짜기 전에 넣을 가전 모델과 자리를 정하고 싶다.',
               '바뀐 마감·가구와 가전이 함께 놓였을 때 어울리는지 보고 싶다.'],
        pains=['가구 제작·콘센트 공사가 가전 결정보다 먼저 와서 대략 잰 치수로 정한다.',
               '냉장고장·TV 벽 같은 자리는 공사가 끝나면 바꾸기 어렵다.',
               '마감 색과 가전 색이 어울리는지 시공이 끝나야 안다.'],
        action='리모델링 중에 냉장고장·TV 벽·수납장 자리를 정하고, 그에 맞춰 가구 제작과 콘센트 공사를 맡긴다.',
        keywords='인테리어, 가구, 배치, 수납, 냉장고, 거실, 리모델링, 조명',
        artifact='냉장고장·수납장 가구 도면, 콘센트 위치표, 인테리어 시안',
        sentiment='감성 0.81 (전체 평균 0.67) · 만족도 5.0 / 10 · 기회점수 13.1 (4위)',
        insight='리모델링 고객에게 가전은 가구 도면에 들어갈 값이다. 공사 전에 가전 모델·자리·콘센트를 3D로 함께 정하면 '
                '대략 잰 치수로 가구를 짜는 위험이 줄어든다.'),
]

EMOJI_POS = [(54, 52, 128), (0, 150, 74), (162, 150, 74), (6, 0, 62), (168, 4, 62)]  # (left, top, size): 가운데 큰 것 + 네 귀퉁이


def cam_html(c):
    def voices(items):
        return ''.join(f'<p>“{E(q)}” <span>— {SRC_NAME[s]} · {WRITER[w]}</span></p>' for q, s, w in items)
    em = ''.join(f'<img src="icons/{n}.png" style="left:{x}px;top:{y}px;width:{w}px">'
                 for n, (x, y, w) in zip(c['emoji'], EMOJI_POS))
    body = f"""<div class="wrap">
<div class="center"><span class="pill">Customer Action Map | {c['id']}</span><h1>{c['title']}</h1><div class="sub">{E(c['sub'])}</div></div>
<div class="voices"><div class="bubble l"><h4>{c['lh']}</h4>{voices(c['left'])}</div><div class="emojis">{em}</div>
<div class="bubble r"><h4>{c['rh']}</h4>{voices(c['right'])}</div></div>
<div class="tables">
<table><tr><th>Needs</th><td>{bullets(c['needs'])}</td></tr><tr><th>Pain Points</th><td>{bullets(c['pains'])}</td></tr></table>
<table><tr><th>Action</th><td>{E(c['action'])}</td></tr><tr><th>Keywords</th><td>{E(c['keywords'])}</td></tr>
<tr><th>Artifact</th><td>{E(c['artifact'])}</td></tr><tr><th>Sentiment</th><td>{E(c['sentiment'])}</td></tr>
<tr class="key"><th>Key Insight</th><td>{E(c['insight'])}</td></tr></table></div>
<div class="note">인용은 수집 원문에 그대로 있는 문장이다(맞춤법 그대로). 감성은 KNU 감성사전 평균(−2~+2), 만족도·기회점수는 0~10 척도의 기회영역 값.</div>
</div>"""
    return page(body, 1000)


# ---------------------------------------------------------------- 페르소나
PERSONA = [
    dict(id='P1', title='준공 20년 아파트 리모델링을 앞둔 44세 회사원 <em>박서연</em>씨',
         about=['#44세 #구축 아파트 32평', '#주방·거실 리모델링', '#냉장고장 맞춤 제작 #키친핏 고민'],
         goal='공사 전에 가전 모델과 자리를 정해, 가구 도면과 콘센트 공사에 그대로 반영하는 것',
         rows=[('새 마감과 가전이 함께 놓였을 때 어울리는지 공사 전에 보고 싶어',
                '제품 사진과 시안만으로 완성 모습을 상상해야 해서, 시공이 끝나야 어울리는지 알게 됩니다.',
                '스캔한 우리 집 3D에서 가전·가구·마감 조합을 바꿔 가며 비교', '웹 3D 편집기'),
               ('냉장고장·수납장을 짜기 전에 들어갈 가전을 확정하고 싶어',
                '가구 제작 일정이 먼저 와서 대략 잰 치수로 장을 짜고, 맞지 않으면 다시 공사합니다.',
                '제품 치수·이격을 장 치수와 견줘 적합·조건부·불가·판정 불가로 판정', '설치 판정 엔진'),
               ('가구 업체·기사와 같은 기준으로 이야기하고 싶어',
                '가구 업체, 가전 기사, 전기 공사가 따로 움직여 정한 내용이 중간에 끊깁니다.',
                '확정한 배치와 판정 결과를 저장해 설치 상담 신청으로 전달', '설치 신청')]),
    dict(id='P2', title='첫 신축 아파트 입주를 앞둔 33세 신혼부부 <em>이도윤</em>씨',
         about=['#33세 #신혼부부', '#신축 아파트 25평 입주', '#혼수가전 한꺼번에 #기본 냉장고장'],
         goal='입주 전에 여러 가전을 함께 놓아 보고, 우리 집에 들어가는 조합만 주문하는 것',
         rows=[('냉장고·세탁기·건조기·TV를 어디에 둘지 한 번에 정하고 싶어',
                '커뮤니티에 자리 사진을 올려 물어도 사람마다 답이 달라 결국 감으로 정합니다.',
                '말로 조건을 말하면 AI 하우니가 맞는 제품과 배치를 추천', 'AI 하우니'),
               ('산 뒤에 안 들어가는 일은 피하고 싶어',
                '폭·높이만 재고 이격·여유 공간 기준은 몰라, 설치 날 기사에게 처음 듣습니다.',
                '제품을 놓는 순간 설치 판정과 치수마다 몇 mm 남거나 모자란지 표시', '설치 판정 엔진'),
               ('여러 가전을 함께 놓은 모습을 미리 보고 싶어',
                '매장·온라인 사진은 제품 하나씩이라, 함께 놓은 모습은 머릿속으로 그려야 합니다.',
                '우리 집 3D에 여러 제품을 함께 놓고 색·위치를 바꿔 비교', '웹 3D 편집기')]),
    dict(id='P3', title='쓰던 빌트인 가전을 들고 이사하는 39세 두 아이 아빠 <em>최민준</em>씨',
         about=['#39세 #전세 이사', '#쓰던 식기세척기·인덕션', '#옛 집 원상복구 #새 집 하부장'],
         goal='이사 갈 집에 쓰던 가전이 들어가는지, 옛 집은 무엇을 되돌릴지 이사 전에 정하는 것',
         rows=[('쓰던 가전이 새 집에 들어가는지 이사 전에 알고 싶어',
                '새 집 하부장·상판 타공이 쓰던 제품과 달라, 이사 날 설치가 막히거나 공사가 생깁니다.',
                '새 집 3D에 쓰던 가전 모델을 놓고 판정, 장 칸·벽감 자리는 줄자로 잰 값으로 다시 판정', '3D 공간 생성 · 설치 판정 엔진'),
               ('옛 집 원상복구와 새 집 공사를 한 번에 정리하고 싶어',
                '타공 복원, 장 철거·리폼을 업체마다 따로 묻고 견적을 받습니다.',
                '안 되는 이유와 고치는 법을 모은 체크 목록을 설치 신청으로 기사에게 전달', '설치 신청'),
               ('안 맞으면 가져갈지 새로 살지 빨리 정하고 싶어',
                '공사할지 새로 살지 정하려면 매장과 업체를 따로 돌며 물어야 합니다.',
                '그 자리에 들어가는 다른 제품을 대안으로 받고 할인·예상가까지 확인', '설치 판정 엔진 · 대안 추천')]),
]


def persona_html(p):
    photo = next((f'../persona_{p["id"]}.{ext}' for ext in ('jpg', 'png', 'jpeg') if (OUT / f'persona_{p["id"]}.{ext}').exists()), None)
    ph = f'<img src="{photo}">' if photo else '사진 자리'
    rows = ''.join(f'<div class="c d">{E(d)}</div><div class="c p">{E(pn)}</div><div class="c s"><div>{E(s)}<small>{E(t)}</small></div></div>'
                   for d, pn, s, t in p['rows'])
    body = f"""<div class="wrap"><div class="center"><h1>{p['title']}</h1><div class="sub">고객 대표 페르소나 {p['id']} (가상 인물)</div></div>
<div class="about"><div class="a"><b>About</b>{'<br>'.join(E(x) for x in p['about'])}</div><div class="photo">{ph}</div>
<div class="g"><b>Goal</b>{E(p['goal'])}</div></div>
<div class="pgrid"><div class="h">Desire</div><div class="h">Pain Points</div><div class="h sol">예상 솔루션</div>{rows}</div></div>"""
    return page(body, 1000)


# ---------------------------------------------------------------- 서비스 정의서
def service_html():
    def sec(t, b, cls=''):
        return f'<div class="sec"><div class="t">{t}</div><div class="b {cls}">{b}</div></div>'
    li = lambda xs: '<ul>' + ''.join(f'<li>{x}</li>' for x in xs) + '</ul>'
    left = (sec('Target', '<div class="tgt">' + ''.join(f'<div>• {x}</div>' for x in
            ['구축 아파트 리모델링 가구', '신축 아파트 입주 가구', '쓰던 가전을 들고 이사하는 가구', 'LG 설치 기사·상담사']) + '</div>')
            + '<div class="shot"><img src="app_3d.jpg"></div>'
            + '<div class="tags">' + ''.join(f'<span>#{t}</span>' for t in
              ['우리집3D', '빌트인가전', '설치판정', 'LiDAR스캔', 'AI하우니', '이사·리모델링']) + '</div>')
    right = (sec('Key Value', li(['따로 보던 가전·가구를 <b>한 공간에서 조합 비교</b>',
                                  '주문·공사 전에 <b>설치 조건과 추가로 확인할 항목</b> 확인',
                                  '판정마다 <b>치수별로 몇 mm 남거나 모자란지</b> 근거 표시',
                                                                    '고른 배치와 확인할 내용을 저장해 <b>상담·설치 준비</b>']))
             + sec('Concept', li(['스캔·도면으로 만든 <b>우리 집 3D에 가전을 미리 놓아 본다</b>',
                                  '가전·가구를 직접 배치하며 <b>여러 조합을 비교</b>한다',
                                  '주문·공사 전에 <b>설치할 수 있는지, 더 확인할 것은 무엇인지</b> 안다']))
             + sec('Touch Point', li(['<b>웹 3D 편집기</b>: 제품을 배치하고 바꾸면 설치 판정',
                                      '<b>AI 하우니</b>: 사용자에게 맞는 제품과 배치 추천',
                                      '<b>설치 신청</b>: 고른 제품과 판정 결과를 기사에게 전달']))
             + sec('Key<br>Accelerator', li(['<b>3D 공간 생성</b>: 스캔·도면에서 벽·문·창을 읽어 우리 집을 3D로 구현',
                                            '<b>설치 판정 엔진</b>: 제품 치수·이격을 우리 집 치수와 비교해 4단계 판정',
                                            '<b>AI 하우니</b>: 말과 사진을 조건으로 바꿔 맞는 제품·조합 추천',
                                            '<b>공식 근거 카탈로그</b>: LGE.COM에서 확인한 제품 1,258개의 치수·이격'])))
    body = f"""<div class="wrap">{sec('서비스 정의', '우리 집 3D에 가전을 미리 놓아 보고 설치 조건까지 확인하는 공간 설계 서비스, LG HouseTwin', 'big')}
<div class="svc"><div>{left}</div><div>{right}</div></div></div>"""
    return page(body, 1000)


def shoot(name, doc, h):
    f = SRC / f'{name}.html'
    f.write_text(doc, encoding='utf-8')
    png = OUT / f'{name}.png'
    subprocess.run([str(EDGE), '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=2',
                    f'--window-size=1280,{h}', f'--screenshot={png}', f.as_uri()], check=True, capture_output=True)
    trim_bottom(png)
    print('saved', png.name)


def trim_bottom(png, pad=56):
    from PIL import Image, ImageChops
    im = Image.open(png).convert('RGB')
    box = ImageChops.difference(im, Image.new('RGB', im.size, 'white')).getbbox()
    if box and box[3] + pad < im.height:
        im.crop((0, 0, im.width, box[3] + pad)).save(png)


if __name__ == '__main__':
    for c in CAM:
        shoot(c['file'], cam_html(c), 1000)
    for p in PERSONA:
        shoot(f'persona_card_{p["id"]}', persona_html(p), 1000)
    shoot('서비스정의서', service_html(), 1000)
