# 서버 배포 (LG HouseTwin)

웹 화면은 Cloudflare Pages, API는 AWS Lightsail에 올린다. 도메인을 따로 사지 않고, 웹은 `pages.dev`, API는 고정 IP를 이름에 담는 무료 와일드카드 DNS `sslip.io`를 쓴다. 누구 도움 없이 바로 HTTPS까지 열린다.

| 구분 | 어디에 | 주소 |
|---|---|---|
| 웹 (apps/web, 빌드 없는 정적 SPA) | Cloudflare Pages `lg-housetwin` | https://lg-housetwin.pages.dev |
| API (FastAPI) | Lightsail `HouseTwin` (서울) 고정 IP 54.116.67.76 | https://api-housetwin.54-116-67-76.sslip.io |
| HTTPS | Lightsail 안 Caddy → 127.0.0.1:8000 | Let's Encrypt 인증서 자동 발급·갱신 |

`api-housetwin.54-116-67-76.sslip.io`는 sslip.io가 이름 속 IP(54.116.67.76)를 그대로 돌려줘서 DNS 등록이 필요 없다. 나중에 우리 도메인을 사면 Caddyfile 주소, Pages `API_BASE`, 서버 `.env` 세 군데만 바꾸면 된다.

팀 PC에서 `start.bat`으로 돌리는 방식은 그대로다. `apps/web/config.js`의 `LGB_API`가 비어 있으면 웹과 API가 같은 서버에서 돈다.

## 1. API 서버 (Lightsail)

방화벽: 22(내 IP만), 80, 443. 8000은 열지 않는다 (Caddy만 안에서 부른다).

