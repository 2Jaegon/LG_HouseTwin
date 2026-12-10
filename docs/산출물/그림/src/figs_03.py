"""03 시스템 아키텍처 그림: 전체 구성도, 서버 안 구조, 도면 올리기 흐름"""
from pathlib import Path

from figlib import Fig, _tw

OUT = Path(__file__).resolve().parent.parent
L, R, T, B = (0, 0.5), (1, 0.5), (0.5, 0), (0.5, 1)
GRAY = "#f4f4f4"


def overview():
    f = Fig("03_전체구성도", 1440, 900)
    # 사용자
    f.add("g_user", "group", 20, 50, 210, 330, "사용자", fs=13, bold=True)
    f.add("scan", "rrect", 40, 95, 170, 60, "아이폰 LiDAR 앱\n(UGScan, USDZ 내보내기)", fs=11)
    f.add("browser", "rrect", 40, 215, 170, 70, "브라우저\n고객 · 기사 · 관리자\n(PC · 휴대폰)", fs=11, bold=True)
    f.edge("scan", "browser", "dashopen", "USDZ 파일", pa=B, pb=T)
    # 웹
    f.add("g_web", "group", 270, 50, 250, 200, "웹: Cloudflare Pages", fs=13, bold=True)
    f.add("spa", "rect", 290, 95, 210, 60, "정적 SPA (빌드 없음)\nHTML · JS 모듈 · three.js 0.160", fs=11)
    f.add("pwa", "rect", 290, 175, 210, 50, "PWA (sw.js)\n홈 화면 설치 · 파일 캐시", fs=11)
    f.edge("browser", "spa", "arrow", "웹 파일 (HTTPS)", pa=(1, 0.25), pb=L, lpos=0.45)
    # 서버
    f.add("g_srv", "group", 560, 50, 450, 570, "API 서버: AWS Lightsail 서울 (Ubuntu 24.04, 메모리 2 GB)", fs=13, bold=True)
    f.add("caddy", "rect", 590, 95, 390, 50, "Caddy: HTTPS (Let's Encrypt 자동 갱신), 요청 200 MB까지", fs=11)
    f.add("api", "rect", 590, 175, 390, 60, "Uvicorn · FastAPI (lgb-api, systemd)\nAPI 경로 169개 · 문지기 gate.py", fs=11, bold=True)
    f.add("svc", "rect", 590, 265, 390, 110,
          "서비스 계층 Service (mixin 19개)\n계정 · 집 만들기 · 배치 · 판정·추천(recommender)\n살아 보기(sim) · 변환(worker) · AI 모듈", fs=11, bold=True)
    f.add("db", "cylinder", 590, 415, 120, 85, "SQLite\napp.sqlite3\n(계정·집·저장본)", fs=10)
    f.add("files", "cylinder", 725, 415, 120, 85, "파일\nstorage/projects\n(USDZ·room.json·glb)", fs=10)
    f.add("data", "cylinder", 860, 415, 120, 85, "정적 데이터 data/\n(카탈로그·마감재·\n도면·3D 모델)", fs=10)
    f.text(590, 520, 390, 80, "서버 .env(git 제외): AI 키, 관리자 계정, 할인 시트 주소\nBlender는 기본 꺼짐 (USE_BLENDER=0)\n8000 포트는 밖에 열지 않는다 (Caddy만 부름)",
           fs=10, align="left", color="#555555")
    f.edge("browser", "caddy", "arrow", "API 호출 (HTTPS, JSON)", pa=(1, 0.75), pb=L,
           pts=[(245, 267), (245, 300), (540, 300), (540, 120)], lpos=0.42)
    f.edge("caddy", "api", "arrow", "127.0.0.1:8000", pa=B, pb=T)
    f.edge("api", "svc", "arrow", pa=B, pb=T)
    f.edge("svc", "db", "arrow", pa=(0.15, 1), pb=T)
    f.edge("svc", "files", "arrow", pa=(0.5, 1), pb=T)
    f.edge("svc", "data", "arrow", pa=(0.85, 1), pb=T)
    # 외부
    f.add("g_ext", "group", 1060, 50, 360, 570, "외부 서비스", fs=13, bold=True)
    f.add("ai", "rect", 1080, 95, 320, 64, "AI: Claude · OpenAI · Gemini\n서버 키로 고른다 (도면 숫자, 하우니 말·사진)\n실사 이미지는 OpenAI 이미지 모델", fs=10)
    f.add("glogin", "rect", 1080, 185, 320, 44, "구글 로그인 (ID 토큰 확인)", fs=11)
    f.add("osm", "rect", 1080, 255, 320, 44, "OpenStreetMap Nominatim (주소 → 위도·경도)", fs=11)
    f.add("sheet", "rect", 1080, 325, 320, 50, "구글 시트: 할인 혜택 (공개 읽기, 10분 기억)", fs=11)
    f.add("n8n", "rect", 1080, 415, 320, 50, "할인 수집 PC (n8n)", fs=11)
    f.add("lge", "rect", 1080, 520, 320, 60, "LGE.COM\n제품 공식 정보 · 대표 사진 · 구매 페이지", fs=11)
    f.edge("n8n", "sheet", "arrow", "올린다", pa=T, pb=B)
    f.edge("lge", "n8n", "arrow", "모은다", pa=T, pb=B)
    f.edge("svc", "ai", "arrow", pa=(1, 0.1), pb=L)
    f.edge("svc", "glogin", "arrow", pa=(1, 0.3), pb=L)
    f.edge("svc", "osm", "arrow", pa=(1, 0.5), pb=L)
    f.edge("svc", "sheet", "arrow", pa=(1, 0.7), pb=L)
    f.edge("svc", "lge", "arrow", "제품 사진", pa=(1, 0.9), pb=L, lpos=0.7)
    # 팀 PC
    f.add("g_pc", "group", 20, 660, 520, 220, "팀 PC (개발 · 인터넷 없이 시연)", fs=13, bold=True)
    f.add("agent", "rrect", 40, 705, 150, 60, "AI 비서\nClaude Code · Codex", fs=11)
    f.add("mcp", "rect", 215, 705, 140, 60, "MCP 서버\n(stdio, 도구 20개)", fs=11)
    f.add("local", "rect", 380, 705, 140, 60, "uv run lgb-api\n(웹 + API 한 번에)", fs=11)
    f.add("lstore", "cylinder", 290, 790, 150, 70, "같은 Service ·\n로컬 storage/", fs=10)
    f.edge("agent", "mcp", "arrow", pa=R, pb=L)
    f.edge("mcp", "lstore", "arrow", pa=B, pb=(0.3, 0))
    f.edge("local", "lstore", "arrow", pa=B, pb=(0.7, 0))
    # 개발·배포
    f.add("g_dev", "group", 580, 660, 840, 220, "개발 · 배포", fs=13, bold=True)
    f.add("gh", "rect", 600, 735, 220, 70, "GitHub (팀 저장소)\njaegon 브랜치에 PR 머지", fs=11, bold=True)
    f.add("pages", "rect", 880, 700, 250, 60, "Cloudflare Pages 빌드\npages-build.sh → config.js에 API 주소", fs=10)
    f.add("act", "rect", 880, 790, 250, 60, "GitHub Actions deploy-api.yml\n서버 코드가 바뀐 머지만", fs=10)
    f.add("upd", "rect", 1160, 790, 250, 60, "SSH (갱신 명령만 되는 키)\nupdate-server.sh: git pull · uv sync · 재시작", fs=10)
    f.text(1170, 705, 230, 50, "→ 웹은 Pages에, API는 Lightsail에\n머지하면 둘 다 자동 반영", fs=10, align="left", color="#555555")
    f.edge("gh", "pages", "arrow", pa=(1, 0.3), pb=L)
    f.edge("gh", "act", "arrow", pa=(1, 0.7), pb=L)
    f.edge("act", "upd", "arrow", pa=R, pb=L)
    return f


