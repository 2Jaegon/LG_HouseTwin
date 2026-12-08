// 서비스 워커: 화면 파일과 three.js는 캐시에서 먼저, API는 항상 서버에서 받는다.

const VERSION = "lgb-shell-v198"; // v198: unslop-anything + ui-ux-pro-max 전체 디자인 정돈(접근성 레이블·포커스 링, 스튜디오 단일 레드 위계·유리 블러/발광 그림자 제거, 주문·할인 중첩 카드 및 다색 배지 평탄화). v197: 스캔 + 도면 집에 스캔이 잰 보를 통로 위에 그림 (3D 상자, 평면도 점선), 스캔만 올린 집 걸어 보기가 스캔 바닥 안이면 벽을 다 못 찍은 방도 들어감(walk.js). v196: 걸어 보기 길 찾기가 열린 문짝 사이 좁은 곳도 지나감(stops.js). v195: 도면에 열리는 호 없이 문짝만 그린 문은 미닫이(평면도 겹친 문짝 두 장, 3D 옆으로 비켜남, 걸어 보기 열린 문짝 없음). v194: 우리 집 추천 조합 카드가 맞춤가구에서 고른 가전으로 만들고 미리보기·적용도 같은 가전(homecombos.js). v193: 걸어 보기 현관에서 맞은편 벽 대신 중문 너머 집 안을 봄(stops.js). v192: 걸어 보기 현관은 도면에 적힌 현관 옆 바깥 문(stops.js). v191: 열리는 쪽 모르는 양개문도 3D 두 짝, 평면도 벽 이름표가 벽·문·글자를 피하고 평면도 안에, 걸어 보기 길 찾기 멈춤, 스캔 + 도면 집을 도면 방향으로. v190: 기사 방문 스캔 신청 UX 개편(visit.js)·전화 자동 형식·빠른 일정 칩·접수/결과 연결(/api/me/requests). v189: 도면 중심 구조+스캔 디테일 통합 보정·스튜디오 UI·스냅샷 재질 복원·업로드 재시도/폴백. v188: 가입·로그인 오류를 칸 아래 우리말로(서버 JSON·비밀번호가 보이던 것 없앰), 비밀번호 보기, 로그인 첫 초점, 설문 칩 초점 유지. v187:가입 설문(목적·관심 가전)과 그 답에 맞춘 첫 화면·제품 목록(prefs.js). v186: 로그인 창에서 고객·기사 고르기를 없애고 사진 + 입력 두 칸(authview.js). v185: 첫 화면 소개 글 한 문장씩, 배지·유리 상자·버튼 번짐 제거. v184: 채광을 켜도 그늘이 평소 화면과 비슷하게 밝음(sunlight.js). v183: 연결 실패·서버 오류 알림을 우리말로, 채광 그늘 밝게(sunlight.js). v182: 3D로 만드는 중 게이지가 느린 화면·뒤에 있는 탭에서도 제때 차서 집이 열림(makegauge.js). v181: 3D·걸어 보기 양개문 두 짝, 도면 문 경첩·여는 쪽 그대로. v180: 평면도 벽 이름표 겹침 빼기, 도면 문은 경첩·열리는 쪽 그대로. v179: v179: 평면도 글자를 크게 쓰고 줄여 Chrome 글자 겹침 없앰, 트인 곳·양개문 그리기. v178: 주방 영역 편집기(kitchenarea.js)·고른 가전 상태·새 규칙으로 다시 맞추기, 캐시 목록에 빠졌던 benefit.js·benefits.js 추가. v177: 집 불러오기 실패 안내(loadfail.js). v176: jaegon 합침: 실시간 할인 칸·쿠폰 표시 같이. v175: 검사 치수: 상판에 묻힌 인덕션 판정 상자·테두리, 검사 치수 칸. v174: 스캔: 얇은 레인지는 쿡탑 판으로
const SHELL = [
  "./js/visit.js", "./js/planclient.js", "./js/kitchenarea.js", "./js/benefit.js", "./js/benefits.js", "./js/sunlight.js",
  "./", "./index.html", "./config.js", "./style.css", "./studio.css", "./polish.css", "./home.css", "./doors.css", "./make.css", "./app.js", "./manifest.webmanifest",
  "./js/core.js", "./js/viewer.js", "./js/room3d.js", "./js/plan.js", "./js/pages.js", "./js/remodel.js", "./js/install.js", "./js/finishes.js", "./js/account.js", "./js/authview.js", "./js/prefs.js", "./js/josa.js", "./js/options.js", "./js/filters.js", "./js/measure.js", "./js/guide.js", "./js/tour.js", "./js/combos.js", "./js/hauni.js", "./js/kitchenplan.js", "./js/snap.js", "./js/collide.js", "./js/gapnote.js", "./js/energy.js", "./js/surface.js", "./js/cabinet.js", "./js/cabinet3d.js", "./js/kitchen.js", "./js/wallrun.js", "./js/homecombos.js", "./js/planflow.js", "./js/dimsbasis.js", "./js/wallbuild.js", "./js/baycard.js", "./js/hoodcard.js", "./js/planfit.js", "./js/planmath.js", "./js/plandiff.js", "./js/loadfail.js", "./js/homeinfo.js", "./js/makeflow.js", "./js/makegauge.js", "./js/makescene.js", "./vendor/anatomy/iso-kit.js", "./js/rigs/handoff.js", "./js/rigs/g646.js", "./js/rigs/g646-kinematics.mjs", "./js/rigs/m876.js", "./js/rigs/p606.js", "./js/rigs/a202.js", "./js/rigs/b053.js", "./js/rigs/b053-b053w14.js", "./js/rigs/b103.js", "./js/rigs/t876.js", "./js/rigs/d646.js", "./js/rigs/g031.js", "./js/rigs/selected.js", "./js/rigs/dishwasher.js", "./js/rigs/laundry.js", "./js/rigs/kimchi.js", "./js/rigs/kimchi-controller.js", "./js/rigs/oven.js", "./js/rigs/parts.js", "./js/doorpanel.js",
  "./icons/icon-192.png", "./icons/icon-512.png", "./icons/icon.svg",
  "./vendor/fonts/PretendardVariable.woff2", "./img/hero-kitchen.webp", "./img/hero-kitchen-m.webp",
  "./vendor/three/three.module.min.js",
  "./vendor/three/addons/loaders/GLTFLoader.js", "./vendor/meshopt/meshopt_decoder.module.js",
  "./vendor/three/addons/controls/OrbitControls.js",
  "./vendor/three/addons/controls/PointerLockControls.js", "./js/walk.js", "./js/walker.js", "./js/stops.js", "./js/furncolors.js", "./js/camkeys.js", "./js/cutaway.js", "./js/wallsnap.js", "./js/symbols.js", "./js/rotring.js", "./js/surfmove.js", "./js/wallmount.js", "./js/slot.js", "./js/stretch.js", "./js/repeat.js",
  "./js/wifi/materials.js", "./js/wifi/propagation.js", "./js/wifi/palette.js", "./js/wifi/scene.js", "./js/wifi/client.js", "./js/wifi/worker.js", "./js/wifi/heat3d.js", "./js/wifi/contours.js", "./js/wifi/ui.js",
  "./vendor/three/addons/utils/SkeletonUtils.js", "./models/devices/router.glb", "./models/people/walker.glb",
  "./vendor/three/addons/environments/RoomEnvironment.js",
  "./models/products/index.json", "./models/furniture/index.json",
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
  // 제품 사진(img/products/<sku>.webp)·모델(models/products/*.glb): 캐시에 있으면 바로 (오프라인 시연)
  if (url.origin === location.origin && /\/(img|models)\/products\/[^/]+\.(webp|glb)$/.test(url.pathname)) {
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