코드는 팀 저장소 [2Jaegon/LG_HouseTwin](https://github.com/2Jaegon/LG_HouseTwin)의 `jaegon` 브랜치에서 받는다. 비공개 저장소라 서버에 읽기 전용 deploy key를 하나 둔다.

### deploy key (서버마다 한 번)

서버에서:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C housetwin-server
cat ~/.ssh/id_ed25519.pub
```

나온 공개 키 한 줄을 팀 저장소 Settings → Deploy keys → Add deploy key에 넣는다. **Allow write access는 끈다** (읽기만). 저장소 관리자 PC에서는 `gh repo deploy-key add key.pub -R 2Jaegon/LG_HouseTwin -t housetwin-server`로도 된다. 개인 키는 서버 밖으로 꺼내지 않는다.

### 처음 한 번

```bash
ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts
git clone -b jaegon git@github.com:2Jaegon/LG_HouseTwin.git ~/apps/lg-ax-builtin
bash ~/apps/lg-ax-builtin/deploy/setup-server.sh api-housetwin.54-116-67-76.sslip.io https://lg-housetwin.pages.dev
```

폴더 이름 `lg-ax-builtin`은 systemd 서비스에 걸려 있어서 저장소를 옮긴 뒤에도 그대로 쓴다.

`setup-server.sh`가 하는 일: git·Caddy·uv 설치 → `~/apps/lg-ax-builtin`에 팀 저장소 `jaegon` 받기 → `uv sync` → `.env` 생성(chmod 600) → systemd `lgb-api` 등록 → `/etc/caddy/Caddyfile` 적용.

### 예전 저장소에서 옮기기 (2026-12-06, 이미 돌던 서버에서 한 번만)

예전에는 jiye-1111/lg-ax-builtin `main`에서 받았다. deploy key를 등록한 뒤:

```bash
cd ~/apps/lg-ax-builtin
ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts
git remote set-url origin git@github.com:2Jaegon/LG_HouseTwin.git
git fetch origin jaegon
git checkout -B jaegon origin/jaegon
bash deploy/update-server.sh
```

`.env`, `storage/`는 git에 없어서 그대로 남는다.

서버 `.env`에서 배포용으로 바뀌는 값:

| 키 | 값 |
|---|---|
| `API_HOST` / `API_PORT` | `127.0.0.1` / `8000` |
| `PUBLIC_BASE_URL` | `https://lg-housetwin.pages.dev` (고객 링크에 쓰임) |
| `CORS_ORIGINS` | `https://lg-housetwin.pages.dev` |
| `USE_BLENDER` | `0` (서버엔 Blender 없음, 렌더는 Python 폴백) |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | 기사 승인용 관리자 계정. 비밀번호는 서버 `.env`에만 둔다 ([accounts.md](specs/accounts.md)) |

MCP HTTP는 서버에서 열지 않는다.

코드를 고친 뒤 반영 (팀 저장소 `jaegon` 최신을 받는다. 다른 브랜치를 올려 보려면 `BRANCH=<브랜치>`):

```bash
bash ~/apps/lg-ax-builtin/deploy/update-server.sh
```

상태·로그: `sudo systemctl status lgb-api`, `journalctl -u lgb-api -n 100`, `journalctl -u caddy -n 50`.

확인: https://api-housetwin.54-116-67-76.sslip.io/api/health 가 `{"ok":true,...}`

### 머지하면 자동으로 갱신 (GitHub Actions, 2026-12-07)

`jaegon`에 서버 코드(`services/`, `data/`, `deploy/`, `pyproject.toml`, `uv.lock`)가 머지되면 `.github/workflows/deploy-api.yml`이 서버에 접속해 위 `update-server.sh`를 돌린다. 손으로 다시 돌리려면 `gh workflow run deploy-api.yml`.

| 저장소 비밀값 | 내용 |
|---|---|
| `DEPLOY_SSH_KEY` | 자동 배포 전용 개인 키 (이름 `github-actions-deploy-housetwin`). 사람 PC에는 두지 않는다 |
| `DEPLOY_KNOWN_HOSTS` | 서버 지문 (`ssh-keyscan 54.116.67.76` 결과). 엉뚱한 서버에 붙지 않게 확인한다 |
| `DEPLOY_HOST` / `DEPLOY_USER` | 서버 주소 / 접속 계정 |

서버 `~/.ssh/authorized_keys`에는 이 키의 공개 키가 `command="bash ~/apps/lg-ax-builtin/deploy/update-server.sh",no-pty,…`로 등록돼 있다. 이 키로 접속하면 무슨 명령을 보내든 갱신 스크립트만 돈다.
키를 바꾸려면: 새 키를 만들어 `gh secret set DEPLOY_SSH_KEY < 새키`, 서버 `authorized_keys`의 그 줄을 새 공개 키로 바꾼다. 서버를 옮기면 `DEPLOY_HOST`와 `DEPLOY_KNOWN_HOSTS`도 바꾼다.


### 내 PC에서 서버 갱신하기 (배포할 PC마다 한 번)

서버 안에서 위 명령을 치는 대신 내 PC에서 한 줄로 갱신한다. 2026-12-07 현재 접속 키가 있는 PC는 개발 PC(DESKTOP-1TISKR6) 한 대다.

```bash
ssh housetwin 'bash ~/apps/lg-ax-builtin/deploy/update-server.sh'
```

다른 PC에서도 하려면 그 PC에서 새 키를 만든다. 남의 개인 키 파일은 복사하지 않는다.

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/lightsail_housetwin -C "<내 이름>-housetwin"
cat ~/.ssh/lightsail_housetwin.pub        # 이 한 줄(공개 키)을 접속되는 사람에게 준다
```

접속되는 사람이 그 줄을 서버에 더한다: `ssh housetwin 'cat >> ~/.ssh/authorized_keys'`에 붙여 넣고 Ctrl+D.
그다음 내 PC `~/.ssh/config`에 적는다:

```
Host housetwin
    HostName 54.116.67.76
    User ubuntu
    IdentityFile ~/.ssh/lightsail_housetwin
    IdentitiesOnly yes
```

누가 언제 갱신하는지는 [team.md](team.md) 6장.

### 서버에서 Blender 쓰기

실사 버튼은 이미지 AI가 먼저 그리고, AI를 못 쓰거나 10분 한도를 넘기면 서버의 Blender가 보던 시점 그대로 그린다.
도면으로 만든 집도 같다. 화면 없이 돌아가므로 서버에 모니터나 GPU가 없어도 된다.

```bash
sudo snap install blender --classic
sudo apt-get install -y libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libsm6 libxkbcommon0 libegl1
/snap/bin/blender -b --version
```

`.env`에 아래 값을 넣고 `sudo systemctl restart lgb-api`. `/api/health`의 `blender`에 경로가 나오면 켜진 것이다.

```
BLENDER_BIN=/snap/bin/blender
USE_BLENDER=1
BLENDER_WIDTH=960
BLENDER_SAMPLES=16
```

메모리 2GB 서버에서 기본 크기(1600px, 64샘플)로 돌리면 메모리가 모자라 중간에 꺼진다. 위처럼 줄여서 쓴다.
렌더는 한 번에 하나만 돌고, 도는 동안에도 웹 요청이 밀리지 않게 우선순위를 낮춰 실행한다.

### 데이터베이스를 Supabase(Postgres)로

`.env`에 `DB_BACKEND=postgres`와 `DATABASE_URL`(Session pooler 주소)이 있으면 집·계정·저장본·기록을 Postgres(`lgb` 스키마)에 쓴다.
셋 다 비우면 `storage/app.sqlite3`를 쓴다. glb·room.json 같은 파일은 그대로 `storage/projects/`에 남는다.
팀 PC는 비워 둔다 (운영 데이터와 섞이지 않게). PC에서도 같은 Supabase를 쓰려면 `DB_SCHEMA=lgb_pc`처럼 스키마를 따로 둔다
(집의 glb·room.json은 컴퓨터마다 따로 있어서, 표를 같이 쓰면 다른 컴퓨터에서 만든 집이 파일 없이 보인다). 넣을 값과 비밀번호 적는 법은 `.env.example`의 '저장소' 부분.

`DB_BACKEND=postgres`인데 연결 정보가 없거나 틀리면 서버는 SQLite로 대신 켜지지 않는다. 확인할 점을 보여 주고 멈춘다.
Lightsail은 IPv4라 Direct 주소(`db.<ID>.supabase.co`)가 아니라 Session pooler 주소(`…pooler.supabase.com:5432`)를 쓴다.

표는 서버가 만들지 않고 Alembic이 만든다 (`alembic.ini`, `services/core/migrations/`). 저장소 맨 위 폴더에서:

```bash
uv run alembic upgrade head   # 처음 한 번. 이미 한 변경은 lgb.alembic_version에 적혀 있어 다시 돌지 않는다
uv run alembic current        # 지금 버전 (0001 (head)이면 준비 끝)
```

표가 없거나 버전이 모자라면 서버가 켜질 때 이 명령을 알려 주고 멈춘다. 표 모양을 바꿀 때는 `services/core/migrations/versions/`에
새 파일을 더하고(`uv run alembic revision -m "설명"`), 서버마다 위 명령을 한 번 돌린 뒤 다시 띄운다.

새 Supabase로 처음 시작하는 순서 (기존 SQLite 데이터는 옮기지 않고 그대로 둔다):

1. API와 MCP HTTP를 멈춘다 (`sudo systemctl stop lgb-api` 등). 둘 다 같은 저장소를 쓴다.
2. 서버 `.env`에 `DB_BACKEND=postgres`, `DATABASE_URL`(필요하면 `DATABASE_PASSWORD`)을 넣는다.
3. `uv run alembic upgrade head`
4. API와 MCP를 다시 띄운다. 로그 첫머리에 `[저장소] Postgres …pooler.supabase.com:5432` 줄이 보이면 Postgres로 뜬 것이다.
5. 되돌릴 때는 `.env`의 세 줄을 비우고 다시 띄우면 SQLite로 돌아간다 (그동안 생긴 데이터는 Postgres에만 있다).

기존 SQLite 데이터를 옮기려면 3번 뒤에 `uv run python -m core.store_migrate` (먼저 `app.sqlite3.pre-postgres-<시각>` 백업을 만들고,
SQLite는 고치지 않는다. Postgres에 문서가 이미 있으면 멈춘다).

## 2. 웹 (Cloudflare Pages)

GitHub 연결로 만들었고, 팀 저장소 `jaegon`에 머지하면 자동 배포된다.
Pages는 한번 연결한 저장소를 바꿀 수 없어서, 저장소를 옮길 때는 프로젝트를 지우고 같은 이름으로 다시 만든다.
팀 저장소가 2Jaegon 개인 계정 것이라 Cloudflare의 GitHub 연결은 2Jaegon 계정으로 한다.

| 설정 | 값 |
|---|---|
| 프로젝트 이름 | `lg-housetwin` |
| 저장소 | `2Jaegon/LG_HouseTwin` |
| Production branch | `jaegon` |
| Framework preset | 없음(None) |
| Root directory | (비움, 저장소 루트) |
| Build command | `bash deploy/pages-build.sh` |
| Build output directory | `apps/web` |
| 환경변수 | `API_BASE` = `https://api-housetwin.54-116-67-76.sslip.io` |

`pages-build.sh`는 `API_BASE`를 `apps/web/config.js`에 적기만 한다. 환경변수를 바꾸면 다시 배포해야 적용된다.

## 3. Google 로그인

로그인 창의 "Google 계정으로 계속하기" 버튼. 웹이 구글 버튼(Google Identity Services)으로 ID 토큰을 받고,
API가 구글 tokeninfo로 확인한 뒤 우리 토큰을 내준다. 리디렉션·클라이언트 보안 비밀은 쓰지 않는다.

**Google Cloud 콘솔 (Google 인증 플랫폼)**

| 항목 | 값 |
|---|---|
| 앱 이름 | LG HouseTwin |
| 범위 | `openid`, `email`, `profile` (기본 범위라 구글 심사 없음) |
| 클라이언트 | 웹 애플리케이션 |
| 승인된 자바스크립트 원본 | `https://lg-housetwin.pages.dev`, `http://localhost:8010` |
| 리디렉션 URI | 없음 (팝업 방식) |

- 서버 `.env`에 `GOOGLE_CLIENT_ID=...apps.googleusercontent.com` 한 줄만 넣고 `lgb-api`를 다시 시작한다. 비우면 웹에 구글 버튼이 안 뜬다.
- 클라이언트 ID는 공개값이라 웹이 `GET /api/auth/google/config`로 받아 간다. 그래도 저장소에는 적지 않는다.
- 웹 주소를 새로 쓰면(다른 도메인, 다른 포트) 콘솔의 자바스크립트 원본에 먼저 넣어야 버튼이 뜬다.
- 이 OAuth는 고객이 Google 계정으로 로그인하는 용도다. 서버가 팀원 구독 계정으로 LLM을 부르는 데 쓰지 않는다(기획 §7).