def layers():
    f = Fig("03_서버구조", 1290, 820)
    # 1층: 입구
    f.add("g_in", "group", 20, 20, 1220, 130, "1. 입구 (services/api, services/mcp-server)", fs=13, bold=True)
    f.add("http", "rect", 40, 60, 360, 70, "웹 API: FastAPI main.py\n경로 169개, 입력은 pydantic 스키마", fs=11, bold=True)
    f.add("gate", "rect", 430, 60, 360, 70, "문지기 gate.py\n집 변경 = 고객 링크 토큰 또는 권한 있는 로그인\n도면 IP당 시간 20번", fs=10)
    f.add("mcp", "rect", 820, 60, 400, 70, "MCP 서버 server.py (팀 PC, stdio)\n도구 20개, 판정은 Service 결과 그대로", fs=11, bold=True)
    f.edge("http", "gate", "arrow", pa=R, pb=L)
    # 2층: 서비스
    f.add("g_svc", "group", 20, 180, 1220, 250, "2. 서비스 계층: core.service.Service 하나 (웹과 MCP가 같이 쓴다)", fs=13, bold=True)
    f.add("base", "rect", 40, 220, 280, 190,
          "Service 본체 (service.py)\n\n집 만들기 (스캔 · 도면)\n배치 · 판정 · 영역\n저장본 · 버전\n카탈로그 · 살아 보기\n계정 연결 (accounts.py)", fs=11)
    groups = [
        ("m_kit", 340, "주방·맞춤가구 (10)",
         "CabinetMixin 맞춤장\nRunMixin 벽면 가구 줄\nPlanMixin 범위 → 배치안\nAreaMixin 주방 영역\nAssemblyMixin 설계안\nAsmEditMixin 설계안 편집\nLayoutMixin 레이아웃 탐색\nReferenceMixin 레퍼런스\nKitchenMixin 하우니 주방\nCooktopMixin 인덕션·후드"),
        ("m_ai", 580, "하우니·추천 (3)", "ComboMixin 조합 추천\nLifeMixin 생활 이야기\nAddonMixin 더하면 좋은 것"),
        ("m_pl", 800, "배치 (3)", "GroupMixin 밀착·충돌·묶음\nLaundryMixin 세탁 적층\nLightMixin 조명 15종"),
        ("m_home", 1020, "집·보기 (3)", "WallMixin 도면 벽 확인\nHomeMixin 우리 집 정보·설비\nPhotorealMixin 실사"),
    ]
    for sid, x, title, body in groups:
        w = 220 if sid == "m_kit" else 200
        f.add(sid, "rect", x, 220, w, 190, f"{title}\n\n{body}", fs=10, valign="top")
    f.edge("gate", "g_svc", "arrow", pa=B, pb=((610 - 20) / 1220, 0))
    f.edge("mcp", "g_svc", "arrow", pa=B, pb=((1020 - 20) / 1220, 0))
    # 3층: 계산 모듈
    f.add("g_lib", "group", 20, 460, 1220, 170, "3. 계산 모듈 (순수 Python, 판정·점수는 여기서)", fs=13, bold=True)
    f.add("rec", "rect", 40, 500, 290, 110, "recommender\nfit 판정 · pose 자유 배치 · cmf 색재질\nfinder 찾기 · benefits 할인\nlight_policy · laundry_stack · collide", fs=10)
    f.add("sim", "rect", 345, 500, 230, 110, "sim\ndaylight 채광 · wifi 와이파이\nflow 동선 · geocode 주소\n결과에 assumptions", fs=10)
    f.add("wrk", "rect", 590, 500, 290, 110, "worker (blender-worker)\nconverter USDZ → room.json (usd-core)\nplan_* 도면 픽셀 → 벽 · glb 만들기\nrunner Blender (선택)", fs=10)
    f.add("aim", "rect", 895, 500, 325, 110, "AI 모듈 (core만 AI를 부른다)\nplan_read 도면 숫자 · ai_style 말로 꾸미기\nai_products 조건 · ai_life 생활 · combos 조합\nphotoreal 실사 · ai_reference 레퍼런스", fs=10)
    f.edge("g_svc", "g_lib", "arrow", "부른다", pa=((660 - 20) / 1220, 1), pb=((660 - 20) / 1220, 0))
    # 4층: 저장
    f.add("g_st", "group", 20, 660, 1220, 140, "4. 저장", fs=13, bold=True)
    f.add("sq", "cylinder", 40, 695, 280, 85, "SQLite (store.py, WAL)\ndocs · counters · audit_logs", fs=10)
    f.add("fs", "cylinder", 345, 695, 280, 85, "파일 storage/projects/<집>/\nscan/room.json · plan/ · glb · 그림", fs=10)
    f.add("dt", "cylinder", 650, 695, 280, 85, "data/ (git에 있음, 읽기만)\ncatalog · finishes · drawings · models", fs=10)
    f.add("mem", "rect", 955, 705, 265, 65, "메모리 (재시작하면 비워짐)\n작업 단계 · 로그인 잠금 · 호출 한도", fs=10, fill=GRAY)
    f.edge("g_lib", "g_st", "arrow", "읽기 · 쓰기", pa=((660 - 20) / 1220, 1), pb=((660 - 20) / 1220, 0))
    f.edge("g_svc", "g_st", "arrow", "쓰기", pa=(1, 0.85), pb=(1, 0.2), pts=[(1262, 392.5), (1262, 688)], lpos=0.5)
    return f


def plan_flow():
    f = Fig("03_도면올리기_흐름", 1300, 780)
    lanes = [("br", "브라우저"), ("api", "FastAPI · 문지기"), ("svc", "Service"), ("px", "worker\n(도면 픽셀)"),
             ("ai", "AI 서비스"), ("st", "저장\n(SQLite · 파일)")]
    xs = {}
    for i, (sid, name) in enumerate(lanes):
        x = 40 + i * 210
        xs[sid] = x + 80
        f.add(sid, "rect", x, 20, 160, 50, name, fs=12, bold=True, fill=GRAY)
        f.add(sid + "_l", "rect", x + 79, 70, 2, 650, "", stroke="#999999", fill="#999999")

    y = [100]

    def msg(a, b, label, dashed=False, dy=52):
        yy = y[0]
        fa = f.add(f"{a}{b}{yy}a", "rect", xs[a] - 0.5, yy, 1, 1, "", stroke="none", fill="none")
        fb = f.add(f"{a}{b}{yy}b", "rect", xs[b] - 0.5, yy, 1, 1, "", stroke="none", fill="none")
        f.edge(fa, fb, "dashopen" if dashed else "arrow")
        lw = _tw(label, 11) + 12
        f.add(f"{a}{b}{yy}t", "rect", (xs[a] + xs[b]) / 2 - lw / 2, yy - 24, lw, 18, label, fs=11,
              fill="#ffffff", stroke="#ffffff")
        y[0] += dy

    def self_note(a, label, dy=52):
        yy = y[0]
        f.add(f"n{a}{yy}", "rect", xs[a] + 8, yy - 14, 190, 34, label, fs=10, fill="#ffffff")
        y[0] += dy

    msg("br", "api", "① POST /api/projects/from-plan (그림, 작업 번호)")
    self_note("api", "② 같은 IP 시간당 20번? 넘으면 429\n20 MB 넘으면 거절")
    msg("api", "svc", "③ create_project_from_plan")
    self_note("svc", "④ 확장자·파일 앞머리 확인\n단계 = read")
    msg("svc", "px", "⑤ 벽 · 치수 눈금 자리 찾기")
    msg("svc", "ai", "⑥ 치수 줄 · 방 칸마다 잘라 숫자·이름만 묻기")
    msg("ai", "svc", "⑦ 숫자 · 방 이름 (JSON)", dashed=True)
    msg("svc", "px", "⑧ 눈금에 숫자 맞춰 mm 평면 → room.json")
    msg("svc", "st", "⑨ 집 문서 · room.json · plan/read.json · 도면 원본")
    self_note("svc", "⑩ 단계 = scene\nglb 다시 만들기")
    msg("svc", "st", "⑪ glb 저장")
    msg("svc", "api", "⑫ 집 정보 (집 번호, 고객 링크)", dashed=True)
    msg("api", "br", "⑬ 201 → 벽 확인 화면 → 3D 편집기", dashed=True)
    f.text(40, 735, 1220, 40,
           "만드는 동안 브라우저는 GET /api/progress/{작업 번호}로 단계(read → scene → done)를 묻는다. 같은 도면을 다시 올리면 ⑤~⑦ 대신 전에 읽은 결과를 쓴다 (내용 해시). "
           "못 읽으면 ⑨ 전에 멈추고 이유 한 문장을 돌려준다.", fs=10, align="left", color="#444444")
    return f


if __name__ == "__main__":
    for fn in (overview, layers, plan_flow):
        p = fn().save(OUT)
        print(p)
