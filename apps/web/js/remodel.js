import { needsSummary } from "./catalogconversation.js";
// 화면: 우리 집 가상 리모델링 (제품 배치, 색·재질, 살아 보기)
import { ringRadius } from "./rotring.js";
import { $app, cleanup, LABEL, SOFT_FIT_NOTES, shownVerdict, CLEARANCE_OPEN, clearanceOpen, PURPOSE, USE, CATEGORY, CATEGORY_GROUP, DIM, OBJ, NOTE, esc, safeHex, safeHref, mm, api, apiUrl, post, put, toast, guard,
  rememberHome, forgetHome, uiState, saveUiState, currentUser, onAuth } from "./core.js";
import { scanCandidates, ownedCandidates, itemFromScan, itemFromOwned, customItem, mineRows, sizeText, mergeItems, loadLocal, saveLocal,
  CUSTOM_KINDS, skuOf } from "./belongings.js";
import { wants } from "./prefs.js";
import { compassNorth, northInfo } from "./north.js";
import { josa } from "./josa.js";
import { makeViewer, modelReady, setProductSurfaces } from "./viewer.js";
import { startEditorViewer, planFallbackHtml } from "./viewerstart.js";
import { setCabinetKinds } from "./cabinet3d.js";
import { closetPanelHtml, focusKey, nextDesign, sameLook, shareable, wireClosetPanel } from "./closetdesign.js";
import { addonPanelHtml } from "./cabaddons.js";
import { doorPanelHtml, tapDoors, toggleDoorsNow, wireDoorPanel } from "./doorpanel.js";
import { doorSupport } from "./rigs/parts.js";
import { holdFocus, innerAxes, innerBox } from "./cabinnerpanel.js";
import { CAB_PREFIX, cabKindOf, cabinetCandidates, cabinetBadgeReview, cabinetCheckLabel, cabPanelHtml, doorReport, islandPassage, kitchenLibHtml, wireCabPanel } from "./kitchen.js";
import { capturePanelState, restorePanelState } from "./panelstate.js";
import { cartRows } from "./cart.js";
import { cabPickHtml, wirePickList } from "./cabpick.js";
import { libraryTabsHtml, catalogDesignEntryHtml, arrangeCatalogSections, libraryLocation, BUILTIN_GROUPS, FURNITURE_GROUPS, isVerifiedBuiltin, decorLibraryGroup } from "./catalogsections.js";
import { DECOR_PICKS, mountLighting } from "./pendant.js";
import { mountCurtains } from "./curtain.js";
import { mountLaundryPanel } from "./laundrypanel.js";
import { mountDoors } from "./doors.js";
import { blocksPlacement, createPlacementDraft, FLOOR_PROMPT } from "./placementdraft.js";
import { applianceSelection, confirmedApplianceSelection, inlineApplianceEntryHtml, inlineApplianceCardHtml, createInlineApplianceSelection, plannedApplianceProfile, planningEntryStart, hasConfirmedAppliances } from "./applianceentry.js";
import { cartHtml, cartOf, needsCheck, payPref, priceTagHtml } from "./benefit.js";
import { nearWalls, openRunEditor } from "./wallrun.js";
import { APP_CATS } from "./planflow.js";
import { CONSTRUCTION } from "./designdraft.js";
import { kitchenCheckHtml, wireKitchenCheck } from "./kitchencheck.js";
import { designZoneAt, designZoneLabel, zoneName, areaChatChoices, areaChatQuestion, applianceChoiceMode, previewObjectPoses, photoPinsHtml, cabinetPhotoControlsHtml } from './areadesign.js';
import { existingAppliances } from './designdraft.js';
import { surveyStep, mainChatDrafts } from './hauniguided.js';
import { rankedFamilies } from "./kitchenrecommendations.js";
import { comparisonRequest, comparisonZone, openComparisonBrief } from "./comparisonbrief.js";
import { placementWarnings } from "./gapnote.js";
import { energyBadge } from "./energy.js";
import { materialLabel } from "./surface.js";
import { buildWorld, flipHang, hangOf, houseHeight } from "./walk.js";
import { planZoom } from "./planzoom.js";
import { IC, openWallCheck } from "./wallcheck.js";
import { tourStops, findPath, lookYaw, nearestStop, nearFree } from "./stops.js";
import { planView, placedSvg } from "./plan.js";
import { diningHintSvg } from "./dininghint3d.js";
import { renderPlanDiff } from "./plandiff.js";
import { loadFailInfo } from "./loadfail.js";
import { floorplanBox, installRequestBox, installCheck } from "./pages.js";
import { viewTurnDeg } from "./planmath.js";
import { openPlanFit, resultSentence } from "./planfit.js";
import { ZONE_HEX, paintPickAt, paintPlaces, placedText, roomGroups, spotText, wallNear } from "./areas.js";
import { homeMarks, openHomePanel, utilityOrderHtml, utilitySideHtml, wireUtilityOrder } from "./homeinfo.js";
import { MADE } from "./sceneready.js";
import { guideHtml, guideState, zonesOrFill } from "./setupguide.js";
import { readLength, fmtMm, cardSpot } from "./measure.js";
import { mountSiteMeasure, siteBody, wallSpot } from "./sitemeasure.js";
import { GUIDE_KO, canBuy, flowStepHtml, hauniMeasureText, measureGoal, newTargets, newUtilityWarns, orderStepHtml, spreadTags, toldKey, utilityToast, utilityWarnAct, utilityWarnHtml } from "./installflow.js";
import { DIM_EDGE_PX, dimChainSvg, openMeasureView, savedText } from "./measureview.js";
import { openHandover } from "./handoverview.js";
import { copyOpening, clipSize, clipBody, clipLabel, openingInfo } from "./opclip.js";
import { opIcon } from "./opicons.js";
import { pullDistance, snapMove, sashDistance, movedSeg, moveRange, movedWalls, outward, setOutline, fitMove as fitMoveTo, slideOpening, newOpeningAt, openingSpan, shownOpenings, lengthEnds, lengthMove, moveNote as sharedMoveNote, mergedText, WIN_STYLES, WIN_PRESETS, wallTopMm, presetMm, presetTitle } from "./wallmove.js";
import { sectionSvg, wallHeightLimits, opEnds, endsHtml, endsBand, wireEnds, opFromEnds, opFigure } from "./wallsection.js";
import { swatchUrl, TEXTURE_KO } from "./finishes.js";
import { askRemove, removeItems } from "./rmchoice.js";
import { liftAbove } from "./floatclear.js";
import { mountSaveBar } from "./account.js";
import { mountEditorHeader } from "./editorheader.js";
import { stayOnBack } from "./backguard.js";
import { fitCardHtml, VERDICT_LABEL } from "./guide.js";
import { altButtonHtml, altPanelHtml, wantsAlternatives } from "./alternatives.js";
import { cabExtras, dimsBasis, dimsHtml } from "./dimsbasis.js";
import { hoodCardHtml, wireHoodCard } from "./hoodcard.js";
import { optionSteps, priceScale } from "./options.js";
import { SIZE_W, SIZE_H, appliedFilters, clearFilter, detailCount, groupOf as catGroupOf, installCounts, matchesProductQuery, matchingProductSku, parseManwon, scopeAfter, scopeRestore, wonText } from "./filters.js";
import { startTour, tourSeen } from "./tour.js";
import { snapPose, SNAP_WALL_M, SNAP_YAW, lateralPadding, homeSnap, wallPieces, HOME_SNAP_M, HOME_NEAR_M } from "./snap.js";
import { elevWall, elevItems, elevOpenings, elevSvg, slideTo as elevSlide, liftTo, liftSnap, dropAt, SNAP_MM } from "./cabelev.js";
import { bodiesFrom, body as colBody, moveThrough, wallLines, sweep, floorsFrom, fitsFloor, tucks, penetration, thinWalls } from "./collide.js";
import { normRect, boxPick, footprint, bodyOf, cornersOf, refuseReason, unitIds, toggle, pivotOf, moveBlocked, turnFootprint, longPress, deleteTargets, aimSet } from "./boxselect.js";
import { slotPose, DOOR_BACK_M } from "./slot.js";
import { stretchTo, handlesFor, objectHandles, objectItem } from "./stretch.js";
import { hangAtRay, hangNear, hangGrab, hangRow, defaultBase, clampBase } from "./wallmount.js";
import { partsOf, partOfMaterial, partColours, lookOfObject, objectLooks, ceilingOf, runOf } from "./furncolors.js";
import { ensureF2, f2Of, categoriesOf, variantsOf, dimsText, SIZE_LABEL } from "./furniture2.js";
import { straighten, snapStart } from "./wallsnap.js";
import { comboCardsHtml, bindComboCards } from "./combos.js";
import { furnitureCardsHtml, bindFurnitureCards } from "./furniturestyle.js";
import { fetchProjectBenefits, benefitsBarHtml, compactBenefitHtml, orderBenefitsHtml } from "./benefits.js";
import { kitchenFlow } from "./kitchenplan.js";
import { designFlow } from "./designplan.js";
import { agentFlow } from "./hauniact.js";
import { spaceFlow } from "./haunispace.js";
import { windowFlow } from "./hauniwin.js";
import { wifiClient } from "./wifi/client.js";
import { ANTENNA_UP_M } from "./wifi/scene.js";
import { contourLabels } from "./wifi/contours.js";
import { colorAt, diffColorAt } from "./wifi/palette.js";
import { paneTabs, paneAttr, wirePaneTabs, revealPane } from "./panetabs.js";
import { ceilingLine, CEIL_TIP } from "./ceiling.js";
import { houseHashes } from "./objhash.js";
import { isOutOfScope, scopeCardHtml } from "./hauniscope.js";
import { ENCLOSURE, WIDTHS_MHZ, DEFAULT_WIDTH_MHZ, MATERIALS as WIFI_MATERIALS, WALL_CHOICES as WIFI_WALL_CHOICES } from "./wifi/materials.js";
import { CAUSES as WIFI_CAUSES, MODES as WIFI_MODES, RANGES as WIFI_RANGES, labelText as wifiLabel, legendHtml as wifiLegend, summarize as wifiSummary,
  summaryHtml as wifiSumHtml, probeHtml as wifiProbeHtml, probeBadges as wifiBadges, mbpsValue } from "./wifi/ui.js";

// 이 폭 이하(폰·태블릿·작은 앱 창)는 앱 배치: 3D 꽉 차게, 제품은 아래 서랍
const APP_MAX_W = 900;
const MAX_DOTS = 5; // 카드에 보이는 색 동그라미 수 (나머지는 상세 창에서)
const WALL_SKUS = new Set(["decor:window", "decor:glassdoor"]); // 벽에 끼우는 창·유리문은 벽 방향 그대로라 회전 고리를 안 띄운다
const DOOR_SKU = "decor:door"; // 벽에 다는 문: 앞이 비어야 열린다 (서버 판정 front_blocked)
const GRP_ICON = {
  kitchen: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="2.5" width="12" height="19" rx="2"/><path d="M6 9.5h12M9 5.5v2M9 12.5v3"/></svg>',
  laundry: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="4.5" y="2.5" width="15" height="19" rx="2"/><circle cx="12" cy="13.5" r="4.5"/><path d="M7.5 5.5h2"/></svg>',
  living: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="4.5" width="19" height="12" rx="1.5"/><path d="M8 20.5h8M12 16.5v4"/></svg>',
  air: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 8h11a3 3 0 1 0-3-3M3 12h15a3 3 0 1 1-3 3M3 16h7"/></svg>',
};
const CATS_CLIP_PX = 72; // 품목 칩 두 줄 높이 (studio.css .cat-row .cat-chips.clip과 같은 값)

export async function customer(pid) {
  const token = new URLSearchParams(location.hash.split("?")[1] || "").get("t");
  const saved = uiState(pid); // 다른 화면에 다녀와도 보던 그대로
  let lighting=null,lightModels=[],lightArm=null,lightHover=null,lightAt=null,lightHint='',lightPlane=null,lightRealState=null,selectedLightId=null;
  let curtains=null,curtainModels=[],curtainArm=null; // 이중 커튼 패널(curtain.js)·창 고르기 중이면 고른 창을 넘길 함수
  let laundryPanel=null,laundryRealState=null;
  function previewStyle(){studio.classList.toggle('scene-preview',!!(lightRealState||laundryRealState));}
  function restoreLightPreview(){if(lightRealState){project.scene_state=lightRealState;lightRealState=null;previewStyle();draw();}}
  function restoreLaundryPreview(){if(laundryRealState){project.scene_state=laundryRealState;laundryRealState=null;previewStyle();draw();}}
  let leaveProbe = () => {}; // 화면이 다 준비되기 전에 마우스가 3D 밖으로 나가도 오류가 나지 않게 (준비가 끝나면 아래에서 바꾼다)
  $app.innerHTML = `
    <div class="studio" data-view="3d">
      <div class="studio-head">
        <div class="studio-title"><h1>우리 집 가상 리모델링</h1><p class="sub" id="sub">불러오는 중…</p></div>
        <div class="file-bar" role="toolbar" aria-label="파일">
          <span class="save-note" id="savebar" aria-live="polite"></span>
          <button class="fbtn app-only" id="extraBtn2">도면·실측</button>
          <div class="file-more">
            <button class="fbtn icon-only" id="fileMore" aria-expanded="false" aria-controls="fileMenu" aria-label="파일 메뉴 펼치기" title="새로 만들기 · 불러오기 · 다른 이름으로 저장"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/></svg></button>
            <div class="file-menu" id="fileMenu" role="group" aria-label="파일" hidden>
              <a class="fbtn" id="newBtn" href="#/new" title="지금 집은 그대로 두고, 다른 집을 새로 스캔해 올려요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M12 11v6M9 14h6"/></svg>새로 만들기</a>
              <button class="fbtn" id="loadBtn" title="저장해 둔 집을 불러와요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>불러오기</button>
              <button class="fbtn" id="saveAsBtn" title="새 이름으로 따로 저장해요 (Ctrl+Shift+S)"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h11l3 3v5M12 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2"/><path d="M7 3v6h8V3M15 21l1-3 4.5-4.5a1.4 1.4 0 0 1 2 2L18 20z"/></svg>다른 이름으로 저장</button>
            </div>
          </div>
          <button class="fbtn" id="handoverBtn" title="설계·설치·이사 담당에게 이 집 기준본 링크를 보내고 확인을 받아요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="8" cy="8" r="3"/><circle cx="17" cy="10" r="2.5"/><path d="M2.5 20a5.5 5.5 0 0 1 11 0M13.5 20a4 4 0 0 1 8 0"/></svg>함께 보기</button>
          <button class="fbtn primary" id="saveBtn" title="지금 열린 집에 덮어써요 (Ctrl+S)"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h11l3 3v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M7 3v6h8V3M7 21v-7h10v7"/></svg>저장</button>
        </div>
      </div>

      <aside class="lib" data-panel="lib" aria-label="공간 꾸미기 라이브러리">
        <nav class="lib-tabs" id="libTabs" role="tablist" aria-label="카테고리">${libraryTabsHtml()}</nav>
        <section id="catalogDesignEntry" class="catalog-design-entry" aria-label="하우니와 설계하기">${catalogDesignEntryHtml()}</section>
        <div class="catalog-body" id="catalogBody" data-panel-scroll="catalog-body">
        <nav id="builtinGroups" class="catalog-groups" role="tablist" aria-label="빌트인 분류" hidden></nav>
        <div id="builtinControls" hidden><h3>빌트인 가전</h3><input id="builtinQ" type="search" placeholder="빌트인 모델명 검색" aria-label="빌트인 가전 검색"></div>
        <nav id="furnitureGroups" class="catalog-groups" role="tablist" aria-label="가구 분류" hidden></nav>
        <div class="lib-side" data-panel-scroll="catalog-furniture">
          <!-- 기존 LG 가전의 주방·품목·설치 방식 필터는 그대로 사용한다. -->
          <section id="lightingLib" aria-label="조명 배치" hidden></section>
          <section id="curtainLib" aria-label="커튼" hidden></section>
          <section class="decor-lib" id="decorLib" aria-label="벽체·가구·수납·소품·벽지·바닥"></section>
          <!-- 대분류(주방·세탁·TV·공기)를 먼저 고르고, 그 안의 품목을 바로 아래 줄에서 고른다 (LGE.COM·삼성닷컴·다나와와 같은 순서) -->
          <section class="grp-pick lg-part" id="grpPick" aria-label="가전 대분류"></section>
          <section id="applianceEditEntry" class="design-entry lg-part" aria-label="가전 선택 변경" hidden></section>
          <div class="cat-row lg-part" id="catRow" hidden><div class="chips cat-chips" id="cats" aria-label="가전 종류"></div>
            <button class="linklike cats-more" id="catsMore" aria-expanded="false" hidden>품목 더 보기</button></div>
          <div class="lib-head lg-part"><h2>LG 가전</h2>
            <button class="primary small app-only" id="orderMini" hidden>구매·설치 신청</button>
            <button class="ghost small app-only" id="libMore" aria-expanded="false">전체 보기</button></div>
          <input id="q" class="lg-part" type="search" placeholder="이름·모델명 검색" aria-label="제품 검색">
          <details class="fbox lg-part" id="filterBox">
            <summary><span class="fbox-t"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/></svg>필터</span><span class="fbox-n" id="filterN" hidden></span><span class="fbox-arrow" aria-hidden="true"></span></summary>
            <section class="fsec" aria-labelledby="fInstall"><h3 id="fInstall">설치 방식</h3>
              <div class="seg2" id="installSeg" role="group" aria-label="설치 방식"></div></section>
            <section class="fsec budget" id="budget" hidden aria-labelledby="fPrice"><h3 id="fPrice">가격 범위</h3>
              <div class="budget-io">
                <label><span>최소 가격</span><span class="won-in"><input id="pLoIn" type="text" inputmode="numeric" autocomplete="off" aria-label="최소 가격 (만 원)"><i>만원</i></span></label>
                <label><span>최대 가격</span><span class="won-in"><input id="pHiIn" type="text" inputmode="numeric" autocomplete="off" aria-label="최대 가격 (만 원)"><i id="pHiUnit">만원</i></span></label>
              </div>
              <div class="budget-rail" id="budgetRail"><input type="range" id="pLo" aria-label="최저 가격"><input type="range" id="pHi" aria-label="최고 가격"></div>
            </section>
            <details class="more-filter fsec" id="moreFilter"><summary><h3>상세 필터</h3><span class="fbox-n ok" id="filterOn" hidden></span><span class="fbox-arrow" aria-hidden="true"></span></summary>
              <div class="fsub"><h4>크기</h4>
                <div class="filters" aria-label="크기 필터">
                  <select id="fW" aria-label="폭"><option value="">폭 전체</option>${SIZE_W.map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select>
                  <select id="fH" aria-label="높이"><option value="">높이 전체</option>${SIZE_H.map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select>
                </div></div>
              <ol class="opt-steps" id="steps" aria-label="옵션을 차례로 골라 좁히기"></ol>
            </details>
            <div class="fact"><button class="linklike" id="resetFilter">필터 초기화</button><button class="primary" id="applyFilter">적용하기</button></div>
          </details>
          <div class="applied lg-part" id="applied" aria-label="적용된 필터" hidden></div>
          <section class="sugg" id="sugg" aria-label="이 집에 들어가는 제품" hidden></section>
          <div class="list-head lg-part"><span id="libCount"></span>
            <select id="sortBy" aria-label="정렬"><option value="">추천순</option><option value="price">낮은 가격순</option><option value="size">작은 크기순</option></select></div>
          <section class="dsec" id="allFinishEntry" hidden><h3>벽지·바닥</h3><button type="button" class="ghost">벽지·바닥 고르기</button></section>
        </div>
        <ul class="list lg-part" id="lib" aria-label="LG 제품 목록" data-panel-scroll="catalog-products"></ul>
        </div>
      </aside>
      <button class="lib-fold" id="libFold" aria-expanded="true" aria-label="제품 패널 접기" title="제품 패널 접기"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="m14 6-6 6 6 6"/></svg></button>
      <button class="dock-fold" id="dockFold" type="button" aria-expanded="true" aria-label="판 접기" title="판 접기 (3D를 넓게)"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="m14 6-6 6 6 6"/></svg><span class="dock-name" aria-hidden="true"></span></button>

      <section class="stage" aria-label="우리 집">
        <section class="pd-modal" id="pdModal" role="dialog" aria-label="제품 상세" hidden></section>
        <section class="order-sheet" id="orderSheet" role="dialog" aria-label="구매 및 설치 신청" hidden></section>
        <section class="run-ed" id="runEd" aria-label="벽면 맞춤가구 편집" hidden></section>
        <div class="toolbar">
          <div class="tool-main">
          <button class="furn-btn" id="planBuiltinReviewBtn" aria-expanded="false" aria-controls="extraPop" title="도면에서 읽은 붙박이장의 위치와 치수 확인사항을 봐요" hidden>붙박이장 확인</button>
          <button class="furn-btn live-btn" id="liveBtn" aria-pressed="false" title="실제로 살아 보듯 둘러보고, 볕·와이파이·동선을 봐요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11 12 4l9 7v9H3z"/><path d="M9 20v-6h6v6"/></svg>살아 보기</button>
          <button class="furn-btn" id="extraBtn" aria-expanded="false" aria-controls="extraPop" title="도면을 올리거나 줄자로 잰 벽 길이를 넣어요">도면·실측</button>
          <button class="furn-btn" id="rulerBtn" title="평면도에서 두 점·벽 길이를 재고 도면 치수와 비교해요">치수 재기</button>
          <button class="furn-btn" id="wallFixBtn" title="3D나 평면도에서 벽을 눌러 옮기고 길이·높이를 바꿔요">벽 고치기</button>
          <button class="furn-btn" id="opFixBtn" aria-pressed="false" title="창·문을 골라 벽에 놓고, 테두리를 끌어 크기를, 가운데를 끌어 자리를 바꾸고, 문 디자인을 골라요">창·문</button>
          <button class="furn-btn" id="pinBtn" title="도면에 영역(주방·거실…)과 콘센트·급수·배수, 지금 쓰는 가전 자리를 표시해요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/></svg>영역·설비</button>
          </div>
          <span class="spacer"></span>
          <div class="icon-row" role="group" aria-label="되돌리기">
            <button class="icon-btn" id="undo" disabled aria-label="되돌리기" title="되돌리기 (Ctrl+Z)"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/></svg></button>
            <button class="icon-btn" id="redo" disabled aria-label="다시 실행" title="다시 실행 (Ctrl+Shift+Z)"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="m15 14 5-5-5-5"/><path d="M20 9H10a6 6 0 0 0 0 12h3"/></svg></button>
            <button class="icon-btn" id="furn" data-l="가구 치우기" aria-pressed="false" aria-label="가구 치우기" title="가구 치우기: 가구나 창문에 마우스를 올리면 뜨는 ✕를 눌러요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12V8a2 2 0 0 1 2-2h4M4 12h9a2 2 0 0 1 2 2v3H4zM5 17v2M14 17v2"/><path d="m16 4 5 5M21 4l-5 5"/></svg></button>
            <button class="icon-btn" id="measureBtn" data-l="벽 재기" aria-pressed="false" aria-label="벽 길이 재기" title="벽 재기: 줄자로 잰 벽 길이를 넣으면 집 전체 치수를 바로잡아요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="m3 16 13-13 5 5L8 21z"/><path d="m7 12 2 2M10 9l2 2M13 6l2 2"/></svg></button>
            <button class="icon-btn" id="planFitBtn" data-l="도면 맞추기" aria-label="도면에 맞추기" title="도면에 맞추기: 스캔한 곳이 도면 어디인지 겹쳐 보고 끌어서 바로잡아요" hidden><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h12v12H3z"/><path d="M9 8h12v12H9z" stroke-dasharray="2.5 2"/></svg></button>
            <button class="icon-btn" id="beforeBtn" data-l="처음 모습" aria-pressed="false" aria-label="처음 모습 보기" title="누르고 있는 동안 처음 모습을 보여 줘요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M12 3v18"/><path d="m7.5 10-2 2 2 2M16.5 10l2 2-2 2"/></svg></button>
            <button class="icon-btn" id="fullBtn" data-l="전체 화면" aria-label="전체 화면" title="전체 화면"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button>
            <button class="icon-btn" id="tourBtn" data-l="안내" aria-label="화면 안내 다시 보기" title="화면 안내 다시 보기"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6M12 17h.01"/></svg></button>
            <button class="icon-btn" id="keysBtn" data-l="조작키" aria-expanded="false" aria-controls="keysPop" aria-label="조작키" title="마우스·키보드 조작 방법"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/></svg></button>
          </div>
        </div>
        <div class="live-bar" id="liveBar" role="group" aria-label="살아 보기" hidden>
          <span class="live-tag">살아 보기</span>
          <div class="seg sims">
</div>
          <button class="ghost small" id="liveEnd">끝내기</button>
        </div>
        <div class="diff-bar" id="diffBar" role="status" aria-label="도면과 다른 벽" hidden></div>
        <div class="canvas">
          <div class="pane plan-pane"><svg class="plan" id="plan" aria-label="평면도"></svg>
            <div class="wc-zoom plan-zoom" id="planZoom" role="group" aria-label="평면도 크게·작게">
              <button type="button" data-pzoom="0.8" aria-label="크게 보기" title="크게 보기 (휠)">${IC.plus}</button>
              <button type="button" data-pzoom="1.25" aria-label="작게 보기" title="작게 보기 (휠)">${IC.minus}</button>
              <button type="button" data-pzoom="fit" aria-label="집 전체 보기" title="집 전체 보기 (오른쪽 단추로 끌면 옮겨 봐요)">${IC.fit}</button>
            </div>
            <button class="pip-swap" data-swap="plan" title="평면도를 크게 보기">평면도 보기</button></div>
          <div class="pane view-pane"><div class="viewer" id="viewer"><span class="hud" id="hud"></span></div><div class="review-furniture-status" id="reviewFurnitureStatus" role="status" hidden></div><div class="kit-bar" id="kitBar" role="region" aria-label="하우니 주방 미리 보기" hidden></div><img class="tour-photo" id="tourPhoto" alt="지금 선 곳의 실사 이미지" hidden>
            <button class="pip-swap" data-swap="3d" title="3D를 크게 보기">3D 보기</button>
            <div class="view-stack" role="group" aria-label="보기 바꾸기">
              <button class="vbtn on" id="viewTop" aria-pressed="true" title="위에서 내려다봐요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 3 8l9 5 9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/></svg><span>위에서</span></button>
              <button class="vbtn" id="walk" aria-pressed="false" title="집 안에 들어가 눈높이로 걸어 봐요 (W A S D)"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="5" r="2.5"/><path d="M8.5 21l1.5-6-2-2.5V10a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2.5L14 15l1.5 6"/></svg><span>걸어 보기</span></button>
              <button class="vbtn" id="render" title="지금 보는 장면을 사진처럼 만들어요"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2"/><circle cx="12" cy="12.5" r="3.5"/><path d="M8 6l1.5-2h5L16 6"/></svg><span>실사</span></button>
            </div>
            <div class="before-pane" id="beforePane" hidden><div class="viewer" id="beforeViewer"></div><span class="before-tag">스캔했을 때 모습</span></div></div>
          <div class="keys-pop" id="keysPop" role="dialog" aria-label="조작키" hidden>
            <div class="keys-head"><b>조작키</b><button class="ghost small" id="keysClose">닫기</button></div>
            <h4>제품</h4>
            <p class="hint-sm">제품이나 가구를 한 번 눌러 고르면 위에 메뉴가 떠요. 고른 것만 끌어서 옮길 수 있어요. 다 꾸몄으면 메뉴의 고정을 눌러 두세요.</p>
            <ul class="keys"><li>고른 물건을 <kbd>누른 채 끌기</kbd> 잡아서 옮기기 · 놓으면 내려놓기</li><li>고른 물건 둘레 <kbd>고리</kbd>를 끌어 돌리기 (45°에 착 붙어요, <kbd>Shift</kbd> 15°씩, <kbd>Alt</kbd> 안 붙게)</li><li>잡은 채 <kbd>휠</kbd> 또는 <kbd>E</kbd> 누르고 마우스 돌리기 (<kbd>Shift</kbd> 45°)</li><li><kbd>R</kbd> 45° 돌리기 (<kbd>Shift</kbd> 반대, <kbd>Alt</kbd> 15°)</li>
              <li><kbd>Shift</kbd> 누른 채 빈 곳부터 끌기: 사각형 안의 가구·가전을 여러 개 고르기 · <kbd>Shift</kbd>·<kbd>Ctrl</kbd>+누르기로 넣고 빼기</li><li><kbd>←↑↓→</kbd> 10 cm 옮기기 (<kbd>Shift</kbd> 1 cm)</li><li><kbd>Delete</kbd> 지우기 · <kbd>Ctrl</kbd><kbd>D</kbd> 하나 더 (<kbd>Ctrl</kbd><kbd>C</kbd>·<kbd>V</kbd>)</li><li>창·문은 <kbd>누른 채 끌기</kbd>나 <kbd>←→</kbd>로 벽을 따라 옮기기</li><li><kbd>Ctrl</kbd><kbd>Z</kbd> 되돌리기 · <kbd>Ctrl</kbd><kbd>Shift</kbd><kbd>Z</kbd> 다시 실행</li><li><kbd>Esc</kbd> 취소</li></ul>
            <h4>화면</h4>
            <ul class="keys"><li><kbd>빈 곳 끌기</kbd> 시점 돌리기</li><li><kbd>휠</kbd> 커서 쪽으로 확대·축소</li><li><kbd>오른쪽 끌기</kbd> 또는 <kbd>휠 누르고 끌기</kbd> 화면 옮기기</li><li><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> 카메라 이동 · <kbd>Q</kbd><kbd>E</kbd> 돌기</li></ul>
            <h4>둘러보기</h4>
            <ul class="keys"><li><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> 걷기 · <kbd>Shift</kbd> 빠르게</li><li><kbd>←</kbd><kbd>→</kbd><kbd>↑</kbd><kbd>↓</kbd> 둘러보기 (화면을 끌어도 돼요)</li></ul>
            <h4>저장 (로그인하면)</h4>
            <ul class="keys"><li><kbd>Ctrl</kbd><kbd>S</kbd> 지금 열린 집에 덮어쓰기 (맥 <kbd>⌘</kbd><kbd>S</kbd>) · 10초마다 자동 저장</li><li><kbd>Ctrl</kbd><kbd>Shift</kbd><kbd>S</kbd> 다른 이름으로 저장</li></ul>
          </div>
          <section class="extra-pop" id="extraPop" role="dialog" aria-label="도면·실측" hidden>
            <div class="keys-head"><b title="스캔만으로도 판정해요. 도면이나 잰 값이 있으면 더 정확해져요.">도면·실측 <span class="muted">선택</span></b><button class="ghost small" id="extraClose">닫기</button></div>
            ${paneTabs("도면·실측", [["plan", "도면"], ["tape", "벽 길이 재기", "벽 하나만 바닥 쪽을 줄자로 재서 넣으면, 스캔과의 오차율로 다른 벽도 모두 바로잡아요."]], saved.extraTab || "plan")}
            <div ${paneAttr("plan", saved.extraTab || "plan")}><div id="fpBox"></div><section id="planBuiltinReviews" aria-label="붙박이장 확인사항" hidden></section></div>
            <div ${paneAttr("tape", saved.extraTab || "plan")}><button class="small" id="measureGo" title="벽 하나만 재도 그 오차율로 다른 벽도 고쳐요">잴 벽 고르기</button>
            <ul class="measured-list" id="measuredList"></ul></div>
          </section>
          <form class="measure-card" id="measureCard" aria-label="벽 길이 재기" hidden>
            <p class="mc-ask" id="measureAsk">줄자로 잴 벽을 누르세요 · 하나만 재도 다른 벽까지 고쳐요</p>
            <label for="measureMm">이 벽 바닥 쪽 길이</label>
            <div class="mc-row"><span class="mc-in"><input id="measureMm" inputmode="decimal" autocomplete="off"><i>mm</i></span>
              <button class="primary small" type="submit">맞추기</button>
              <button class="ghost small" type="button" id="measureClear" hidden>지우기</button></div>
            <button class="mc-x" type="button" id="measureCancel" aria-label="벽 재기 끝내기"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>
          </form>
          <p class="render-wait" id="renderWait" role="status" hidden><i aria-hidden="true"></i>실사 사진을 만들고 있어요</p>
          <nav class="walk-tour" id="walkTour" aria-label="둘러보기" hidden>
            <div class="wt-head"><b id="wtName" aria-live="polite"></b>
              <button type="button" class="wt-play" id="wtPlay" aria-pressed="false"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path class="wt-go" d="M8 5.5v13l10.5-6.500z"/><path class="wt-halt" d="M8 6v12M16 6v12"/></svg><span>한 번에 둘러보기</span></button></div>
            <ol class="wt-line" id="wtLine"></ol>
          </nav>
          <figure class="render-shot" id="renderBox" hidden><img id="renderImg" alt="실사 이미지">
            <figcaption id="renderCap" class="hint-sm"></figcaption>
            <span class="render-act"><a class="ghost small btn" id="renderSave" download="우리집-실사.png">저장</a><button class="ghost small" id="renderClose">닫기</button></span></figure>
          <div class="sim-switches" role="group" aria-label="살아 보기"><button class="simsw" data-sim="daylight" role="switch" aria-checked="false"><span class="sw-track" aria-hidden="true"><i></i></span>채광</button><button class="simsw" data-sim="wifi" role="switch" aria-checked="false"><span class="sw-track" aria-hidden="true"><i></i></span>와이파이</button><button class="simsw" data-sim="flow" role="switch" aria-checked="false"><span class="sw-track" aria-hidden="true"><i></i></span>동선</button></div>
          <section class="minimap" id="minimap" aria-label="도면" hidden></section>
          <p class="hint" id="hint" aria-live="polite"></p>
          <p class="fit-badge" id="fitBadge" aria-live="polite" hidden></p>
          <button class="need-banner" id="needBanner" hidden></button>
          <div class="act-bar" id="actBar" role="toolbar" aria-label="고른 제품 조작" hidden></div>
          <div class="gap-tags" id="gapTags" aria-live="off"></div>
          <p class="need-tag" id="needTag" hidden><i aria-hidden="true"></i>점선 안은 제품과 문을 여는 데 필요한 공간이에요</p>
          <div class="flow-xs" id="flowX"></div>
          <div class="flow-xs" id="furnX"></div>
          <button class="furn-all" id="furnAll" hidden></button>
          <div class="sheet" id="simctl"></div>
          <button class="sheet-fold" id="simFold" aria-expanded="true" aria-controls="simctl">정보 접기</button>
        </div>
      </section>

      <!-- 오른쪽 작업 정보: 고르면 그 제품 상세, 안 고르면 놓은 제품·설치 체크·추천·도면, 맨 아래 신청 -->
      <aside class="side" aria-label="작업 정보">
        <div class="side-body">
          <section id="insp"></section>
          <div class="chk" id="chkBox" aria-label="설치 체크"></div>
          <div class="side-slot" id="mapSlot"></div>
          <div class="side-slot" id="suggSlot"></div>
          <details class="pl-box" id="plBox" aria-label="놓은 제품">
            <summary><h3>놓은 제품 <span class="count" id="plCount">0</span></h3><span class="muted">목록 보기</span></summary>
            <ul class="list" id="pls"></ul>
          </details>
        </div>
        <div class="order-bar${saved.orderOpen ? "" : " folded"}" id="orderBar">
          <button class="order-fold" id="orderFold" aria-expanded="${saved.orderOpen ? "true" : "false"}" aria-controls="orderBody" title="구매·설치 신청 접기·펴기"><span id="orderFoldText">구매·설치</span><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>
          <div id="orderBody"><p class="order-total" id="orderTotal" hidden></p><button class="primary" id="orderBtn">구매 및 설치 신청 <span aria-hidden="true">›</span></button></div></div>
      </aside>
      ${botHtml()}
    </div>`;
  const studio = $app.querySelector(".studio");
  // '3D로 만드는 중' 화면(makeflow.js)이 덮고 있으면(inert) 사람이 못 본다. 그동안 목록 다시 그리기·시트 높이 재기를 미뤄 그 화면이 버벅이지 않게
  const covered = () => !!studio.closest("[inert]");
  let libLater = false;
  cleanup.push(mountEditorHeader(studio));
  // 뒤로 가기(마우스 옆 단추·트랙패드 밀기 포함)는 열린 창만 닫고 편집기에 남는다. 트랙패드 밀기로 페이지를 넘기지도 않게
  cleanup.push(stayOnBack());
  document.documentElement.style.overscrollBehaviorX = "none";
  cleanup.push(() => { document.documentElement.style.overscrollBehaviorX = ""; });
  // 앱(폰·작은 창): 3D를 꽉 채우고, 제품은 아래 서랍, 고른 제품은 아래 카드로. 덜 쓰는 버튼은 숨긴다
  const appMq = matchMedia(`(max-width: ${APP_MAX_W}px)`);
  const libMore = document.getElementById("libMore");
  const openLib = (on) => { studio.classList.toggle("lib-open", on); libMore.textContent = on ? "접기" : "전체 보기"; libMore.setAttribute("aria-expanded", on); };
  const syncApp = () => { studio.classList.toggle("app", appMq.matches); if (!appMq.matches) openLib(false); placeSlots(); };
  syncApp();
  // 큰 화면: 추천과 도면은 오른쪽 작업 정보에. 앱 배치: 추천은 아래 서랍, 도면은 숨김
  function placeSlots() {
    const app = studio.classList.contains("app");
    const sugg = document.getElementById("sugg"), mini = document.getElementById("minimap");
    if (app) { studio.querySelector(".list-head").before(sugg); studio.querySelector(".canvas").append(mini); }
    else { document.getElementById("suggSlot").append(sugg); studio.querySelector(".canvas").append(mini); } // 지예: 평면도는 3D 화면 구석에 작은 지도처럼
  }
  appMq.addEventListener("change", syncApp);
  cleanup.push(() => appMq.removeEventListener("change", syncApp));
  libMore.onclick = () => openLib(!studio.classList.contains("lib-open"));
  // 제품 패널 접기: 3D를 화면 가득 넓게 쓰고 싶을 때 (접은 상태는 기억해 둔다)
  const libFold = document.getElementById("libFold");
  const foldLib = (on) => {
    studio.classList.toggle("lib-folded", on);
    const label = on ? "제품 패널 펼치기" : "제품 패널 접기";
    libFold.setAttribute("aria-expanded", !on); libFold.setAttribute("aria-label", label); libFold.title = label;
    saveUiState(pid, { libFolded: on });
  };
  libFold.onclick = () => foldLib(!studio.classList.contains("lib-folded"));
  // 3D 아래 채광·와이파이·동선 정보 칸도 접어 둘 수 있다
  const simFold = document.getElementById("simFold");
  simFold.onclick = () => {
    const on = !studio.classList.contains("sim-folded");
    studio.classList.toggle("sim-folded", on);
    simFold.textContent = on ? "정보 펼치기" : "정보 접기";
    simFold.setAttribute("aria-expanded", !on);
  };
  // 도구 판(영역·설비·벽 고치기·고른 물건·고른 것 목록·조작키)을 접으면 48px 띠만 (docs/ui-rules.md 8). 도구줄을 다시 누르면 펼친 채로 연다
  const dockFold = document.getElementById("dockFold");
  const foldDock = (on) => {
    studio.classList.toggle("dock-folded", on);
    dockFold.setAttribute("aria-expanded", !on); dockFold.setAttribute("aria-label", on ? "판 펼치기" : "판 접기"); dockFold.title = on ? "판 펼치기" : "판 접기 (3D를 넓게)";
  };
  dockFold.onclick = () => foldDock(!studio.classList.contains("dock-folded"));
  studio.querySelector(".stage > .toolbar").addEventListener("click", () => foldDock(false), true);
  // 걸어 보기의 큰 도면은 정보 칸 위까지만 (칸 높이는 켠 것마다 달라 재서 CSS로 넘긴다)
  new ResizeObserver(([e]) => studio.querySelector(".canvas").style.setProperty("--sheet-h", `${e.target.offsetHeight}px`)).observe(document.getElementById("simctl"));
  new ResizeObserver(([e]) => studio.querySelector(".canvas").style.setProperty("--order-card-h", `${e.target.offsetHeight}px`)).observe(document.getElementById("orderBar")); // 맞추기 카드를 구매·설치 위로
  if (saved.libFolded) foldLib(true);
  studio.addEventListener("click", (e) => { if (e.target === studio) openLib(false); }); // 서랍 바깥 어두운 곳
  document.getElementById("q").addEventListener("focus", () => { if (studio.classList.contains("app")) openLib(true); });
  // 큰 화면이 아닌 쪽(평면 또는 3D)은 오른쪽 패널 아래 미니맵으로 옮겨서 시야를 가리지 않게 한다
  const canvasEl = studio.querySelector(".canvas"), minimap = document.getElementById("minimap");
  const planPane = studio.querySelector(".plan-pane"), viewPane = studio.querySelector(".view-pane");
  const placePanes = (v) => {
    const small = v === "3d" ? planPane : v === "plan" ? viewPane : null;
    canvasEl.prepend(planPane);
    planPane.after(viewPane);
    if (small) minimap.append(small);
    if (small && !minimap.querySelector(".mini-grow")) minimap.insertAdjacentHTML("afterbegin", `<button class="mini-grow" id="miniGrow" aria-pressed="false" title="도면 크게 보기">크게</button>`);
    minimap.hidden = !small;
    studio.classList.toggle("has-mini", !!small);
  };
  placePanes(studio.dataset.view);
  minimap.addEventListener("click", (e) => {
    const b = e.target.closest("#miniGrow");
    if (!b) return;
    const on = minimap.classList.toggle("big");
    b.setAttribute("aria-pressed", on); b.textContent = on ? "작게" : "크게";
  });
  const VIEWS = ["3d", "plan"];
  // 오른쪽은 탭 없이: 고른 제품 카드, 안 골랐으면 놓은 제품 목록. 벽지·바닥은 왼쪽 탭
  const setTab = (t) => {
    if (t === "list" && selPl) { selPl = null; selObj = null; draw(); renderInspector(); renderPlacements(); }
  };
  // 처음 모습: 스캔 그대로의 집을 같은 시점으로 3D 위에 겹쳐 보여 준다 (지금 꾸민 것은 건드리지 않는다)
  const beforeBtn = document.getElementById("beforeBtn"), beforePane = document.getElementById("beforePane");
  let beforeViewer = null;
  const showBefore = async (on) => {
    beforeBtn.setAttribute("aria-pressed", on);
    beforeBtn.classList.toggle("on", on);
    beforePane.hidden = !on;
    if (!on) { if (beforeViewer) viewer.setCamera(beforeViewer.camera()); beforeViewer?.dispose(); beforeViewer = null; return; }
    beforeViewer = makeViewer(document.getElementById("beforeViewer"));
    beforeViewer.setCamera(viewer.camera());
    const scan = await api(`/api/projects/${pid}/files/room.json`);
    if (!beforeViewer) return;
    beforeViewer.setObjects(scan.objects);
    beforeViewer.load(apiUrl(`/api/projects/${pid}/files/before.glb`));
  };
  // 사진 앱처럼: 누르고 있는 동안만 처음 모습, 떼면 지금 모습
  const holdBefore = (on) => { if (on === beforePane.hidden) showBefore(on).catch(() => {}); };
  beforeBtn.onpointerdown = (e) => { beforeBtn.setPointerCapture?.(e.pointerId); holdBefore(true); };
  ["pointerup", "pointercancel", "lostpointercapture", "blur"].forEach((ev) => beforeBtn.addEventListener(ev, () => holdBefore(false)));
  beforeBtn.onkeydown = (e) => { if ((e.key === " " || e.key === "Enter") && !e.repeat) { e.preventDefault(); holdBefore(true); } };
  beforeBtn.onkeyup = (e) => { if (e.key === " " || e.key === "Enter") holdBefore(false); };
  cleanup.push(() => beforeViewer?.dispose());
  // 조작키 창: 버튼으로 열고 닫는다
  const keysPop = document.getElementById("keysPop"), keysBtn = document.getElementById("keysBtn");
  const showKeys = (on) => { keysPop.hidden = !on; keysBtn.classList.toggle("on", on); keysBtn.setAttribute("aria-expanded", on); };
  keysBtn.onclick = () => showKeys(keysPop.hidden);
  document.getElementById("keysClose").onclick = () => showKeys(false);
  // 도면·실측: 탭 대신 버튼 하나로 여는 창
  const extraPop = document.getElementById("extraPop"), extraBtn = document.getElementById("extraBtn");
  const planBuiltinReviewBtn = document.getElementById("planBuiltinReviewBtn");
  let extraReturnFocus = extraBtn;
  const showExtra = (on, opener = extraBtn) => {
    extraPop.hidden = !on;
    for (const btn of [extraBtn, planBuiltinReviewBtn]) { btn.classList.toggle("on", on); btn.setAttribute("aria-expanded", on); }
    if (on) { extraReturnFocus = opener; showKeys(false); document.getElementById("extraClose").focus(); }
    if (studio.classList.contains("app")) document.getElementById("botBtn")?.toggleAttribute("hidden", on); // 폰에서 하우니 얼굴이 닫기 버튼을 가리지 않게
  };
  extraBtn.onclick = () => showExtra(extraPop.hidden);
  wirePaneTabs(extraPop, (k) => (saved.extraTab = k));
  document.getElementById("extraBtn2").onclick = () => showExtra(true, document.getElementById("extraBtn2"));
  planBuiltinReviewBtn.onclick = () => { showExtra(true, planBuiltinReviewBtn); extraPop.querySelector('[data-pane-tab="plan"]')?.click(); document.getElementById("planBuiltinReviews").scrollIntoView({ block: "nearest" }); };
  document.getElementById("extraClose").onclick = () => { showExtra(false); extraReturnFocus.focus(); };
  extraPop.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); showExtra(false); extraReturnFocus.focus(); } });
  // 전체 화면: 3D 쪽만 크게
  const fullBtn = document.getElementById("fullBtn");
  fullBtn.onclick = () => {
    if (document.fullscreenElement) document.exitFullscreen?.();
    else studio.querySelector(".stage").requestFullscreen?.().catch(() => toast("이 브라우저는 전체 화면을 지원하지 않아요", true));
  };
  const onFull = () => { fullBtn.classList.toggle("on", !!document.fullscreenElement); viewer?.reframe(true); };
  document.addEventListener("fullscreenchange", onFull);
  cleanup.push(() => document.removeEventListener("fullscreenchange", onFull));
  let planView2d = null; // 평면도 크게·작게 (아래에서 채운다)
  const setView = (v, keepCamera = false, remember = true) => {
    viewer.cancelBoxSelection?.();
    viewer?.edgeDrag?.(false);
    viewer?.cancelPlacementDrag?.();
    if (viewer.planOnly) { v = "plan"; remember = false; }
    if (v === "plan" && walking) setWalking(false); // 평면만 볼 때는 둘러보기를 끝낸다
    studio.dataset.view = v;
    placePanes(v);
    if (remember) saveUiState(pid, { view: v });
    studio.querySelectorAll(".toolbar [data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === v));
    planView2d?.show(); // 작은 창에서는 집 전체, 크게 열면 보던 자리
    viewer?.reframe(keepCamera);
    if (wallMove) renderInspector(); // 벽 카드의 '평면도에서·3D에서 고치기' 글자가 지금 화면에 맞게
  };
  // ---- 1인칭 둘러보기: 눈높이에서 걸어 보기. 켜져 있는 동안 집어 들기·배치·건축 키는 꺼진다 ----
  let walking = false;
  const walkWorld = () => buildWorld(room, project.scene_state.placements, project.scene_state.hidden_objects, project.scene_state); // 문 자리로 방 사이를 오간다
  // 둘러보기 줄: 현관·창 앞·가구 앞·놓은 가전 앞을 차례로. 누르면 걸어서 가고, '한 번에 둘러보기'는 끝까지 이어서 간다
  const TOUR_STAY_MS = 2200; // 한 곳에서 머무는 시간
  const TOUR_DECOR = new Set(["decor:sofa", "decor:bed", "decor:sink", "decor:island"]);
  const tourBar = document.getElementById("walkTour"), wtLine = document.getElementById("wtLine"), wtPlay = document.getElementById("wtPlay");
  let stops = [], stopAt = -1, touring = false, tourTimer = 0;
  const stopNames = { objects: OBJ, placement: (x) => (isDecor(x.sku) ? (TOUR_DECOR.has(x.sku) ? decorOf(x.sku)?.name : null) : CATEGORY[prodOf(x.sku)?.category]) || null };
  const markStop = (i) => {
    stopAt = i;
    wtLine.querySelectorAll("button").forEach((b, j) => {
      b.classList.toggle("on", j === i); b.classList.toggle("done", i >= 0 && j < i);
      if (j === i) { b.setAttribute("aria-current", "step"); b.scrollIntoView?.({ block: "nearest", inline: "nearest" }); } else b.removeAttribute("aria-current");
    });
    wtLine.style.setProperty("--p", i > 0 && stops.length > 1 ? i / (stops.length - 1) : 0);
    document.getElementById("wtName").textContent = i >= 0 ? stops[i].name : "걸어 보는 중";
  };
  const drawStopDots = () => {
    const g = document.getElementById("stopDots");
    if (g && pv) g.innerHTML = walking ? stops.map((x) => `<circle class="stop-dot" cx="${x.pos[0]}" cy="${x.pos[1]}" r="${pv.sw(4)}"/>`).join("") : "";
  };
  const loadStops = () => {
    const was = stops[stopAt]?.id;
    stops = tourStops(room, project.scene_state.placements, project.scene_state.hidden_objects, walkWorld(), stopNames);
    wtLine.innerHTML = stops.map((x, i) => `<li><button type="button" data-stop="${i}"><i aria-hidden="true"></i><span>${esc(x.name)}</span></button></li>`).join("");
    markStop(stops.findIndex((x) => x.id === was));
    drawStopDots();
  };
  const setTouring = (on) => {
    touring = !!on;
    clearTimeout(tourTimer);
    wtPlay.classList.toggle("on", touring); wtPlay.setAttribute("aria-pressed", touring);
    wtPlay.querySelector("span").textContent = touring ? "멈추기" : "한 번에 둘러보기";
  };
  const herePos = () => { const w = viewer.walkInfo(); return [w.pos[0], w.pos[2]]; };
  const goStop = (i, then) => {
    const x = stops[i];
    if (!x || !walking) return;
    const path = findPath(herePos(), x.pos, walkWorld());
    const arrive = () => { markStop(i); then?.(); };
    if (path) viewer.walkTo(path, x.yaw, arrive, x.pitch);
    else { viewer.walkPlace(x.pos, x.yaw, x.pitch); arrive(); } // 걸어서 갈 길이 없으면 바로 그 자리로
  };
  const tourNext = (i) => {
    if (!touring || !walking) return;
    if (i >= stops.length) { setTouring(false); return; }
    goStop(i, async () => {
      if (photoOn) await showPhoto(stops[i]).catch(() => {}); // 실사는 다 뜬 뒤부터 머문다
      if (touring) tourTimer = setTimeout(() => tourNext(i + 1), TOUR_STAY_MS * (photoOn ? 1.6 : 1));
    });
  };
  wtLine.onclick = (e) => { const b = e.target.closest("[data-stop]"); if (!b) return; setTouring(false); goStop(+b.dataset.stop); };
  wtPlay.onclick = () => {
    if (touring) { viewer.walkStop(); setTouring(false); return; }
    setTouring(true);
    // 실사를 켠 채 시작하면 지금 선 곳부터 실사로 보고 넘어간다
    tourNext(stopAt < 0 || stopAt >= stops.length - 1 ? 0 : photoOn ? stopAt : stopAt + 1);
  };
  // 실사로 둘러보기: 걸어 보는 중에 실사를 켜면, 들르는 곳에 설 때마다 그 장면을 실사 사진으로 바꿔 보여 준다.
  // 한 번 만든 곳은 서버에 남아서(장면이 그대로면) 다시 갈 때 바로 뜬다.
  const tourPhoto = document.getElementById("tourPhoto");
  let photoOn = false, photoAt = null, spotPhotos = {}; // photoAt: 지금 사진을 보여 주는(만드는) 곳 id
  const photoJobs = new Map(); // 곳 id → 만드는 중인 약속 (같은 곳을 두 번 만들지 않게)
  const hidePhoto = () => { photoAt = null; tourPhoto.classList.remove("on"); document.getElementById("renderWait").hidden = true; };
  const setPhotoOn = (on) => {
    photoOn = !!on;
    const b = document.getElementById("render");
    b.classList.toggle("on", photoOn); b.setAttribute("aria-pressed", photoOn);
    if (!photoOn) hidePhoto();
  };
  const spotPhoto = (x) => {
    const had = spotPhotos[x.id];
    if (had && had.version === project.version) return Promise.resolve(apiUrl(had.url));
    const key = `${x.id}@${project.version}`;
    if (!photoJobs.has(key)) {
      const version = project.version;
      photoJobs.set(key, post(`/api/projects/${pid}/photoreal`, { ...takeShot(), spot: x.id })
        .then((r) => { spotPhotos = { ...spotPhotos, [x.id]: { url: r.url, version } }; return apiUrl(r.url); })
        .finally(() => photoJobs.delete(key)));
    }
    return photoJobs.get(key);
  };
  /** 그 곳에 서 있을 때 실사를 띄운다. 만드는 동안 자리를 뜨면 버린다. 끝나면(띄웠든 아니든) 돌아온다 */
  let photoRun = null; // 지금 띄우는 중인 일 (같은 곳을 또 부르면 그 일이 끝나기를 같이 기다린다)
  const showPhoto = (x) => {
    if (photoAt === x.id && photoRun) return photoRun;
    photoRun = runPhoto(x);
    return photoRun;
  };
  const runPhoto = async (x) => {
    photoAt = x.id;
    const waitEl = document.getElementById("renderWait");
    waitEl.hidden = !!(spotPhotos[x.id]?.version === project.version);
    try {
      const url = await spotPhoto(x);
      if (photoAt !== x.id || !photoOn) return;
      await new Promise((ok) => { tourPhoto.onload = tourPhoto.onerror = ok; tourPhoto.src = url; });
      if (photoAt !== x.id || !photoOn) return;
      tourPhoto.hidden = false;
      requestAnimationFrame(() => tourPhoto.classList.add("on"));
    } catch (err) {
      setPhotoOn(false); setTouring(false);
      if (err.status !== 503 && err.status !== 429) throw err;
      toast(err.message, true);
    } finally { if (photoAt === x.id || !photoAt) waitEl.hidden = true; }
  };
  const setWalking = (on) => {
    if(on && catalogDraft?.state())cancelCatalog();
    walking = !!(on && room && viewer && !viewer.planOnly);
    setTouring(false);
    setPhotoOn(false);
    if (walking) {
      if (studio.dataset.view === "plan") setView("3d");
      armed = null; ghost(null); renderLib();
      viewer.setWalk(walkWorld());
      loadStops();
      if (stops[0]) { viewer.walkPlace(stops[0].pos, stops[0].yaw, stops[0].pitch); markStop(0); } // 현관에서 시작
      api(`/api/projects/${pid}/photoreal/spots`).then((r) => { spotPhotos = r.spots || {}; }).catch(() => { /* 없으면 새로 만든다 */ });
    } else { viewer?.setWalk(null); stops = []; stopAt = -1; }
    tourBar.hidden = !walking;
    drawStopDots();
    setTimeout(() => { if (project) draw(); }, 320); // 도면 칸 크기가 바뀌니 글자·선 굵기를 다시 맞춘다
    const b = document.getElementById("walk");
    b.classList.toggle("on", walking);
    studio.classList.toggle("walking", walking);
    b.setAttribute("aria-pressed", walking);
    const top = document.getElementById("viewTop"); top.classList.toggle("on", !walking); top.setAttribute("aria-pressed", !walking);
    setHint();
    if (walking) document.getElementById("hint").textContent = "둘러보기: 마우스로 둘러보고 W A S D로 걸어요 · 문·가전은 누르면 열려요 · Esc를 누르면 아래에서 갈 곳을 고를 수 있어요";
  };
  // 작은 도면을 누르면 그 자리로 걸어간다
  minimap.addEventListener("pointerdown", (e) => {
    if (!walking || !pv || e.target.closest("#miniGrow")) return;
    e.stopPropagation(); e.preventDefault();
    const world = walkWorld(), from = herePos(), to = nearFree(pv.toWorld(e), world); // 가구 위를 눌렀으면 그 옆으로
    if (!to) return;
    const path = findPath(from, to, world);
    if (!path) return;
    setTouring(false);
    viewer.walkTo(path, lookYaw(from, to));
  }, true);
  document.getElementById("walk").onclick = () => setWalking(true);
  document.getElementById("viewTop").onclick = () => setWalking(false);
  // 살아 보기: 버튼 하나로 들어가서 둘러보기·채광·와이파이·동선을 고른다 (켜고 끄는 토글 줄은 이 안에만)
  const liveBtn = document.getElementById("liveBtn"), liveBar = document.getElementById("liveBar");
  const setLive = (on) => {
    liveBar.hidden = !on; liveBtn.classList.toggle("on", on); liveBtn.setAttribute("aria-pressed", on);
    studio.classList.toggle("living", on);
  };
  liveBtn.onclick = () => (liveBar.hidden ? setLive(true) : endLive());
  const endLive = () => { if (walking) setWalking(false); if (sims.size) { sims.clear(); saveSims(); showSim(); } setLive(false); };
  document.getElementById("liveEnd").onclick = endLive;
  studio.querySelectorAll(".toolbar [data-view]").forEach((b) => (b.onclick = () => setView(b.dataset.view)));
  studio.querySelectorAll("[data-swap]").forEach((b) => (b.onclick = () => setView(b.dataset.swap)));
  // 3D 안에서 바로 놓기·옮기기·고르기 (plans/virtual-remodel.md S10)
  let drag3d = null, hovering = false; // hovering: 마우스가 3D 위에 있는지 (버튼 위로 나가면 늦게 온 미리 보기를 버린다)
  let wallPicking = false, removeWall = () => {}, removeAt = () => {}; // 벽 철거: 3D에서 벽을 눌러 고르는 중 (아래에서 채운다)
  let furnPick = false, furnHover = () => {}; // 가구 치우기: 마우스가 올라간 가구·창에만 ✕ (아래에서 채운다)
  let measuring = null, measureWall = () => {}; // 벽 길이 재기: {wall: 고른 벽 id 또는 null} (아래에서 채운다)
  let wallDraw = null, wallPoint = () => {}; // 벽 추가: 바닥에서 시작점 → 끝점 ({start} 또는 {})
  let edgeRows = null, edgeNow = null; // 벽 고치기 테두리 손잡이가 움직이는 카드 손잡이(슬라이더)들과 지금 사각형 (mm)
  let opClip = null; // 창·문 모드에서 복사한 창·문 (opclip.copyOpening). 창·문 모드를 껐다 켜도 남는다
  let wallMove = null, moveWallHandlers = {}, hoverWallId = null, opGhost = () => {}; // hoverWallId: 3D에서 마우스가 올라간 벽 (옮길 자리 미리 보기). 확장: {id: 고른 벽 또는 null, d: 끄는 거리 m, stop} (아래에서 채운다)
  let ceilInfo = null; // GET /ceiling: 집 천장 높이. 벽 고치기 > 천장에서만 고친다 (지예 12-22)
  let hideProbe = () => {}, probeWifi = () => {}; // 와이파이 커서 탐침 (아래에서 채운다)
  let reviewFurnitureIds = null;
  let runEd = null, realState = null; // 배치·벽 편집 세션 상태 (포인터 핸들러 TDZ 방지)
  let botPhoto = null, botPhotoOriginal = null, waitingPhoto = null, photoEpoch = 0, photoLoad = 0;
  let designTextTurn = null;
  let mainPreviousTurn = null, mainTurnNumber = 0, mainApplying = false;
  let mainFocus = null;
  let mainPreview = null;
  const renderPhotoReferences = new WeakMap();  // Only a live photo design retains its original file.
  let ghost = () => {}, follow = () => {}; // 카탈로그 미리보기 고스트 (아래에서 채운다)
  let routerHint = false; // 공유기 놓기 안내를 3D 위 알약에 띄웠는지
  let armedRouter = false, band = "5", wallMatPick = false, wifiSpots = [], probeAt = null, probeRaf = 0; // 와이파이 도구 상태
  let armedStart = false, flowBlocked = []; // 동선 시뮬레이터 상태
  // 맞춤장 안에 넣은 가전을 누르면 장을 고른다 (장과 가전은 같이 움직인다)
  const cabHost = (hit) => {
    if (hit?.type !== "placement" || !project) return hit;
    const x = project.scene_state.placements.find((q) => q.placement_id === hit.id);
    return x?.in_cab ? { ...hit, id: x.in_cab } : hit;
  };
  const viewer = startEditorViewer(makeViewer, document.getElementById("viewer"), {
    editorViewport: full => editorViewport(full),
    previewBlock:(from,to,yaw,base)=>blockCatalog(from,to,yaw,base),
    previewSnap:(to,yaw)=>snapCatalog(to,yaw),
    onPreviewMove:(pose,wanted)=>{ // 벽에 거는 제품: 가리킨 자리에서 가장 가까운 벽에 걸려 미끄러진다 (고른 벽도 같이 바뀐다)
      const s=catalogDraft?.state();
      if(s?.requiredSurface==='wall' && wanted){const h=hangDraft(s,null,null,wanted,s.surface?s.base_m:null);if(h){updateCatalog({...h.pose,surface:{kind:'wall',id:h.wall}});return;}}
      updateCatalog(pose);
    },
    onPreviewCancel:pose=>updateCatalog(pose),
    // 걸어 보기에서 가전을 누르면 문·서랍을 여닫는다 (저장하지 않고, 나오면 되돌린다)
    onWalkTap: (id, part) => { const r = tapDoors(viewer, id, part, prodOf(plOf(id)?.sku)?.category); if (r.message) toast(r.message); return r.used; },
    onWalkStop: () => setTouring(false), // 직접 걷거나 화면을 누르면 이어 보기를 멈춘다
    canDrag: (id) => !mainPreview && !curtainArm && !lightArm && !lightRealState && !laundryRealState && !runEd && !kitReal && mode === "move" && !armed && !armedRouter && !armedStart && (id === selPl || plOf(id)?.in_cab === selPl) && !isLocked(id) && !hungId(id),
    // 고른 물건만 누른 채 끌면 잡힌다 (IKEA·Planner 5D처럼 먼저 눌러 고르고 옮긴다). 안 고른 물건 위에서 끌면 화면이 돈다
    // 고정한 물건은 끌어도 안 움직인다. 잡은 채 휠이나 E+마우스로 돌린다
    canGrab: (hit) => !curtainArm && !lightArm && !lightRealState && !laundryRealState && !runEd && !kitReal && mode === "move" && !armed && !armedRouter && !armedStart && !wallDraw && !wallPicking && !wallMove && !measuring && !furnPick
      && (hit.type === "router" || (hit.type === "placement" ? hit.id === selPl || cabHost(hit).id === selPl || (multi.size >= 2 && multi.has(cabHost(hit).id)) : hit.id === selObj || (multi.size >= 2 && multi.has(hit.id)))) && !isLocked(hit.id), // 공유기는 고르지 않고 바로 잡는다
    onGrab: (hit, point) => {
      if (hit.type === "router") { pickUp(hit, point); return; } // 공유기: 누른 채 끌면 따라오고 놓으면 그 자리 (누르기만으로는 안 든다, 지예 12-16)
      hit = cabHost(hit);
      if (hit.type === "placement") { selPl = hit.id; selObj = null; } else { selObj = hit.id; selPl = null; }
      if (!(multi.size >= 2 && multi.has(hit.id))) multi = new Set(hit.type === "placement" ? groupOf(hit.id)?.ids || [] : []); // 여러 개 고른 채 끌면 같이 (스캔 가구도)
      pickUp(hit, point);
      if (viewer.held() && !moveSet(selPl || selObj)) setHint("놓으면 그 자리에 내려놓아요 · 휠을 굴리거나 E를 누른 채 마우스를 움직이면 돌아가요 (Shift 45°) · Esc 취소");
      renderAct();
    },
    // 공유기는 책상·선반 윗면에도, 전자레인지·정수기 같은 작은 가전은 식탁·아일랜드·하부장 윗면에도 놓인다
    onSurface: () => (wallMove?.arm ? "wall" : armedRouter ? "router" : armed && hangs(armed) ? "wall" : armed && tabletop(armed) ? "product" : armed && slotOf(armed) ? "slot" : lightArm && lightPlane != null ? lightPlane : false), // 든 조명은 그 높이 평면
    slots: (sku) => slotOf(sku),
    // 벽걸이 제품: 마우스가 가리키는 벽 자리 (놓기 전 미리 보기 / 들고 옮길 때)
    hangPoint: (o, d, p, free) => { if (wallMove?.arm) { opGhost(o, d); return p; } lastHang = armed && hangs(armed) ? hangPose(armed, armedSize(armed), o, d, p, cabKindOf(armed) ? null : lastHang?.base, { follow: true, free }) : null; return lastHang?.xz || p; },
    // 누른 점이 커서에 붙어 있게 잡은 자리를 재 둔다 (전에는 잡자마자 장 가운데가 커서로 튀어 높이가 바뀌었다)
    hangGrab: (h, o, d) => { const x = plOf(h.id); return x?.size_m ? hangGrab(o, d, { xz: h.xz, yaw: h.yaw, base: h.y }, { w: x.size_m[0], h: x.size_m[1], d: x.size_m[2] }) : null; },
    hang: (h, o, d, p, free) => {
      const x = h.kind === "placement" && project?.scene_state.placements.find((q) => q.placement_id === h.id);
      if (!x) return null;
      const r = hangPose(x.sku, x.size_m, o, d, p, h.y, { own: x.base_m || 0, grab: h.hangGrab, free, skip: h.group ? moveSet(h.id)?.ids : [h.id] });
      if (!r || !h.group) return r;
      if (Math.cos(r.yaw - x.yaw_rad) < 0.996) return null; // 묶음은 돌지 않으니 같은 쪽을 보는 벽에서만
      return selTemp() ? { ...r, base: x.base_m || 0, line: null } : r; // 잠깐 여러 개 고른 것은 바닥에서만 옮긴다 (높이는 그대로)
    },
    onHover: (p) => { hovering = true; lightAt = p; follow(p); probeWifi(p); moveWallHandlers.hover?.(p); },
    onWallHover: (id) => { hoverWallId = id; }, // 바로 뒤 onHover가 이 벽으로 옮길 자리를 미리 보여 준다
    // 확장: 고른 벽을 누른 채 끌면 따라오고, 놓으면 옮긴다
    wallDrag: (id) => wallMove?.kind === "wall" && wallMove.id === id,
    onWallDrag: (id, p, o) => moveWallHandlers.drag?.(p, o),
    onWallDrop: (id, p, o) => moveWallHandlers.drop?.(p, o),
    // 창·문: 누른 채 끌면 벽을 따라 미끄러지고(끄는 동안은 화면에서만), 놓으면 저장. 벽 고치기 중에는 벽이 먼저
    openingWall: (id) => room?.openings.find((o) => o.opening_id === id)?.wall_id || null, // 벽 고르기 중 문·창을 누르면 그 벽
    openingDrag: (id) => { // 벽 고치기에서 고른 창·문만 (평소에는 창·문을 고치지 않는다, 지예 12-15)
      if (!wallMove || wallMove.op !== id) return null;
      const op = room?.openings.find((o) => o.opening_id === id), w = op && room.walls.find((x) => x.wall_id === op.wall_id);
      return w ? { start: w.start, end: w.end } : null;
    },
    onOpeningDrag: (id, dt, o) => {
      const op = room?.openings.find((q) => q.opening_id === id);
      if (op && hopShow(op, o)) { viewer.setOpeningPreview(null); return; } // 다른 벽 위: 그 벽 자리만 보여 준다
      if (opFrame && wallMove?.op === id) viewer.setEdgeFrame?.(opFrame);
      if (dt != null) slideShow(id, dt, o);
    },
    // 벽 고치기: 3D 테두리 손잡이를 끄는 동안 카드의 같은 손잡이를 같이 움직여 그 계산(최소·최대·옆 창)을 그대로 쓰고, 놓으면 그 손잡이처럼 저장
    edgeDrag: (key, k, mmv, fine) => {
      const inp = edgeRows?.[k];
      if (!inp) return null;
      const step = fine ? 1 : 10;
      inp.value = Math.round(mmv / step) * step; // 슬라이더 범위 밖이면 범위 끝으로
      inp.oninput?.();
      return edgeNow?.();
    },
    onEdgeDrop: (key, k) => edgeRows?.[k]?.onchange?.(),
    onOpeningDrop: (id, dt, o) => {
      const op0 = room.openings.find((q) => q.opening_id === id), hop = op0 && hopShow(op0, o);
      if (hop) { viewer.setOpeningPreview(null); hopTo(op0, hop); return; }
      const op = op0, off = dt == null ? null : slideShow(id, dt, o);
      if (op && off != null && Math.abs(off - op.offset_m) >= 0.001) slideTo(op, off); else viewer.setOpeningPreview(null);
    },
    wantHoverHit: () => furnPick || !!lightHover,
    onHoverHit: (h) => { if (lightHover && lightAt) lightHover(lightAt, h || {}); if (furnPick) furnHover(h); }, // 든 조명은 가리킨 벽·가구까지 읽어 따라온다
    onLeave: () => { hovering = false; leaveProbe(); hoverWallId = null; moveWallHandlers.hover?.(null); if (wallMove?.arm) opGhost(); },
    // 문 열리는 모델이 늦게 도착했으면, 고른 그 제품(또는 그것을 넣은 장) 패널을 다시 그려 '문 열어 보기'를 띄운다
    onRig: (id) => { if(laundryRealState)return; const x = selPl && project?.scene_state.placements.find((q) => q.placement_id === selPl); if (x && (x.placement_id === id || (x.cab && project.scene_state.placements.some((q) => q.placement_id === id && q.in_cab === x.placement_id)))) renderInspector(); },
    // 천장에 단 조명(펜던트·매입등)은 끌면 천장 면을 따라 움직인다. 식탁에 맞춘 펜던트는 식탁을 따라가므로 패널에서만 옮긴다
    lightDrag: (id) => {
      if (lightArm || laundryRealState || runEd || kitReal || mode !== "move") return null;
      const L = (project?.scene_state.ceiling_lights || []).find((l) => l.light_id === id), place = lightModels.find((m) => m.key === L?.model)?.place;
      const plane = place === "pendant" ? L.lamps?.[0]?.anchor_y_mm : place === "ceiling_recessed" ? L.position_y_mm : null;
      return L?.center_xz && !L.table_id && plane != null ? { plane_m: plane / 1000, center_xz: [...L.center_xz] } : null;
    },
    onLightDrop: (id, xz) => {
      laundryPanel?.dispose(); laundryPanel = null; selPl = null; selObj = null;
      setLibTab('decor'); openLib(true);
      if (!lighting?.moveTo(id, xz)) viewer.setCeilingLights(project.scene_state.ceiling_lights || [], lightModels); // 저장 중이면 제자리로
      renderInspector();
    },
    onClick: ({ hit, point, event }) => {
      if (mainPreview && !aimPick) return;
      const draftPlacement=catalogDraft?.state();
      if(draftPlacement){
        if(catalogSurfacePick){
          const picked=viewer.previewSurfaceAt?.(event,catalogSurfacePick,draftPlacement.sku,draftPlacement.size_m);
          if(picked && catalogSurfacePick==='opening'){
            const id=picked.surface.id,op=room.openings.find(o=>o.opening_id===id);
            if(op && ['door','opening'].includes(op.type)){cancelCatalog();openingDoors?.open(id);return;}
            toast('문이나 트인 곳을 선택해 주세요');return;
          }
          if(picked && catalogSurfacePick==='wall'){
            const h=hangDraft(draftPlacement,picked.ray.origin,picked.ray.direction,null,draftPlacement.base_m);
            if(h){updateCatalog({...h.pose,surface:{kind:'wall',id:picked.wall_id}});catalogSurfacePick=null;}
            else toast('이 제품을 걸 수 있는 벽면을 선택해 주세요');return;
          }
          if(picked){updateCatalog(picked);catalogSurfacePick=null;if(catalogFollow)dropFollowed(draftPlacement.requiredSurface);}
          else toast('이 제품에 맞는 실제 설치면을 선택해 주세요');
        }else moveDraftTo(draftPlacement,viewer.previewFloorAt?.(event));
        return;
      }
      if (!project || !room) return; // 집을 다 받기 전에 누른 것은 넘긴다
      if (aimPick) { aimPick(hit, point, event); return; } // 하우니 포인터: 고르기만 하고 다른 동작은 하지 않는다
      if (runEd?.furnitureReviewActive?.()) {
        if (hit?.type === "object" || hit?.type === "placement") runEd.pickReviewFurniture(hit.id);
        return;
      }
      if(curtainArm){curtainArm(hit||{});return;} // 커튼 달 창 고르기: 창이 아니면 패널이 '창문을 골라 주세요'
      if(lightArm&&point){lightArm(point,hit||{});return;}
      if(laundryRealState){laundryPanel?.dispose();laundryPanel=null;}
      if(hit?.type==='light'){
        laundryPanel?.dispose();laundryPanel=null;selPl=null;selObj=null;
        setLibTab('decor');openLib(true);lighting?.select(hit.id);draw();renderInspector();return;
      }
      if(hit?.type==='curtain'){
        laundryPanel?.dispose();laundryPanel=null;selPl=null;selObj=null;lighting?.select(null);
        if(decorPick&&decorPick!=='curtain'){decorPick='curtain';saveUiState(pid,{decorPick});}
        setLibTab('decor');openLib(true);curtains?.select(hit.id);draw();renderInspector();return;
      }
      if(!runEd&&curtains?.selected())curtains.select(null);
      if(!runEd&&(selectedLightId||lightRealState))lighting?.select(null);
      if (measuring) { if (hit?.type === "wall") measureWall(hit.id); return; }
      if (wallMove) { if (hit?.type === "wall") moveWallHandlers.pick?.(hit.id, hit.opening); return; } // 누르면 고르기만. 옮기기는 고른 벽을 잡고 끌 때만 (지예 12-16)
      if (kitReal) return; // 하우니 주방 미리 보기 중: 저장 안 된 장면이라 고치지 않는다 (아래 막대에서 적용·그만 보기)
      if (runEd) { // 벽면 맞춤가구 편집 중: 벽을 누르면 그 벽, 장이나 냉장고(장 안 냉장고도)를 누르면 그것을 고른다
        if (hit?.type === "wall" && runEd.picking()) runEd.pickWall(hit.id, hit.xz || null);
        else if(point&&runEd.pickZoneAt?.(point))return;
        else if (hit?.type === "placement" && runEd.has(hit.id)) runEd.select(hit.id);
        else if (hit?.type === "placement" && runEd.has(cabHost(hit).id)) runEd.select(cabHost(hit).id);
        return;
      }
      // 장 안 제품을 누르면 그 제품을 고른다 (문 열어 보기·상세). 끌면 장과 같이 움직인다 (onGrab의 cabHost, 지예 12-17)
      if (wallPicking) { if (hit?.type === "wall") removeAt(hit.id, hit.opening, event); return; }
      if (wallMatPick) { if (hit?.type === "wall") chooseWallMat(hit.id); return; }
      // 들고 있는 것(공유기·동선 출발 자리·제품·벽 그리기)이 먼저다. 벽지 탭이 열려 있어도 (평면도 클릭과 같은 순서, 시연 리허설 12-21)
      if (point && floorAction(point)) return;
      if (roomPicking() && !armed && !viewer.held() && !(event?.ctrlKey || event?.metaKey || event?.shiftKey)) { // 벽지 탭: 바닥·벽(세운 벽·스캔 벽)·가구·문 어디를 눌러도 그 자리 영역(방) 전체를 칠할 곳으로
        const id = paintPickAt(hit?.xz || viewer.roomPointAt(event), PL().places, paintRoom); // 고른 곳을 다시 누르거나 밖을 누르면 푼다
        if (id !== undefined) { pickPaintRoom(id); return; }
      }
      if (hit?.type === "router") { if (mode === "move" && !armed) setHint("공유기를 누른 채 끌면 옮겨져요"); return; } // 누르기만으로는 들지 않는다 (지예 12-16: 옮기기는 잡고 끌기)
      if (hit?.type === "placement" || hit?.type === "object") { // 누른 곳(등받이·헤드·상판)을 기억해 두면 색 버튼이 그 부위부터 연다
        const same = hit.id === (hit.type === "placement" ? selPl : selObj), key = partHit(hit);
        if (key || !same) colourPart = key;
      }
      if (hit?.type === "placement" && (hit.id === selPl || (multi.size >= 2 && multi.has(hit.id))) && !(event?.ctrlKey || event?.metaKey || event?.shiftKey)) {
        // 고른 장(세트)을 한 번 더 누르면 그 안 가전을 고른다. 식기세척기처럼 장 앞판에 가려도 (지예 12-17)
        const inside = project.scene_state.placements.find((q) => q.in_cab === hit.id);
        if (inside) hit = { ...hit, id: inside.placement_id };
      }
      if ((event?.ctrlKey || event?.metaKey || event?.shiftKey) && (hit?.type === "placement" || hit?.type === "object") && mode === "move" && !armed) {
        // Ctrl(⌘)·Shift+클릭: 고르기에 더하기·빼기. 고른 것은 끌거나 방향키로 같이 움직이고, Ctrl+G로 묶을 수 있다
        selToggle(hit.type, hit.id);
        return;
      }
      multi = new Set(hit?.type === "placement" ? groupOf(hit.id)?.ids || [] : []); // 그룹 가구를 누르면 그룹이 같이 골라진다
      if (hit?.type === "placement") { selPl = hit.id; selObj = null; setTab("sel"); }
      else if (hit?.type === "object") { selObj = hit.id; selPl = null; setTab("sel"); }
      else { selPl = null; selObj = null; }
      // 기본 화면은 배치·시뮬레이션만: 벽·창·문을 눌러도 아무 창도 안 띄운다. 벽은 '벽 고치기', 창·문은 '창·문' 모드에서 (지예 12-15)
      if (openingDoors?.active()) openingDoors.close();
      // 벽을 눌러도 벽 고치기로 들어가지 않는다. 벽은 위 '벽 고치기'를 켰을 때만 고른다 (지예 12-11)
      draw(); renderInspector(); renderPlacements();
      // 누르면 고르기만 한다. 옮기기는 끌거나 아래 '이동' 버튼으로 (키보드 없이도 되게)
    },
    onHoldMove: (h, xz) => {
      if (h.kind === "router") { if (simOn("wifi")) { hideProbe(); guard(runWifi)(true, { xz, surfaceY: viewer.held()?.y }); } return; }
      if (h.kind !== "placement") return;
      const x = project.scene_state.placements.find((q) => q.placement_id === h.id);
      fitBadge.hidden = true;
      if (x) preview({ sku: x.sku, center_xz: xz, yaw_rad: h.yaw, snap: false, placement_id: h.id, ...sizeArgs(x), ...slotArg(x.sku, x.size_m, xz, h.yaw, h.id), ...(h.surface === "wall" ? { base_m: Math.max(0, h.y) } : {}) }, (r) => { if (viewer.held()?.id === h.id && !armed) { viewer.holdVerdict(r.verdict); showGaps(r); } });
    },
    // 끄는 길에 다른 가구·벽이 있으면 닿는 자리에서 멈춘다 (그룹이면 구성원 모두의 실제 형상으로). want = 포인터가 정한 자리
    block: (h, from, to, yaw, want) => {
      if (h.group && selTemp()) { // 고른 것 여러 개: 막혀도 멈추지 않고 막힌 것을 빨갛게 보여 준다. 놓을 때 하나라도 막히면 아무것도 안 옮긴다
        const d = [to[0] - h.start[0], to[1] - h.start[1]];
        const blocked = selMoveCheck(d), before = [from[0] - h.start[0], from[1] - h.start[1]];
        // 자동 프레임은 현재 위치부터의 실제 경로도 검사한다. 막힌 그룹을 화면 밖으로 계속 밀지 않는다.
        const stepBlocked = h.edgePanning ? selMoveCheck(d, before) : [];
        if (h.edgePanning && (blocked.length || stepBlocked.length)) {
          selBad = { blocked: blocked.length ? blocked : stepBlocked, warnings: [], shift: before };
          syncOutlines(); renderSelList();
          return from;
        }
        selBad = { blocked, warnings: [], shift: d };
        syncOutlines(); renderSelList();
        return to;
      }
      if (h.kind === "object") { const r=blockObjectMove(h.id,yaw,from,to,want,!!h.edgePanning);blockNote(r.hit,r.normal);showHome(h,r.xz);return r.xz; }
      showHome();
      if (h.kind !== "placement") return to;
      const g = h.group && moveSet(h.id), mate = h.group && !g && pairOf(h.id);
      const r = blockMove(g ? [h.id, ...g.ids.filter((i) => i !== h.id)] : mate ? [h.id, mate] : [h.id], yaw, from, to, h.surface === "wall" ? h.y : undefined, want,!!h.edgePanning);
      blockNote(r.hit, r.normal);
      return r.xz;
    },
    canPose: it => poseFitsFloor(it),
    // Shift를 누른 채(휴대폰은 길게 누른 뒤) 빈 곳(바닥·벽)부터 끌면 사각형으로 고른다. 다른 편집 중에는 켜지 않는다
    boxMode: (e) => !!(e?.shiftKey || e?.longPress) && boxReady(),
    onBoxStart: (e) => boxStart(e, viewer.screenItems(), "3d"),
    onBoxMove: (e) => boxMove(e),
    onBoxEnd: (e) => boxEnd(e),
    onBoxCancel: () => boxCancel(),
    // 들고 옮기거나 끌 때 벽·가전 옆에 착 붙는 자리 (없으면 null)
    snap: (h, xz, yaw) => {
      if (h.group) return snapSet(h, xz);
      if (h.kind === "object") return snapObject(h, xz);
      if (h.kind !== "placement") return null;
      const x = project?.scene_state.placements.find((q) => q.placement_id === h.id);
      return x ? snapAt(x.sku, x.size_m, xz, yaw ?? x.yaw_rad, x.placement_id, h.valid) : null;
    },
    onHoldClick: () => putDown(),
    onDragMove: (id, c, yaw) => {
      const x = project.scene_state.placements.find((q) => q.placement_id === id);
      if (!x) return;
      drag3d = id; selPl = id; selObj = null;
      fitBadge.hidden = true; // 옮기는 동안에는 전 자리 판정 문구를 치운다 (바닥 색이 지금 자리를 말해 준다)
      preview({ sku: x.sku, center_xz: c, yaw_rad: yaw ?? x.yaw_rad, snap: false, placement_id: id, ...sizeArgs(x), ...slotArg(x.sku, x.size_m, c, yaw ?? x.yaw_rad, id) }, (r) => { if (drag3d === id && !armed) { viewer.setDragVerdict(id, r.verdict); showGaps(r); } });
    },
    onDragEnd: (id, c, baseY, yaw) => {
      const x = project.scene_state.placements.find((q) => q.placement_id === id);
      drag3d = null; resetPreview(); needKey = "";
      setTab("sel");
      if (x && baseY !== undefined) x.base_m = baseY; // 저장 응답이 오기 전에도 올려 둔 높이 그대로
      // 붙는 물건은 화면에서 본 자리 그대로 저장한다 (서버가 다시 벽에 맞추면 본 것과 달라진다)
      if (x) patch(id, { center_xz: c, yaw_rad: yaw ?? x.yaw_rad, check: "end", ...(snappable(x.sku) ? { snap: false } : {}), ...slotArg(x.sku, x.size_m, c, yaw ?? x.yaw_rad, id) });
    },
    onDropSku: (sku, p) => placeAt(sku, p),
    // 회전 고리: 돌리는 동안 판정만 다시 보고, 놓으면 저장
    onRingMove: (it) => {
      if (it.kind !== "placement") return;
      const x = project.scene_state.placements.find((q) => q.placement_id === it.id);
      if (!x) return;
      drag3d = it.id;
      preview({ sku: x.sku, center_xz: it.xz, yaw_rad: it.yaw, snap: false, placement_id: it.id, slot: false, ...sizeArgs(x) }, (r) => { if (drag3d === it.id && !armed) { viewer.setDragVerdict(it.id, r.verdict); showGaps(r); } });
    },
    // 장 끝 손잡이: 끄는 동안 화면에서 바로 늘리고, 놓으면 저장
    stretch: (base, side, want, free, axis = "w") => {
      if (base.kind === "object") return objOf(base.id) ? stretchTo(base, side, want, stretchStops(base.id), { min: OBJ_SIZE_MIN[axis] / 1000, max: OBJ_SIZE_MAX[axis] / 1000, free }) : null;
      const x = project.scene_state.placements.find((q) => q.placement_id === base.id);
      return x ? stretchTo(base, side, want, stretchStops(base.id), { min: STRETCH_MIN_M[axis], max: SIZE_MAX[axis] / 1000, free }) : null;
    },
    onStretchMove: (id, r, axis = "w") => {
      const o = !project.scene_state.placements.some((q) => q.placement_id === id) && objOf(id);
      if (o) { // 스캔 가구: 화면에서만 바로 늘리고, 놓으면 저장해서 3D를 새로 만든다
        o.position = [r.xz[0], o.position[1], r.xz[1]];
        o.bbox_m = axis === "d" ? { ...o.bbox_m, d: r.w } : { ...o.bbox_m, w: r.w };
        viewer.sizeObject(id, r.xz, [o.bbox_m.w, o.bbox_m.h, o.bbox_m.d]);
        return;
      }
      const x = project.scene_state.placements.find((q) => q.placement_id === id);
      if (!x) return;
      x.center_xz = [...r.xz]; x.size_m = axis === "d" ? [x.size_m[0], x.size_m[1], r.w] : [r.w, x.size_m[1], x.size_m[2]];
      viewer.setPlacements(project.scene_state.placements, selPl);
    },
    onStretchEnd: (base, r, axis = "w") => stretchSave(base, r, axis),
    onRingEnd: (it) => { drag3d = null; resetPreview(); needKey = ""; savePose(it); },
  }, { viewTurn: () => project && room ? viewTurnDeg(project, room) : 0 });
  if (viewer.planOnly) {
    studio.dataset.renderer = "plan";
    canvasEl.insertAdjacentHTML("afterbegin", planFallbackHtml());
    studio.querySelector("[data-viewer-retry]").onclick = () => location.reload();
    studio.querySelector("[data-viewer-copy]").onclick = async () => {
      try { await navigator.clipboard.writeText(location.href); toast("집 주소를 복사했어요. Edge나 Chrome에서 열어 주세요."); }
      catch { toast("주소창의 전체 주소를 복사해 주세요.", true); }
    };
    studio.querySelectorAll('#walk,#beforeBtn,#render,[data-view="3d"],[data-swap="3d"],[data-mode="photo"]').forEach(button => {
      button.disabled = true; button.title = "3D를 지원하는 브라우저에서 사용할 수 있어요";
    });
    setView("plan", false, false);
  }
  const saveCamera = () => { if (viewer.planOnly) return; try { saveUiState(pid, { cam: viewer.camera() }); } catch { /* 이미 닫힌 화면 */ } };
  cleanup.push(saveCamera, () => viewer.dispose()); // 화면을 떠나기 전에 카메라부터 적어 둔다
  window.addEventListener("pagehide", saveCamera);
  cleanup.push(() => window.removeEventListener("pagehide", saveCamera));
  const restoredCam = viewer.setCamera(saved.cam);
  if (VIEWS.includes(saved.view) && saved.view !== "3d") setView(saved.view, restoredCam);
  const svg = document.getElementById("plan");
  let mode = "move", draft = [], dragging = null, version = -1, zoneSel = null, project, room, zones, pv;
  let dims = null; // 도면 치수 대조 (GET floorplan/compare), 평면도 치수줄
  let homeInfo = null, tourLater = null; // 우리 집 정보 (보유 가전·설비 핀)
  let runZones = { zones: [], picking: false }; // 하우니와 설계하기가 바닥에 보일 영역 (고르는 중이면 모두, 고르면 그 영역)
  let aimPick = null; // 하우니 포인터: 3D에서 누른 대상의 해시번호를 입력란에 넣는 중
  const aimAt = {}; // 해시번호 → 누른 쪽 점 [x, z]. 벽 양쪽이 다 공간이면 누른 쪽에 맞춤장을 짠다 (지예 12-21)
  const aimKind = {}; // 해시번호 → 포인터로 고른 것의 종류 (wall·opening·zone·object…). 메인 하우니로 보낼지 고르는 데 쓴다
  let cabSession = null; // 하우니가 짜는 맞춤장 {wall_id, toward_xz, answers…}: 설계 창이 그 벽을 여는 동안 말을 이어 받는다
  let renderGuide = () => false; // 막 만든 집 첫 맞추기 안내 (아래에서 채운다). 띄웠으면 true
  let finishDesignReady;
  const designReady=new Promise(resolve=>{finishDesignReady=resolve;});
  cleanup.push(()=>finishDesignReady(false));
  // 만드는 중 화면(.mk) 밑에서 먼저 그려 두는 동안에도 안내창은 열지 않는다
  const popupOpen = () => !!document.querySelector(".mk, .pf, .onb");
  // 도면을 붙였는데 아직 맞추기 창을 안 보여 준 집 (그 창이 먼저다)
  const fitPending = () => { const at = project?.floorplan?.uploaded_at; return !!(project?.floorplan?.place && at && uiState(pid).planFitAsked !== at); };
  // 앞 창이 닫히면: 도면 맞춘 결과를 한 문장으로 알리고, 첫 맞추기 안내 → 둘러보기 안내 차례로 연다
  const afterPopup = (saved) => {
    // 저장하지 않고 닫으면 처음 맞춘 결과가 어디에도 안 보이니 한 문장으로 알린다 (저장했으면 이미 알렸다)
    if (!saved && project?.floorplan?.applied) toast(resultSentence(project.floorplan));
    if (renderGuide()) return; // 첫 맞추기 안내가 떠 있으면 둘러보기 안내는 그 카드를 닫은 뒤에
    if (tourLater) { const t = tourLater; tourLater = null; setTimeout(t, 400); }
  };
  // 다시 읽기는 한 번에 하나씩 차례로: 겹치면 늦게 끝난 옛 응답이 새 상태를 덮는다. MADE가 먼저 와도 쓸 수 있게 onMade보다 먼저 선언
  let chain = Promise.resolve();
  // 만드는 중 화면이 닫히면 다시 읽어, 미뤄 둔 창(도면 맞추기 → 첫 맞추기 안내 → 둘러보기)을 차례대로 연다
  const onMade = async () => {
    if (libLater) { libLater = false; renderLib(); } // 가려진 동안 미룬 목록 (다시 읽기 전에 그려 빈 목록이 안 보이게)
    const fit = fitPending();
    await (chain = chain.catch(() => {}).then(() => load(true)));
    if (!fit && !renderGuide() && tourLater) { const t = tourLater; tourLater = null; setTimeout(t, 400); }
  };
  document.addEventListener(MADE, onMade);
  cleanup.push(() => document.removeEventListener(MADE, onMade));
  let tabletop = () => false; // 카탈로그를 받은 뒤 채운다
  let mountOf = () => null;   // 설치 방식: wall(벽에 건다) · flush(뒷면을 벽에) · builtin(벽이나 장에). 서버가 정한다
  let slotOf = () => false;   // 하부장·키큰장 칸에 끼워 넣는 빌트인인지 (서버가 정한다)
  const hangs = (sku) => mountOf(sku) === "wall" || !!decorOf(sku)?.hang; // 벽걸이 제품과 벽 후드
  const hungId = (id) => hangs(project?.scene_state.placements.find((q) => q.placement_id === id)?.sku);
  let lastHang = null; // 벽걸이 제품을 들고 있을 때 마지막으로 가리킨 벽 자리 {xz, yaw, base, wall}
  let mineItems = currentUser() ? [] : loadLocal(), armedMine = null; // 내 짐 (아래 renderMine)
  let armed = null, selPl = null, selObj = null, drag = null, cat = typeof saved.cat === "string" ? saved.cat : "", catalog = [];
  const sims = new Set(); // 켜 둔 살아 보기 (채광·와이파이·동선을 같이 켤 수 있다)
  let openingDoors = null;
  let catalogDraft = null, catalogSurfacePick = null, catalogCheckTimer = null, catalogFollow = false; // catalogFollow: PC에서 설치면 제품이 마우스를 따라오는 중
  function editorViewport(full) {
    let left=full.left,top=full.top,right=full.right ?? full.left+full.width,bottom=full.bottom ?? full.top+full.height;
    const exclusions=[];
    for(const panel of studio.querySelectorAll('.lib,.side')){
      if(!panel.getClientRects().length)continue;
      const b=panel.getBoundingClientRect();
      if(b.width<=0 || b.height<full.height*.55 || b.bottom<=top || b.top>=bottom)continue;
      if(b.left<=left+2 && b.right>left && b.right<right)left=b.right;
      else if(b.right>=right-2 && b.left<right && b.left>left)right=b.left;
    }
    for(const node of studio.querySelectorAll('#actBar,#fitBadge,#minimap,.view-modes,.tour-bar,.sim-bar')){
      if(node.getClientRects().length){const b=node.getBoundingClientRect();if(b.width&&b.height)exclusions.push({left:b.left,top:b.top,width:b.width,height:b.height,right:b.right,bottom:b.bottom});}
    }
    return {rect:{left,top,right,bottom,width:Math.max(0,right-left),height:Math.max(0,bottom-top)},exclusions};
  }
  const SIM_ORDER = ["daylight", "wifi", "flow"], SIM_KO = { daylight: "채광", wifi: "와이파이", flow: "동선" };
  const simOn = (k) => sims.has(k);
  const saveSims = () => saveUiState(pid, { sims: [...sims] });
  const secOf = (k) => document.querySelector(`#simctl [data-sec="${k}"]`);
  const ctlOf = (k) => secOf(k)?.querySelector(".sim-ctl"), resOf = (k) => secOf(k)?.querySelector(".sim-res");
  let overlay = "", simState = { date: new Date().toISOString().slice(0, 10), time: "12:00" };
  const placedCatalog = new Map();
  const prodOf = (sku) => catalog.find((p) => p.sku === sku) || placedCatalog.get(sku)?.product;
  // 공간 꾸미기 가구 (제품 정보 없이 모양만, sku = "decor:종류"). 주문·설치 신청에는 넣지 않는다
  let decorList = [];
  const isDecor = (sku) => typeof sku === "string" && sku.startsWith("decor:");
  const decorOf = (sku) => decorList.find((d) => d.sku === sku);
  const flatSkus = () => decorList.filter((d) => d.flat).map((d) => d.sku); // 러그처럼 바닥에 까는 것은 아무것도 막지 않는다
  const nameOf = (sku) => prodOf(sku)?.name || decorOf(sku)?.name || sku;
  // 받침 있으면 "을", 없으면 "를" (한글이 아니면 "을(를)")
  const eul = (w) => josa(w, "을");
  const gwa = (w) => josa(w, "과");
  // ---- 벽·가전 옆에 착 붙기 (js/snap.js). 장·소파·침대·책상과 바닥에 세우는 LG 가전만 붙는다 ----
  const SNAP_MORE = new Set(["decor:sofa", "decor:bed", "decor:desk"]);
  const HOOD_SKUS = new Set(["decor:hood", "decor:islandhood"]); // 인덕션 위에 다는 것: 바닥 가구처럼 벽·옆에 붙이지 않는다
  const MOUNT_REACH_M = 0.6; // 벽에 붙여 설치하는 제품(월핏·핏 앤 맥스·빌트인)은 더 멀리서도 벽으로 끌려간다 (서버 mount.py와 같은 값)
  const SNAP_MARGIN_M = 0.03; // 가전은 벽에서 뒤 여유 + 이만큼 띄운다 (서버 '벽에 붙이기'와 같은 값)
  const isPurifier = (sku) => prodOf(sku)?.category === "water_purifier";
  // 맞춤장(하부장·키큰장·가전장 등)도 장처럼 등을 벽에 붙인다 (12-17 지예). 벽에 거는 장·아일랜드·연속 상판은 빼고
  const CAB_LOOSE = new Set(["decor:cab_island_storage", "decor:cab_counter"]);
  const floorCab = (sku) => decorOf(sku)?.group === "kitchen" && !decorOf(sku).hang && !CAB_LOOSE.has(sku);
  const snappable = (sku) => (isDecor(sku)
    ? (decorOf(sku)?.group === "storage" && sku !== "decor:island" && !HOOD_SKUS.has(sku)) || SNAP_MORE.has(sku) || floorCab(sku)
    : !!prodOf(sku) && !tabletop(sku) && !isPurifier(sku) && !hangs(sku));
  // 빌트인 가전처럼 벽에 붙여 짜는 것은 더 멀리서도 벽으로 끌려간다
  const snapReach = (sku) => (mountOf(sku) || floorCab(sku) ? MOUNT_REACH_M : null);
  // 벽에 붙일 때 띄울 여유: LG 값이 없으면 서버가 빌린 값·세탁류 최소 50 mm (place_clearance_mm). 판정 표시는 clearance_mm 그대로
  const placeClear = (sku) => { const p = prodOf(sku); return p?.place_clearance_mm ? { ...p.clearance_mm, ...p.place_clearance_mm } : p?.clearance_mm; };
  const sideNeed = (sku) => (isDecor(sku) ? 0 : lateralPadding(placeClear(sku)));
  // 빌트인을 하부장·키큰장 줄 가까이 가져가면 줄에 끼운 자리 (js/slot.js, 서버와 같은 계산). 장은 놓을 때 서버가 칸을 내준다
  const slotAt = (sku, size, xz, skipId = null) => {
    if (!size || !project || !slotOf(sku)) return null;
    const c = prodOf(sku)?.clearance_mm || {};
    const cabs = project.scene_state.placements.filter((q) => q.sku in DOOR_BACK_M && q.size_m && q.placement_id !== skipId)
      .map((q) => ({ id: q.placement_id, sku: q.sku, xz: q.center_xz, yaw: q.yaw_rad, w: q.size_m[0], h: q.size_m[1], d: q.size_m[2], hex: q.hex, topHex: q.top_hex, keep: isLocked(q.placement_id) || !!q.host_of }));
    // 스캔한 낮은 수납장도 하부장처럼 칸을 내준다 (앞뒤는 서버가 정해 준다)
    const gone = project.scene_state.hidden_objects || [];
    for (const h of project.scene_state.scan_hosts || []) {
      if (!gone.includes(h.placement_id)) cabs.push({ id: h.placement_id, sku: "decor:basecab", xz: h.center_xz, yaw: h.yaw_rad, w: h.size_m[0], h: h.size_m[1], d: h.size_m[2], door: 0, scanned: true });
    }
    const side = (c.side || 0) / 1000;
    const sl = slotPose({ w: size[0], h: size[1], d: size[2], side, back: (c.back || 0) / 1000 }, xz, cabs);
    if (!sl) return null;
    // 끄는 동안 3D에 보여 줄 모습: 칸을 내준 장 조각과 위를 덮는 상판
    const by = Object.fromEntries(cabs.map((q) => [q.id, q]));
    const ids = [...new Set(sl.edits.map((e) => e.id || e.like))];
    sl.carve = {
      hide: ids.filter((id) => !by[id].scanned), hideObjects: ids.filter((id) => by[id].scanned),
      pieces: sl.edits.filter((e) => e.xz).map((e, i) => { const q = by[e.id || e.like];
        return { placement_id: `carve-${i}`, sku: q.sku, center_xz: e.xz, yaw_rad: q.yaw, size_m: [e.w, q.h, q.d], hex: q.hex, top_hex: q.topHex, verdict: "fit" }; }),
      lid: sl.cover && { xz: sl.xz, yaw: sl.yaw, size_m: [...size],
        slot: { top_m: sl.cover.top, depth_m: sl.cover.depth, off_m: sl.cover.off, look: sl.cover.look, hex: sl.cover.hex, top_hex: sl.cover.topHex, left_m: side, right_m: side, back_m: sl.cover.seat } },
    };
    return sl;
  };
  // 저장·판정에 같이 보낸다: 화면에서 장 줄에 끼워 둔 자리일 때만 서버가 장을 자른다 (Alt로 그냥 둔 자리는 그대로)
  const slotArg = (sku, size, xz, yaw, skipId = null) => {
    const sl = slotAt(sku, size, xz, skipId);
    return { slot: !!sl && Math.hypot(sl.xz[0] - xz[0], sl.xz[1] - xz[1]) < 2e-3 && Math.abs(Math.atan2(Math.sin(sl.yaw - yaw), Math.cos(sl.yaw - yaw))) < 1e-3 };
  };
  // 벽에 붙으면 어떻게 돌려 두었든 등이 벽에 닿는다 (12-15 지예). 다른 방향은 붙인 뒤 회전으로
  // 바닥에서 높이 h까지 서는 것이 피할 집 가구 (그 위에 달린 스캔 상부장은 빼고)
  const snapSolids = (h) => bodiesFrom([], [], room.objects, [], { hidden: project.scene_state.hidden_objects || [] }).filter((b) => b.y0 < h - 1e-6);
  const snapWalls = () => wallPieces(standingWalls(), room.closet_fronts);
  // 붙는 자리를 벽의 어느 쪽에서 볼지: 지금 서 있는 자리(at) 쪽. 새로 놓는 것은 가리킨 자리가 집 안이면 그쪽, 아니면 집 가운데 쪽
  const snapSide = (xz, at, walls) => at || (fitsFloor([{ xz, yaw: 0, w: 0.01, d: 0.01 }], [0, 0], floorsFrom(room)) ? xz
    : walls.reduce((a, w) => [a[0] + (w.start[0] + w.end[0]) / 2 / walls.length, a[1] + (w.start[1] + w.end[1]) / 2 / walls.length], [0, 0]));
  // 같이 옮겨 가는 것(장 안 제품·위에 올린 것)은 아직 예전 자리에 있으니 뺀다
  const snapMates = (skip) => project.scene_state.placements
    .filter((q) => !skip.includes(q.placement_id) && ![q.on, q.in_cab, q.host_of].some((id) => id && skip.includes(id)) && q.size_m && !(q.base_m > 0) && !flatSkus().includes(q.sku) && !isPurifier(q.sku))
    .map((q) => ({ xz: q.center_xz, yaw: q.yaw_rad, w: q.size_m[0], d: q.size_m[2], side: sideNeed(q.sku) }));
  const snapAt = (sku, size, xz, yaw, skipId = null, at = null) => {
    if (!size || !room || !project || !snappable(sku)) return null;
    const sl = slotAt(sku, size, xz, skipId);
    if (sl) return { xz: sl.xz, yaw: sl.yaw, wall: true, slot: true, carve: sl.carve };
    const walls = snapWalls();
    const back = isDecor(sku) ? 0 : (placeClear(sku)?.back || 0) / 1000 + SNAP_MARGIN_M;
    const r = snapPose({ xz, yaw, w: size[0], d: size[2], side: sideNeed(sku), backOff: back, solids: snapSolids(size[1]), ...(snapReach(sku) ? { reach: snapReach(sku) } : {}) }, walls, snapMates([skipId]), snapSide(xz, at, walls));
    const sl2 = r.wall ? slotAt(sku, size, r.xz, skipId) : null; // 벽에 붙고 보니 장 줄 안이면 줄에 맞춘다
    if (sl2) return { xz: sl2.xz, yaw: sl2.yaw, wall: true, slot: true, carve: sl2.carve };
    return r.wall || r.side || r.yaw !== yaw ? r : null;
  };
  // 붙여 둔 맞춤장 세트(그룹)도 한 덩어리로 벽·빈자리에 붙는다. 모두 바닥에서 같은 쪽을 볼 때만, 간격·방향은 그대로
  const snapSet = (h, xz) => {
    const g = h.group && groupOf(h.id), x = g && !selTemp() && plOf(h.id), all = x ? g.ids.map(plOf).filter((q) => q?.size_m) : [];
    if (!room || !x?.size_m || (x.base_m > 0)) return null;
    const floor = all.filter((q) => !(q.base_m > 0) && !q.in_cab);
    if (!floor.every((q) => snappable(q.sku) && Math.abs(Math.atan2(Math.sin(q.yaw_rad - x.yaw_rad), Math.cos(q.yaw_rad - x.yaw_rad))) < 1e-3)) return null;
    const u = [Math.sin(x.yaw_rad), -Math.cos(x.yaw_rad)], v = [Math.cos(x.yaw_rad), Math.sin(x.yaw_rad)];
    const along = (q, ax) => (q.center_xz[0] - x.center_xz[0]) * ax[0] + (q.center_xz[1] - x.center_xz[1]) * ax[1];
    const ends = (ax, i) => [Math.min(...floor.map((q) => along(q, ax) - q.size_m[i] / 2)), Math.max(...floor.map((q) => along(q, ax) + q.size_m[i] / 2))];
    const [u0, u1] = ends(u, 0), [v0, v1] = ends(v, 2), cu = (u0 + u1) / 2, cv = (v0 + v1) / 2;
    const off = [u[0] * cu + v[0] * cv, u[1] * cu + v[1] * cv], walls = snapWalls(); // 끄는 장에서 덩어리 가운데까지
    // 구성원이 요구하는 뒤·옆 여유. 이미 덩어리 뒤끝보다 앞에 선 만큼은 뺀다
    const backOff = Math.max(0, ...floor.filter((q) => !isDecor(q.sku)).map((q) => (placeClear(q.sku)?.back || 0) / 1000 + SNAP_MARGIN_M - (along(q, v) - q.size_m[2] / 2 - v0)));
    const r = snapPose({ xz: [xz[0] + off[0], xz[1] + off[1]], yaw: x.yaw_rad, w: u1 - u0, d: v1 - v0, backOff, side: Math.max(0, ...floor.map((q) => sideNeed(q.sku))), solids: snapSolids(Math.max(...floor.map((q) => q.size_m[1]))) },
      walls, snapMates(g.ids), h.valid);
    if (!(r.wall || r.side) || Math.abs(Math.atan2(Math.sin(r.yaw - x.yaw_rad), Math.cos(r.yaw - x.yaw_rad))) > 1e-3) return null;
    return { xz: [r.xz[0] - off[0], r.xz[1] - off[1]], yaw: x.yaw_rad };
  };
  // 벽걸이 제품을 걸 수 있는 벽: 서 있는 스캔 벽(방 안쪽 면)과 놓은 가벽(양쪽 면)
  const hangWalls = () => {
    const gone = new Set(project.scene_state.hidden_walls || []);
    const out = room.walls.filter((w) => !gone.has(w.wall_id)).map((w) => ({ id: w.wall_id, start: w.start, end: w.end, t: w.thickness_m || 0.1, h: w.measured?.height_m || w.scanned.height_m }));
    for (const q of project.scene_state.placements) {
      if (q.sku !== "decor:wall" || !q.size_m) continue;
      const u = q.yaw_rad - Math.PI / 2, hx = (Math.cos(u) * q.size_m[0]) / 2, hz = (Math.sin(u) * q.size_m[0]) / 2;
      out.push({ id: q.placement_id, start: [q.center_xz[0] - hx, q.center_xz[1] - hz], end: [q.center_xz[0] + hx, q.center_xz[1] + hz], t: q.size_m[2], h: q.size_m[1], both: true });
    }
    return out;
  };
  // 가리키는 벽 자리. 벽을 안 가리키면(바닥·평면도) 가장 가까운 벽에, 높이는 지금 높이(없으면 기본 높이) 그대로
  // 거는 맞춤장은 같은 벽 장들의 높이 줄·옆 끝에 붙는다 (지예 12-19, wallmount.js hangRow). follow: 새 장은 깊이도 옆 상부장·아래 하부장에
  const hangPose = (sku, size, o, d, floorP, base, { own = null, grab = null, free = false, follow = false, skip = [] } = {}) => {
    if (!size || !room || !project) return null;
    const walls = hangWalls(), item = { w: size[0], h: size[1], d: size[2] };
    const mid = walls.reduce((a, w) => [a[0] + (w.start[0] + w.end[0]) / 2 / walls.length, a[1] + (w.start[1] + w.end[1]) / 2 / walls.length], [0, 0]);
    const kind = cabKindOf(sku) && cabKind(cabKindOf(sku));
    const lined = (r, own) => hangRow(r, item, project.scene_state.placements.filter((q) => q.cab && q.size_m && !skip.includes(q.placement_id)).map((q) => {
      const k = cabKind(q.cab.kind);
      return { id: q.placement_id, xz: q.center_xz, yaw: q.yaw_rad, w: q.size_m[0], h: q.size_m[1], d: q.size_m[2], y0: q.base_m || 0, hang: k?.hang_mm, band: k?.band };
    }), walls, { hang: kind.hang_mm / 1000, band: kind.band, own, follow, free });
    const hit = o && hangAtRay(o, d, walls, item, mid, grab);
    if (hit) return kind?.hang_mm ? lined(hit, own) : hit;
    const near = floorP && hangNear(floorP, walls, item, mid);
    if (near && kind?.hang_mm) return lined({ ...near, base: base != null ? clampBase(base, item.h, near.h) : null }, base);
    return near ? { ...near, base: base != null ? clampBase(base, item.h, near.h) : defaultBase(HOOD_SKUS.has(sku) ? "hood" : prodOf(sku)?.category, item.h, near.h) } : null;
  };
  const sizeArgs = (x) => (isDecor(x?.sku) && x.size_m ? { size_m: [...x.size_m] } : {});
  const mineArg = (x) => (x?.mine_id ? { mine: { id: x.mine_id, label: x.label || "내 짐" } } : {}); // 되돌려 다시 놓아도 같은 짐
  const lgOnly = (pls) => pls.filter((x) => !isDecor(x.sku));
  const HINT = {
    move: "제품이나 가구를 누르면 고를 수 있어요. Shift를 누른 채(휴대폰은 빈 곳을 길게 누른 뒤) 끌면 여러 개를 한 번에 골라요",
    rect: "평면도에서 드래그해 영역을 그리세요 (5cm 단위).",
    poly: "꼭짓점을 차례로 누르고, 첫 점을 다시 누르거나 더블클릭하면 완성됩니다.",
  };
  let renderAct = () => {}; // 3D 아래 조작 버튼 (아래에서 채운다)
  // 고정: 다 꾸민 물건은 고정해 두면 끌어도, 키보드로도 안 움직인다 (scene_state.locked)
  const isLocked = (id) => !!id && (project?.scene_state.locked || []).includes(id);
  // ---- 여러 개 고르기·그룹 (docs/specs/collide.md) ----
  // Ctrl(⌘)+클릭으로 고르기에 더하거나 빼고, Ctrl+G로 묶는다. 그룹은 가구 id만 묶는다 (형상·색은 각자 그대로)
  let multi = new Set();
  const groupOf = (id) => (id && (project?.scene_state.groups || []).find((g) => g.ids.includes(id))) || null;
  // 빌트인 정수기와 같이 놓인 하부장은 늘 한 묶음 (들면 같이 들리고, 서버도 한쪽을 옮기면 다른 쪽을 같이 옮긴다)
  const pairOf = (id) => {
    const pls = project?.scene_state.placements || [];
    const x = id && pls.find((q) => q.placement_id === id);
    if (!x) return null;
    const y = x.host_of ? pls.find((q) => q.placement_id === x.host_of) : pls.find((q) => q.host_of === id);
    const wp = x.host_of ? y : x;
    return y && prodOf(wp?.sku)?.category === "water_purifier" ? y.placement_id : null;
  };
  // 같이 움직일 묶음: Ctrl·Shift로 여러 개 골랐으면 고른 것 전부(묶지 않아도), 아니면 그 가구의 그룹
  // 고른 것 중 그룹에 든 가구가 있으면 그 그룹 구성원도 같이 (그룹은 늘 함께 움직인다)
  const moveSet = (id) => {
    if (!id) return null;
    if (multi.size >= 2 && multi.has(id)) {
      const ids = new Set([id, ...multi]);
      [...ids].forEach((i) => groupOf(i)?.ids.forEach((j) => ids.add(j)));
      const g = groupOf(id);
      if (g && ids.size === g.ids.length) return g;
      return { group_id: null, ids: [...ids].filter((i) => plOf(i)), objs: [...ids].filter((i) => !plOf(i) && room?.objects.some((o) => o.object_id === i)) };
    }
    return groupOf(id);
  };
  const plOf = (id) => project?.scene_state.placements.find((q) => q.placement_id === id);
  // ---- Shift+끌기: 빈 곳부터 끌어 사각형으로 고르기 (docs/specs/collide.md '선택 묶음 편집') ----
  // 따로 고르기 상태를 두지 않는다: 사각형으로 고른 것도 Ctrl+클릭과 같은 multi에 들어간다 (스캔 가구 object_id도 같이).
  // 고른 것(임시 묶음)은 같이 옮기고 돌리고 지우며, 하나라도 막히면 아무것도 바꾸지 않는다 (서버 /selection이 다시 본다).
  let boxRun = null;   // 끄는 중: {from: [clientX, clientY], items: 화면 외곽, add: Shift·Ctrl로 더하기, cand: 지금 후보 id}
  let selSkip = [];    // 마지막 사각형에서 못 고른 것과 이유 [{id, label, reason}]
  let selOpen = false; // 좁은 화면에서 목록을 편 상태
  let dropNudge = () => {}; // 방향키로 모아 둔 이동 버리기 (아래 nudgeSel에서 채운다)
  let selBad = null;   // 옮기기·돌리기 미리 보기에서 막힌 것 {blocked: [{id, label, reason}], warnings, shift: [dx, dz] | null, turn: {pivot, ang} | null}
  const selObjOf = (id) => room?.objects.find((o) => o.object_id === id);
  const objHidden = (id) => (project?.scene_state.hidden_objects || []).includes(id);
  const baseLabel = (id) => { const x = plOf(id); if (x) return x.label || decorOf(x.sku)?.name || prodOf(x.sku)?.name || "가구"; const o = selObjOf(id); return (o && objName(o)) || "기존 가구"; };
  // 같은 이름이 여럿이면 번호를 붙인다 (의자 1·의자 2…). 목록·막힌 이유·지우기 확인에서 같은 번호
  const selLabel = (id) => {
    const name = baseLabel(id);
    if (!project || !room) return name;
    const same = [...project.scene_state.placements.map((q) => q.placement_id), ...room.objects.filter((o) => !objHidden(o.object_id)).map((o) => o.object_id)].filter((i) => baseLabel(i) === name);
    return same.length > 1 && same.includes(id) ? `${name} ${same.indexOf(id) + 1}` : name;
  };
  const known = (id) => !!id && !!(plOf(id) || selObjOf(id));
  const selOpts = () => ({ locked: new Set(project?.scene_state.locked || []), laundryLinked: (id) => (project?.scene_state.placements || []).some((q) => q.stack_on === id) });
  // 임시 묶음 (저장형 그룹과 같은 구성이면 그룹으로 본다: 그룹은 원래 규칙대로 닿은 자리에서 멈춘다)
  const selTemp = () => {
    if (multi.size < 2) return null;
    const g = groupOf([...multi].find(plOf));
    if (g && g.ids.length === multi.size && g.ids.every((i) => multi.has(i))) return null;
    return { ids: [...multi].filter(plOf), objects: [...multi].filter((i) => !plOf(i) && selObjOf(i)) };
  };
  // 같이 골라야 하는 묶음: 장 속 가전은 그 장, 정수기와 하부장은 둘 다, 저장한 그룹은 그룹 전체 (그룹은 늘 함께 움직인다)
  const unitOf = (id) => {
    const ids = plOf(id) ? unitIds(id, project.scene_state.placements) : [id];
    for (const i of [...ids]) groupOf(i)?.ids.forEach((j) => { if (!ids.includes(j)) ids.push(j); });
    return ids;
  };
  const boxReady = () => mode === "move" && !catalogDraft?.state() && !curtainArm && !lightRealState && !laundryRealState && !wallMatPick && !(paintRoom && roomPicking()) && !armed && !armedRouter && !armedStart && !wallDraw && !wallPicking && !wallMove && !measuring && !furnPick && !runEd && !kitReal && !lightArm && !viewer.held();
  // 누른·사각형에 든 것 → 같이 골라야 하는 묶음, 또는 못 고르는 이유 (벽·문 같은 집 구조는 말없이 뺀다)
  const pickUnit = (kind, id, chosen = multi) => {
    if (kind === "object") {
      const o = selObjOf(id);
      if (!o || objHidden(id)) return null;
      return isLocked(id) ? { reason: "고정한 가구예요. 고정을 풀면 고를 수 있어요" } : { ids: [id] };
    }
    const ids = unitOf(id);
    if (!plOf(ids[0])) return null;
    if (["decor:wall", "decor:partition"].includes(plOf(ids[0]).sku) || WALL_SKUS.has(plOf(ids[0]).sku)) return null;
    const all = new Set([...chosen, ...ids]);
    for (const i of ids) { const why = refuseReason(plOf(i), all, selOpts()); if (why) return { reason: why }; }
    return { ids };
  };
  const selMembers = (ids) => { // 같이 따라가는 것까지 (위에 올린 것·장 속 가전·같이 놓은 하부장)
    const out = [...ids];
    for (let n = 0; n < out.length; n++) for (const q of project.scene_state.placements) if (!out.includes(q.placement_id) && [q.on, q.in_cab, q.host_of].includes(out[n])) out.push(q.placement_id);
    return out;
  };
  const selBodies = (t = selTemp()) => t ? [...selMembers(t.ids).map(plOf).filter((q) => q?.size_m).map((x) => ({ ...bodyOf({ kind: "placement", x }), kind: "placement" })),
    ...t.objects.map((id) => ({ ...bodyOf({ kind: "object", o: selObjOf(id) }), kind: "object" }))] : [];
  const selPivot = (t = selTemp()) => (t ? pivotOf(selBodies(t).map(cornersOf)) : null);
  // 함께 옮길 때 막히는 것 (화면 미리 보기. 서버와 같은 계산: 구성원끼리는 안 막고, 스캔 식탁·의자는 서로 지나간다)
  const selMoveCheck = (d, from = [0, 0]) => {
    const t = selTemp();
    if (!t || !room) return [];
    const ss = project.scene_state, movers = selBodies(t).map(m => ({ ...m, xz: [m.xz[0] + from[0], m.xz[1] + from[1]] })), moving = selMembers(t.ids);
    const obs = bodiesFrom(ss.placements, room.walls, room.objects, moving, { flat: decorList.filter((q) => q.flat).map((q) => q.sku),
      hidden: [...(ss.hidden_objects || []), ...(ss.hidden_walls || []), ...t.objects], scan_hosts: (ss.scan_hosts || []).map((c) => c.placement_id),
      openings: passOpenings() });
    const cat = new Map(room.objects.map((o) => [o.object_id, o.category]));
    return moveBlocked(movers, [d[0] - from[0], d[1] - from[1]], (m) => obs.filter((o) => !(cat.get(m.id) && tucks(cat.get(m.id), cat.get(o.id)))), floorsFrom(room))
      .map((b) => ({ id: b.id, label: selLabel(b.id), reason: b.hit === "__floor__" ? "도면 바깥으로 나가요" : plOf(b.hit) || selObjOf(b.hit) ? `${selLabel(b.hit)}에 걸려요` : "벽에 걸려요" }));
  };
  // 고른 것 윤곽: 3D는 상자 선, 2D는 바닥 윤곽. 후보(파랑)·막힘(빨강)·기준점
  const selMarks = () => {
    const t = selTemp(), bad = new Set((selBad?.blocked || []).map((b) => b.id)), out = [];
    const shift = selBad?.shift, turn = selBad?.turn;
    for (const b0 of selBodies(t)) {
      let b = b0;
      if (shift) b = { ...b, xz: [b.xz[0] + shift[0], b.xz[1] + shift[1]] };
      if (turn) b = { ...b, xz: turnFootprint([b.xz], turn.pivot, turn.ang)[0], yaw: b.yaw + turn.ang };
      out.push({ id: b.id, pts: cornersOf(b), tone: bad.has(b.id) ? "bad" : "sel", body: b });
    }
    for (const id of boxRun?.cand || []) {
      const it = plOf(id) ? { kind: "placement", x: plOf(id) } : selObjOf(id) ? { kind: "object", o: selObjOf(id) } : null;
      if (it && !multi.has(id) && (plOf(id) ? plOf(id).size_m : true)) out.push({ id, pts: footprint(it), tone: "cand", body: bodyOf(it) });
    }
    return out;
  };
  const drawSelMarks = () => {
    const g = pv?.layer?.querySelector?.("#selMarks");
    if (!g) return;
    const marks = selMarks(), piv = selPivot(), sw = pv.sw;
    g.innerHTML = marks.map((m) => `<polygon class="sel-mark ${m.tone}" points="${m.pts.map((p) => p.join(",")).join(" ")}" style="stroke-width:${sw(m.tone === "cand" ? 1.5 : 2)}px"/>`).join("")
      + (piv && !boxRun ? `<g class="sel-pivot"><circle cx="${piv[0]}" cy="${piv[1]}" r="${sw(6)}" style="stroke-width:${sw(2)}px"/><path d="M ${piv[0] - sw(10)} ${piv[1]} H ${piv[0] + sw(10)} M ${piv[0]} ${piv[1] - sw(10)} V ${piv[1] + sw(10)}" style="stroke-width:${sw(1.5)}px"/></g>` : "");
  };
  // 고른 것 목록 카드: 항목마다 빼기, 못 고른 것·막힌 것의 이유
  const selList = document.createElement("section");
  selList.className = "sel-list"; selList.id = "selList"; selList.hidden = true;
  selList.setAttribute("aria-label", "고른 물건");
  document.getElementById("actBar")?.after(selList);
  const renderSelList = () => {
    const t = selTemp(), n = multi.size;
    selList.hidden = !t;
    if (selList.hidden) { selList.innerHTML = ""; return; }
    const rows = [...multi].map((id) => `<li><span>${esc(selLabel(id))}${plOf(id) ? "" : ' <small class="muted">스캔</small>'}</span><button type="button" class="ghost small" data-unsel="${esc(id)}" aria-label="${esc(selLabel(id))} 선택에서 빼기">빼기</button></li>`).join("");
    const skip = selSkip.length ? `<p class="sel-sub">빠진 것 ${selSkip.length}개</p><ul class="sel-why">${selSkip.map((s) => `<li><b>${esc(s.label)}</b> ${esc(s.reason)}</li>`).join("")}</ul>` : "";
    const bad = selBad?.blocked?.length ? `<p class="sel-sub bad">옮기지 않았어요: 막힌 것 ${selBad.blocked.length}개</p><ul class="sel-why bad">${selBad.blocked.map((b) => `<li><b>${esc(b.label)}</b> ${esc(b.reason)}</li>`).join("")}</ul>` : "";
    const warn = selBad?.warnings?.length ? `<ul class="sel-why warn">${selBad.warnings.map((w) => `<li><b>${esc(w.label)}</b> ${esc(w.reason)} <small>(옮기기는 돼요)</small></li>`).join("")}</ul>` : "";
    // 좁은 화면에서는 머리줄만 보이고 눌러서 편다 (3D를 가리지 않게). 막힌 것이 생기면 저절로 편다
    if (bad) selOpen = true;
    selList.classList.toggle("open", selOpen);
    selList.innerHTML = `<div class="sel-head"><button type="button" class="sel-fold" data-selfold aria-expanded="${selOpen}"><b>선택 ${n}개</b><span class="sel-caret" aria-hidden="true">▾</span></button><button type="button" class="ghost small" data-selclear>선택 해제</button></div>
      <div class="sel-body">${n >= 2 && t.ids.length === n && t.ids.every((i) => plOf(i)?.cab) ? `<div class="sel-even"><button type="button" class="small" data-even="w" title="양옆 장 사이를 같은 너비로 채워요">너비 맞추기</button><button type="button" class="small ghost" data-even="h" title="상부장은 위 끝을 가장 높은 장에, 붙어 있는 낮은 장(하부장·싱크·식기세척기)은 가장 높은 장 높이로. 키큰장·냉장고장은 빠져요">높이 맞추기</button><button type="button" class="small ghost" data-even="d" title="상부장과 하부장을 가장 깊은 장 깊이로 맞춰 앞면을 한 줄로. 뒷면은 벽 쪽에 맞아요">깊이 맞추기</button></div>` : ""}${n ? `<ul class="sel-items">${rows}</ul>` : `<p class="hint-sm">Shift를 누른 채(휴대폰은 빈 곳을 길게 누른 뒤) 끌면 사각형 안에 다 들어온 가구·가전을 골라요.</p>`}${skip}${bad}${warn}</div>`;
    selList.querySelector("[data-selfold]").onclick = () => { selOpen = !selOpen; renderSelList(); };
    selList.querySelectorAll("[data-unsel]").forEach((b) => { b.onclick = () => selToggle(plOf(b.dataset.unsel) ? "placement" : "object", b.dataset.unsel); });
    selList.querySelector("[data-selclear]").onclick = () => selClear();
    selList.querySelectorAll("[data-even]").forEach((b) => { b.onclick = () => evenCabs(b.dataset.even); });
  };
  // 고른 맞춤장 맞추기: 너비는 양옆 장 사이를 같은 폭으로, 높이는 상부장 위 끝끼리·붙은 낮은 장끼리 가장 높은 장에, 깊이는 가장 깊은 장에 (서버가 계산)
  const partsSnap = (cab) => ({ inner: {}, ...cab.parts }); // 되돌리기에 쓸 부재. 안쪽 칸을 나누기 전이었으면 나눈 칸도 지우게
  const cabSnap = (ids) => ({ kind: "multi", steps: ids.map(plOf).filter((q) => q?.cab).map((q) => ({ kind: "cabPatch", id: q.placement_id, body: { outer_mm: { ...q.cab.outer_mm }, parts: partsSnap(q.cab), center_xz: [...q.center_xz], ...(q.hung ? { base_mm: Math.round((q.base_m || 0) * 1000) } : {}) } })) });
  const setMates = (ids) => [...new Set(ids.flatMap((i) => [i, ...(groupOf(i)?.ids || [])]))];
  const evenCabs = (what) => cabCall(async () => {
    const ids = [...multi].filter((i) => plOf(i)?.cab), snap = cabSnap(setMates(ids));
    const r = await post(`/api/projects/${pid}/cabinets/even`, { ids, what });
    remember(snap); // 되돌리면 크기와 자리를 그때대로 (세트 옆 장까지)
    const kept = (r.kept || []).length;
    const done = { w: "고른 장을 같은 너비로 맞췄어요", h: "고른 장 높이를 가장 높은 장에 맞췄어요", d: "고른 장 깊이를 가장 깊은 장에 맞췄어요" }[what];
    toast(!kept ? done : what === "w" ? `제품이 든 장 ${kept}개는 설치 규격 폭을 지키고, 나머지를 같은 너비로 맞췄어요` : `${done}. ${kept}개는 설치 규격에 안 맞거나 다른 물건과 겹쳐서 그대로 뒀어요`);
  });
  // 고른 것이 바뀌면: 하나만 남으면 그것을 하나 고른 상태로, 둘 이상이면 임시 묶음으로
  const selChanged = () => {
    selBad = null; dropNudge();
    const ids = [...multi];
    if (ids.length === 1) { const only = ids[0]; multi = new Set(); if (plOf(only)) { selPl = only; selObj = null; } else { selObj = only; selPl = null; } }
    else if (ids.length >= 2) { const lead = ids.find(plOf); selPl = lead || null; selObj = lead ? null : ids[0]; setTab("sel"); }
    else { selPl = null; selObj = null; }
    draw(); renderInspector(); renderPlacements(); renderAct(); renderSelList();
  };
  const selClear = () => { dropNudge(); multi = new Set(); selSkip = []; selBad = null; selPl = null; selObj = null; draw(); renderInspector(); renderAct(); renderSelList(); };
  // 하나 넣기·빼기 (Ctrl·Shift+누르기, 목록의 빼기)
  // 세트 안 맞춤장은 Ctrl+클릭하면 그 장 하나만 (지예 12-17: 키큰장 사이 상부장 셋만 골라 너비 맞추기). 그냥 누르면 세트 전체
  const cabOne = (id) => { const ids = unitIds(id, project.scene_state.placements); return plOf(ids[0])?.cab && groupOf(ids[0]) ? ids : null; };
  const selToggle = (kind, id) => {
    const one = kind === "placement" && cabOne(id);
    if (one) {
      const g = groupOf(one[0]), whole = g && g.ids.length === multi.size && g.ids.every((i) => multi.has(i));
      if (whole || !multi.size) multi = new Set(selPl && selPl !== one[0] ? cabOne(selPl) || unitOf(selPl) : []); // 세트로 고른 데서는 누른 장 하나부터
      multi = one.some((i) => multi.has(i)) ? new Set([...multi].filter((i) => !one.includes(i))) : new Set([...multi, ...one]);
      selChanged();
      return;
    }
    if (!multi.size && (selPl || selObj)) { const u = pickUnit(selPl ? "placement" : "object", selPl || selObj); u?.ids?.forEach((i) => multi.add(i)); } // 하나 고른 데서 시작하면 그것도 넣는다
    const unit = unitOf(id);
    if (unit.some((i) => multi.has(i))) multi = new Set([...multi].filter((i) => !unit.includes(i))); // 고른 것을 다시 누르면 그 묶음만 뺀다
    else {
      const u = pickUnit(kind, id);
      if (!u) return;
      if (u.reason) { toast(`${selLabel(id)}: ${u.reason}`, true); return; }
      multi = toggle(multi, [...new Set(u.ids)]);
    }
    selChanged();
  };

  // 끄는 사각형 (화면 좌표로 그린다: 3D·도면 둘 다)
  const boxRect = document.createElement("div");
  boxRect.className = "box-rect"; boxRect.hidden = true;
  document.body.appendChild(boxRect);
  cleanup.push(() => boxRect.remove());
  const boxStart = (e, items, where) => {
    boxRun = { from: [e.clientX, e.clientY], items, add: e.shiftKey || e.ctrlKey || e.metaKey, cand: [], where };
    boxRect.classList.toggle("press", !!e.longPress); // 길게 눌러 시작하면 누른 자리에 고리를 띄운다 (손가락에 가려도 시작한 걸 알게)
    boxMove(e);
  };
  const boxCands = (rect) => {
    const out = [], chosen = new Set(boxRun.add ? multi : []);
    for (const { kind, id } of boxPick(boxRun.items, rect)) {
      const u = pickUnit(kind, id, chosen);
      if (u?.ids) u.ids.forEach((i) => { chosen.add(i); out.push(i); });
    }
    return out;
  };
  const boxMove = (e) => {
    if (!boxRun) return;
    const r = normRect(boxRun.from, [e.clientX, e.clientY]);
    Object.assign(boxRect.style, { left: `${r.x0}px`, top: `${r.y0}px`, width: `${r.x1 - r.x0}px`, height: `${r.y1 - r.y0}px` });
    const small = r.x1 - r.x0 < 4 && r.y1 - r.y0 < 4;
    if (!small) boxRect.classList.remove("press");
    boxRect.hidden = small && !boxRect.classList.contains("press");
    boxRun.cand = boxCands(r);
    syncOutlines(); drawSelMarks();
  };
  const boxEnd = (e) => {
    if (!boxRun) return;
    const run = boxRun, r = normRect(run.from, [e.clientX, e.clientY]);
    boxRun = null; boxRect.hidden = true; boxRect.classList.remove("press");
    if (r.x1 - r.x0 < 6 && r.y1 - r.y0 < 6) { if (!run.add) selClear(); return; } // 빈 곳을 누르기만: 고르기 풀기
    const next = new Set(!run.add ? [] : multi.size ? multi : pickUnit(selPl ? "placement" : "object", selPl || selObj)?.ids || []);
    selSkip = [];
    for (const { kind, id } of boxPick(run.items, r)) {
      const u = pickUnit(kind, id, next);
      if (!u) continue;
      if (u.reason) { if (!selSkip.some((s) => s.id === id)) selSkip.push({ id, label: selLabel(id), reason: u.reason }); continue; }
      u.ids.forEach((i) => next.add(i));
    }
    multi = next;
    selChanged();
    toast(multi.size || selPl || selObj ? `${(multi.size || 1)}개를 골랐어요${selSkip.length ? ` · ${selSkip.length}개는 빠졌어요 (목록에 이유)` : ""}` : selSkip.length ? `고를 수 있는 것이 없어요 · ${selSkip[0].label}: ${selSkip[0].reason}` : "사각형 안에 다 들어온 가구·가전이 없어요");
  };
  const boxCancel = () => { boxRun = null; boxRect.hidden = true; boxRect.classList.remove("press"); syncOutlines(); drawSelMarks(); };
  // 2D 평면도의 바닥 윤곽 → 화면 좌표 (보이는 것만: 치운 스캔 가구는 안 그린다)
  const planItems = () => {
    if (!pv?.toScreen) return [];
    const ss = project.scene_state, out = [];
    for (const x of ss.placements) if (x.size_m) out.push({ kind: "placement", id: x.placement_id, pts: footprint({ kind: "placement", x }).map(pv.toScreen) });
    for (const o of room.objects) if (!objHidden(o.object_id)) out.push({ kind: "object", id: o.object_id, pts: footprint({ kind: "object", o }).map(pv.toScreen) });
    return out;
  };
  // ---- 고른 것 한꺼번에: 옮기기·돌리기·지우기 (되돌리기 한 번에 전부) ----
  const selPost = (body) => post(`/api/projects/${pid}/selection`, body);
  const selRefused = (r, preview) => {
    const relabel = (b) => ({ ...b, label: known(b.id) ? selLabel(b.id) : b.label, reason: known(b.hit?.id) && /에 걸려요$/.test(b.reason || "") ? `${selLabel(b.hit.id)}에 걸려요` : b.reason });
    selBad = { blocked: (r.blocked || []).map(relabel), warnings: (r.warnings || []).map(relabel), ...preview };
    const b = selBad.blocked[0];
    toast(b ? `옮기지 않았어요 · ${b.label}: ${b.reason}${selBad.blocked.length > 1 ? ` 외 ${selBad.blocked.length - 1}개` : ""}` : "옮기지 않았어요", true);
    renderSelList(); syncOutlines(); drawSelMarks();
    clearTimeout(selBadTimer);
    selBadTimer = setTimeout(() => { if (selBad?.shift || selBad?.turn) { selBad = { ...selBad, shift: null, turn: null }; syncOutlines(); drawSelMarks(); } }, 2500); // 막힌 자리 미리 보기는 잠깐만, 이유는 목록에 남긴다
  };
  let selBadTimer = 0;
  const saveSelMove = guard(async (d, { reload = false } = {}) => {
    const t = selTemp();
    if (!t || Math.hypot(d[0], d[1]) < 1e-5) { await refresh(true); return; }
    const local = selMoveCheck(d);
    if (local.length) { selRefused({ blocked: local }, { shift: d }); if (reload) lastSceneKey = null; await refresh(true); return; }
    // 저장 응답 전에도 새 자리에 (서버가 막으면 되돌린다)
    const shiftAll = (k) => {
      editSeq++;
      for (const id of selMembers(t.ids)) { const x = plOf(id); if (x) x.center_xz = [x.center_xz[0] + k * d[0], x.center_xz[1] + k * d[1]]; }
      for (const id of t.objects) { const o = selObjOf(id); if (o) o.position = [o.position[0] + k * d[0], o.position[1], o.position[2] + k * d[1]]; }
    };
    shiftAll(1);
    const r = await selPost({ op: "move", ...t, delta_xz: d }).catch((err) => { shiftAll(-1); lastSceneKey = null; refresh(true); throw err; });
    if (!r.applied) { shiftAll(-1); selRefused(r, { shift: d }); lastSceneKey = null; await refresh(true); return; } // 화면에서 옮겨 둔 스캔 가구도 제자리로
    remember({ kind: "selPoses", poses: r.before });
    selBad = r.warnings?.length ? { blocked: [], warnings: r.warnings } : null;
    toast(`${multi.size}개를 같이 옮겼어요${r.warnings?.length ? ` · 현장 확인할 것 ${r.warnings.length}개 (옮기기는 됐어요)` : ""}`);
    await refresh(true); renderSelList();
  });
  { // 휴대폰: 아래 시트(설계 판·대화·서랍·살아 보기)가 3D를 덮는 높이를 알려, 장면 가운데가 시트 위 보이는 칸에 오게
    let raf = 0, shown = 0;
    const put = (px) => { if (px !== shown) { shown = px; viewer.setBottomInset?.(px); } }; // 바뀔 때만: viewer API를 부르면 쉬던 3D가 깨어난다
    const sync = () => {
      raf = 0;
      if (!studio.classList.contains("app")) return put(0);
      const c = document.getElementById("viewer").getBoundingClientRect();
      let cover = 0;
      for (const e of studio.querySelectorAll(".run-ed, .lib, .bot.open, #simctl, .pd-modal")) {
        const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
        if (cs.display === "none" || cs.visibility === "hidden" || e.hidden || r.height < 2 || r.top <= c.top + 40) continue;
        if (r.bottom >= c.bottom - 2 && r.left <= c.left + 8 && r.right >= c.right - 8) cover = Math.max(cover, c.bottom - r.top);
      }
      put(Math.round(cover));
    };
    const kick = () => { if (!raf) raf = covered() ? setTimeout(sync, 500) : requestAnimationFrame(sync); };
    new MutationObserver(kick).observe(studio, { attributes: true, attributeFilter: ["class", "hidden"], subtree: true, childList: true });
    studio.addEventListener("transitionend", kick);
    addEventListener("resize", kick);
    kick();
  }
  const selHung = () => !!selTemp()?.ids.some(hungId); // 벽에 건 장이 섞이면 돌리지 않는다 (벽에서 떨어진다)
  const turnSel = guard(async (deg) => {
    if (selHung()) { toast("벽에 건 장은 같이 돌릴 수 없어요. 벽에 건 장을 빼고 돌려 주세요", true); return; }
    const t = selTemp();
    if (!t) return;
    viewer.cancelHold();
    const ang = (deg * Math.PI) / 180, r = await selPost({ op: "turn", ...t, turn_rad: ang });
    if (!r.applied) { selRefused(r, { turn: { pivot: r.pivot, ang } }); return; }
    remember({ kind: "selPoses", poses: r.before });
    selBad = r.warnings?.length ? { blocked: [], warnings: r.warnings } : null;
    toast(`${multi.size}개를 같이 ${Math.abs(deg)}° 돌렸어요${r.warnings?.length ? ` · 현장 확인할 것 ${r.warnings.length}개 (옮기기는 됐어요)` : ""}`);
    await refresh(true); renderSelList();
  });
  // 지우기: 대상 수와 같이 바뀌는 것을 먼저 보여 주고 확인받는다. 놓은 것은 빼고 스캔 가구는 숨긴다 (스캔 원본은 그대로)
  // 둘 이상 고른 것은 전부 지운다: 저장한 그룹·맞춤장 세트와 똑같이 골라도 (지예 12-17: 세트만 골라 지우면 하나만 지워졌다)
  const delSel = () => { const d = deleteTargets(multi, (i) => !!plOf(i)); return d && { ...d, objects: d.objects.filter(selObjOf) }; };
  // 누르면 바로 지운다 (지예 12-17: 확인을 한 번 더 누르게 하니 '선택한 n개 삭제'가 안 먹는 줄 알았다). 되돌리기 한 번에 다 돌아온다.
  // 서버가 몇 초 걸려도 화면에서는 먼저 뺀다. 실패하면 서버 상태로 다시 그린다. 놓은 것은 빼고 스캔 가구는 숨긴다 (스캔 원본은 그대로)
  const removeSel = guard(async () => {
    const t = delSel();
    if (!t) return;
    viewer.cancelHold();
    const n = t.ids.length + t.objects.length;
    const gone = new Set(t.ids);
    const steps = [];
    captureSteps = steps; // 되돌리기 단계를 쌓지 않고 모은다 (되돌리기 목록이 꽉 차도 한 단계로 남게)
    try {
      t.ids.forEach(rememberRemoval);
      for (const q of project.scene_state.placements) if (!gone.has(q.placement_id) && gone.has(q.host_of) && !q.cab) rememberRemoval(q.placement_id); // 같이 빠지는 하부장·정수기
      t.objects.forEach((id) => remember({ kind: "objShow", id }));
      // 지우면 풀리는 그룹(맞춤장 세트 등)은 되돌릴 때 다시 묶는다 (다시 놓은 것은 새 번호라 liveId로 찾는다)
      for (const g of project.scene_state.groups || []) if (g.ids.some((i) => gone.has(i)) && g.ids.filter((i) => !gone.has(i)).length < 2) remember({ kind: "groupMake", ids: [...g.ids] });
    } finally { captureSteps = null; }
    const ss = project.scene_state;
    ss.placements = ss.placements.filter((q) => !gone.has(q.placement_id) && !gone.has(q.host_of) && !gone.has(q.in_cab));
    ss.hidden_objects = [...new Set([...(ss.hidden_objects || []), ...t.objects])];
    multi = new Set(); selPl = null; selObj = null; selBad = null; selSkip = [];
    draw(); renderInspector(); renderAct(); renderSelList();
    const r = await selPost({ op: "remove", ...t }).catch((e) => { toast(e.message, true); return null; });
    if (!r?.applied) { if (r) toast("삭제하지 않았어요 · 아무것도 바뀌지 않았어요"); await refresh(true); renderSelList(); return; }
    if (steps.length) remember({ kind: "multi", steps });
    toast(`${n}개를 삭제했어요`, false, { label: "되돌리기", run: () => undoBtn.click() });
    await refresh(true); renderSelList();
  });
  // 옮기는 길에 다른 가구·벽이 있으면 처음 닿는 자리에서 멈춘다. 서버(recommender/collide.py)와 같은 계산
  // ids[0]이 끄는 것, 나머지는 같이 움직이는 그룹 구성원 (지금 간격 그대로)
  // 벽에 막힌 채 포인터(want)가 벽 너머로 멀어지면 건너편으로 넘긴다 (collide.js moveThrough)
  const blockMove = (ids, yaw, from, to, baseY, want = to, sweepOnly = false) => {
    const lead = plOf(ids[0]);
    if (!project || !room || !lead?.size_m) return { xz: to, hit: null, normal: null };
    ids=[...ids];
    for(let n=0;n<ids.length;n++)for(const q of project.scene_state.placements)if(!ids.includes(q.placement_id)&&[q.on,q.in_cab,q.host_of].includes(ids[n]))ids.push(q.placement_id);
    const movers = ids.map(plOf).filter((q) => q?.size_m).map((q) => {
      const center=[q.center_xz[0]+from[0]-lead.center_xz[0],q.center_xz[1]+from[1]-lead.center_xz[1]];
      const b = colBody({...q,center_xz:center,...(q===lead&&yaw!==undefined?{yaw_rad:yaw}:{})});
      if (q === lead) {
        if (baseY !== undefined) { b.y1 = baseY + (b.y1 - b.y0); b.y0 = baseY; }
      } else if (baseY !== undefined && hungId(q.placement_id)) { const up = baseY - (lead.base_m || 0); b.y0 += up; b.y1 += up; } // 세트의 거는 장은 같이 올라간다
      return b;
    });
    const slotIn = ids.length === 1 && !isDecor(lead.sku) && slotOf(lead.sku); // 장 칸에 끼우는 빌트인은 끼우기 규칙이 따로 본다
    const ss = project.scene_state;
    const obs = bodiesFrom(ss.placements, room.walls, room.objects, ids, {
      flat: decorList.filter((d) => d.flat).map((d) => d.sku), hidden: [...(ss.hidden_objects || []), ...(ss.hidden_walls || [])],
      slot_hosts: slotIn ? Object.keys(DOOR_BACK_M) : [], scan_hosts: (ss.scan_hosts || []).map((c) => c.placement_id),
      openings: passOpenings() });
    const off = (p) => [p[0] - from[0], p[1] - from[1]];
    const lines = wallLines(room.walls, ss.hidden_walls || [], ss.placements.filter((q) => !ids.includes(q.placement_id)));
    const floors=floorsFrom(room);
    const r = lead.tabletop?sweep(movers,off(to),[],{floors}):sweepOnly?sweep(movers,off(to),obs,{floors}):moveThrough(movers, off(to), off(want), obs, lines, { search: baseY === undefined, floors });
    return { xz: [from[0] + r.delta[0], from[1] + r.delta[1]], hit: r.hit, normal: r.normal };
  };
  // 평면도에서 끄는 놓은 가구: 3D에서 끌 때처럼 벽·빈자리에 붙이고, 막히면 닿는 자리에서 멈춘다
  const planDrag = (d, p, free) => {
    const target = [d.orig[0] + p[0] - d.start[0], d.orig[1] + p[1] - d.start[1]], x = d.set ? null : plOf(d.plid);
    const sn = free ? null : d.set ? snapSet({ id: d.plid, group: true, valid: d.at || d.orig }, target) : x && snapAt(x.sku, x.size_m, target, d.yaw, d.plid, d.at || d.orig);
    const on = sn && !sn.slot ? sn : null, ids = d.set ? [d.plid, ...d.set.ids.filter((id) => id !== d.plid)] : [d.plid];
    // 붙일 때는 지금 선 자리에서부터 간다 (처음 자리에서 곧장 그으면 옆 장 모서리에 걸린다)
    const r = on ? blockMove(ids, on.yaw, d.at || d.orig, on.xz, undefined, target) : blockMove(ids, d.yaw, d.orig, target);
    d.at = r.xz;
    return { r, yaw: on ? on.yaw : d.yaw, snapped: !!on };
  };
  // 가구가 드나드는 구멍: 문·트인 곳·창과 붙박이장 앞. 장 앞은 화면 문 목록(room.openings)에 없어서 따로 넣는다 (빠지면 막힌 벽이 된다)
  const passOpenings = () => [...room.openings, ...(room.closet_fronts || [])].filter((o) => !(project.scene_state.hidden_openings || []).includes(o.opening_id));
  // 집에 원래 있던 가구의 제자리 {xz, yaw, taken}. taken = 그 사이 그 자리에 들어온 것의 id. 크기를 바꾼 가구와 벽을 옮겨 못 들어가게 된 가구는 제자리가 없다
  const homeSpot = (id) => {
    const at = room?.object_homes?.[id], o = objOf(id);
    if (!at || !o || objHidden(id)) return null;
    const ss = project.scene_state, moved = ss.object_poses || {};
    const me = { ...bodiesFrom([], [], [o], [])[0], xz: [...at.center_xz], yaw: at.yaw_rad + Math.PI / 2 };
    const came = bodiesFrom(ss.placements, [], room.objects.filter((q) => q.object_id !== id && moved[q.object_id] && !tucks(o.category, q.category)), [], { flat: flatSkus(), hidden: ss.hidden_objects || [] });
    return { xz: [...at.center_xz], yaw: at.yaw_rad, taken: came.find((b) => penetration(me, b)[0] > 0.002)?.id || null };
  };
  const objHome = (id) => { const h = homeSpot(id); return h && !h.taken ? h : null; };
  const atHome = (home, xz, yaw) => !!home && Math.hypot(xz[0] - home.xz[0], xz[1] - home.xz[1]) <= 1e-3 && Math.abs(Math.atan2(Math.sin(yaw - home.yaw), Math.cos(yaw - home.yaw))) <= 1e-3;
  // 꺼낸 가구를 제자리 가까이 끌면 쏙 들어간다. h = 끄는 동안 이어지는 것 {id, yaw, far}
  const snapObject = (h, xz) => {
    const o = objOf(h.id), home = o && objHome(h.id);
    if (!home) return null;
    const closet = !!o.plan_builtin || o.category === "storage";
    const s = homeSnap(home, xz, (h.far ||= {}), closet ? HOME_SNAP_M : HOME_NEAR_M);
    if (s && !closet && Math.abs(Math.atan2(Math.sin(h.yaw - s.yaw), Math.cos(h.yaw - s.yaw))) > SNAP_YAW) return null; // 일부러 돌려 둔 소파·의자
    return s;
  };
  // 들고 있는 동안 제자리를 파란 테두리로 보여 준다 (거기로 끌면 들어간다). h 없이 부르면 치운다
  let homeMark = null;
  const showHome = (h = null, xz = null) => {
    const home = h && objHome(h.id), id = home && Math.hypot(xz[0] - home.xz[0], xz[1] - home.xz[1]) > 0.05 ? h.id : null;
    if (id === homeMark) return;
    homeMark = id;
    const b = id && bodiesFrom([], [], [objOf(id)], [])[0];
    viewer.setHomeOutline(id ? { id, xz: home.xz, yaw: home.yaw + Math.PI / 2, w: b.w, d: b.d, h: b.y1 - b.y0, y0: b.y0, tone: "cand" } : null);
  };
  const blockObjectMove = (id, yaw, from, to, want=to,sweepOnly=false) => {
    const object=objOf(id);
    if(!object||!room||!project)return {xz:to,hit:null,normal:null};
    if(atHome(objHome(id),to,yaw??object.yaw_rad??0))return {xz:to,hit:null,normal:null}; // 제자리로는 언제든 돌아간다
    const mover=bodiesFrom([],[],[object],[])[0];
    mover.xz=[...from];mover.yaw=(yaw??object.yaw_rad??0)+Math.PI/2;
    const ss=project.scene_state;
    const tucked=room.objects.filter(o=>tucks(object.category,o.category)).map(o=>o.object_id); // 식탁·의자는 서로 지나간다
    const obs=thinWalls(bodiesFrom(ss.placements,room.walls,room.objects,[],{flat:flatSkus(),hidden:[id,...tucked,...(ss.hidden_objects||[]),...(ss.hidden_walls||[])],openings:passOpenings()}));
    const off=p=>[p[0]-from[0],p[1]-from[1]];
    const r=sweepOnly?sweep([mover],off(to),obs,{floors:floorsFrom(room)}):moveThrough([mover],off(to),off(want),obs,wallLines(room.walls,ss.hidden_walls||[],ss.placements),{floors:floorsFrom(room)});
    return {xz:[from[0]+r.delta[0],from[1]+r.delta[1]],hit:r.hit,normal:r.normal};
  };
  const poseFitsFloor = it => {
    if(it.kind==='router'||!room||(it.kind==='object'&&atHome(objHome(it.id),it.xz,it.yaw)))return true;
    let movers;
    if(it.kind==='placement'){
      const x=plOf(it.id);if(!x?.size_m)return true;
      const ids=[it.id];
      for(let n=0;n<ids.length;n++)for(const q of project.scene_state.placements)if(!ids.includes(q.placement_id)&&[q.on,q.in_cab,q.host_of].includes(ids[n]))ids.push(q.placement_id);
      const angle=it.yaw-x.yaw_rad,c=Math.cos(angle),s=Math.sin(angle);
      movers=ids.map(plOf).filter(q=>q?.size_m).map(q=>{
        const dx=q.center_xz[0]-x.center_xz[0],dz=q.center_xz[1]-x.center_xz[1];
        return colBody({...q,center_xz:[it.xz[0]+dx*c-dz*s,it.xz[1]+dx*s+dz*c],yaw_rad:q.yaw_rad+angle});
      });
    }else{
      const o=objOf(it.id);if(!o)return true;
      const mover=bodiesFrom([],[],[o],[])[0];mover.xz=[...it.xz];mover.yaw=it.yaw+Math.PI/2;movers=[mover];
    }
    return fitsFloor(movers,[0,0],floorsFrom(room));
  };
  // 닿은 것을 한 줄로: '오른쪽 서랍장과 닿았어요'. 같은 것에 닿아 있는 동안은 되풀이하지 않는다
  let lastBlock = null;
  const wa = (w) => { const c = w.charCodeAt(w.length - 1); return c >= 0xac00 && c <= 0xd7a3 && (c - 0xac00) % 28 ? "과" : "와"; };
  const blockNote = (hit, normal) => {
    if (!hit) { lastBlock = null; return; }
    if (lastBlock === hit) return;
    lastBlock = hit;
    const x = plOf(hit), o = !x && room.objects.find((q) => q.object_id === hit);
    const name = hit==='__floor__'?'도면 바깥 경계':x ? (x.label || decorOf(x.sku)?.name || prodOf(x.sku)?.name || "가구") : o ? objName(o) || "기존 가구" : "벽";
    let side = "";
    if (normal && viewer) { // 닿은 쪽 = 빼내는 쪽의 반대. 지금 화면 기준으로 말한다
      const { fwd, right } = viewer.screenAxes(), dx = -normal[0], dz = -normal[1];
      const a = dx * right[0] + dz * right[1], b = dx * fwd[0] + dz * fwd[1];
      side = Math.abs(a) >= Math.abs(b) ? (a > 0 ? "오른쪽 " : "왼쪽 ") : b > 0 ? "안쪽 " : "앞쪽 ";
    }
    toast(`${side}${name}${wa(name)} 닿았어요`);
  };
  const setLocked = guard(async (id, on) => {
    const ss = project.scene_state;
    ss.locked = on ? [...(ss.locked || []).filter((i) => i !== id), id] : (ss.locked || []).filter((i) => i !== id);
    renderAct();
    await put(`/api/projects/${pid}/locked`, { id, locked: on });
    toast(on ? "고정했어요. 이제 끌어도 안 움직여요" : "고정을 풀었어요");
  });
  let trackFurnX = () => {}; // 가구 치우기에서 가구마다 뜨는 ✕ 자리
  let trackFlowX = () => {}; // 동선에서 길이 막힌 제품의 ✕ 자리 (아래에서 채운다)
  const setHint = (msg) => {
    renderAct();
    if (!viewer?.held()) showHome(); // 내려놓았거나 Esc로 그만뒀다
    if (msg) { document.getElementById("hint").textContent = msg; return; }
    document.getElementById("hint").innerHTML = armed ? (hangs(armed) ? `<b>벽</b>을 가리키면 그 자리에 걸려요. 위아래로 움직여 높이를 맞추고 누르세요` : tabletop(armed)
      ? `바닥이나 <b>식탁·아일랜드·하부장 위</b>를 누르면 그 자리에 놓여요. 아래 <b>알맞은 자리에 놓기</b>도 돼요`
      : `제품이 마우스를 따라와요. 놓을 자리를 누르세요 · R 회전 · Esc 취소`) : HINT[mode];
    const u = document.getElementById("unarm");
    if (u) u.onclick = (e) => { e.preventDefault(); armed = null; ghost(null); setHint(); renderLib(); };
  };

  // ---- 제품 서랍 ----
  catalog = await api("/api/catalog");
  if (!studio.isConnected) return;
  setProductSurfaces(catalog); // 재질대로 반짝이고 비치게
  // 기본 꾸미기 가구(서버 목록) + v2 가구(models/furniture2/catalog.json, 크기마다 하나). v2를 못 받으면 기본 가구만
  const [decorRes, f2List] = await Promise.all([api("/api/decor").catch(() => ({ items: [] })), ensureF2()]);
  decorList = [...decorRes.items, ...f2List];
  if (!studio.isConnected) return;
  // 빌트인 주방 맞춤장: 종류·마감·공식 기준이 있는 모델 (마감 색은 LG 가전 색과 따로)
  const cabInfo = await api("/api/cabinet/kinds").catch(() => ({ kinds: [], finishes: {}, rules: [] }));
  if (!studio.isConnected) return;
  setCabinetKinds(cabInfo);
  // 마감 조합 (사진에서 본 부위별 마감). 못 읽으면 조합 카드만 빠지고 개별 색 고르기는 그대로다
  const palInfo = await api("/api/kitchen-palettes").catch(() => ({ palettes: [] }));
  if (!studio.isConnected) return;
  const ruleSkus = new Set(cabInfo.rules.flatMap((r) => r.skus));
  const cabKind = (k) => cabInfo.kinds.find((q) => q.kind === k);
  // 벽면 맞춤가구: 프리셋(IKEA 공개 치수 / HouseTwin 시작값)과 시작 세트
  const cabPresets = await api("/api/cabinet/presets").catch(() => null);
  const cabAddons = await api("/api/cabinet/addons").catch(() => ({ enabled: false, addons: [] })); // 추가 부품(개발용 데모): 서버에서 켠 곳에서만 붙인다
  let addonView = { volumes: false, open: 0 };
  if (!studio.isConnected) return;
  runEd = null; realState = null; // 편집 중인 세트와 편집 전 장면 (취소하면 이것으로 돌아간다)
  let cabSku = null; // 장 타일 다음 '넣을 제품'에서 고른 가전: 장을 놓으면 그 안에 넣는다
  let cabFit = null; // {sku, kind, size_m}: 그 가전에 맞춘 장 크기 (서버 /api/cabinet/fit, 미리보기와 놓은 장이 같은 크기)
  let cabAlso = []; // 마감을 같이 바꿀 다른 장
  let cabPage = null, cabSide = 1; // 맞춤장 사이드바에서 보던 탭, 붙일 쪽 (다시 그려도 그대로)
  let cabInner = { id: null }; // 안쪽 탭에서 고른 칸과 저장 전 값 (cabinnerpanel.js). 다른 장을 고르면 새로
  const showInside = (x) => { // 안쪽 탭을 보는 동안만 그 장의 문·서랍 앞판을 떼고 고른 칸을 보여 준다
    const box = x?.cab && cabPage === "inner" && !viewer.planOnly ? innerBox(x.cab, cabInner) : null;
    viewer.setCabInside?.(box ? x.placement_id : null, box, box ? innerAxes(x.cab, cabInner) : null, (a, v, done) => cabInner.axis?.(a, v, done)); // 축 손잡이를 끌면 안쪽 탭이 고친다
  };
  const doorReports = new Map(); // 장 id → 문 열림 3D 근사 검사 (그릴 때마다 다시)
  let rigSweepCache = null;
  const inspectSelectedRig = (app) => {
    if (!app || viewer.planOnly || !viewer.doorsOf(app.placement_id) || !viewer.inspectRigSweep) return null;
    const ss=project.scene_state;
    const motionKey=viewer.rigSweepStateKey?.();
    const key=JSON.stringify([app.placement_id, ss.placements.map(x=>[x.placement_id,x.sku,x.center_xz,x.yaw_rad,x.base_m,x.size_m,x.env_m,x.cab]),
      room.walls,room.openings,room.objects,ss.hidden_walls,ss.hidden_openings,ss.hidden_objects,motionKey]);
    if(motionKey!==null&&rigSweepCache?.key===key)return rigSweepCache.report;
    const report=viewer.inspectRigSweep(app.placement_id);
    if(!report.parts?.length || report.reason==='rig_not_ready')return null;
    for(const part of report.parts){
      const hit=part.first_collision;
      if(!hit)continue;
      const ob=ss.placements.find(x=>x.placement_id===hit.obstacle);
      const scanned = room.objects.find(o => o.object_id === hit.obstacle);
      const wall = room.walls.find(w => w.wall_id === hit.obstacle);
      hit.obstacle_label = (ob?.cab ? cabKind(ob.cab.kind)?.label : ob ? nameOf(ob.sku) : null)
        || scanned?.label || scanned?.category_ko || (scanned ? "스캔한 가구" : null)
        || wall?.name || (wall ? "벽" : hit.obstacle);
    }
    rigSweepCache=motionKey===null ? null : {key,report};
    return report;
  };
  // 맞춤장에 넣을 수 있는 제품: 그 장의 새 장 후보 (빌트인 모델이 있는 제품군은 빌트인만, 없는 제품군은 일반 모델도)
  const cabFitSkus = new Set(cabInfo.kinds.filter((k) => k.stage === 1 && k.host.length).flatMap((k) => cabinetCandidates(catalog, k.host, "new", ruleSkus).map((c) => c.sku)));
  const cabHostKind = (p) => (!p || !cabFitSkus.has(p.sku) ? null
    : cabInfo.kinds.find((k) => k.stage === 1 && k.host.includes(p.category))?.kind || null);
  const cabCandidates = (kind, mode) => {
    const hosts = cabKind(kind)?.host || [];
    return cabinetCandidates(catalog, hosts, mode, ruleSkus).map((r) => { // 사진·색·종류 이름은 LG 제품 목록 카드와 같은 곳에서
      const v = familyOf(r.sku)?.variants.find((q) => q.sku === r.sku);
      return { ...r, thumb: v?.thumb || null, hex: v?.hex || null, cat: CATEGORY[prodOf(r.sku)?.category] || "" };
    });
  };
  // 앞 단계에서 확정한 모델·수량을 그대로 설계에 전달한다.
  let confirmedDesignAppliances=null,inlineAppliances=null;
  // 가족·혜택 요청을 기다리는 동안 눌린 탭은 기억하고 준비된 뒤 그린다.
  let renderLib=()=>{};
  let catalogViewReady=false;
  const currentAppliances = () => inlineAppliances&&!inlineAppliances.state().editing?inlineAppliances.state():confirmedDesignAppliances||applianceSelection(homeInfo?.profile,(realState||project?.scene_state)?.kitchen_assembly);
  const plannedForFlow = () => {
    return {...currentAppliances(),people:homeInfo?.profile?.people||"unknown",people_count:homeInfo?.profile?.people_count,
      reference_id:project.style?.reference_id||null,style_label:project.style?.label||null}; // 하우니와 같은 집 스타일로 시작
  };
  let appliancePickPromise=null,appliancePickFinish=null,applianceEntryDisposed=false;
  const designRecommendations={recommendations:[],planning_context:null};
  let designRecommendationKey=null,designRecommendationSeq=0;
  async function refreshDesignRecommendations(force=false) {
    if(!homeInfo||applianceEntryDisposed)return;
    const request=comparisonRequest(homeInfo.profile,zones);
    const key=JSON.stringify([homeInfo.profile?.people,homeInfo.profile?.people_count,homeInfo.profile?.area_m2,request,comparisonZone(homeInfo.profile,zones)?.polygon_m,room?.floor,room?.floors]);
    if(!force&&key===designRecommendationKey)return;
    designRecommendationKey=key;const seq=++designRecommendationSeq;
    Object.assign(designRecommendations,{recommendations:[],planning_context:null,recommendationsLoading:true,recommendationError:null});
    renderLib();
    try {
      const result=await api(`/api/projects/${pid}/assembly/recommendations`,{method:'POST',body:JSON.stringify(request)});
      if(applianceEntryDisposed||seq!==designRecommendationSeq)return;
      Object.assign(designRecommendations,{recommendations:Array.isArray(result.recommendations)?result.recommendations:[],planning_context:result.planning_context||null});
    } catch(error) {if(seq===designRecommendationSeq)designRecommendations.recommendationError=error.message||'추천 정보를 읽지 못했어요';}
    finally {if(!applianceEntryDisposed&&seq===designRecommendationSeq){designRecommendations.recommendationsLoading=false;renderLib();}}
  }
  let comparisonDialog=null;
  function openComparison(){
    if(comparisonDialog||!homeInfo||!room)return;
    const panel=capturePanelState(studio.querySelector('.lib'));
    comparisonDialog=openComparisonBrief({profile:homeInfo.profile,zones,room,
      markKitchenArea:polygon=>viewer.markKitchenArea(polygon),
      save:async payload=>{
        const before=zones.find(z=>z.zone_id===payload.zone_id);
        let zone=before,changed=false;
        try{
          if(!before){zone=await post(`/api/projects/${pid}/zones`,{purpose:payload.purpose,name:PURPOSE[payload.purpose],polygon_m:payload.polygon_m});changed=true;}
          else if(JSON.stringify(before.polygon_m)!==JSON.stringify(payload.polygon_m)){zone=await api(`/api/projects/${pid}/zones/${before.zone_id}`,{method:'PATCH',body:JSON.stringify({polygon_m:payload.polygon_m})});changed=true;}
          const home=await put(`/api/projects/${pid}/home/profile`,{people:payload.people,people_count:payload.people_count,comparison_space:payload.purpose,comparison_zone_id:zone.zone_id});
          return {home,zone};
        }catch(error){
          if(changed&&zone){
            try{await api(`/api/projects/${pid}/zones/${zone.zone_id}`,before?{method:'PATCH',body:JSON.stringify({polygon_m:before.polygon_m})}:{method:'DELETE'});}
            catch{throw Error(`${error.message||'저장 실패'} · 영역 복원을 확인해 주세요`);}
          }
          throw error;
        }
      },
      onDone:({home,zone})=>{homeInfo=home;zones=[...zones.filter(z=>z.zone_id!==zone.zone_id),zone];renderLib();restorePanelState(studio.querySelector('.lib'),panel);refreshDesignRecommendations(true);},
      onClose:()=>{comparisonDialog=null;restorePanelState(studio.querySelector('.lib'),panel);},
    });
  }
  function renderDesignEntry() {
    const button=document.getElementById('catalogDesignEntry')?.querySelector('[data-hd-open]');
    if(button){
      button.disabled=!project||!room;
      button.onclick=()=>{if(button.disabled)return;openLib(false);openHauniDesign();};
    }
    // 기존 장 편집에서 명시적으로 가전을 바꿀 때만 완료·취소를 제공한다.
    const box=document.getElementById('applianceEditEntry');if(!box)return;
    const state=inlineAppliances?.state()||{...currentAppliances(),ready:false};
    box.hidden=!state.editing;
    if(!state.editing){box.innerHTML='';return;}
    const panel=capturePanelState(box);
    box.innerHTML=inlineApplianceEntryHtml(state,nameOf,{productOf:prodOf});
    box.querySelector('[data-design-retry]')?.addEventListener('click',()=>inlineAppliances.retry());
    box.querySelector('[data-design-cancel]')?.addEventListener('click',()=>{inlineAppliances.cancel();appliancePickFinish?.(null);});
    box.querySelector('[data-design-commit]')?.addEventListener('click',async()=>{const selected=await inlineAppliances.commit();if(selected)appliancePickFinish?.(selected);});
    restorePanelState(box,panel);
  }
  function chooseDesignAppliances() {
    if(appliancePickPromise)return appliancePickPromise;
    if(applianceEntryDisposed||!inlineAppliances.beginEdit())return Promise.resolve(null);
    const aside=studio.querySelector('.lib'),editor=document.getElementById('runEd');
    const previous={run:studio.classList.contains('run-on'),open:studio.classList.contains('lib-open'),tab:libTab,top:aside.scrollTop,side:aside.querySelector('.lib-side')?.scrollTop||0};
    appliancePickPromise=new Promise(resolve=>{appliancePickFinish=skus=>{
      appliancePickPromise=null;appliancePickFinish=null;studio.classList.remove('appliance-picking','pick-from-run');
      if(previous.run&&runEd){studio.classList.add('run-on');editor.hidden=false;}
      setLibTab(previous.tab);openLib(previous.open);aside.scrollTop=previous.top;
      const side=aside.querySelector('.lib-side');if(side)side.scrollTop=previous.side;
      resolve(skus?[...skus]:null);
    };});
    studio.classList.remove('run-on');studio.classList.add('appliance-picking');studio.classList.toggle('pick-from-run',previous.run);editor.hidden=true; // 편집기에서 가전을 바꾸면 고르는 목록도 편집기가 있던 오른쪽에 (지예 12-09: 갑자기 왼쪽에 뜨지 않게)
    setLibTab('lg');openLib(true);renderDesignEntry();renderLib();
    return appliancePickPromise;
  }
  inlineAppliances=createInlineApplianceSelection({initial:applianceSelection(homeInfo?.profile),productOf:prodOf,
    save:async skus=>{
      editSeq++;
      try{
        const latest=await api(`/api/projects/${pid}/home`);
        const body=plannedApplianceProfile(latest.profile,skus,prodOf,{allowEmpty:true});
        const home=await api(`/api/projects/${pid}/home/profile`,{method:'PUT',body:JSON.stringify(body)});
        const selection=skus.length?confirmedApplianceSelection(home,skus):{skus:[],confirmed:false};
        return {...selection,home};
      }finally{editSeq++;}
    },
    onSaved:selection=>{if(applianceEntryDisposed)return;homeInfo=selection.home;confirmedDesignAppliances={...selection,skus:[...selection.skus]};saveUiState(pid,{designSkus:[...selection.skus]});},
    onChange:()=>{if(applianceEntryDisposed)return;const panel=capturePanelState(studio.querySelector('.lib'));renderDecorLib();renderLib();restorePanelState(studio.querySelector('.lib'),panel);},
  });
  cleanup.push(()=>{applianceEntryDisposed=true;appliancePickFinish?.(null);inlineAppliances.dispose();comparisonDialog?.dispose();});
  // ---- 벽면 맞춤가구 편집기 (wallrun.js): 미리보기는 화면에만, 확정해야 저장 ----
  const BAY_PRESET = { fridge: "bay_fridge", dishwasher: "bay_dishwasher", oven_tall: "bay_oven", cooktop_base: "bay_cooktop", tvwall: "tvwall" };
  // 브라우저 점검(tests/e2e)용: 지금 화면 장면과 고르기
  window.__lgbScene = () => project?.scene_state.placements || [];
  window.__lgbCatalogPreview=()=>{const held=viewer.held();return {state:catalogDraft?.state(),render:viewer.placementPreviewInfo?.(),camera:viewer.cameraPose(),drag:held?{id:held.id,xz:[...held.xz],yaw:held.yaw,start:held.start,byDrag:held.byDrag}:null,viewport:editorViewport(document.getElementById('viewer').querySelector('canvas')?.getBoundingClientRect() || {left:0,top:0,width:0,height:0})};};
  window.__lgbOpeningDoor = {
    saved:()=>project?.scene_state.doors || [],
    report:oid=>openingDoors?.report(oid),
    node:key=>viewer.openingDoorInfo?.(key),
    keys:()=>viewer.openingDoorKeys?.() || [],
  };
  window.__lgbToScreen = (xz,y=0) => viewer.toScreen(xz,y);
  window.__lgbOpenPreview = (sku) => beginCatalogPlacement(sku); // 점검용: 배치 미리보기 바로 열기 (PC 목록의 배치하기는 손에 들기라)
  window.__lgbDraftMove = (xz, yaw) => updateCatalog({ center_xz: xz, ...(yaw == null ? {} : { yaw_rad: yaw }) }); // 점검용: 미리보기를 그 자리로
  window.__lgbRoomMarked = () => viewer.roomMarked(); // 점검용: 3D 바닥에 영역·방 테두리가 떠 있나
  window.__lgbPhoto = () => viewer.snapshot(); // 점검용: 실사에 보내는 사진
  window.__lgbBounds = id => viewer.drawnBox(id);
  window.__lgbDoorNode = (id,part) => viewer.doorNode(id,part);
  window.__lgbLights = () => project?.scene_state.ceiling_lights || [];
  window.__lgbLightInfo = id => viewer.lightInfo(id);
  window.__lgbCurtains = () => project?.scene_state.curtains || [];
  window.__lgbCurtainInfo = id => viewer.curtainInfo(id);
  window.__lgbCurtainNode = (id, name) => viewer.curtainNode(id, name);
  window.__lgbLightGlow = () => viewer.lightGlow();
  window.__lgbWalkAt = (pos, yaw, pitch) => viewer.walkPlace(pos, yaw, pitch);
  window.__lgbDoors = id => viewer.doorsOf(id);
  window.__lgbWallSpot = (id) => viewer.wallSpot(id);
  window.__lgbRunPick = (wid, xz = null) => { if (runEd?.picking()) runEd.pickWall(wid, xz); }; // 3D 벽 클릭과 같은 경로
  window.__lgbCam = (c) => viewer.setCamera(c);
  window.__lgbRoomDoors = () => viewer.roomDoors();
  window.__lgbMulti = () => [...multi]; // 점검용: 같이 골라진 것 (세트·여러 개)
  window.__lgbHitAt = (x, y) => viewer.hitAt?.(x, y); // 점검용: 화면 한 점에 보이는 것 (하우니 커서가 누른 자리)
  window.__lgbSelect = (id) => { if (!project) return; selPl = id; selObj = null; draw(); renderInspector(); };
  window.__lgbSelectObj = (id) => { if (!project) return; selPl = null; selObj = id === undefined ? room.objects.find((o) => o.plan_builtin)?.object_id ?? null : id; draw(); renderInspector(); return selObj; };
  const endRun = () => { const hd = studio.classList.contains("hd-on") && !studio.classList.contains('hd-photo-only'); runEd = null; cabSession = null; studio.classList.remove("cab-talk"); realState = null; studio.classList.remove("run-on", "hd-on", "hd-chat", "hd-photo-only"); document.getElementById("hdToggle")?.remove();
    if (hd && document.getElementById("bot")?.classList.contains("open")) document.getElementById("botClose")?.click(); /* 설계 판이 같이 연 대화창도 같이 닫는다 (닫은 뒤 화면은 열기 전과 같게) */
    clearDesignTextTurn();
    viewer.setCabInside?.(null); viewer.markWall(null); syncHauniPrompt();setHint(); syncUndo(); }; // 모드 표시를 먼저 푼다: 3D 정리가 실패해도 반쪽만 닫히지 않게
  // 하우니와 설계하기: 설계 초안은 프로젝트마다 하나 (닫았다 열어도 이어 간다. 지우는 건 '처음부터'만)
  const DRAFT_KEY = `lgb-design-draft:${pid}`;
  const hauniDraft = {
    load: () => { try { return JSON.parse(localStorage.getItem(DRAFT_KEY) || "null"); } catch { return null; } },
    save: (d) => { try { localStorage.setItem(DRAFT_KEY, JSON.stringify(d)); } catch { /* 저장 공간이 없으면 이번 화면에서만 */ } },
    info: (s) => prodOf(s) || null,
    photo: (s) => familyOf(s)?.variants.find((v) => v.sku === s)?.photo_url || null,
    thumb: (s) => familyOf(s)?.variants.find((v) => v.sku === s)?.thumb || null,
    previous: () => [...currentAppliances().skus], // 예전에 '설계에 담기'로 저장한 선택: 놓은 가전이 아니라 '이전 선택'으로만 보인다
  };
  const markReviewFurniture = (ids, selecting = false) => {
    const updateScene = ids?.length || reviewFurnitureIds?.length;
    reviewFurnitureIds = ids;
    const status = document.getElementById("reviewFurnitureStatus");
    status.hidden = !selecting || !ids?.length;
    status.textContent = status.hidden ? "" : `가구 ${ids.length}개 치웠어요`;
    if (updateScene) draw();
    else syncOutlines();
    syncUndo();
  };
  const furnitureReviewScene = scene => {
    if (!reviewFurnitureIds?.length) return scene;
    const cleared = new Set(reviewFurnitureIds);
    const assembly = scene.kitchen_assembly;
    const changedRuns = (assembly?.runs || []).filter(run =>
      (run.cabinets || []).some(cabinet => cabinet.tier === "base" && cleared.has(cabinet.placement_id)));
    const separateFinishes = new Set(changedRuns.flatMap(run =>
      (run.cabinets || []).map(cabinet => cabinet.placement_id)));
    return {
      ...scene,
      placements: scene.placements.filter(item => !cleared.has(item.placement_id)).map(item =>
        separateFinishes.has(item.placement_id) && item.cab?.asm
          ? { ...item, cab: { ...item.cab, asm: undefined } }
          : item),
      ...(changedRuns.length ? { kitchen_assembly: {
        ...assembly, runs: assembly.runs.filter(run => !changedRuns.includes(run)),
      } } : {}),
      hidden_objects: [...new Set([...(scene.hidden_objects || []), ...cleared])],
    };
  };
  const reviewableFurniture = (zone) => {
    if (!zone) return [];
    const scene = realState || project.scene_state;
    const fixed = new Set([...(scene.hidden_objects || []), ...(scene.locked || []),
      ...scene.placements.flatMap(item => [item.on, item.in_cab, item.host_of, item.stack_on].filter(Boolean)),
      ...(scene.home?.owned || []).filter(item => item.keep || item.locked).flatMap(item => [item.object_id, item.placement_id].filter(Boolean))]);
    const joined = new Set((room.joined_groups || []).flatMap(group => group.object_ids));
    const categories = new Set(["table","chair","sofa","bed","storage","shelf","desk","seat","bookcase","dresser","cabinet","tvstand"]);
    const builtInDecor = new Set(["decor:sink","decor:basecab","decor:island"]);
    const fixedDecor = new Set(["decor:hood","decor:islandhood"]);
    const inside = body => fitsFloor([body], [0,0], [zone.polygon_m]);
    return [
      ...room.objects.filter(object => {
        const builtIn = joined.has(object.object_id) || object.plan_builtin || object.scan_depth_m != null
          || object.lidar?.slot || object.lidar?.counter_height_m;
        return categories.has(object.category.toLowerCase()) && !fixed.has(object.object_id)
          && (builtIn || object.position[1] - object.bbox_m.h / 2 <= 0.12)
          && inside(bodyOf({ kind: "object", o: object }));
      }).map(object => ({ id: object.object_id, name: objName(object) || "가구" })),
      ...scene.placements.filter(item => {
        const builtIn = item.cab || builtInDecor.has(item.sku);
        const movable = clearablePl(item) && ["furniture", "storage"].includes(decorOf(item.sku)?.group)
          && !item.hung && (item.base_m || 0) <= 0.08;
        return !!item.size_m && !fixed.has(item.placement_id) && !fixedDecor.has(item.sku)
          && !item.locked && !item.on && !item.in_cab && !item.host_of && !item.float && !item.stack_on
          && (builtIn || movable) && inside(colBody(item));
      })
        .map(item => ({ id: item.placement_id, name: nameOf(item.sku) })),
    ];
  };
  let manualDesignZone=null;
  // 영역은 공간을 고를 때만 보인다 (12-14): 하우니가 고르는 중이거나 하우니 포인터로 대상을 짚는 중. 3D 바닥과 평면도에 같은 것을 그린다
  const planZones = () => (aimPick ? zones || [] : runZones.zones).map((z) => ({ ...z, name: zoneName(z) }));
  const syncZones = () => {
    const pick = aimPick || runZones.picking ? planZones() : []; // 고른 영역은 3D에서 markKitchenArea가 그린다
    viewer.setHomeEdit(pick.length ? { zones: pick.map((z) => ({ id: z.zone_id, polygon: z.polygon_m, name: z.name, purpose: z.purpose, hex: ZONE_HEX[z.purpose] || ZONE_HEX.other })) } : null);
    draw();
  };
  // 영역 읽기. 하나도 없으면 도면 방 이름으로 채운다 (편집 중에는 refresh가 쉬므로 여기서 바로 넣는다)
  const markZoneFill = () => saveUiState(pid, { zoneFill: true });
  const readZones = async () => (zones = await zonesOrFill({ zones, ui: uiState(pid), read: () => api(`/api/projects/${pid}/zones`),
    fill: () => post(`/api/projects/${pid}/zones/from-rooms`, {}), onFill: markZoneFill }));
  const setRunScene = (scene) => {
    const key = ss => JSON.stringify([ss.room_finishes || {}, ss.room_floors || {}, ss.hidden_objects || [], ss.wall_colors || {}]);
    const changed = key(project.scene_state) !== key(scene);
    project.scene_state = scene;
    if (changed) {
      // Area finishes dress the room mesh when it loads. Cabinet updates alone do not repaint it.
      viewer.setFinishes(finishSet());
      viewer.load(apiUrl(`/api/projects/${pid}/files/scene.glb`));
    }
  };
  const saveRunScene = (resp) => {
    const owned = resp.scene_state.home?.owned;
    if (homeInfo && owned && JSON.stringify(owned) !== JSON.stringify(realState?.home?.owned)) {
      homeInfo = { ...homeInfo, owned };
    }
    realState = resp.scene_state;
    setRunScene(realState);
    if (Number.isInteger(resp.version)) project.version = resp.version;
    document.dispatchEvent(new Event("lgb:changed"));
  };
  const openSelectedRun = (start = {}, opts = {}) => {
    if (!cabPresets || !project || !room) { toast("맞춤가구 목록을 아직 못 불러왔어요", true); return; }
    start=planningEntryStart(start);
    if (runEd) runEd.cancel();
    if (walking) setWalking(false);
    realState = project.scene_state;
    selPl = null; selObj = null;
    studio.classList.add("run-on");
    renderInspector();
    runEd = openRunEditor(document.getElementById("runEd"), {
      pid, room, presets: cabPresets, finishes: cabInfo.finishes, palettes: palInfo.palettes || [], kinds: Object.fromEntries(cabInfo.kinds.map((k) => [k.kind, k])),
      api, toast, nameOf, candidates: cabCandidates, category: (sku) => prodOf(sku)?.category,
      photo: (sku) => { const v = familyOf(sku)?.variants.find((q) => q.sku === sku); return { thumb: v?.thumb || null, hex: v?.hex || null, cat: CATEGORY[prodOf(sku)?.category] || "" }; },
      homeProfile: () => homeInfo?.profile,
      homeOwned: () => homeInfo?.owned,
      homeChanged: home => {homeInfo=home;},
      hauniPending: () => Boolean(botForm.dataset.busy),
      areaFinishes:()=>FIN,
      areaExisting:zone=>zone?[
        ...(realState||project.scene_state).placements.filter(p=>designZoneAt([zone],p.center_xz)).map(p=>({id:p.placement_id,sku:p.sku,name:nameOf(p.sku)})),
        ...(room.objects||[]).filter(o=>!(realState||project.scene_state).hidden_objects?.includes(o.object_id)&&designZoneAt([zone],[o.position[0],o.position[2]])).map(o=>({id:o.object_id,name:OBJ[o.category]||o.category})),
      ]:[],
      reviewableFurniture,
      markReviewFurniture,
      markAreas:()=>{runEd?.cancel();document.getElementById('pinBtn')?.click();},
      editCeiling:()=>{runEd?.cancel();openCeilEdit();},
      browseArea:(tab,zone)=>{runEd?.cancel();manualDesignZone=zone;setLibTab(tab,{reveal:true});viewer.markKitchenArea(zone?.polygon_m||null);toast(`${zone?zoneName(zone):'선택 영역'} 안에서 직접 배치해 주세요`);},
      drafted: () => {
        if (designTextTurn && !designTextTurn.current()) clearDesignTextTurn();
        syncHauniPrompt();
      },
      showDesign3D:()=>{if(studio.dataset.view!=='3d')setView('3d');},
      showDesignPanel:()=>setHauniView('mine'),
      showDesignChat:()=>setHauniView('chat'),
      planned: plannedForFlow, // 집 정보에 있는 구매 예정 가전을 배치안 가전 목록에 미리 담는다
      // 빌트인 카탈로그에서 시작한 직접 설계만 공통 선택을 쓴다. 하우니 초안·기존 장 편집은 최신 흐름 그대로.
      ...(!opts.hauni&&opts.catalogSelection?{selectedSkus:()=>[...currentAppliances().skus],changeAppliances:chooseDesignAppliances}:{}),
      styleChanged: (style) => { if (style) project.style = style; },
      initialZone:()=>comparisonZone(homeInfo?.profile,zones), zones: () => zones, readZones,
      markZones: (list, picking) => {
        const same = picking === runZones.picking && list.length === runZones.zones.length && list.every((z, i) => z === runZones.zones[i]);
        if (!same) { runZones = { zones: list, picking }; syncZones(); }
      },
      hauni: opts.hauni ? hauniDraft : null,
      applied: () => remember({ kind: "asmUndo" }), // 하우니와 설계하기 '이 안 적용': 되돌리기 한 번에 적용 전 주방으로 (서버 asm_history)
      assemblyHistory:()=>({undo:undoStack.at(-1)?.kind==='asmUndo',redo:redoStack.at(-1)?.kind==='asmRedo'}),
      assemblyTravel:redo=>travel(redo?redoStack:undoStack,redo?undoStack:redoStack,redo?'다시 적용했어요':'되돌렸어요',true)(),
      builtIn: (sku) => ["built_in", "built_in_look"].includes(prodOf(sku)?.install_type), // 빌트인·빌트인 핏만 맞춤장에 넣는다
      placed: () => (realState || project.scene_state).placements,
      currentScene:({original=false}={}) => (original && realState) || project.scene_state,
      version:()=>project.version,
      preview: (ss) => { markReviewFurniture(null); setRunScene(ss); draw(); },
      inside: (id, box, axes, onAxis) => viewer.setCabInside?.(id, box, axes, onAxis),
      restore: (end) => { try { if (end) markReviewFurniture(null); if (realState) setRunScene(realState); draw(); } finally { if (end) endRun(); } },
      // 모듈 하나를 놓거나 저장할 때마다: 저장된 장면을 원래 장면으로 삼는다 (취소해도 이미 놓은 것은 남는다)
      saved: saveRunScene,
      runs: () => (realState || project.scene_state).cab_runs || [],
      assembly: () => (realState || project.scene_state).kitchen_assembly || null,
      confirmed: async (_resp, msg) => {
        if (realState) project.scene_state = realState;
        markReviewFurniture(null);
        viewer.setObjectOffsets({});
        endRun();
        toast(msg || "배치를 확정했어요");
        await refresh(true);
      },
      // 미리보기 장면으로 그린 뒤의 문 열림 근사 (장 안 가전 문 · 아일랜드 서랍)
      doors: (ss) => ss.placements.filter((x) => x.cab && doorReports.has(x.placement_id)).map((x) => {
        const app = ss.placements.find((q) => q.in_cab === x.placement_id);
        return { id: x.placement_id, label: `${nameOf(app?.sku)} 문`, ...doorReports.get(x.placement_id) };
      }),
      wallPick: (on) => { viewer.setWallPick(on, "hover"); setHint(on ? "3D에서 맞춤가구를 만들 벽을 눌러 주세요" : undefined); },
      lookWall: (wid) => { const w = room.walls.find((q) => q.wall_id === wid); if (w) viewer.lookAt([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2]); },
      markWall: (wid) => { const w = wid && room.walls.find((q) => q.wall_id === wid); viewer.markWall(w ? { start: w.start, end: w.end } : null); },
      markKitchenArea: (polygon) => viewer.markKitchenArea(polygon),
      // 설치 유형과 무관하게 판매·치수를 확인하고 실제 배치 및 설치 판정은 서버에서 처리한다.
      planProducts: (cats) => catalog.filter((p) => (!cats||cats.includes(p.category)) && (opts.hauni||p.purchase_eligible !== false && p.listed !== false && p.sale_status !== "discontinued" && p.product_dims_mm?.w))
        .map((p) => ({ ...p, category_label:p.category_label||CATEGORY[p.category]||p.category, color: (p.cmf_options || []).map((c) => c.color).filter(Boolean).join(" / ") || null })),
      productOf: prodOf,
      categoryLabel:c=>catalog.find(p=>p.category===c)?.category_label||CATEGORY[c]||c,
      look: (xz) => viewer.lookAt(xz),
      // 고른 가전 상태: 모델을 불러온 뒤 화면에 실제로 그렸으면 ok, 못 불러오면 fail(치수 상자), 아직이면 loading
      modelShown: (sku) => modelReady(sku).then((ok) => (!ok ? "fail" : new Promise((res) => {
        let n = 0; // 모델이 도착하면 viewer가 다시 그린다. 몇 장면 기다려 실제로 그려졌는지 본다
        const look = () => (viewer.drawnBoxes().some((b) => b.sku === sku) ? res("ok") : ++n > 30 ? res("loading") : requestAnimationFrame(look));
        look();
      }))),
      onHist: () => syncUndo(),
    }, start);
    syncUndo();
  };
  // 맞춤가구 편집기 열기 (장 고치기·제품 상세 '맞춤장 만들기'·하우니와 설계하기). 저장한 가전 선택이 없어도 연다
  let runEntering = null;
  const openRun=(start={},opts={})=>{
    if(runEntering)return runEntering;
    if (mainApplying) { toast('하우니가 변경을 적용하고 있어요. 적용이 끝난 뒤 설계를 열어 주세요'); return Promise.resolve(false); }
    if(start.anchor_app){const app=(realState||project.scene_state).placements.find(p=>p.placement_id===start.anchor_app);if(app?.sku)start={...start,rows:{...start.rows,base:(start.rows?.base||[]).map(m=>m.app?.id===start.anchor_app?{...m,app:{...m.app,sku:app.sku}}:m)}};}
    runEntering=(async()=>{
      if(!await designReady||!studio.isConnected)return false;
      if(!homeInfo){homeInfo=await api(`/api/projects/${pid}/home`);if(studio.isConnected)renderDecorLib();}
      if(!studio.isConnected)return false;
      openSelectedRun(start,opts);return !!runEd;
    })().catch(e=>{toast(e.message||"설계 창을 열지 못했어요",true);return false;}).finally(()=>{runEntering=null;});
    return runEntering;
  };
  // 하우니와 설계하기: 왼쪽 설계 패널 + 오른쪽 하우니 대화. 대화 기록은 그대로 두고 같은 대화창을 쓴다
  const setHauniView = view => {
    const chat=view==='chat';studio.classList.toggle('hd-chat',chat);
    document.querySelectorAll('#hdToggle [data-hd-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.hdView===view)));
    if(chat)openBot(true);
  };
  const showHauniAppliances = (mode='recommend') => {
    if(!runEd?.openAppliances?.(mode))return false;
    setHauniView('mine');return true;
  };
  const showHauniDesignFinishes = () => {
    runEd?.showDesignFinishes?.();
    setHauniView('mine');
  };
  const openHauniDesign = async () => {
    if(catalogDraft?.state()&&!cancelCatalog())return false;
    manualDesignZone=null;
    if (!runEd?.hauni?.() && !(await openRun({}, { hauni: true }))) return false;
    if (mainFocus) setMainFocus(null);
    if(studio.dataset.view!=='3d')setView('3d');
    studio.classList.add("hd-on");
    if (!document.getElementById("hdToggle")) {
      studio.insertAdjacentHTML("beforeend", `<div class="hd-toggle" id="hdToggle" role="group" aria-label="보기 바꾸기"><button type="button" data-hd-view="mine" aria-pressed="true">내 설계</button><button type="button" data-hd-view="chat" aria-pressed="false">하우니</button></div>`);
      document.querySelectorAll("#hdToggle [data-hd-view]").forEach((b) => (b.onclick = () => {
        setHauniView(b.dataset.hdView);
      }));
    }
    openBot(true);
    syncHauniPrompt();
    await runEd.zonesReady?.(); // 채운 영역까지 있어야 첫 말("주방 꾸며 줘")에 영역이 실린다
    return !!runEd?.hauni?.();
  };
  // 제품 상세의 '맞춤장 만들기': 이미 놓은 가전이면 그 자리에서 감싸고(새로 놓지 않음), 아니면 벽을 골라 같이 미리 본다
  const presetRoom = (id) => cabPresets?.presets?.find((q) => q.id === id)?.room || "kitchen";
  // 세탁기·스타일러·슈케어는 같은 가전 키큰장이라도 방·기본 칸이 다르다
  const BAY_BY_CAT = { styler: "bay_styler", shoe_care: "bay_shoecare", wash_tower: "bay_laundry", washer: "bay_laundry", dryer: "bay_laundry", washer_dryer: "bay_laundry" };
  const cabForProduct = (p, placed = null) => {
    const kind = cabHostKind(p), preset = BAY_BY_CAT[p?.category] || BAY_PRESET[kind];
    if (!kind || !preset) { toast("이 제품은 맞춤장을 만들 수 없어요", true); return; }
    const pls = project.scene_state.placements;
    const mine = placed || pls.find((q) => q.sku === p.sku && !q.in_cab);
    const held = pls.find((q) => q.sku === p.sku && q.in_cab);
    if (!mine && held) { // 이미 장에 들어 있으면 그 장을 고른다
      selPl = held.in_cab; draw(); renderInspector(); viewer.lookAt(held.center_xz);
      toast("이미 맞춤장 안에 있어요. 그 장을 골랐어요");
      return;
    }
    if (mine) {
      // 놓인 가전 그대로 연결하고(새로 만들지 않음), 장 가운데를 그 가전 자리에 맞춘다(anchor_app). 가까운 벽이 둘 비슷하면 고르게 한다
      const rows = { base: [{ uid: "fridge0", preset, gap_mm: 0, app: { id: mine.placement_id } }], wall: [] };
      const near = nearWalls(room, mine.center_xz);
      const sure = near.length === 1 || (near.length > 1 && near[1].d - near[0].d > 0.25);
      openRun({ ...(sure ? { wall_id: near[0].w.wall_id } : {}), room: presetRoom(preset), rows, anchor_app: mine.placement_id,
        note: sure ? `이미 놓은 ${p.name}${eul(p.name)} 그 자리에서 감싸요. 새로 놓지 않아요`
          : `${p.name} ${near.length ? "옆에 벽이 둘이라" : "가까이에 벽이 없어"} 어느 벽에 붙일지 골라 주세요. 가전은 새로 놓지 않아요` });
      return;
    }
    openRun({ room: presetRoom(preset), rows: { base: [{ uid: "fridge0", preset, gap_mm: 0, app: { sku: p.sku } }], wall: [] },
      note: `벽을 고르면 ${p.name}${gwa(p.name)} 맞춤장을 같이 미리 보여 줘요` });
  };
  // 장 고르기 → 넣을 제품 고르기 (지예 12-17). 창 대신 오른쪽 사이드바에 사진 목록을 띄운다.
  // 고르면 {sku}, 건너뛰면 {skip: true}, 닫기·Esc·다른 것 고르기는 null
  let cabPicking = null;
  const endCabPick = (result) => {
    const p = cabPicking;
    if (!p) return;
    cabPicking = null;
    p.done(result);
    if (studio.isConnected) renderInspector();
    if (!result && p.opener?.isConnected) p.opener.focus({ preventScroll: true });
  };
  const openCabPick = (label, rows, opener) => new Promise((done) => {
    endCabPick(null); // 앞에서 열어 둔 고르기는 닫는다
    selPl = null; selObj = null;
    cabPicking = { label, rows, opener, done };
    draw(); renderInspector();
    document.querySelector("#insp .cp-findbox")?.focus({ preventScroll: true });
  });
  const renderCabPick = (box) => {
    document.getElementById("plBox").hidden = true;
    document.getElementById("chkBox").hidden = true;
    studio.classList.add("has-sel", "cab-sel");
    renderAct();
    if (box.querySelector(".cp-side")) return; // 다시 읽어 그려도 치던 찾기 글·스크롤은 그대로
    box.innerHTML = cabPickHtml({ label: cabPicking.label, rows: cabPicking.rows, query: "" });
    const side = box.querySelector(".cp-side");
    wirePickList(side, (sku) => endCabPick({ sku }));
    side.querySelector("[data-pick-skip]").onclick = () => endCabPick({ skip: true });
    side.querySelector("[data-pick-cancel]").onclick = () => endCabPick(null);
  };
  // 가전 장은 넣을 제품부터 (장 타일·붙이기 모두): 사이드바 사진 목록 → 그 제품 설치 규격의 장 크기. null = 그만둠, {skip} = 장만
  const askCabProduct = async (kind, opener) => {
    const picked = await openCabPick(cabKind(kind)?.label || "맞춤장", cabCandidates(kind, "new"), opener);
    if (!picked || !studio.isConnected) return null;
    if (!picked.sku) return { skip: true };
    try {
      const r = await api(`/api/cabinet/fit?kind=${encodeURIComponent(kind)}&sku=${encodeURIComponent(picked.sku)}`);
      return { sku: picked.sku, outer_mm: r.outer_mm };
    } catch (e) { toast(e.message || "장 크기를 정하지 못했어요", true); return null; }
  };
  const pickForCab = async (decorSku, opener) => {
    const kind = cabKindOf(decorSku);
    const got = await askCabProduct(kind, opener);
    if (!got) return;
    cabSku = got.sku || null;
    cabFit = got.sku ? { sku: got.sku, kind, size_m: ["w", "h", "d"].map((a) => got.outer_mm[a] / 1000) } : null;
    startPlace(decorSku);
    toast(cabSku ? `${nameOf(cabSku)} 크기에 맞춘 장이에요. 놓을 자리를 누르세요` : "장만 놓아요. 제품은 놓은 뒤 오른쪽에서 넣을 수 있어요");
  };
  // ---- 공간 꾸미기 라이브러리: 일반 가구와 빌트인 설계를 나누고 벽체·구조 변경은 전체 맨 위 ----
  // 벽지·바닥 색 (탭을 집이 다 열리기 전에 눌러도 되게 탭보다 먼저 둔다)
  let FIN = [];
  const finById = (id) => FIN.find((f) => f.id === id);
  const curFinish = (kind) => project?.scene_state.finish_ids?.[kind] || null;
  // 방·영역마다 벽지·바닥: 영역을 그렸으면 영역, 아니면 벽으로 닫힌 칸(GET /rooms). paintRoom = 지금 칠할 곳 id (null이면 집 전체)
  let ROOMS = { rooms: [], sides: {} }, paintRoom = null;
  const PL = () => paintPlaces(ROOMS, zones || []);
  const objName = (o) => o.plan_builtin?.label || (o.category === "sink" && ROOMS.bath_sinks?.includes(o.object_id) ? "세면대" : OBJ[o.category]); // 욕실 개수대는 세면대
  const roomFin = () => project?.scene_state.room_finishes || {};
  const roomFloor = () => project?.scene_state.room_floors || {};
  const finishSet = (scene = project?.scene_state) => {
    const out = Object.fromEntries(["wall", "floor"].map(k => [k, finById(scene?.finish_ids?.[k]?.id)]).filter(([, f]) => f));
    if (scene?.wall_colors) out.wallColors = scene.wall_colors;
    if (scene?.materials?.door) out.doorTone = scene.materials.door;
    if (out.wall) out.wallTone = scene.finish_ids.wall.tone;
    if (out.floor) out.floorTone = scene.finish_ids.floor.tone;
    const { places, sides } = PL(), shape = (rid) => places.find((q) => q.room_id === rid)?.polygon;
    const looks = (m) => Object.entries(m).map(([rid, v]) => [rid, finById(v.id) ? { finish: finById(v.id), tone: v.tone } : null]).filter(([rid, v]) => v && shape(rid));
    const rooms = Object.fromEntries(looks(scene?.room_finishes || {}).map(([rid, v]) => [rid, { ...v, polygon: shape(rid) }])); // 모양: 보는 들어 있는 방 벽지
    if (Object.keys(rooms).length) Object.assign(out, { rooms, sides });
    const floors = Object.fromEntries(looks(scene?.room_floors || {}).map(([rid, v]) => [rid, { ...v, polygon: shape(rid) }]));
    if (Object.keys(floors).length) out.floors = floors;
    return out;
  };
  const inPoly = ([x, y], poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[i], [bx, by] = poly[j]; if ((ay > y) !== (by > y) && x < ax + ((y - ay) * (bx - ax)) / (by - ay)) c = !c; } return c; };
  const manyPlaces = () => { const { places, zoned } = PL(); return places.length > (zoned ? 0 : 1); }; // 영역은 하나만 그려도 '집 전체'와 나눠 칠한다
  const roomPicking = () => libTab === "finish" && manyPlaces();
  // 영역은 평소 3D에 그리지 않는다. 영역·설비 창을 열었을 때만 그 창이 그린다 (지예 12-14. 빈 바닥을 누르면 영역을 띄우던 것은 뺐다)
  const markPaintRoom = () => viewer.markRoom(roomPicking() && paintRoom ? PL().places.find((r) => r.room_id === paintRoom)?.polygon : null);
  const FIN_KIND = [["wall", "벽지"], ["floor", "바닥"]];
  let finTab = "wall"; // 벽지·바닥 탭에서 보고 있는 쪽
  const toneLabel = (f, t) => `${TEXTURE_KO[f.texture]} ${t.name.replace(/ 톤$/, "")}`;
  const finChip = (f, t) => {
    const cur = (paintRoom && (f.kind === "wall" ? roomFin() : roomFloor())[paintRoom]) || curFinish(f.kind), on = cur?.id === f.id && cur.tone === t.hex, label = toneLabel(f, t);
    return `<button class="fin-sw${on ? " on" : ""}" data-fin="${esc(f.id)}" data-tone="${esc(t.hex)}" role="radio" aria-checked="${on}" aria-label="${esc(label)}" title="${esc(label)}"><img src="${swatchUrl(f, t.hex, 96)}" alt="" width="48" height="48" draggable="false"></button>`;
  };
  const libAside = studio.querySelector(".lib");
  let {tab:libTab,furnitureGroup,builtinGroup}=libraryLocation(saved);
  // 소품 탭 분류 버튼 (pendant.js DECOR_PICKS): "" 전체, 조명 종류면 그 조명만, "curtain"이면 커튼만, "items"면 인테리어 소품만
  let decorPick = DECOR_PICKS.some(([k]) => k === saved.decorPick) ? saved.decorPick : "";
  const syncLightView = () => lighting?.setView({ chips: libTab === "decor", place: libTab === "decor" ? decorPick : "" });
  const SECTION = [["structure", "벽체 & 구조 변경"], ["furniture", "가구"], ["storage", "수납·선반"], ["decor", "인테리어 소품"]];
  const tileHtml = (d) => `<button class="dtile" data-decor="${esc(d.sku)}" draggable="true" title="${esc(d.label)} 놓기">
      <span class="dimg"><img src="img/decor/${esc(d.model)}.webp" alt="" loading="lazy" decoding="async" draggable="false" onerror="this.remove()"></span><span>${esc(d.label)}</span></button>`;
  const wallTile = () => `<button class="dtile ${wallPicking ? "on" : ""}" id="wallRm" aria-pressed="${wallPicking}" title="3D에서 철거할 벽을 눌러요">
      <span class="dimg"><img src="img/decor/wall-remove.webp" alt="" loading="lazy" decoding="async" draggable="false" onerror="this.remove()"></span><span>${wallPicking ? "벽 고르는 중" : "벽 제거"}</span></button>`;
  // 확장: 벽을 골라 옮기고(발코니를 방에 합치기) 높이를 바꾸고 창을 낸다. 그림 대신 평면 기호
  const moveTile = () => `<button class="dtile ${wallMove ? "on" : ""}" id="wallMv" aria-pressed="${!!wallMove}" title="벽을 골라 옮기거나 높이를 바꿔요 (발코니 확장)">
      <span class="dimg wm-ic"><svg viewBox="0 0 48 48" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M8 14h32M8 34h32" stroke-dasharray="3 4"/><path d="M8 24h32" stroke-width="5"/><path d="M24 30v10M20 36l4 4 4-4"/></svg></span><span>${wallMove ? "벽 고르는 중" : "확장·높이"}</span></button>`;
  // v2 가구 (furniture2.js): 가구·수납 칸 아래에 분류 칩 · 크기(S·M·L) · 형태별 타일. 타일을 누르면 고른 크기의 모델을 손에 든다
  const F2_TITLE = { furniture: "디자인 가구", storage: "디자인 수납" };
  const f2Pick = { cat: { furniture: "", storage: "" }, size: "m" };
  const f2SectionHtml = (g) => {
    const cats = categoriesOf(decorList.filter((d) => d.v2), g);
    if (!cats.length) return "";
    const cat = cats.some((c) => c.key === f2Pick.cat[g]) ? f2Pick.cat[g] : "";
    const vs = variantsOf(decorList.filter((d) => d.v2), { group: g, category: cat || null });
    const chip = (key, label) => `<button type="button" class="f2-chip${key === cat ? " on" : ""}" data-f2-cat="${esc(key)}" data-f2-group="${g}" aria-pressed="${key === cat}">${esc(label)}</button>`;
    const sizes = ["s", "m", "l"].map((s) => `<button type="button" data-f2-size="${s}" aria-pressed="${s === f2Pick.size}" title="${SIZE_LABEL[s]} 크기">${SIZE_LABEL[s]}</button>`).join("");
    const tiles = vs.map((v) => {
      const d = v.sizes[f2Pick.size] || v.sizes.m || Object.values(v.sizes)[0];
      const seat = d.v2.seatLabel ? ` · ${d.v2.seatLabel}` : "";
      return `<button class="dtile f2tile" data-decor="${esc(d.sku)}" draggable="true" title="${esc(`${d.label} ${SIZE_LABEL[d.v2.size]} · ${dimsText(d)}${seat}${d.v2.motions.length ? " · 문 열어 보기" : ""} 놓기`)}">
      <span class="dimg"><img src="${esc(v.thumb)}" alt="" loading="lazy" decoding="async" draggable="false" onerror="this.remove()"></span><span>${esc(d.label)}</span><small class="f2-dim">${SIZE_LABEL[d.v2.size]} · ${esc(dimsText(d))}${esc(seat)}</small></button>`;
    }).join("");
    return `<section class="dsec f2sec" data-f2="${g}"><h3>${esc(F2_TITLE[g])} <span class="f2-tag" title="사진을 참고해 만든 일반 가구예요. 치수·좌석 수는 기획 추정값이에요">사진 참고</span></h3>
      <div class="f2-bar"><div class="f2-cats" role="group" aria-label="분류">${chip("", "전체")}${cats.map((c) => chip(c.key, c.label)).join("")}</div>
      <div class="f2-size" role="group" aria-label="크기">${sizes}</div></div>
      <div class="dgrid">${tiles}</div></section>`;
  };
  function renderLibraryGroups(){
    const builtin=document.getElementById('builtinGroups'),furniture=document.getElementById('furnitureGroups');
    document.getElementById('builtinControls').hidden=libTab!=='builtin'||builtinGroup!=='appliances';
    libAside.dataset.builtinGroup=builtinGroup;
    for(const [box,show,groups,current,attr] of [[builtin,libTab==='builtin',BUILTIN_GROUPS,builtinGroup,'builtin'],[furniture,libTab==='furniture',FURNITURE_GROUPS,furnitureGroup,'furniture']]){
      box.hidden=!show;
      box.innerHTML=groups.map(([id,label])=>`<button type="button" role="tab" data-${attr}-group="${id}" aria-selected="${id===current}" class="${id===current?'on':''}">${label}</button>`).join('');
      box.querySelectorAll('button').forEach(b=>b.onclick=()=>{if(attr==='builtin')builtinGroup=b.dataset.builtinGroup;else furnitureGroup=b.dataset.furnitureGroup;saveUiState(pid,{builtinGroup,furnitureGroup});renderDecorLib();renderLib();});
    }
  }
  const arrangeCatalog = () => arrangeCatalogSections(libTab,{body:document.getElementById('catalogBody'),side:libAside.querySelector('.lib-side'),products:document.getElementById('lib'),decor:document.getElementById('decorLib'),lighting:document.getElementById('lightingLib'),curtain:document.getElementById('curtainLib')},catalogViewReady);
  // 담은 것: '설계에 담기'로 담은 가전. 놓기를 누르면 손에 들고, 놓은 것은 보기로 그 제품에 화면을 옮긴다
  const renderCart = (box) => {
    const placed=project?.scene_state.placements || [],rows=cartRows(inlineAppliances?.state().skus || [],placed);
    box.innerHTML=rows.length?`<ul class="cart-list" aria-label="담은 가전">${rows.map((r)=>{
      const v=familyOf(r.sku)?.variants.find((x)=>x.sku===r.sku) || {},done=r.placed>=r.want;
      return `<li class="cart-row${r.sku===armed?' armed':''}"><i class="cart-thumb" style="background:${esc(v.hex || '#fff')}">${v.thumb?`<img src="${esc(v.thumb)}" alt="" loading="lazy" draggable="false">`:''}</i>
        <span class="cart-nm"><b>${esc(nameOf(r.sku))}</b><small>${r.placed?`${r.placed}/${r.want}대 놓음`:`${r.want}대 · 아직 안 놓음`}</small></span>
        <span class="cart-act">${r.placed?`<button class="ghost small" data-cart-see="${esc(r.sku)}">보기</button>`:''}${cabHostKind(prodOf(r.sku))&&cabPresets?`<button class="ghost small" data-cart-cab="${esc(r.sku)}" title="이 제품 크기에 맞춘 맞춤장을 만들어요">맞춤장</button>`:''}<button class="${done?'ghost':'primary'} small" data-cart-place="${esc(r.sku)}">${done?'하나 더 놓기':'놓기'}</button></span></li>`;
    }).join('')}</ul>`
      :`<p class="cart-empty" title="LG 가전 카드에서 '설계에 담기'를 누르면 여기에 모여요">담은 가전이 없어요</p><button class="ghost small" data-cart-go>LG 가전 보기</button>`;
    box.querySelectorAll('[data-cart-place]').forEach((b)=>(b.onclick=()=>{startPlace(b.dataset.cartPlace);openLib(false);}));
    box.querySelectorAll('[data-cart-cab]').forEach((b)=>(b.onclick=()=>{openLib(false);cabForProduct(prodOf(b.dataset.cartCab));}));
    box.querySelectorAll('[data-cart-see]').forEach((b)=>(b.onclick=()=>{
      const x=placed.filter((q)=>q.sku===b.dataset.cartSee).at(-1);if(!x)return;
      selPl=x.placement_id;selObj=null;viewer.lookAt?.(x.center_xz);setTab('sel');renderInspector();draw();
    }));
    box.querySelector('[data-cart-go]')?.addEventListener('click',()=>setLibTab('lg',{reveal:true}));
  };
  const syncCartTab = () => { const b=document.querySelector('#catalogDesignEntry [data-tab="cart"]'),n=inlineAppliances?.state().skus.length || 0; if(b)b.textContent=n?`담은 것 ${n}`:'담은 것'; syncMineTab(); }; // 옆 '내 짐' 단추 숫자도 같이
  // ---- 내 짐 (belongings.js): 스캔에서 찾은 가구·가전, 보유 가전, 치수로 만든 모의 가전을 모아 다른 집에도 놓는다 ----
  // 로그인하면 계정에, 아니면 이 브라우저에 둔다. 로그인하면 이 브라우저에 담아 둔 것을 계정으로 옮기고 브라우저 쪽은 비운다
  // (같은 브라우저를 다른 사람이 써도 짐이 남의 계정으로 섞이지 않게). 놓기는 다른 가구처럼 startPlace: 마우스를 따라오다 누르면 놓인다
  // 든 것이 내 짐이면 armedMine = {id, label, size_m, sku}: 짐 크기 그대로 따라오고, 놓으면 어떤 짐인지 남긴다 (변수는 armed 옆에)
  function heldMine(sku) { return armedMine && armedMine.sku === sku ? armedMine : null; }
  function syncMineTab() { const b = document.querySelector('#catalogDesignEntry [data-tab="mine"]'); if (b) b.textContent = mineItems.length ? `내 짐 ${mineItems.length}` : "내 짐"; }
  const mineSave = async (items) => {
    const before = mineItems;
    mineItems = items;
    syncMineTab(); if (libTab === "mine") renderDecorLib();
    if (!currentUser()) { saveLocal(undefined, items); return; }
    try { await put("/api/me/belongings", { items }); }
    catch (e) { mineItems = before; syncMineTab(); if (libTab === "mine") renderDecorLib(); toast(`내 짐을 저장하지 못했어요. 잠시 뒤 다시 해 주세요 (${e.message})`, true); }
  };
  const mineLoad = async () => {
    if (!currentUser()) mineItems = loadLocal();
    else {
      try {
        const got = (await api("/api/me/belongings")).items || [], guest = loadLocal();
        mineItems = mergeItems(got, guest);
        if (guest.length) { await put("/api/me/belongings", { items: mineItems }); saveLocal(undefined, []); } // 로그인 전에 담은 것도 계정으로
      } catch { /* 계정 목록을 못 읽으면 지금 목록 그대로 둔다 */ }
    }
    if (!studio.isConnected) return;
    syncMineTab(); if (libTab === "mine") renderDecorLib();
  };
  mineLoad();
  cleanup.push(onAuth(() => { if (studio.isConnected) mineLoad(); }));
  const mineHome = () => ({ pid, home: project?.name || "" });
  // 짐 앞모습 비율 (폭 × 높이)을 같은 축척으로: 냉장고는 길쭉하게, 식탁은 납작하게 보인다
  function mineBox(s) { const k = 36 / Math.max(2, s[0], s[1]); return `<i class="mine-box" aria-hidden="true"><b style="width:${Math.max(4, Math.round(s[0] * k))}px;height:${Math.max(3, Math.round(s[1] * k))}px"></b></i>`; }
  const placeMine = (item) => {
    const sku = skuOf(item);
    if (!decorOf(sku)) { toast("이 짐 모양을 아직 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요", true); return; }
    openLib(false);
    startPlace(sku, { id: item.id, label: item.label, size_m: [...item.size_m], sku }); // 다른 가구와 같은 길: PC는 마우스를 따라오다 누르면 놓인다
    if (armed === sku) setHint(`${item.label}${eul(item.label)} 놓을 곳을 누르세요 · R 회전 · Esc 취소`);
  };
  function renderMine(box) {
    const MINE_NOTE = { scan: "스캔한 자리", away: "치움", placed: "이 집에 놓음" };
    if (!project || !room) { box.innerHTML = `<p class="cart-empty">집을 불러오는 중이에요</p>`; return; }
    const ss = project.scene_state, hidden = ss.hidden_objects || [];
    const rows = mineRows(mineItems, { pid, placements: ss.placements, hidden });
    const scans = scanCandidates(room.objects, { pid, items: mineItems, hidden, joined: (room.joined_groups || []).flatMap((g) => g.object_ids || []) }), owned = ownedCandidates(homeInfo?.owned || [], { pid, items: mineItems });
    const fresh = [...scans.filter((c) => !c.taken), ...owned.filter((c) => !c.taken)];
    const from = (it) => (it.kind === "custom" ? "직접 만듦" : it.from?.pid === pid ? "이 집" : it.from?.home ? `${it.from.home}에서` : "다른 집에서");
    const act = (r) => {
      const id = esc(r.item.id);
      if (r.state === "scan") return `<button class="ghost small" data-mine-away="${id}" title="이 집에서 치워요. 짐 목록에는 남아요">치우기</button>`;
      if (r.state === "placed") return `<button class="ghost small" data-mine-see="${id}">보기</button><button class="ghost small" data-mine-away="${id}" title="이 집에서 빼요. 짐 목록에는 남아요">치우기</button>`;
      return `${r.state === "away" ? `<button class="ghost small" data-mine-back="${id}" title="스캔한 자리로 되돌려요">제자리</button>` : ""}<button class="primary small" data-mine-place="${id}" title="마우스를 따라오다 누르는 곳에 놓여요">놓기</button>`;
    };
    const head = (t, n, tip, extra = "") => `<div class="mine-head"><h3 title="${esc(tip)}">${t} <span class="count">${n}</span></h3>${extra}</div>`;
    box.innerHTML = `<section class="mine" aria-label="내 짐">
      ${head("내 짐", mineItems.length, currentUser() ? "담은 가구·가전이에요. 계정에 저장돼서 다른 집을 열어도 그대로 있어요" : "담은 가구·가전이에요. 로그인하지 않으면 이 브라우저에만 저장돼요")}
      ${rows.length ? `<ul class="cart-list" aria-label="내 짐 목록">${rows.map((r) => `<li class="cart-row mine-row${heldMine(skuOf(r.item))?.id === r.item.id ? " armed" : ""}">${mineBox(r.item.size_m)}
        <span class="cart-nm"><b>${esc(r.item.label)}</b><small>${sizeText(r.item.size_m)} · ${esc(MINE_NOTE[r.state] || from(r.item))}</small></span>
        <span class="cart-act">${act(r)}<button class="ghost small mine-x" data-mine-drop="${esc(r.item.id)}" title="내 짐에서 빼기" aria-label="${esc(r.item.label)} 내 짐에서 빼기">✕</button></span></li>`).join("")}</ul>`
        : `<p class="cart-empty">아직 담은 짐이 없어요</p>`}
      ${scans.length || owned.length ? head("이 집에서 찾은 것", fresh.length, "스캔에서 찾은 가구·가전과 우리 집 정보에 적은 보유 가전이에요. 담으면 다른 집에도 놓을 수 있어요",
        fresh.length > 1 ? `<button class="ghost small" data-mine-all>모두 담기</button>` : "") : ""}
      ${fresh.length ? `<ul class="cart-list" aria-label="담을 수 있는 것">${fresh.map((c) => `<li class="cart-row">${mineBox(c.size_m)}
        <span class="cart-nm"><b>${esc(c.label)}</b><small>${sizeText(c.size_m)} · ${c.owned_id ? "보유 가전" : c.hidden ? "치움" : "스캔"}</small></span>
        <span class="cart-act"><button class="ghost small" data-mine-take="${esc(c.object_id || c.owned_id)}" data-mine-src="${c.owned_id ? "owned" : "scan"}">담기</button></span></li>`).join("")}</ul>`
        : scans.length || owned.length ? `<p class="cart-empty">이 집 물건은 모두 담았어요</p>` : ""}
      <details class="mine-new"><summary title="사려는 다른 회사 가전처럼 모델이 없는 것도 치수만 넣으면 만들어요">모의 가전 만들기</summary>
        <form class="mine-form" novalidate>
          <label class="mine-f mine-wide">종류<select name="kind">${CUSTOM_KINDS.map((k) => `<option value="${k.key}">${esc(k.label)}</option>`).join("")}</select></label>
          <label class="mine-f mine-wide">이름<input name="label" maxlength="40" placeholder="비우면 종류 이름" autocomplete="off"></label>
          ${[["w", "가로"], ["h", "높이"], ["d", "깊이"]].map(([k, t]) => `<label class="mine-f">${t}<span class="won-in"><input name="${k}" inputmode="numeric" autocomplete="off" aria-label="${t} (mm)"><i>mm</i></span></label>`).join("")}
          <p class="mine-err" role="alert" hidden></p>
          <div class="mine-go"><button type="submit" class="ghost small" value="keep">만들기</button><button type="submit" class="primary small" value="place">만들고 놓기</button></div>
        </form></details>
    </section>`;
    const find = (id) => mineItems.find((x) => x.id === id);
    box.querySelectorAll("[data-mine-place]").forEach((b) => (b.onclick = () => { const it = find(b.dataset.minePlace); if (it) placeMine(it); }));
    box.querySelectorAll("[data-mine-see]").forEach((b) => (b.onclick = () => {
      const x = ss.placements.find((q) => q.mine_id === b.dataset.mineSee); if (!x) return;
      selPl = x.placement_id; selObj = null; viewer.lookAt?.(x.center_xz); setTab("sel"); renderInspector(); draw();
    }));
    box.querySelectorAll("[data-mine-away]").forEach((b) => (b.onclick = guard(async () => {
      const it = find(b.dataset.mineAway); if (!it) return;
      b.disabled = true;
      const pl = ss.placements.filter((q) => q.mine_id === it.id);
      if (pl.length) { // 이 집에 놓은 짐: 빼기 (되돌리기로 다시 놓인다)
        for (const x of pl) { rememberRemoval(x.placement_id); await api(`/api/projects/${pid}/placements/${x.placement_id}`, { method: "DELETE" }); if (selPl === x.placement_id) selPl = null; }
      } else { // 이 집 스캔 물건: 숨기기 (가구 치우기와 같다)
        remember({ kind: "objShow", id: it.from.object_id });
        await put(`/api/projects/${pid}/objects/${it.from.object_id}/hidden`, { hidden: true });
        if (selObj === it.from.object_id) selObj = null;
      }
      toast(`${it.label}${eul(it.label)} 치웠어요. 내 짐에는 남아 있어요`);
      await refresh(true);
    })));
    box.querySelectorAll("[data-mine-back]").forEach((b) => (b.onclick = guard(async () => {
      const it = find(b.dataset.mineBack); if (!it?.from?.object_id) return;
      b.disabled = true;
      remember({ kind: "objHide", id: it.from.object_id });
      await put(`/api/projects/${pid}/objects/${it.from.object_id}/hidden`, { hidden: false });
      await refresh(true);
    })));
    box.querySelectorAll("[data-mine-drop]").forEach((b) => (b.onclick = () => {
      const it = find(b.dataset.mineDrop); if (!it) return;
      if (!confirm(`'${it.label}'${eul(it.label)} 내 짐에서 뺄까요? 집에 놓은 것은 그대로 있어요`)) return;
      mineSave(mineItems.filter((x) => x.id !== it.id));
    }));
    const take = (c) => (c.owned_id ? itemFromOwned(c, mineHome()) : itemFromScan(c, mineHome()));
    box.querySelectorAll("[data-mine-take]").forEach((b) => (b.onclick = () => {
      const c = (b.dataset.mineSrc === "owned" ? owned.find((x) => x.owned_id === b.dataset.mineTake) : scans.find((x) => x.object_id === b.dataset.mineTake));
      if (c) { mineSave([...mineItems, take(c)]); toast(`${c.label}${eul(c.label)} 내 짐에 담았어요`); }
    }));
    box.querySelector("[data-mine-all]")?.addEventListener("click", () => { mineSave([...mineItems, ...fresh.map(take)]); toast(`${fresh.length}개를 내 짐에 담았어요`); });
    const form = box.querySelector(".mine-form");
    form.onkeydown = (e) => e.stopPropagation(); // 치수를 적는 동안 R·Delete 같은 편집 단축키가 돌지 않게
    form.onsubmit = (e) => {
      e.preventDefault();
      const f = new FormData(form), r = customItem({ kind: f.get("kind"), label: f.get("label"), w: f.get("w"), h: f.get("h"), d: f.get("d") });
      const err = form.querySelector(".mine-err");
      if (!r.ok) { err.textContent = r.error; err.hidden = false; return; } // 적은 값은 그대로 두고 틀린 것만 알린다
      mineSave([...mineItems, r.item]);
      toast(`${r.item.label}${eul(r.item.label)} 만들었어요 (${sizeText(r.item.size_m)})`);
      if (e.submitter?.value === "place") placeMine(r.item);
    };
  }
  function renderDecorLib() {
    const box = document.getElementById("decorLib");
    syncCartTab();
    const finishEntry=document.getElementById('allFinishEntry');if(finishEntry){finishEntry.hidden=libTab!=='all';finishEntry.querySelector('button').onclick=()=>setLibTab('finish',{reveal:true});}
    renderLibraryGroups();
    arrangeCatalog();
    document.getElementById('lightingLib').hidden=!['all','decor'].includes(libTab);
    document.getElementById('curtainLib').hidden=!['all','decor'].includes(libTab)||(libTab==='decor'&&!!decorPick&&decorPick!=='curtain'&&!curtains?.selected()); // 고른 커튼 편집 칸은 분류와 상관없이 보인다
    renderDesignEntry();
    if (libTab === "finish") { renderFinishes(); return; }
    if (libTab === "cart") { renderCart(box); return; }
    if (libTab === "mine") { renderMine(box); return; }
    syncLightView();
    const groups = libTab === "all" ? [...SECTION.filter(([g])=>['furniture','storage'].includes(g)),...SECTION.filter(([g])=>!['furniture','storage'].includes(g))] : libTab === "furniture" ? SECTION.filter(([g])=>['furniture','storage'].includes(g)&&(furnitureGroup==='all'||furnitureGroup===g)) : SECTION.filter(([g]) => g === libTab && !(g === "decor" && decorPick && decorPick !== "items"));
    const legacyBuiltins=decorList.filter(d=>decorLibraryGroup(d)==='builtin'&&d.listed!==false&&!d.v2).map(tileHtml).join('');
    const builtinFurniture=legacyBuiltins?`<section class="dsec"><h3>빌트인 가구 · 기본 모델</h3><div class="dgrid">${legacyBuiltins}</div></section>`:'';
    const kitchenHtml = libTab === "builtin" && builtinGroup !== 'appliances' ? kitchenLibHtml(cabInfo.kinds,builtinGroup)+(builtinGroup==='furniture'?builtinFurniture:'') : libTab === "all" ? kitchenLibHtml(cabInfo.kinds)+builtinFurniture : "";
    box.innerHTML = libTab === "lg" ? "" : libTab === "builtin" ? kitchenHtml : (libTab === "all" ? kitchenHtml : "") + groups.map(([g, title]) => {
      const items = decorList.filter((d) => decorLibraryGroup(d) === g && d.listed !== false && !d.v2);
      const tiles = (g === "structure" ? [items.find((d) => d.sku === "decor:wall")].filter(Boolean).map(tileHtml).join("") + wallTile() + moveTile() + items.filter((d) => d.sku !== "decor:wall").map(tileHtml).join("") : items.map(tileHtml).join(""));
      const design=F2_TITLE[g]?f2SectionHtml(g):'';
      if(libTab==='all'&&!tiles&&!design)return '';
      return (tiles||libTab!=='all'?`<section class="dsec"><h3>${esc(title)}</h3><div class="dgrid">${tiles}</div></section>`:'') + design;
    }).join("");
    box.querySelectorAll("[data-f2-cat]").forEach((b) => (b.onclick = () => { f2Pick.cat[b.dataset.f2Group] = b.dataset.f2Cat; renderDecorLib(); }));
    box.querySelectorAll("[data-f2-size]").forEach((b) => (b.onclick = () => { f2Pick.size = b.dataset.f2Size; renderDecorLib(); }));
    box.querySelectorAll("[data-decor]").forEach((b) => {
      b.classList.toggle("on", b.dataset.decor === "decor:wall" ? !!wallDraw : b.dataset.decor === armed);
      b.onclick = () => {
        if (wallPicking) setWallPick(false);
        if (wallMove) moveWallHandlers.set?.(false);
        openLib(false);
        if (b.dataset.decor === "decor:wall") { setWallDraw(!wallDraw); return; } // 벽은 바닥에 직접 그린다
        endCabPick(null);
        if (!b.closest("[data-cab-keep]")) { cabSku = null; cabFit = null; }
        const ck = cabKindOf(b.dataset.decor);
        if (ck && cabKind(ck)?.host?.length && !b.closest("[data-cab-keep]")) { pickForCab(b.dataset.decor, b); return; } // 가전 장: 넣을 제품부터
        startPlace(b.dataset.decor);
      };
      b.ondragstart = (e) => e.dataTransfer.setData("text/sku", b.dataset.decor);
    });
    const wr = document.getElementById("wallRm");
    if (wr) wr.onclick = () => { openLib(false); if (wallDraw) setWallDraw(false); if (wallMove) moveWallHandlers.set?.(false); setWallPick(!wallPicking); };
    const wm = document.getElementById("wallMv");
    if (wm) wm.onclick = () => { openLib(false); moveWallHandlers.set?.(!wallMove); };
    box.querySelector("[data-go]")?.addEventListener("click", () => setLibTab("lg"));
  }
  let benefitMeta = null;
  const setLibTab = (t, {reveal=false}={}) => {
    ({tab:t,furnitureGroup,builtinGroup}=libraryLocation({libTab:t,furnitureGroup,builtinGroup}));
    const changed=libTab!==t;
    if(!['all','decor'].includes(t)&&(selectedLightId||lightArm||lightRealState))lighting?.select(null);
    if(!['all','decor'].includes(t)&&(curtains?.selected()||curtainArm))curtains?.select(null);
    libTab = t;
    libAside.dataset.tab = t;
    document.querySelectorAll("#libTabs [data-tab], #catalogDesignEntry [data-tab]").forEach((b) => { const on = b.dataset.tab === t; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
    saveUiState(pid, { libTab: t, furnitureGroup, builtinGroup });
    renderDecorLib();
    renderLib();
    if(changed){const body=libAside.querySelector?.('.catalog-body');if(body)body.scrollTop=0;}
    if(t==='builtin'||reveal){libAside.scrollTop=0;openLib(true);}
    markPaintRoom(); // 벽지 탭을 떠나면 방 테두리를 지운다
    if (t === "lg") syncCatsMore(); // 탭이 가려져 있을 때는 칩 높이를 잴 수 없다
  };
  document.querySelectorAll("#libTabs [data-tab], #catalogDesignEntry [data-tab]").forEach((b) => (b.onclick = () => setLibTab(b.dataset.tab,{reveal:true})));
  // 고른 꾸미기 가구: 위치·회전·크기 조절·주변 간격만 (가격·출처 같은 제품 정보는 없다)
  const LONG = new Set(["decor:wall", "decor:partition"]); // 길이만 바꾸는 것
  // 먼저 이 공간을 어떤 용도로 쓸지 묻고, 그 용도에 맞는 가전 종류부터 보여 준다 (카탈로그 zone_fit 기준)
  const ORDER = CATEGORY_GROUP.flatMap(([, , cs]) => cs);
  const rank = (c) => (ORDER.indexOf(c) < 0 ? 999 : ORDER.indexOf(c));
  const catsFor = (pu) => [...new Set(catalog.filter((p) => (p.demo_only || (p.listed !== false && (!catalog.some((x) => x.sale_status) || p.sale_status === "ACTIVE" || p.sale_status === "SOLD_OUT"))) && (!pu || (p.zone_fit || []).includes(pu))).map((p) => p.category))].sort((a, b) => rank(a) - rank(b));
  // 대분류(grp)와 품목(cat)은 늘 같은 쪽을 가리킨다: 다른 대분류의 품목을 고르면 대분류도 따라간다 (filters.js)
  let grp = "";
  ({ grp, cat } = scopeRestore({ grp: saved.grp, cat }, CATEGORY_GROUP)); // "": 대분류를 안 골랐으면 전체
  let sel = saved.sel && typeof saved.sel === "object" ? saved.sel : {};
  if (!catsFor("").includes(cat)) cat = "";
  const inGrp = (c) => !grp || catGroupOf(c, CATEGORY_GROUP) === grp;
  const inScope = (c) => (cat ? c === cat : inGrp(c));
  const setScope = (patch) => {
    const next = scopeAfter({ grp, cat }, patch, CATEGORY_GROUP);
    if (next.grp !== grp) catsOpen = false;
    if (next.grp !== grp || next.cat !== cat) sel = sel.install ? { install: sel.install } : {};
    ({ grp, cat } = next);
    saveUiState(pid, { grp, cat, sel });
    renderCats(); renderLib();
  };
  const renderCats = () => {
    // 대분류 타일: 다시 누르면 전체로. 파는 품목이 하나도 없는 분류는 누를 수 없다
    const sold = catsFor("");
    const gp = document.getElementById("grpPick");
    gp.innerHTML = `<div class="grp-grid" role="group" aria-label="가전 대분류">${CATEGORY_GROUP.map(([k, label, cs]) => `<button class="grp ${grp === k ? "on" : ""}" data-grp="${k}" aria-pressed="${grp === k}" ${cs.some((c) => sold.includes(c)) ? "" : "disabled"}>${GRP_ICON[k] || ""}<b>${esc(label)}</b></button>`).join("")}</div>`;
    gp.querySelectorAll("[data-grp]").forEach((b) => (b.onclick = () => setScope({ grp: grp === b.dataset.grp ? "" : b.dataset.grp })));
    document.getElementById("catRow").hidden = !grp;
    const inG = sold.filter(inGrp);
    document.getElementById("cats").innerHTML = (grp ? `<button class="chip ${cat ? "" : "on"}" data-cat="" aria-pressed="${!cat}">전체</button>` : "") + inG.map((c) => `<button class="chip ${cat === c ? "on" : ""}" data-cat="${esc(c)}" aria-pressed="${cat === c}">${esc(CATEGORY[c] || c)}</button>`).join("");
    document.querySelectorAll("#cats [data-cat]").forEach((b) => (b.onclick = () => setScope({ cat: cat === b.dataset.cat ? "" : b.dataset.cat })));
    syncCatsMore();
  };
  // 품목이 많으면 두 줄만 보이고 나머지는 '품목 더 보기'로 (고른 품목이 가려져 있으면 펼쳐 둔다)
  let catsOpen = false;
  const syncCatsMore = () => {
    const box = document.getElementById("cats"), more = document.getElementById("catsMore");
    const on = box.querySelector(".chip.on");
    box.classList.remove("clip");
    const tall = box.scrollHeight > CATS_CLIP_PX + 8;
    if (on && on.offsetTop - box.offsetTop > CATS_CLIP_PX - 8) catsOpen = true;
    box.classList.toggle("clip", tall && !catsOpen);
    more.hidden = !tall;
    more.textContent = catsOpen ? "품목 접기" : "품목 더 보기";
    more.setAttribute("aria-expanded", catsOpen);
  };
  document.getElementById("catsMore").onclick = () => { catsOpen = !catsOpen; syncCatsMore(); };
  // 같은 모델의 색·재질 다른 SKU는 한 줄로 묶고, 색·재질은 동그라미로 고른다
  const families = await api("/api/catalog/families");
  // 할인 시트 기준 시각·카드 결제일 할인 조건 (제품별 할인은 각 제품의 benefit). 못 받아도 판매가는 그대로 보인다
  benefitMeta = await api("/api/catalog/benefits").catch(() => null);
  if (!studio.isConnected) return;
  const placedVariant = (sku) => placedCatalog.get(sku)?.family.variants[0];
  const familyOf = (sku) => families.find((f) => f.variants.some((v) => v.sku === sku)) || placedCatalog.get(sku)?.family;
  const onTops = new Set(families.flatMap((f) => f.variants.filter((v) => v.tabletop).map((v) => v.sku)));
  tabletop = (sku) => onTops.has(sku) || placedVariant(sku)?.tabletop === true; // 가구 위에 올려 둘 수 있는 가전 (서버가 정한다)
  const mounts = new Map(families.flatMap((f) => f.variants.filter((v) => v.mount).map((v) => [v.sku, v.mount])));
  mountOf = (sku) => mounts.get(sku) || placedVariant(sku)?.mount || null;
  const slots = new Set(families.flatMap((f) => f.variants.filter((v) => v.slot).map((v) => v.sku)));
  slotOf = (sku) => slots.has(sku) || placedVariant(sku)?.slot === true;
  const pick = saved.pick&&typeof saved.pick==='object'?{...saved.pick}:{}; // 카드를 직접 고른 대표 SKU. 필터 결과와 설계 선택을 구분한다.
  function rememberCatalogModel(sku){const f=familyOf(sku);if(f){pick[f.family_id]=sku;saveUiState(pid,{pick:{...pick}});}}
  const finishLabel = (v) => [v.color, v.material].filter(Boolean).join(" · ");
  // 목록 카드의 색 동그라미는 색마다 하나만
  // 색 점은 LGE.COM에 색 이름이 있는 것만 (hex_approx는 3D 근사색이라 색상 표시로 쓰지 않는다)
  const colorDots = (f) => f.variants.filter((x, i, a) => x.color && a.findIndex((y) => y.color === x.color && y.hex === x.hex) === i);
  // 단계별 옵션 필터: 종류를 고르면 설치 방식 → 종류 → 도어 수 → 용량 → … → 색상 순으로 좁힌다 (options.js)
  const inRange = (val, r) => { if (!r) return true; if (!val) return false; const [a, b] = r.split("-").map(Number); return val >= a && val <= b; };
  ["fW", "fH", "sortBy"].forEach((id) => { const el = document.getElementById(id); if (el) el.onchange = () => renderLib(); });
  // 지금 LGE.COM에서 파는 제품만 고를 수 있다 (판매중·일시품절). 비매품과 판매 여부를 확인 못 한 제품은 목록에 넣지 않는다
  // (API 서버가 아직 판매 여부를 안 주는 옛 버전이면 전부 보여 준다)
  const saleKnown = families.some((f) => f.variants.some((v) => v.sale_status));
  // 내놓는 모델(listed)만: 지금은 전달받은 3D 모델이 있는 제품만 목록에 나온다 (서버 data/catalog/lineup.json)
  const sellable = (v) => (v.listed !== false && (!saleKnown || v.sale_status === "ACTIVE" || v.sale_status === "SOLD_OUT"));
  const shop = families.map((f) => (f.demo_only ? f : { ...f, variants: f.variants.filter(sellable) })).filter((f) => f.variants.length);
  const stepsHtml = (steps) => steps.map((st) => `<li class="step ${st.picked ? "done" : ""}"><span class="step-l">${esc(st.label)}</span>
      <div class="chips">${st.values.map((v) => `<button class="chip ${st.picked === v.label ? "on" : ""}" data-step="${esc(st.key)}" data-val="${esc(v.label)}" aria-pressed="${st.picked === v.label}">${esc(v.label)} <i>${v.count}</i></button>`).join("")}</div></li>`).join("");
  const pickStep = (key, val) => {
    if (sel[key] === val) delete sel[key]; else sel[key] = val;
    saveUiState(pid, { sel });
    renderLib();
  };
  // 설치 방식(빌트인·일반)은 둘 중 하나를 고르는 버튼으로 늘 보이게, 나머지 옵션은 상세 필터 안에
  const renderInstall = (variants) => {
    const n = installCounts(variants), box = document.getElementById("installSeg");
    box.innerHTML = ["빌트인", "일반"].map((k) => `<button data-install="${k}" aria-pressed="${sel.install === k}" class="${sel.install === k ? "on" : ""}" ${n[k] || sel.install === k ? "" : "disabled"}>${k} <span class="n">(${n[k].toLocaleString("ko-KR")})</span></button>`).join("");
    box.querySelectorAll("[data-install]").forEach((b) => (b.onclick = () => pickStep("install", b.dataset.install)));
  };
  const renderSteps = (steps) => {
    const rest = steps.filter((st) => st.key !== "install");
    document.getElementById("steps").innerHTML = stepsHtml(rest);
    document.querySelectorAll("#steps [data-step]").forEach((b) => (b.onclick = () => pickStep(b.dataset.step, b.dataset.val)));
  };
  // 이 집에 들어가는 제품: 지금 목록 앞쪽 후보를 서버가 벽을 따라 놓아 보고(find_spot) 들어가는 것만 3개
  let recSkus = new Set(), suggItems = [], suggKey = "", suggTimer = 0, suggPool = [], suggReady = false;
  const isRec = (f) => f.variants.some((v) => recSkus.has(v.sku));
  const SUGG_POOL = 30, SUGG_WAIT_MS = 1200; // 연달아 놓는 동안에는 기다렸다가 한 번만
  const renderSugg = () => {
    if (!studio.isConnected) return;
    const box = document.getElementById("sugg");
    if (!box) return;
    box.hidden = !suggReady;
    // 들어가는 제품이 없으면 "없어요"로 끝내지 않고 다음에 볼 종류를 바로 고르게 한다
    const nextCats = catsFor("").filter((c) => c !== cat).slice(0, 3);
    box.innerHTML = suggItems.length ? `<div class="sugg-head"><h3>이 집에 들어가는 제품</h3><button class="ghost small" id="askBot">하우니에게 묻기</button></div>
      <ul>${suggItems.map((it) => {
        const f = familyOf(it.sku), v = f?.variants.find((x) => x.sku === it.sku) || {};
        return `<li><div class="sugg-card"><button class="sugg-main" data-sugg="${esc(it.sku)}" title="${esc(f?.name || it.sku)} 상세 보기">
          <span class="ph" style="background-color:${esc(v.hex || "#fff")}">${v.thumb ? `<img src="${esc(v.thumb)}" alt="" loading="lazy">` : ""}</span>
          <span class="nm">${esc(f?.name || it.sku)}</span>${typeof v.price_krw === "number" ? `<span class="vv">${v.price_krw.toLocaleString("ko-KR")}원</span>` : ""}</button>
          <button class="small sugg-place" data-splace="${esc(it.sku)}" aria-label="${esc(f?.name || it.sku)} 공간에 배치하기">배치</button></div></li>`;
      }).join("")}</ul>`
      : `<div class="sugg-head"><h3>현재 공간에 어울리는 제품을 찾아보세요</h3></div>
        <p class="sugg-empty">${cat ? `지금 고른 ${esc(CATEGORY[cat] || cat)} 중에는 이 집 벽에 들어가는 제품이 없어요.` : "이 집 벽을 따라 놓아 볼 제품을 골라 주세요."}</p>
        <div class="chips">${nextCats.map((c) => `<button class="chip" data-scat="${esc(c)}">${esc(CATEGORY[c] || c)} 추천 보기</button>`).join("")}
          <button class="chip" id="askBot">하우니에게 묻기</button></div>`;
    box.querySelectorAll("[data-sugg]").forEach((b) => (b.onclick = () => openDetail(b.dataset.sugg)));
    box.querySelectorAll("[data-splace]").forEach((b) => (b.onclick = () => { startPlace(b.dataset.splace); openLib(false); }));
    box.querySelectorAll("[data-scat]").forEach((b) => (b.onclick = () => setScope({ cat: b.dataset.scat })));
    box.querySelector("#askBot")?.addEventListener("click", () => openBot(true));
  };
  const scheduleSuggest = () => {
    if (!studio.isConnected || !project) return;
    // 추천은 LG 가전 자리만 본다. 가구·가벽을 놓거나 옮길 때마다 다시 계산하면 서버가 몇 초씩 막혀 버벅인다
    const key = JSON.stringify([suggPool, lgOnly(project.scene_state.placements).map((x) => x.placement_id), project.scene_state.hidden_objects]);
    if (key === suggKey) return;
    suggKey = key;
    clearTimeout(suggTimer);
    suggTimer = setTimeout(async () => {
      let got = [];
      try { got = suggPool.length ? (await post(`/api/projects/${pid}/suggest`, { skus: suggPool, limit: 3 })).items : []; }
      catch { got = []; } // 옛 API 서버면 줄을 숨긴다
      if (!studio.isConnected || suggKey !== key) return;
      suggItems = got; suggReady = true;
      const next = new Set(got.map((x) => x.sku)), changed = next.size !== recSkus.size || [...next].some((x) => !recSkus.has(x));
      recSkus = next;
      renderSugg();
      if (changed) renderLib();
    }, SUGG_WAIT_MS);
  };
  // ---- 필터 상태: 적용된 조건은 목록 위 칩으로 보여 주고, ×로 하나씩 뺀다 ----
  const qEl = document.getElementById("q"), fWEl = document.getElementById("fW"), fHEl = document.getElementById("fH");
  const filterBox = document.getElementById("filterBox");
  const filterState = () => ({ cat, sel, budget, fW: fWEl.value, fH: fHEl.value, q: qEl.value.trim() });
  const setFilterState = (st) => {
    const catChanged = st.cat !== cat;
    ({ grp, cat } = scopeAfter({ grp, cat }, { cat: st.cat }, CATEGORY_GROUP));
    sel = st.sel; budget = st.budget; fWEl.value = st.fW; fHEl.value = st.fH; qEl.value = st.q;
    saveUiState(pid, { grp, cat, sel });
    if (catChanged) renderCats();
    renderLib();
  };
  const renderApplied = () => {
    const chips = appliedFilters(filterState(), { cat: CATEGORY }), box = document.getElementById("applied");
    box.hidden = !chips.length;
    box.innerHTML = chips.map((c) => `<button class="fchip" data-clear="${esc(c.key)}" aria-label="${esc(c.label)} 조건 빼기"><span>${esc(c.label)}</span><i aria-hidden="true">×</i></button>`).join("");
    box.querySelectorAll("[data-clear]").forEach((b) => (b.onclick = () => setFilterState(clearFilter(filterState(), b.dataset.clear))));
    const n = chips.length, fn = document.getElementById("filterN"), dn = detailCount(filterState()), fo = document.getElementById("filterOn");
    fn.hidden = !n; fn.textContent = n;
    fo.hidden = !dn; fo.textContent = `${dn}개 적용`;
    const applyBtn = document.getElementById("applyFilter");
    const resetBtn = document.getElementById("resetFilter");
    if (applyBtn) applyBtn.textContent = n ? `적용하기 (${n})` : "적용하기";
    if (resetBtn) resetBtn.disabled = !n;
  };
  const resetFilterBtn = document.getElementById("resetFilter");
  if (resetFilterBtn) resetFilterBtn.onclick = () => setFilterState({ cat: "", sel: {}, budget: null, fW: "", fH: "", q: "" });
  // 적용하기: 필터 칸을 접고 고른 조건의 제품 목록을 바로 보여 준다 (조건은 고르는 대로 이미 반영돼 있다)
  const openFilter = (on) => { filterBox.open = on; saveUiState(pid, { filterOpen: on }); };
  const applyFilterBtn = document.getElementById("applyFilter");
  if (applyFilterBtn) applyFilterBtn.onclick = () => {
    openFilter(false);
    libAside.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  filterBox.addEventListener("toggle", () => { saveUiState(pid, { filterOpen: filterBox.open }); if (filterBox.open) syncCatsMore(); });
  if (saved.filterOpen === true) filterBox.open = true; // 처음에는 접어 둔다: 제품이 먼저 보이게
  // ---- 가격 범위: 지금 보이는 종류(예: 냉장고)의 실제 가격 범위 안에서 손잡이 두 개나 금액 입력으로 예산을 맞춘다 ----
  let budget = null, budgetScope = "", scale = null; // budget: {lo, hi} (원), 범위 전체면 null. scale: 눈금 {lo, hi, step, open}
  const pLo = document.getElementById("pLo"), pHi = document.getElementById("pHi"), pLoIn = document.getElementById("pLoIn"), pHiIn = document.getElementById("pHiIn");
  const rail = document.getElementById("budgetRail");
  const man = (v) => Math.round(v / 1e4).toLocaleString("ko-KR");
  const pricesOf = (f) => f.variants.filter((v) => typeof v.price_krw === "number" && (f.demo_only || sellable(v))).map((v) => v.price_krw);
  const paintBudget = () => {
    const lo = +pLo.value, hi = +pHi.value, span = scale.hi - scale.lo || 1;
    rail.style.setProperty("--a", (lo - scale.lo) / span);
    rail.style.setProperty("--b", (hi - scale.lo) / span);
    if (document.activeElement !== pLoIn) pLoIn.value = man(lo);
    if (document.activeElement !== pHiIn) pHiIn.value = man(hi);
    document.getElementById("pHiUnit").textContent = scale.open && hi >= scale.hi ? "만원 이상" : "만원";
    pLo.setAttribute("aria-valuetext", wonText(lo)); pHi.setAttribute("aria-valuetext", wonText(hi));
  };
  const setupBudget = (list) => {
    const ps = list.flatMap(pricesOf), box = document.getElementById("budget");
    box.hidden = ps.length < 2;
    if (box.hidden) { budget = null; return; }
    scale = priceScale(ps);
    const key = `${cat}|${grp}`;
    if (key !== budgetScope) { budgetScope = key; budget = null; } // 종류가 바뀌면 그 종류의 전체 범위로
    for (const r of [pLo, pHi]) Object.assign(r, { min: scale.lo, max: scale.hi, step: scale.step });
    // 끝에 닿아 있던 손잡이는 범위가 바뀌어도 끝에 둔다 (그쪽은 제한이 없다는 뜻이니까)
    pLo.value = budget && !budget.atMin ? Math.min(scale.hi, Math.max(scale.lo, budget.lo)) : scale.lo;
    pHi.value = budget && !budget.atMax ? Math.max(scale.lo, Math.min(scale.hi, budget.hi)) : scale.hi;
    paintBudget();
  };
  const inBudget = (f) => !budget || pricesOf(f).some((v) => (budget.atMin || v >= budget.lo) && (budget.atMax || v <= budget.hi));
  let budgetTimer = 0;
  const commitBudget = (lo, hi) => {
    pLo.value = lo; pHi.value = hi;
    budget = lo <= scale.lo && hi >= scale.hi ? null : { lo, hi, atMin: lo <= scale.lo, atMax: hi >= scale.hi };
    paintBudget();
    clearTimeout(budgetTimer); budgetTimer = setTimeout(renderLib, 120); // 끄는 동안은 숫자만, 손을 멈추면 목록
  };
  const onBudget = (e) => {
    let lo = +pLo.value, hi = +pHi.value;
    if (lo > hi) { if (e.target === pLo) lo = hi; else hi = lo; }
    commitBudget(lo, hi);
  };
  pLo.oninput = onBudget; pHi.oninput = onBudget;
  // 금액을 직접 넣기 (만 원). 범위를 벗어나면 가장 가까운 값으로 맞춘다
  const onBudgetType = (e) => {
    if (!scale) return;
    const v = parseManwon(e.target.value, scale);
    let lo = +pLo.value, hi = +pHi.value;
    if (v != null) { if (e.target === pLoIn) lo = Math.min(v, hi); else hi = Math.max(v, lo); }
    e.target.blur();
    commitBudget(lo, hi);
  };
  for (const el of [pLoIn, pHiIn]) {
    el.onchange = onBudgetType;
    el.onfocus = () => el.select();
  }
  renderLib = () => {
    if (covered()) { libLater = true; return; }
    const panel=capturePanelState(studio.querySelector(".lib"));
    renderDesignEntry();
    const builtinView=libTab==='builtin'&&builtinGroup==='appliances',allView=libTab==='all';
    if(libTab!=='lg'&&!builtinView&&!allView)return;
    const viewPick={...pick},variants=f=>builtinView?f.variants.filter(v=>isVerifiedBuiltin(prodOf(v.sku))):f.variants;
    const q = allView?'':(builtinView?document.getElementById('builtinQ'):qEl).value.trim();
    const fW = fWEl.value, fH = fHEl.value;
    const scope = shop.filter((f) => builtinView?variants(f).length:allView||inScope(f.category));
    const all = scope.flatMap((f) => variants(f).map((v) => ({ ...v, fam: f.family_id }))); // 보기용 참조이며 원본 카탈로그·선택 목록을 수정하지 않는다.
    const found = (f) => matchesProductQuery(q, builtinView?{...f,variants:variants(f)}:f, CATEGORY[f.category]);
    // 종류를 아직 안 골랐으면 설치 방식(빌트인/일반)만, 골랐으면 그 종류의 옵션을 차례로
    const narrowed = builtinView||allView?{remaining:all}:optionSteps(all, sel, cat ? null : ["install"]);
    if(!builtinView&&!allView){
      sel = narrowed.sel;
      renderInstall(optionSteps(all, { ...sel, install: undefined }, cat ? null : ["install"]).remaining);
      renderSteps(narrowed.steps);
    }
    const left = new Set(narrowed.remaining.map((v) => v.sku));
    scope.forEach((f) => { // 고른 옵션에 맞는 SKU를 그 모델의 대표로
      if (!left.has(viewPick[f.family_id] || variants(f)[0].sku)) { const v = variants(f).find((x) => left.has(x.sku)); if (v) viewPick[f.family_id] = v.sku; }
    });
    const pre = scope.filter((f) => variants(f).some((v) => left.has(v.sku)) && found(f)
      && (builtinView||allView||inRange(f.product_dims_mm?.w, fW) && inRange(f.product_dims_mm?.h, fH)));
    if(!builtinView&&!allView)setupBudget(pre);
    const items = builtinView||allView?pre:pre.filter(inBudget);
    if (!builtinView&&!allView&&budget) items.forEach((f) => { // 카드에 보이는 대표 모델도 고른 가격 범위 안의 것으로
      const ok = (v) => typeof v?.price_krw === "number" && (budget.atMin || v.price_krw >= budget.lo) && (budget.atMax || v.price_krw <= budget.hi);
      const cur = variants(f).find((v) => v.sku === viewPick[f.family_id]) || variants(f)[0];
      if (!ok(cur)) { const v = variants(f).find((x) => left.has(x.sku) && ok(x)); if (v) viewPick[f.family_id] = v.sku; }
    });
    items.forEach((f) => { // 판매 코드도 실제 선택·배치할 SKU까지 연결한다
      const hit = matchingProductSku(q, variants(f).filter(v=>left.has(v.sku)), viewPick[f.family_id] || variants(f)[0].sku);
      if (hit) viewPick[f.family_id] = hit;
    });
    if(!builtinView&&!allView){suggPool = items.filter((f) => !f.demo_only && f.product_dims_mm?.w && f.product_dims_mm?.h && f.product_dims_mm?.d)
      .slice(0, SUGG_POOL).map((f) => viewPick[f.family_id] || variants(f)[0].sku);scheduleSuggest();}
    const sortBy = document.getElementById("sortBy").value;
    const priceOf = (f) => (variants(f).find((v) => v.sku === viewPick[f.family_id]) || variants(f)[0]).price_krw ?? Infinity;
    const sizeOf = (f) => { const d = f.product_dims_mm || {}; return d.w && d.d ? d.w * d.d : Infinity; };
    const prefs = currentUser()?.prefs;
    items.sort((a, b) => a.demo_only - b.demo_only || (sortBy === "price" ? priceOf(a) - priceOf(b) : sortBy === "size" ? sizeOf(a) - sizeOf(b) : wants(prefs, b.category) - wants(prefs, a.category))
      || isRec(b) - isRec(a)); // 기본: 가입 때 고른 관심 가전, 그다음 이 집에 들어가는 제품을 위로
    items.splice(0,items.length,...rankedFamilies(items,designRecommendations,sortBy));
    if(!builtinView&&!allView)renderApplied();
    document.getElementById("libCount").innerHTML = `<b>${items.length.toLocaleString("ko-KR")}</b>개 모델`;
    document.getElementById("lib").innerHTML = (allView&&items.length?'<li class="catalog-section-title"><h3>LG 가전</h3></li>':'')+items.map((f) => {
      const d = f.product_dims_mm || {}, sized = d.w && d.h && d.d;
      const sku = viewPick[f.family_id] || variants(f)[0].sku, v = variants(f).find((x) => x.sku === sku);
      const dots = colorDots(builtinView?{...f,variants:variants(f)}:f), many = dots.length > 1;
      return `<li class="prod ${f.variants.some((x) => x.sku === armed) ? "armed" : ""} ${sized ? "" : "nosize"}" draggable="${sized ? "true" : "false"}" data-sku="${esc(sku)}" tabindex="0" role="button" aria-label="${esc(f.name)} 상세 보기">
        <i class="dot tile thumb" style="--tint:${esc(v.hex || "#fff")}${v.thumb ? "" : `;background:${esc(v.hex || "#fff")}`}">${v.thumb ? `<img src="${esc(v.thumb)}" alt="${esc(f.name)} ${esc(finishLabel(v))}" loading="lazy" decoding="async" draggable="false">` : ""}<span>${esc(CATEGORY[f.category] || f.category)}</span></i>
        <div class="body"><div class="name">${esc(f.name)}</div>
          ${f.demo_only ? "" : `<div class="model">${esc(sku)}</div>`}
          ${sized ? "" : `<div class="cat">치수 정보 없음</div>`}
          ${typeof v.price_krw === "number" ? `<div class="price">${priceTagHtml(v.price_krw, v.benefit)}</div>` : ""}
          ${f.demo_only ? `<span class="badge demo">가상 데이터 · 실제 제품 아님</span>` : ""}</div>
        <div class="card-foot">
          ${v.color ? `<div class="color-row"><span class="vk">색상</span>${many ? `<span class="variants" role="radiogroup" aria-label="색상 고르기">${dots.slice(0, MAX_DOTS).map((x) => { const on = x.color === v.color && x.hex === v.hex; return `<button class="vsw ${on ? "on" : ""}" data-fam="${esc(f.family_id)}" data-pick="${esc(on ? sku : x.sku)}" title="${esc(finishLabel(x))}" aria-label="${esc(finishLabel(x))}" role="radio" aria-checked="${on}"><i style="background:${esc(x.hex || "#fff")}"></i></button>`; }).join("")}${dots.length > MAX_DOTS ? `<span class="more-dots" title="상세에서 색상 ${dots.length}가지를 모두 볼 수 있어요">+${dots.length - MAX_DOTS}</span>` : ""}</span>` : `<span class="one-color">${esc(v.color)}</span>`}</div>` : `<span></span>`}
          ${inlineApplianceCardHtml({...prodOf(sku),sku,demo_only:f.demo_only},inlineAppliances.state(),designRecommendations)}${sized && !f.demo_only ? `<button class="small place-btn" data-place="${esc(sku)}" aria-label="${esc(f.name)} 공간에 배치하기" title="공간에 배치하기">배치하기</button>` : ""}</div></li>`;
    }).join("") || (allView?'':`<li class="muted">해당 제품이 없습니다.</li>`);
    document.querySelectorAll('#lib [data-design-add]').forEach(button=>{button.onclick=e=>{e.stopPropagation();const sku=button.dataset.designAdd;rememberCatalogModel(sku);inlineAppliances.setQuantity(sku,inlineAppliances.state().skus.filter(s=>s===sku).length+1);};});
    document.querySelectorAll('#lib [data-design-qty]').forEach(input=>{input.onclick=e=>e.stopPropagation();input.oninput=e=>{e.stopPropagation();const sku=input.dataset.designQty,n=input.value.trim()===''?NaN:Number(input.value);if(n>0)rememberCatalogModel(sku);inlineAppliances.setQuantity(sku,n);};});
    document.querySelectorAll("#lib [data-pick]").forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        const was = pick[b.dataset.fam];
        rememberCatalogModel(b.dataset.pick);
        if (armed && familyOf(armed)?.family_id === b.dataset.fam && armed !== b.dataset.pick) {
          resetPreview();
          armed = b.dataset.pick;
          if (hovering && lastHover) follow(lastHover);
        }
        if (was !== b.dataset.pick) renderLib();
        setHint();
      };
    });
    document.querySelectorAll("#lib [data-place]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); startPlace(b.dataset.place); openLib(false); }));
    document.querySelectorAll("#lib [data-sku]").forEach((li) => {
      const openCard = () => {
        if (armed && armed === li.dataset.sku) { armed = null; ghost(null); setHint(); renderLib(); return; }
        openDetail(li.dataset.sku);
      };
      li.onclick = openCard;
      li.onkeydown = (e) => {
        if (e.target !== li) return;
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openCard(); }
      };
      li.ondragstart = (e) => {if(e.target.closest(".design-model")){e.preventDefault();return;}e.dataTransfer.setData("text/sku", li.dataset.sku);};
    });
    restorePanelState(studio.querySelector(".lib"),panel);
  };
  catalogViewReady=true;
  arrangeCatalog();
  document.getElementById('builtinQ').oninput=renderLib;
  // ---- 제품 상세 창: 사진·모델명·크기·색상 ----
  // 카탈로그 spec_notes(근거)·필요 공간 같은 숫자는 판정에만 쓰고 화면에는 내지 않는다
  const pdModal = document.getElementById("pdModal");
  // 지예: 색 칩에 모델 번호가 붙어 20개 넘게 늘어지면 보기 싫다 → 칩은 색마다 하나, 같은 색 안의 모델은 작은 목록에서 고른다
  const pdOptions = (f, sku) => {
    const opts = f.variants.filter((x) => f.demo_only || sellable(x) || x.sku === sku);
    const cur = opts.find((x) => x.sku === sku) || f.variants.find((x) => x.sku === sku) || {};
    const groups = [];
    opts.forEach((x) => { const k = finishLabel(x); const g = groups.find((y) => y.k === k); if (g) g.items.push(x); else groups.push({ k, items: [x] }); });
    const mine = groups.find((g) => g.k === finishLabel(cur)) || { items: [cur] };
    const chips = groups.length > 1 || groups[0]?.k
      ? `<div class="pd-variants" role="radiogroup" aria-label="색상 옵션">${groups.filter((g) => g.k).map((g) => { const on = g === mine, to = on ? sku : g.items[0].sku, x = g.items[0];
        return `<button class="swatch ${on ? "on" : ""}" data-pd-variant="${esc(to)}" title="${esc(g.k)}" aria-label="${esc(g.k)}" role="radio" aria-checked="${on}"><i style="background:${esc(x.hex || "#fff")}"></i>${esc(g.k)}</button>`; }).join("")}</div>`
      : "";
    const models = mine.items.length > 1
      ? `<label class="pd-model"><span>모델</span><select id="pdModel" aria-label="모델 고르기">${mine.items.map((x) => `<option value="${esc(x.sku)}" ${x.sku === sku ? "selected" : ""}>${x.note ? esc(x.note) + " · " : ""}${esc(x.sku)}</option>`).join("")}</select></label>`
      : "";
    return chips + models;
  };
  let openDetailSeq = 0;
  let lastDetailTrigger = null;
  const closeDetail = () => {
    openDetailSeq += 1;
    pdModal.hidden = true;
    pdModal.removeAttribute("aria-modal");
    pdModal.innerHTML = "";
    const ret = lastDetailTrigger;
    lastDetailTrigger = null;
    if (ret?.isConnected) ret.focus({ preventScroll: true });
  };
  // 지예: 들어가는지는 넣고 나서 3D에서 판단한다 (초록/빨강). 상세 창에는 판정 줄을 두지 않는다
  const openDetail = (sku, pl = null) => { // pl: 3D 메뉴 '상세'로 연 배치 → 그 배치의 검사 치수도 보여 준다 (⑥)
    const p = prodOf(sku), f = familyOf(sku);
    if (!p || !f) return;
    if (pdModal.hidden && document.activeElement instanceof HTMLElement) lastDetailTrigger = document.activeElement;
    pick[f.family_id] = sku;
    const v = f.variants.find((x) => x.sku === sku) || {};
    const d = p.product_dims_mm || {}, sized = d.w && d.h && d.d;
    // 지예: 상세 창이 조잡하다 → 크기·색만 짧게 (설치 방식·옵션·모델명 표는 뺀다, 모델명은 제목 아래에)
    const o = p.options || {};
    const cap = o.capacity_l ? `${mm(o.capacity_l)} L` : o.capacity || [o.wash_kg && `세탁 ${o.wash_kg} kg`, o.dry_kg && `건조 ${o.dry_kg} kg`].filter(Boolean).join(" · ");
    const price = typeof v.price_krw === "number" ? v.price_krw : p.price_krw;
    // 살지 말지 정하려면 가격과 용량은 있어야 한다. 그 밖의 표는 넣지 않는다
    const rows = [
      ["용량", cap ? esc(String(cap)) : ""],
      ["크기", sized ? `<span title="폭 × 높이 × 깊이">${mm(d.w)} × ${mm(d.h)} × ${mm(d.d)} mm</span>` : ""],
      ["색상", esc(v.color || "")],
      ["재질", esc(materialLabel(p))],
      ["에너지 효율", energyBadge(p.energy_grade, p.energy_parts)],
    ].filter(([, val]) => val);
    pdModal.innerHTML = `
      <div class="pd-top">
        <div class="pd-photo${v.thumb ? " has-photo" : ""}" style="background-color:${safeHex(v.hex, "#fff")}${v.thumb && !/['"\\()<>]/.test(v.thumb) ? `;background-image:url('${esc(v.thumb)}')` : ""}" role="img" aria-label="${esc(f.name)} ${esc(finishLabel(v))}"><span>${esc(CATEGORY[p.category] || p.category)}</span></div>
        <div class="pd-title">
          <h2>${esc(f.name)}</h2>
          <p class="muted">${esc(CATEGORY[p.category] || p.category)} · ${esc(sku)}</p>
          ${typeof price === "number" ? `<p class="pd-price">${priceTagHtml(price, v.benefit ?? p.benefit)}</p>${needsCheck(v.benefit ?? p.benefit) ? `<p class="hint-sm">${esc((v.benefit ?? p.benefit).reason)}</p>` : ""}` : ""}
          <div class="pd-benefit" id="pdBenefit"></div>
          ${f.demo_only ? `<span class="badge demo">가상 데이터 · 실제 제품 아님</span>` : ""}
          ${pdOptions(f, sku)}
        </div>
        <button class="ghost small pd-close" id="pdClose" aria-label="상세 창 닫기">닫기</button>
      </div>
      <table class="pd-spec"><tbody>${rows.map(([k, val]) => `<tr><th>${k}</th><td>${val}</td></tr>`).join("")}</tbody></table>
      ${pl?.sku === sku ? dimsHtml(dimsBasis(pl, p, viewer.drawnBox?.(pl.placement_id))) : ""}
      <div class="pd-actions">
        ${p.withdrawn ? '<span class="hint-sm">기존 설계에서 유지하는 모델이에요</span>' : `<button class="primary" id="pdPlace" ${sized ? "" : "disabled"}>${sized ? "넣어 보기" : "치수가 없어 놓을 수 없어요"}</button>`}
        ${!p.withdrawn && sized && cabHostKind(p) && cabPresets ? `<button class="ghost" id="pdCab" title="${ruleSkus.has(sku) ? "LG 공식 설치 기준으로 판정해요" : "공식 설치 기준이 없어 외형만 견줘요"}">맞춤장 만들기</button>` : ""}
        ${safeHref(p.source_url) ? `<a class="btn ghost" href="${esc(safeHref(p.source_url))}" target="_blank" rel="noopener">LGE.COM에서 보기</a>` : ""}
      </div>`;
    pdModal.setAttribute("aria-modal", "true");
    pdModal.hidden = false;
    pdModal.querySelectorAll("[data-pd-variant]").forEach((b) => (b.onclick = () => { openDetail(b.dataset.pdVariant); renderLib(); }));
    const pdModel = document.getElementById("pdModel");
    if (pdModel) pdModel.onchange = () => { openDetail(pdModel.value); renderLib(); };
    document.getElementById("pdClose").onclick = closeDetail;
    const place = document.getElementById("pdPlace");
    if (sized && place) place.onclick = () => {
      closeDetail();
      if (walking) setWalking(false);
      openLib(false); // 앱에서는 서랍을 내려 3D 바닥이 보이게
      startPlace(sku);
    };
    const pdCab = document.getElementById("pdCab");
    if (pdCab) pdCab.onclick = () => {
      closeDetail();
      if (walking) setWalking(false);
      openLib(false);
      cabForProduct(p);
    };
    (place || document.getElementById("pdClose")).focus({ preventScroll: true });
    pdModal.scrollTop = 0;
    if (!f.demo_only) {
      const seq = ++openDetailSeq;
      const effAff = benefitIssuer === "NONE" ? false : benefitIncludeAffiliate;
      loadBenefitEstimate([{ sku }], benefitIssuer, effAff).then((data) => {
        const pb = document.getElementById("pdBenefit");
        if (seq !== openDetailSeq || !pb || !pb.isConnected) return;
        pb.innerHTML = compactBenefitHtml(data);
        pb.querySelectorAll("[data-benefit-sku]").forEach((btn) => (btn.onclick = () => openDetail(btn.dataset.benefitSku)));
      });
    }
  };
  pdModal.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); closeDetail(); } });
  document.getElementById("q").oninput = renderLib;
  renderCats(); renderLib();

  // ---- 미리 보기(저장 없이 판정) ----
  ghost = (res) => {
    if (!res) viewer.setRowLine?.(null);
    if (!res && previewKey !== null) resetPreview();
    const g = document.getElementById("ghost");
    if (!g) return;
    g.innerHTML = res ? placedSvg({ center_xz: res.pose.center_xz, yaw_rad: res.pose.yaw_rad, size_m: res.size_m, verdict: res.verdict }, pv.sw, false, true) : "";
    viewer.setGhost(res && { ...res, sku: armed, hex: prodOf(armed)?.cmf_options[0]?.hex_approx });
  };
  // ---- 손에 든 물건이 마우스를 따라온다 (심즈 건축 모드처럼) ----
  // 자리는 서버를 기다리지 않고 바로 옮기고, 들어가는지 색만 서버 판정이 오면 바꾼다. 누르면 그 자리에 놓인다
  let armedYaw = Math.PI / 2, armedVerdict = "unknown", lastHover = null;
  const armedSize = (sku) => {
    if (heldMine(sku)) return heldMine(sku).size_m;
    if (cabFit && cabSku === cabFit.sku && cabKindOf(sku) === cabFit.kind) return cabFit.size_m;
    const d = isDecor(sku) ? decorOf(sku)?.size_mm : prodOf(sku)?.product_dims_mm;
    return d?.w && d?.h && d?.d ? [d.w / 1000, d.h / 1000, d.d / 1000] : null;
  };
  const showFollow = (center_xz, yaw_rad, size_m, verdict, sku, base_m = 0, carve = null) => {
    const res = { pose: { center_xz, yaw_rad }, size_m, verdict, base_m };
    const g = document.getElementById("ghost");
    if (g && pv) g.innerHTML = placedSvg({ center_xz, yaw_rad, size_m, verdict }, pv.sw, false, true);
    viewer.setGhost({ ...res, sku, hex: prodOf(sku)?.cmf_options[0]?.hex_approx, surface: tabletop(sku) ? "product" : null, carve });
  };
  // 벽을 그리는 동안 Shift를 누르고 있으면 기존 벽과 나란하거나 직각으로, 가까운 벽에 딱 붙게 맞춘다
  let shiftDown = false;
  const standingWalls = () => { const gone = new Set(project.scene_state.hidden_walls || []); return room.walls.filter((w) => !gone.has(w.wall_id)); };
  const wallAt = (p) => (!shiftDown || !wallDraw ? p : wallDraw.start ? straighten(wallDraw.start, p, standingWalls()) : snapStart(p, standingWalls()));
  const onShift = (e) => { if (e.key !== "Shift" || shiftDown === (e.type === "keydown")) return; shiftDown = e.type === "keydown"; if (wallDraw && lastHover) follow(lastHover); };
  document.addEventListener("keydown", onShift); document.addEventListener("keyup", onShift);
  // 손에 든 제품은 오른쪽 클릭으로도 내려놓는다 (오른쪽으로 끌어 화면을 옮긴 것은 빼고)
  const viewerEl = document.getElementById("viewer");
  let rightDown = null;
  const onRightDown = (e) => { if (e.button === 2) rightDown = [e.clientX, e.clientY]; };
  const onRightClick = (e) => {
    const d = rightDown; rightDown = null;
    if (catalogFollow && d && Math.hypot(e.clientX - d[0], e.clientY - d[1]) <= 6) { e.preventDefault(); cancelCatalog(); return; } // 따라오던 상판 제품도 오른쪽 클릭으로 취소
    if (lightArm && d && Math.hypot(e.clientX - d[0], e.clientY - d[1]) <= 6) { e.preventDefault(); lighting?.cancelHold(); return; } // 든 조명도
    if (!armed || !d || Math.hypot(e.clientX - d[0], e.clientY - d[1]) > 6) return;
    e.preventDefault(); armed = null; ghost(null); setHint(); renderLib(); renderDecorLib();
  };
  viewerEl?.addEventListener("pointerdown", onRightDown, true); viewerEl?.addEventListener("contextmenu", onRightClick, true);
  cleanup.push(() => { viewerEl?.removeEventListener("pointerdown", onRightDown, true); viewerEl?.removeEventListener("contextmenu", onRightClick, true); });
  cleanup.push(() => { document.removeEventListener("keydown", onShift); document.removeEventListener("keyup", onShift); });
  follow = (p) => {
    lastHover = p;
    if (armedRouter && !armed) { viewer.routerFollow(p); if (simOn("wifi")) guard(runWifi)(true, { xz: p, surfaceY: viewer.routerInfo?.().y }); return; }
    if (armedStart && !armed) { viewer.personFollow(p); return; }
    if (mode !== "move" || wallPicking) return;
    if (wallDraw) { // 가벽: 시작점 전에는 기둥 하나, 시작점을 찍은 뒤에는 시작점부터 마우스까지 벽
      const a = wallDraw.start;
      p = wallAt(p);
      if (!a) { showFollow(p, Math.PI / 2, [WALL_T, wallH(), WALL_T], "fit", "decor:wall"); return; }
      const len = Math.hypot(p[0] - a[0], p[1] - a[1]), ang = Math.atan2(p[1] - a[1], p[0] - a[0]);
      showFollow([(a[0] + p[0]) / 2, (a[1] + p[1]) / 2], ang + Math.PI / 2, [Math.max(len, WALL_T), wallH(), WALL_T], len < WALL_MIN ? "no_fit" : "fit", "decor:wall");
      return;
    }
    if (!armed) return;
    const size = armedSize(armed);
    if (hangs(armed)) { // 벽걸이: 가리키는 벽에 걸린 모습으로 따라온다 (평면도에서는 가장 가까운 벽)
      const h = lastHang && lastHang.xz === p ? lastHang : hangPose(armed, size, null, null, p, cabKindOf(armed) ? null : lastHang?.base, { follow: true });
      if (!h) return;
      const held = h.d != null && size ? [size[0], size[1], h.d] : size; // 새 상부장은 옆 장 깊이로 보인다
      viewer.setRowLine?.(h.line || null);
      preview({ sku: armed, center_xz: h.xz, yaw_rad: h.yaw, snap: false, base_m: h.base, ...(h.d != null ? { size_m: held } : {}) }, (r) => {
        if (!armed || !hovering) return;
        armedVerdict = r.verdict;
        showFollow(h.xz, h.yaw, held, armedVerdict, armed, h.base);
        showGaps(r);
      });
      showFollow(h.xz, h.yaw, held, armedVerdict, armed, h.base);
      return;
    }
    const a = snapAt(armed, size, p, armedYaw) || { xz: p, yaw: armedYaw };
    preview({ sku: armed, center_xz: a.xz, yaw_rad: a.yaw, snap: false, slot: !!a.slot, ...(size && armed.startsWith("decor:") ? { size_m: size } : {}) }, (r) => { // 가구는 든 크기 그대로 (내 짐은 짐 크기) // 판정 색과 남는 틈
      if (!armed || !hovering) return;
      armedVerdict = r.verdict;
      showFollow(r.pose.center_xz, r.pose.yaw_rad, size || r.size_m, armedVerdict, armed, r.base_m || 0, a.carve);
      showGaps(r);
    });
    if (size) showFollow(a.xz, a.yaw, size, armedVerdict, armed, 0, a.carve);
  };
  const arm = (sku) => {
    if (wallPicking) setWallPick(false);
    if (wallDraw) setWallDraw(false);
    resetPreview();
    armed = sku; armedYaw = Math.PI / 2; mode = "move";
    selPl = null; selObj = null;
    syncMode(); setHint(); renderLib(); renderDecorLib(); renderInspector();
    if (lastHover && hovering) follow(lastHover);
  };
  let busy = false, queued = null, previewKey = null, previewRevision = 0;
  const resetPreview = () => {
    previewRevision++;
    previewKey = null;
    queued = null;
    armedVerdict = "unknown";
    showGaps(null);
  };
  const preview = async (args, onRes) => {
    const key = JSON.stringify(args);
    if (key !== previewKey) {
      resetPreview();
      previewKey = key;
    }
    if (busy) { queued = [args, onRes]; return; }
    busy = true;
    const revision = previewRevision;
    try {
      const result = await post(`/api/projects/${pid}/pose-check`, args);
      if (revision === previewRevision && studio.isConnected) {
        if (onRes) onRes(result);
        else if (result.size_m && ((armed && hovering) || drag)) ghost(result);
      }
    } catch { if (revision === previewRevision) resetPreview(); }
    finally {
      busy = false;
      if (queued) { const [a, cb] = queued; queued = null; preview(a, cb); }
    }
  };

  // ---- 되돌리기: 놓기·옮기기·돌리기·빼기·가구 치우기를 한 단계씩 되돌린다 ----
  const UNDO_MAX = 50; // 되돌리기·다시 하기는 50번까지 (벽면 맞춤가구 편집기도 같은 수)
  const undoStack = [], undoIds = {}; // 뺐다가 되돌린 제품은 번호가 새로 붙으므로 옛 번호 → 새 번호
  const undoBtn = document.getElementById("undo");
  const liveId = (id) => { while (undoIds[id]) id = undoIds[id]; return id; };
  let captureSteps = null; // 묶음 지우기가 단계들을 한데 모을 때
  /** 붙박이장 디자인 저장 {장 id: 디자인 | null}. 3D는 답이 오는 대로 그 장만 바꾸고, 되돌릴 단계를 돌려준다 */
  let closetQueue = Promise.resolve(), closetSaving = 0; // 저장은 누른 차례대로 하나씩. 그동안 읽은 옛 상태로는 덮지 않는다 (load)
  const saveClosets = async (designs) => {
    const ids = Object.keys(designs), had = project.scene_state.object_designs || {};
    const before = Object.fromEntries(ids.map((id) => [id, had[id] || null]));
    const set = (from) => { // 답이 오기 전에 또 눌러도 방금 고른 것 위에 쌓인다
      const next = { ...project.scene_state.object_designs };
      for (const [id, d] of Object.entries(from)) if (d) next[id] = d; else delete next[id];
      project.scene_state.object_designs = next;
    };
    set(designs);
    editSeq++; closetSaving++;
    const sent = closetQueue.then(() => put(`/api/projects/${pid}/closets`, { designs }));
    closetQueue = sent.catch(() => {});
    try {
      closets = (await sent).closets;
      viewer.setClosets(closets);
    } catch (e) { // 그사이 다시 고른 장은 두고, 이번에 못 바꾼 장만 되돌린다
      const now = project.scene_state.object_designs;
      set(Object.fromEntries(ids.filter((id) => (now[id] || null) === (designs[id] || null)).map((id) => [id, before[id]])));
      throw e;
    } finally { editSeq++; closetSaving--; }
    return sourceStep({ kind: "closet", designs: before });
  };
  const sourceStep = (step) => {
    if (step.kind === "multi") return { ...step, steps: step.steps.map(sourceStep) };
    if (step.kind === "closet") { // 도면을 다시 읽어 장 번호가 바뀌어도 같은 장에 되돌린다
      const sources = Object.fromEntries(Object.keys(step.designs).map((id) => [id, step.plan_builtin_sources?.[id] || project.scene_state.plan_builtin_objects?.[id]]).filter(([, source]) => source));
      return { ...step, plan_builtin_sources: sources };
    }
    if (step.kind === "selPoses") {
      const sources = Object.fromEntries(Object.keys(step.poses.objects || {}).map(id => [id, step.plan_builtin_sources?.[id] || project.scene_state.plan_builtin_objects?.[id]]).filter(([, source]) => source));
      return Object.keys(sources).length ? { ...step, plan_builtin_sources: sources } : step;
    }
    if (step.kind !== "objShow" && step.kind !== "objHide" && step.kind !== "objPose") return step;
    const source = step.plan_builtin_source || project.scene_state.plan_builtin_objects?.[step.id];
    return source ? { ...step, plan_builtin_source: source } : step;
  };
  const remember = (step) => { step = sourceStep(step); if (captureSteps) { captureSteps.push(step); return; } undoStack.push(step); if (undoStack.length > UNDO_MAX) undoStack.shift(); redoStack.length = 0; syncUndo(); };
  // 되돌리기는 그 자리로 그대로 (길 검사 없이: 원래 있던 자리다)
  const poseStep = (x) => ({ kind: "pose", id: x.placement_id, body: { center_xz: [...x.center_xz], yaw_rad: x.yaw_rad, ...(isDecor(x.sku) ? sizeArgs(x) : { sku: x.sku }), ...(x.hung ? { base_m: x.base_m || 0 } : {}), snap: false, slot: false, check: "off" } });
  const rememberPlacement = (plid) => {
    const x = project.scene_state.placements.find((q) => q.placement_id === plid);
    if (x && !x.zone_id) remember(poseStep(x));
  };
  // 빌트인을 장 칸에 끼우면서 서버가 장을 줄이거나 갈랐으면, 되돌릴 때 그 장들도 같이 되돌린다 (한 단계로 묶는다)
  const withSlot = (step, r) => {
    const ch = r?.slot_changes;
    if (!ch) return step;
    const yawOf = (id) => project.scene_state.placements.find((q) => q.placement_id === id)?.yaw_rad;
    return { kind: "multi", steps: [step,
      ...ch.added.map((id) => ({ kind: "remove", id })),
      ...(ch.hidden || []).map((id) => sourceStep({ kind: "objShow", id })), // 칸을 내주느라 치운 스캔 장
      ...ch.resized.map((c) => ({ kind: "pose", id: c.id, body: { center_xz: c.center_xz, yaw_rad: yawOf(c.id), size_m: c.size_m, snap: false, slot: false } })),
      ...ch.removed.map((c, i) => ({ kind: "add", id: `gone-${Date.now()}-${i}`, body: { sku: c.sku, center_xz: c.center_xz, yaw_rad: c.yaw_rad, size_m: c.size_m, snap: false, slot: false, ...(c.color ? { color: c.color } : {}) }, hex: c.hex, top_hex: c.top_hex })),
    ] };
  };
  const cabAddStep = (x) => {
    const c = x.cab, app = project.scene_state.placements.find((q) => q.in_cab === x.placement_id);
    return { kind: "cabAdd", id: x.placement_id, body: { kind: c.kind, mode: c.mode, center_xz: [...x.center_xz], yaw_rad: x.yaw_rad, outer_mm: c.outer_mm,
      ...(c.mode === "existing" && c.measured_mm ? { measured_mm: c.measured_mm } : {}), parts: c.parts, finish: c.finish, ...(c.glass ? { glass: c.glass } : {}), ...(app ? { sku: app.sku } : {}) } };
  };
  const rememberRemoval = (plid) => {
    const x = project.scene_state.placements.find((q) => q.placement_id === plid);
    if (x?.cab) { remember(cabAddStep(x)); return; }
    if (x && !x.zone_id) remember({ kind: "add", id: plid, body: { sku: x.sku, center_xz: [...x.center_xz], yaw_rad: x.yaw_rad, snap: false, slot: false, ...sizeArgs(x), ...mineArg(x), ...(x.hung ? { base_m: x.base_m || 0 } : {}), ...(x.color ? { color: x.color } : {}) } });
  };
  // 단계 하나를 되돌리고, 그 반대 단계를 돌려준다 (되돌리기 ↔ 다시 실행)
  const sourceObjectId = (source, outcome) => {
    const matches = Object.entries(project.scene_state.plan_builtin_objects || {}).filter(([, value]) => value === source);
    if (matches.length === 1) return matches[0][0];
    outcome.skippedBuiltin = true;
    toast("원래 도면의 붙박이장을 찾지 못해 이 가구의 되돌리기는 건너뛰었어요");
    return null;
  };
  const applyStep = async (step, outcome = {}) => {
    if (step.kind === "multi") { // 묶인 단계는 차례로 되돌리고, 다시 할 때는 거꾸로
      const back = [];
      for (const one of step.steps) { const b = await applyStep(one, outcome); if (b) back.unshift(b); }
      return back.length ? { kind: "multi", steps: back } : null;
    }
    if (step.kind === "asmUndo" || step.kind === "asmRedo") { // 하우니 안 적용: 서버에 남긴 그 전 주방으로 한 번에 (치운 장까지)
      const redo = step.kind === "asmRedo";
      const ok = await post(`/api/projects/${pid}/assembly/${redo ? "redo" : "undo"}`, {}).then(r=>{runEd?.assemblyRestored?.(r);return true;}, () => false);
      return ok ? { kind: redo ? "asmUndo" : "asmRedo" } : null;
    }
    let id = liveId(step.id);
    if (step.plan_builtin_source) {
      id = sourceObjectId(step.plan_builtin_source, outcome);
      if (!id) return null;
    }
    if (step.kind === "groupMake") { // 묶기 (되돌리면 풀기)
      const r = await post(`/api/projects/${pid}/groups`, { ids: step.ids.map(liveId) });
      if (step.gid) undoIds[step.gid] = r.group.group_id;
      return { kind: "groupDrop", id: r.group.group_id, gid: r.group.group_id };
    }
    if (step.kind === "groupDrop") {
      const g = (project.scene_state.groups || []).find((q) => q.group_id === id);
      if (!g) return null;
      await api(`/api/projects/${pid}/groups/${id}`, { method: "DELETE" });
      return { kind: "groupMake", ids: [...g.ids], gid: step.id };
    }
    if (step.kind === "cabApp") { // 장 안 제품 넣기·빼기 (장 크기는 그대로)
      const cur = project.scene_state.placements.find((q) => q.in_cab === id)?.sku || null;
      await put(`/api/projects/${pid}/cabinets/${id}/appliance`, { sku: step.sku, resize: false });
      return { kind: "cabApp", id: step.id, sku: cur };
    }
    if (step.kind === "cabPatch") { // 맞춤장 치수·부재를 그때 값으로
      const x = plOf(id);
      if (!x?.cab) return null;
      const back = { kind: "cabPatch", id: step.id, body: { outer_mm: { ...x.cab.outer_mm }, parts: partsSnap(x.cab), ...(step.body.center_xz ? { center_xz: [...x.center_xz] } : {}) } };
      await api(`/api/projects/${pid}/cabinets/${id}`, { method: "PATCH", body: JSON.stringify(step.body) });
      return back;
    }
    if (step.kind === "cabAdd") {
      const r = await post(`/api/projects/${pid}/cabinets`, step.body);
      undoIds[step.id] = r.placement.placement_id; selPl = r.placement.placement_id; selObj = null;
      return { kind: "remove", id: r.placement.placement_id };
    }
    if (step.kind === "remove") {
      const x = project.scene_state.placements.find((q) => q.placement_id === id);
      const back = x?.cab ? cabAddStep(x) : null;
      await api(`/api/projects/${pid}/placements/${id}`, { method: "DELETE" });
      if (selPl === id) selPl = null;
      if (back) return back;
      return x && { kind: "add", id, body: { sku: x.sku, center_xz: [...x.center_xz], yaw_rad: x.yaw_rad, snap: false, slot: false, ...sizeArgs(x), ...mineArg(x), ...(x.hung ? { base_m: x.base_m || 0 } : {}), ...(x.color ? { color: x.color } : {}) }, ...(isDecor(x.sku) && x.hex ? { hex: x.hex } : {}), ...(isDecor(x.sku) && x.part_colors ? { parts: { ...x.part_colors } } : {}), ...(x.top_hex ? { top_hex: x.top_hex } : {}) };
    }
    if (step.kind === "site") { // 자리 실측: 그때 잰 값으로 (없었으면 지우기)
      const site = (opt) => (step.wall ? api(`/api/projects/${pid}/walls/${step.wall}/site?x=${step.at[0]}&y=${step.at[1]}`, opt)
        : api(`/api/projects/${pid}/placements/${id}/site`, opt));
      const cur = (await site()).measured;
      const body = step.vals && Object.fromEntries(Object.entries(step.vals).filter(([, v]) => v != null));
      await site(body && Object.keys(body).length ? { method: "PUT", body: JSON.stringify(siteBody({ plid: id, at: step.at }, body)) } : { method: "DELETE" });
      needKey = "";
      return { ...step, vals: cur };
    }
    if (step.kind === "pose") {
      const x = project.scene_state.placements.find((q) => q.placement_id === id);
      await api(`/api/projects/${pid}/placements/${id}`, { method: "PATCH", body: JSON.stringify(step.body) });
      return x && poseStep(x);
    }
    if (step.kind === "add") {
      const r = await post(`/api/projects/${pid}/placements`, step.body);
      if (step.hex || step.top_hex) await api(`/api/projects/${pid}/placements/${r.placement.placement_id}`, { method: "PATCH", body: JSON.stringify({ ...(step.hex ? { hex: step.hex } : {}), ...(step.top_hex ? { top_hex: step.top_hex } : {}) }) }); // 칠해 둔 장 색·상판 색
      for (const [part, hex] of Object.entries(step.parts || {})) await api(`/api/projects/${pid}/placements/${r.placement.placement_id}`, { method: "PATCH", body: JSON.stringify({ hex, part }) });
      undoIds[step.id] = r.placement.placement_id; selPl = r.placement.placement_id; selObj = null;
      return { kind: "remove", id: r.placement.placement_id };
    }
    if (step.kind === "selPoses") { // 여러 개 같이 옮기기·돌리기: 전부 한 번에 제자리로 (되돌렸다 다시 놓은 것은 새 번호로)
      const pl = Object.fromEntries(Object.entries(step.poses.placements || {}).map(([i, q]) => [liveId(i), q]));
      const objects = {};
      for (const [i, pose] of Object.entries(step.poses.objects || {})) {
        const source = step.plan_builtin_sources?.[i], target = source ? sourceObjectId(source, outcome) : i;
        if (target) objects[target] = pose;
      }
      if (!Object.keys(pl).length && !Object.keys(objects).length) return null;
      const r = await post(`/api/projects/${pid}/selection`, { op: "restore", poses: { placements: pl, objects } });
      return sourceStep({ kind: "selPoses", poses: r.before });
    }
    if (step.kind === "closet") {
      const designs = {};
      for (const [i, design] of Object.entries(step.designs)) {
        const source = step.plan_builtin_sources?.[i], target = source ? sourceObjectId(source, outcome) : i;
        if (target) designs[target] = design;
      }
      return Object.keys(designs).length ? saveClosets(designs) : null;
    }
    if (step.kind === "objPose") {
      const o = objOf(id), had = (project.scene_state.object_poses || {})[id];
      if (step.pose) await put(`/api/projects/${pid}/objects/${id}/pose`, step.pose);
      else await api(`/api/projects/${pid}/objects/${id}/pose`, { method: "DELETE" });
      return { kind: "objPose", id, pose: had && o ? objNow(o) : null, ...(step.plan_builtin_source ? { plan_builtin_source: step.plan_builtin_source } : {}) };
    }
    if (step.kind === "opSize") {
      const op = room.openings.find((q) => q.opening_id === step.id);
      await put(`/api/projects/${pid}/openings/${step.id}/size`, step.body);
      return op && { kind: "opSize", id: step.id, body: opBody(op) };
    }
    if (step.kind === "wallUndo") { // 벽 옮기기·높이·창 넣기: 서버에 남긴 그 전 집으로. 다시 하기는 같은 일을 다시
      await post(`/api/projects/${pid}/walls/undo`, {});
      return { kind: "wallRedo", op: step.op };
    }
    if (step.kind === "wallRedo") {
      await api(`/api/projects/${pid}/walls/${step.op.path}`, { method: step.op.method, body: JSON.stringify(step.op.body) });
      return { kind: "wallUndo", op: step.op };
    }
    if (step.kind === "opHang") {
      const op = room.openings.find((q) => q.opening_id === step.id), had = op && hangOf(room, op);
      await put(`/api/projects/${pid}/openings/${step.id}/hang`, step.body);
      return had && { kind: "opHang", id: step.id, body: had };
    }
    if (step.kind === "furnClear") { // 모두 치우기 되돌리기: 치운 그대로(번호·색·그룹) 다시 놓는다
      const ok = await post(`/api/projects/${pid}/furniture/restore`, { token: step.token }).then(() => true, () => false);
      return ok ? { kind: "furnReclear" } : null;
    }
    if (step.kind === "furnReclear") {
      const r = await post(`/api/projects/${pid}/furniture/clear`, {}).catch(() => null);
      return r ? { kind: "furnClear", token: r.cleared.token } : null;
    }
    if (step.kind === "winHide" || step.kind === "winShow") {
      const on = step.kind === "winHide";
      await put(`/api/projects/${pid}/openings/${step.id}/hidden`, { hidden: on });
      return { kind: on ? "winShow" : "winHide", id: step.id };
    }
    if (step.kind === "wallHide" || step.kind === "wallShow") {
      const on = step.kind === "wallHide";
      await put(`/api/projects/${pid}/walls/${step.id}/hidden`, { hidden: on });
      return { kind: on ? "wallShow" : "wallHide", id: step.id };
    }
    const hide = step.kind === "objHide";
    await put(`/api/projects/${pid}/objects/${id}/hidden`, { hidden: hide });
    return { kind: hide ? "objShow" : "objHide", id, ...(step.plan_builtin_source ? { plan_builtin_source: step.plan_builtin_source } : {}) };
  };
  const redoStack = [];
  const redoBtn = document.getElementById("redo");
  const syncUndo = () => {
    const h = runEd?.hist?.(); // 벽면 맞춤가구 편집 중에는 편집기 안의 되돌리기를 쓴다
    undoBtn.disabled = h ? !h.undo : !undoStack.length; redoBtn.disabled = h ? !h.redo : !redoStack.length;
  };
  const travel = (from, to, msg, fromAssemblyEditor=false) => guard(async () => {
    if (runEd&&!fromAssemblyEditor) { if (from === undoStack) runEd.undo(); else runEd.redo(); return; }
    if(fromAssemblyEditor&&from.at(-1)?.kind!==(from===undoStack?'asmUndo':'asmRedo'))return;
    const step = fromAssemblyEditor?from.at(-1):from.pop();
    syncUndo();
    if (!step) return;
    viewer.cancelHold(); selBad = null; dropNudge();
    const outcome = {};
    const back = await applyStep(step, outcome);
    if(fromAssemblyEditor&&!back){toast('장 마감을 복원하지 못했어요. 다시 시도해 주세요',true);return false;}
    if(fromAssemblyEditor)from.pop();
    if (back) { to.push(back); if (to.length > UNDO_MAX) to.shift(); }
    syncUndo();
    if (!outcome.skippedBuiltin) toast(msg);
    setHint();
    await refresh(true);
  });
  const undo = travel(undoStack, redoStack, "되돌렸어요");
  const redo = travel(redoStack, undoStack, "다시 했어요");
  undoBtn.onclick = undo;
  redoBtn.onclick = redo;

  // 문 앞을 막는 자리에는 놓지 않는다 (지예: 문을 못 여는 곳에는 가전·가구를 못 놓게, 한 줄로 알려 주기)
  const DOOR_SHUT = "여기 두면 문을 열 수 없어요";
  const shutsDoor = (pl) => (pl?.reasons || []).some((r) => r.code === "door_blocked" && r.verdict === "no_fit");
  // 맞춤장 놓기: 장을 놓고, 제품 상세에서 고른 가전이 있으면 그 안에 넣는다 (새 장은 공식 권장 안쪽 치수로)
  // asShown: 미리 보기에 보이던 자리 그대로 저장한다 (서버가 다시 벽에 붙이면 3 cm 떠서 본 자리와 달라진다).
  // 가전을 넣는 장도 크기를 미리 받아 보여 준 것(cabFit)이면 그대로. 크기를 모르면 서버가 붙인다
  // 거는 장은 보이던 높이(base)와 옆 장을 따라간 깊이(d)도 같이 보낸다 (지예 12-19: 높이를 안 보내 늘 1450에 걸렸다)
  const placeCab = async (sku, at, asShown = false) => {
    const body = { kind: cabKindOf(sku), ...(at ? { center_xz: at.xz, yaw_rad: at.yaw } : {}), ...(cabSku ? { sku: cabSku } : {}), ...(at && asShown && (!cabSku || cabFit?.sku === cabSku) ? { snap: false } : {}),
      ...(at?.base != null ? { base_mm: Math.round(at.base * 1000) } : {}), ...(at?.d != null && !cabSku ? { outer_mm: { d: Math.round(at.d * 1000) } } : {}) };
    editSeq++; // 그사이 읽던 옛 상태가 새 장을 지우고 선택을 풀지 않게
    let r = await post(`/api/projects/${pid}/cabinets`, body);
    editSeq++;
    // 다른 장·가전 위에 놓였으면 맞추기로 가까운 빈 자리로 옮기고, 그런 자리가 없으면 놓지 않고 그대로 들고 있는다
    // (시연 리허설 12-21: 오븐장을 ㄷ자 주방 위에 놓아 하부장·필러·상부장까지 같이 '안 들어가요'가 됐다)
    if (at && (r.placement.reasons || []).some((x) => x.code === "overlaps_placement" && x.verdict === "no_fit")) {
      const id = r.placement.placement_id;
      try {
        r = await post(`/api/projects/${pid}/placements/${id}/fix`, { stretch: false });
        r.placement = r.placement || r.scene_state?.placements?.find((q) => q.placement_id === id);
      } catch (e) {
        await applyStep({ kind: "remove", id });
        await refresh(true);
        throw new Error("다른 장·가전과 겹쳐서 놓지 않았어요. 빈 곳을 눌러 주세요");
      }
    }
    remember({ kind: "remove", id: r.placement.placement_id });
    selPl = r.placement.placement_id; selObj = null; armed = null; cabSku = null; cabFit = null; lastHang = null; ghost(null); setTab("sel");
    const chk = r.placement.cab_check;
    placedToast(r.placement.placement_id, chk ? `${nameOf(sku)}: ${cabinetCheckLabel(chk)} ${{ fit: "적합", conditional: "조건부", no_fit: "불가", unknown: "판정 불가" }[chk.verdict]}` : `${nameOf(sku)}${eul(nameOf(sku))} 놓았어요`);
    setHint(); renderLib(); renderDecorLib();
    await refresh(true);
    return r;
  };
  // 빈 맞춤장 위에 그 장에 넣는 가전을 놓으면 장 안에 넣는다 (지예 12-17: 눈으로는 들어갈 것 같은데 겹친다며 안 놓이던 것)
  const emptyCabAt = (sku, xz) => {
    const cat = prodOf(sku)?.category, pls = project?.scene_state.placements || [];
    if (!cat || !xz || cabKindOf(sku)) return null;
    return pls.find((q) => {
      if (!q.cab || !q.size_m || !cabKind(q.cab.kind)?.host?.includes(cat) || pls.some((y) => y.in_cab === q.placement_id)) return false;
      const dx = xz[0] - q.center_xz[0], dz = xz[1] - q.center_xz[1], a = q.yaw_rad;
      return Math.abs(dx * Math.sin(a) - dz * Math.cos(a)) <= q.size_m[0] / 2 && Math.abs(dx * Math.cos(a) + dz * Math.sin(a)) <= q.size_m[2] / 2;
    }) || null;
  };
  // 안 맞아도 일단 넣고, 새로 짜는 장이면 그 제품 크기(설치 여유 포함)로 장을 바로 맞춘다 (지예 12-17). 되돌리면 빈 장·그 크기로
  const putInCab = async (cab, sku) => {
    const before = { kind: "cabPatch", id: cab.placement_id, body: { outer_mm: { ...cab.cab.outer_mm }, parts: partsSnap(cab.cab) } };
    const fill = (resize) => put(`/api/projects/${pid}/cabinets/${cab.placement_id}/appliance`, { sku, resize });
    editSeq++;
    let r = await fill(false), grew = false;
    // 장 판정만이 아니라 가전 판정(LGE.COM 설치 여유)이 '안 들어가요'여도 새 장은 제품 규격대로 키운다 (미리보기 _cabinet_pose_preview와 같은 규칙)
    const inside = r.scene_state?.placements?.find((q) => q.in_cab === cab.placement_id);
    if ((r.placement?.cab_check?.verdict === "no_fit" || inside?.verdict === "no_fit") && cab.cab.mode === "new") { r = await fill(true); grew = true; }
    editSeq++;
    remember(grew ? { kind: "multi", steps: [{ kind: "cabApp", id: cab.placement_id, sku: null }, before] } : { kind: "cabApp", id: cab.placement_id, sku: null });
    armed = null; cabSku = null; cabFit = null; lastHang = null; ghost(null); showGaps(null);
    const chk = r.placement?.cab_check, o = r.placement?.cab?.outer_mm;
    toast(`${nameOf(sku)}${eul(nameOf(sku))} 장 안에 넣었어요${grew && o ? `. 장을 ${mm(o.w)} × ${mm(o.h)} × ${mm(o.d)} mm로 맞췄어요` : !chk || chk.verdict === "fit" ? "" : `. ${chk.summary}`}`, !grew && chk?.verdict === "no_fit");
    selPl = cab.placement_id; selObj = null; setTab("sel"); setHint(); renderLib();
    await refresh(true);
    return r;
  };
  const placeAt = guard(async (sku, p) => {
    const yaw0 = armed === sku ? armedYaw : Math.PI / 2;
    if(manualDesignZone){await beginCatalogPlacement(sku);if(catalogDraft?.state()?.sku===sku)updateCatalog({center_xz:p,yaw_rad:yaw0,base_m:0});return;}
    resetPreview();
    const into = emptyCabAt(sku, p);
    if (into) { await putInCab(into, sku); return; }
    if (cabKindOf(sku)) {
      if (hangs(sku)) {
        const h = lastHang && lastHang.xz === p ? lastHang : hangPose(sku, armedSize(sku), null, null, p, null, { follow: true });
        await placeCab(sku, h ? { xz: h.xz, yaw: h.yaw, base: h.base, d: h.d } : { xz: p, yaw: yaw0 }, !!h);
      } else {
        const sn = snapAt(sku, armedSize(sku), p, yaw0);
        await placeCab(sku, sn ? { xz: sn.xz, yaw: sn.yaw } : { xz: p, yaw: yaw0 }, true);
      }
      return;
    }
    if (hangs(sku)) { // 벽걸이: 미리 보기에서 걸려 있던 그 자리·높이에 건다
      const h = lastHang && lastHang.xz === p ? lastHang : hangPose(sku, armedSize(sku), null, null, p, null);
      const r = await post(`/api/projects/${pid}/placements`, h ? { sku, center_xz: h.xz, yaw_rad: h.yaw, snap: false, base_m: h.base } : { sku, center_xz: p, yaw_rad: yaw0 });
      remember({ kind: "remove", id: r.placement.placement_id });
      selPl = r.placement.placement_id; selObj = null; armed = null; lastHang = null; ghost(null); setTab("sel");
      placedToast(r.placement.placement_id, `${nameOf(sku)}: ${LABEL[r.placement.verdict]}`);
      setHint(); renderLib();
      await refresh(true);
      return;
    }
    const sn = snapAt(sku, armedSize(sku), p, yaw0); // 미리 보기에서 붙어 있던 그 자리에 놓는다
    const mine = heldMine(sku), mineBody = mine ? { size_m: mine.size_m, mine: { id: mine.id, label: mine.label } } : {};
    // 붙은 자리든 아니든 미리 보기에 보이던 자리 그대로 놓는다 (서버가 다시 벽에 붙이면 본 자리와 달라진다)
    const r = await post(`/api/projects/${pid}/placements`, sn ? { sku, center_xz: sn.xz, yaw_rad: sn.yaw, snap: false, slot: !!sn.slot, ...mineBody } : { sku, center_xz: p, yaw_rad: yaw0, snap: false, slot: false, ...mineBody });
    if (shutsDoor(r.placement)) { // 놓지 않고 그대로 들고 있게 한다
      await applyStep(withSlot({ kind: "remove", id: r.placement.placement_id }, r));
      toast(`${DOOR_SHUT}. 문 앞을 비워 주세요`);
      await refresh(true);
      return;
    }
    remember(withSlot({ kind: "remove", id: r.placement.placement_id }, r));
    selPl = r.placement.placement_id; selObj = null; armed = null; armedMine = null; ghost(null); setTab("sel");
    placedToast(r.placement.placement_id, `${mine ? mine.label : nameOf(sku)}: ${LABEL[r.placement.verdict]}`);
    setHint(); renderLib();
    await refresh(true);
  });
  const patch = guard(async (plid, body) => {
    const kept = undoStack.length;
    rememberPlacement(plid);
    const was = project.scene_state.placements.find((q) => q.placement_id === plid);
    const r = await api(`/api/projects/${pid}/placements/${plid}`, { method: "PATCH", body: JSON.stringify(body) });
    if (r?.slot_changes) undoStack.push(withSlot(undoStack.pop(), r));
    if (body.center_xz && shutsDoor(r?.placement) && !shutsDoor(was) && undoStack.length > kept) { // 문 앞으로 옮기면 원래 자리로 돌려놓는다
      await applyStep(undoStack.pop()); syncUndo();
      toast(`${DOOR_SHUT}. 원래 자리로 돌려놨어요`);
    }
    await refresh(true);
  });

  // ---- 평면도 조작 ----
  const syncMode = () => document.querySelectorAll("[data-mode]").forEach((x) => x.classList.toggle("on", x.dataset.mode === mode));
  document.querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => {
    if(catalogDraft?.state())cancelCatalog();
    mode = b.dataset.mode; draft = []; armed = null; ghost(null);
    if (mode !== "move") setView("plan"); // 영역 그리기는 평면에서
    syncMode(); setHint(); renderLib(); drawDraft();
  }));
  const drawDraft = () => {
    const g = document.getElementById("draft");
    if (!g || !pv) return;
    let pts = draft;
    if (mode === "rect" && dragging) { const [a, b] = dragging; pts = [a, [b[0], a[1]], b, [a[0], b[1]]]; }
    g.innerHTML = pts.length ? `<polygon class="draft" points="${pts.map((p) => p.join(",")).join(" ")}" stroke-width="${pv.sw(1.5)}"/>` + pts.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="${pv.sw(4)}" fill="#a50034"/>`).join("") : "";
  };
  const createZone = guard(async (poly) => {
    const purpose = "kitchen";
    const n = zones.filter((z) => z.purpose === purpose).length;
    const z = await post(`/api/projects/${pid}/zones`, { purpose, polygon_m: poly, name: PURPOSE[purpose] + (n ? ` ${n + 1}` : ""), replace_overlap: true });
    zoneSel = z.zone_id; draft = [];
    toast(`${zoneName(z)} 영역을 만들었어요. ‘추천’ 탭에서 들어가는 제품을 확인하세요`); setTab("zones");
    await refresh(true);
  });
  // 바닥을 눌렀을 때 할 일 (평면·3D 공통): 동선 출발 자리, 공유기 놓기, 제품 놓기
  const floorAction = (p) => {
    if (mode !== "move") return false;
    if (armedStart && !armed) { // "어디서 출발할까요?" (제품을 들고 있으면 제품 놓기가 먼저): 누른 자리에 사람을 세우고 거기서 걷기 시작
      armedStart = false;
      viewer.personFollow(null);
      guard(async () => {
        try { project = await put(`/api/projects/${pid}/marks/start`, { center_xz: p }); }
        finally { if (simOn("flow")) await flowCtl(); } // 저장이 안 됐으면 flowCtl이 다시 묻는다
      })();
      return true;
    }
    if (armedRouter && !armed) {
      armedRouter = false;
      viewer.routerFollow(null); // 서버가 높이까지 정해 돌려주면 그 자리로 (실패하면 원래 자리)
      guard(async () => { project = await put(`/api/projects/${pid}/router`, { center_xz: p, band }); wifiKey = ""; if (simOn("wifi")) await wifiCtl(); })();
      return true;
    }
    if (wallDraw) { wallPoint(wallAt(p)); return true; }
    if (armed) { placeAt(armed, p); return true; }
    return false;
  };
  // 크게·작게, 옮겨 보기. 아래 누르기·끌기보다 먼저 받아서 오른쪽 단추와 두 손가락을 가져간다
  planView2d = planZoom(svg, { on: () => studio.dataset.view !== "3d", cancel: () => {
    svg.dispatchEvent(new PointerEvent("pointercancel"));
    dragging = null; if (wallMove) wallMove.drag2d = null;
    if (drag) { drag = null; ghost(null); draw(); }
  } });
  studio.querySelectorAll("[data-pzoom]").forEach((b) => (b.onclick = () => (b.dataset.pzoom === "fit" ? planView2d.fit() : planView2d.zoom(+b.dataset.pzoom))));
  // 휴대폰: 평면도 빈 곳을 길게 누르면 사각형 고르기 (onpointerdown 다음에 돈다)
  let planLong = null;
  const endPlanLong = () => { planLong?.cancel(); planLong = null; };
  svg.addEventListener("pointerdown", (e) => {
    endPlanLong();
    if (!pv || e.pointerType !== "touch" || boxRun || drag || e.target.closest("[data-pl],[data-obj]") || !boxReady()) return;
    planLong = longPress(e, (from) => {
      planLong = null;
      if (boxRun || !boxReady()) return;
      boxStart(from, planItems(), "plan");
      try { svg.setPointerCapture(from.pointerId); } catch {}
      navigator.vibrate?.(12);
    });
  });
  svg.addEventListener("pointermove", (e) => planLong?.move(e));
  svg.addEventListener("pointerup", endPlanLong);
  svg.addEventListener("pointercancel", () => { endPlanLong(); if (boxRun) boxCancel(); });
  // 벽 고치기에서 고른 창·문을 평면도에서 누른 채 끌면 벽을 따라 옮긴다 (3D와 같게)
  const startOpDrag = (e, op) => {
    const w = room.walls.find((x) => x.wall_id === op.wall_id), len = w && (Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) || 1);
    if (!w) return;
    drag = { op, dir: [(w.end[0] - w.start[0]) / len, (w.end[1] - w.start[1]) / len], start: pv.toWorld(e, 0.001), x: e.clientX, y: e.clientY, moved: false };
    svg.setPointerCapture(e.pointerId);
  };
  svg.onpointerdown = (e) => {
    if (!pv || (mainPreview && !aimPick)) return;
    const p = pv.toWorld(e);
    if(curtainArm){const placed=e.target.closest('[data-pl]');curtainArm(placed?{type:'placement',id:placed.dataset.pl}:{});return;} // 평면도에서는 직접 넣은 창만 (스캔 창은 패널 목록·3D에서)
    if(lightArm){const placed=e.target.closest('[data-pl]'),object=e.target.closest('[data-obj]');lightArm(p,placed?{type:'placement',id:placed.dataset.pl}:object?{type:'object',id:object.dataset.obj}:{});return;}
    const onOp = e.target.closest("[data-op]"), opHit = onOp && room.openings.find((o) => o.opening_id === onOp.dataset.op);
    const wallHit = opHit ? opHit.wall_id : e.target.closest("[data-wall]")?.dataset.wall; // 문·창을 눌러도 그 벽 (3D와 같게, 벽 고르는 모든 곳)
    if (aimPick) { // 하우니 포인터: 평면도에서도 3D와 같이 놓은 것·가구·문·창·벽·영역을 고른다
      const pl = e.target.closest("[data-pl]"), ob = e.target.closest("[data-obj]");
      // 평면도 벽 선은 얇다: 벽 면에서 10 px 안을 눌러도 그 벽 (안 그러면 벽 옆 영역이 골라졌다, 12-21 지예 '거실 벽 → 침실 4')
      const q = pv.toWorld(e, 0.001), r = pv.toWorld({ clientX: e.clientX + 10, clientY: e.clientY }, 0.001);
      const near = !pl && !ob && !opHit && !wallHit && wallNear(room.walls, q, Math.hypot(r[0] - q[0], r[1] - q[1]));
      aimPick(pl ? { type: "placement", id: pl.dataset.pl } : ob ? { type: "object", id: ob.dataset.obj } : opHit ? { type: "opening", id: opHit.opening_id } : (wallHit || near) ? { type: "wall", id: wallHit || near } : null, p, e);
      return;
    }
    if(runEd){if(wallHit&&runEd.picking())runEd.pickWall(wallHit,p);else if(!runEd.hauni?.()&&!runEd.furnitureReviewActive?.())runEd.pickZoneAt?.(p);return;}
    if (wallPicking) { if (wallHit) removeAt(wallHit, opHit?.opening_id, e); return; } // 벽 철거: 평면도에서도 고른다
    if (wallMove) { // 확장: 평면에서도 벽을 눌러 고르고, 누른 채 끌어 옮긴다
      if (!wallHit) return;
      if (wallMove.kind === "op") { moveWallHandlers.pick(wallHit, opHit?.opening_id); if (opHit) startOpDrag(e, opHit); return; } // 창·문 모드: 창·문을 고르고 누른 채 끌면 벽을 따라 옮긴다. 벽을 누르면 넣을 벽
      if (opHit && wallMove.id === wallHit) return; // 벽 고치기: 고른 벽의 창·문 자리를 눌러도 벽만 (끌어 옮기지 않는다)
      if (wallMove.id !== wallHit) moveWallHandlers.pick?.(wallHit); // 다른 벽을 누르면 고르고, 누른 채 끌면 바로 옮긴다 (누르기만으로는 옮기지 않는다)
      wallMove.drag2d = { x: e.clientX, y: e.clientY, moved: false };
      svg.setPointerCapture(e.pointerId);
      return;
    }
    if (mode === "move") {
      if (floorAction(p)) return;
      if (roomPicking() && !e.ctrlKey && !e.metaKey && !e.shiftKey) { const id = paintPickAt(p, PL().places, paintRoom); if (id !== undefined) { pickPaintRoom(id); return; } } // 벽지 탭: 평면도도 누른 영역 전체 (3D와 같게)
      const g = e.target.closest("[data-pl]"), og = !g && e.target.closest("[data-obj]");
      const hitId = g ? cabHost({ type: "placement", id: g.dataset.pl }).id : og ? og.dataset.obj : null, hitKind = g ? "placement" : "object";
      if (hitId && selTemp() && multi.has(hitId) && !armed && !e.ctrlKey && !e.metaKey && !e.shiftKey) { // 고른 것 여러 개 중 하나를 끌면 같이 (놓을 때 한 번에 검사)
        drag = { temp: true, id: hitId, kind: hitKind, start: p, moved: false };
        svg.setPointerCapture(e.pointerId);
        return;
      }
      if (hitId && (e.ctrlKey || e.metaKey || e.shiftKey) && !armed) { // 도면에서도 Ctrl·Shift+클릭으로 넣고 빼기
        selToggle(hitKind, hitId);
        return;
      }
      if (!hitId && e.shiftKey && boxReady()) { // Shift를 누른 채 빈 곳부터 끌면 사각형
        boxStart(e, planItems(), "plan");
        svg.setPointerCapture(e.pointerId);
        return;
      }
      if (g) {
        const x = project.scene_state.placements.find((q) => q.placement_id === g.dataset.pl);
        if (!(multi.size >= 2 && multi.has(x.placement_id))) multi = new Set(groupOf(x.placement_id)?.ids || []);
        drag = { plid: x.placement_id, sku: x.sku, start: p, orig: x.center_xz, yaw: x.yaw_rad, moved: false, set: moveSet(x.placement_id) };
        selPl = x.placement_id; selObj = null;
        svg.setPointerCapture(e.pointerId);
        setTab("sel"); renderInspector();
        return;
      }
      const o = e.target.closest("[data-obj]");
      selObj = o ? o.dataset.obj : null;
      selPl = null; multi = new Set(); selBad = null; // 다른 데를 누르면 여러 개 고른 것은 풀린다
      if (selObj) {
        setTab("sel");
        const it = objOf(selObj);
        if (it && !isLocked(selObj)) { drag = { obj: selObj, start: p, orig: [it.position[0], it.position[2]], yaw: it.yaw_rad, moved: false }; svg.setPointerCapture(e.pointerId); } // 스캔한 가구도 끌어서 옮긴다
      }
      draw(); renderInspector();
      return;
    }
    if (mode === "rect") { dragging = [p, p]; svg.setPointerCapture(e.pointerId); }
    else {
      if (draft.length >= 3 && Math.hypot(p[0] - draft[0][0], p[1] - draft[0][1]) < 0.15) { createZone(draft); return; }
      draft.push(p);
    }
    drawDraft();
  };
  svg.onpointermove = (e) => {
    if (!pv) return;
    const p = pv.toWorld(e);
    if (boxRun) { boxMove(e); return; }
    if (drag?.temp) {
      const d = [p[0] - drag.start[0], p[1] - drag.start[1]];
      if (Math.hypot(d[0], d[1]) > 0.04) drag.moved = true;
      if (drag.moved) { selBad = { blocked: selMoveCheck(d), warnings: [], shift: d }; drawSelMarks(); renderSelList(); }
      return;
    }
    if (drag?.op) {
      if (!drag.moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) > 4) drag.moved = true;
      if (!drag.moved) return;
      const q = pv.toWorld(e, 0.001), off = slideShow(drag.op.opening_id, (q[0] - drag.start[0]) * drag.dir[0] + (q[1] - drag.start[1]) * drag.dir[1], { fine: e.shiftKey });
      if (off == null) return;
      drag.off = off;
      const d = off - drag.op.offset_m;
      svg.querySelector(`[data-op="${CSS.escape(drag.op.opening_id)}"]`)?.setAttribute("transform", `translate(${drag.dir[0] * d} ${drag.dir[1] * d})`);
      return;
    }
    if (drag?.obj) {
      if (Math.hypot(p[0] - drag.start[0], p[1] - drag.start[1]) > 0.04) drag.moved = true;
      if (!drag.moved) return;
      const to = [drag.orig[0] + p[0] - drag.start[0], drag.orig[1] + p[1] - drag.start[1]];
      const sn = e.altKey ? null : snapObject(drag.hold ||= { id: drag.obj, yaw: drag.yaw }, to);
      const r = blockObjectMove(drag.obj, sn ? sn.yaw : drag.yaw, drag.orig, sn ? sn.xz : to, to);
      blockNote(r.hit, r.normal);
      drag.at = r.xz; drag.turned = sn ? sn.yaw : drag.yaw;
      const el = svg.querySelector(`rect[data-obj="${CSS.escape(drag.obj)}"]`);
      if (el) { drag.turn ??= el.getAttribute("transform") || ""; el.setAttribute("transform", `translate(${r.xz[0] - drag.orig[0]} ${r.xz[1] - drag.orig[1]}) ${drag.turn}`); }
      return;
    }
    if (drag) {
      const {r,yaw,snapped}=planDrag(drag,p,e.altKey),c=r.xz;
      blockNote(r.hit,r.normal);
      if (Math.hypot(p[0] - drag.start[0], p[1] - drag.start[1]) > 0.04) drag.moved = true;
      if (drag.moved) {
        svg.querySelector(`[data-pl="${drag.plid}"]`)?.classList.add("dragging");
        preview({ sku: drag.sku, center_xz: c, yaw_rad: yaw, placement_id: drag.plid, ...(snapped ? { snap: false } : {}) });
      }
      return;
    }
    if (wallMove?.drag2d) {
      if (Math.hypot(e.clientX - wallMove.drag2d.x, e.clientY - wallMove.drag2d.y) > 4) wallMove.drag2d.moved = true;
      if (wallMove.drag2d.moved) moveWallHandlers.drag?.(p, { free: e.altKey });
      return;
    }
    if (wallDraw) { // 벽 그리기: 시작점부터 지금 자리까지 선을 미리 (3D 작은 화면에도 같이)
      follow(p);
      const g = document.getElementById("draft"), a = wallDraw.start, b = wallAt(p);
      if (g) g.innerHTML = a ? `<line class="wm-ghost" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke-width="${pv.sw(6)}"/>` : "";
      return;
    }
    if (armed && mode === "move") { hovering = true; preview({ sku: armed, center_xz: p, yaw_rad: Math.PI / 2 }); return; }
    if (dragging) { dragging[1] = p; drawDraft(); }
  };
  svg.onpointerup = (e) => {
    if (boxRun) { boxEnd(e); return; }
    if (drag?.temp) {
      const d0 = drag; drag = null;
      if (!d0.moved) { // 누르기만: 그것 하나만 고른다
        multi = new Set([d0.id]); selSkip = []; selChanged();
        return;
      }
      const p = pv.toWorld(e);
      saveSelMove([p[0] - d0.start[0], p[1] - d0.start[1]]);
      return;
    }
    if (drag?.op) {
      const d = drag; drag = null;
      if (d.moved && d.off != null && Math.abs(d.off - d.op.offset_m) >= 0.001) slideTo(d.op, d.off); else if (d.moved) { viewer.setOpeningPreview(null); draw(); }
      return;
    }
    if (drag?.obj) {
      const d = drag; drag = null; lastBlock = null;
      if (d.moved && d.at) savePose({ kind: "object", id: d.obj, xz: d.at, yaw: d.turned ?? d.yaw });
      return;
    }
    if (drag) {
      const d = drag; drag = null; ghost(null);
      if (d.moved) {
        const p = pv.toWorld(e);
        const {r,yaw,snapped}=planDrag(d,p,e.altKey);
        blockNote(r.hit,r.normal);
        if (d.set) { if (!d.set.ids.some(isLocked)) saveGroupMove(d.set, [r.xz[0] - d.orig[0], r.xz[1] - d.orig[1]]); else draw(); return; } // 고른 것·그룹은 같이
        patch(d.plid, { center_xz:r.xz, yaw_rad: yaw, ...(snapped ? { snap: false, check: "end" } : {}) }); // 붙은 자리는 본 그대로 (3D에서 끌 때와 같게)
      } else draw();
      return;
    }
    if (wallMove?.drag2d) {
      const g = wallMove.drag2d;
      wallMove.drag2d = null;
      if (g.moved) moveWallHandlers.drop?.(pv.toWorld(e), { free: e.altKey });
      return;
    }
    if (!dragging) return;
    const [a, b] = dragging; dragging = null;
    if (Math.abs(a[0] - b[0]) < 0.3 || Math.abs(a[1] - b[1]) < 0.3) { drawDraft(); return; }
    const x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
    createZone([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]);
  };
  svg.onpointerleave = () => { hovering = false; if (armed) ghost(null); };
  svg.addEventListener("pointercancel", () => { if (drag?.op || drag?.obj) { drag = null; viewer.setOpeningPreview(null); draw(); } if (boxRun) boxCancel(); if (drag?.temp) { drag = null; selBad = null; drawSelMarks(); } });
  svg.ondblclick = () => { if (mode === "poly" && draft.length >= 3) createZone(draft); };
  svg.ondragover = (e) => e.preventDefault();
  svg.ondrop = (e) => { e.preventDefault(); const sku = e.dataTransfer.getData("text/sku"); if (sku && pv) placeAt(sku, pv.toWorld(e)); };
  // ---- 건축 모드: 집어 들기 · 내려놓기 · 키보드 ----
  const ROT_STEP = 45, ROT_FINE = 15, NUDGE = 0.1, NUDGE_FINE = 0.01;
  const objOf = (id) => room.objects.find((o) => o.object_id === id);
  // 되돌리기에 적어 두는 스캔 가구 모습 (자리·방향·크기)
  const objNow = (o) => ({ center_xz: [o.position[0], o.position[2]], yaw_rad: o.yaw_rad, size_m: [o.bbox_m.w, o.bbox_m.h, o.bbox_m.d] });
  const poseOf = (hit) => {
    if (hit.type === "router") {
      const rt = project.scene_state.router;
      return rt && { kind: "router", id: "router", xz: [...rt.center_xz], yaw: rt.yaw_rad ?? 0, surface: "router" };
    }
    if (hit.type === "placement") {
      const x = project.scene_state.placements.find((q) => q.placement_id === hit.id);
      return x && { kind: "placement", id: x.placement_id, xz: [...x.center_xz], yaw: x.yaw_rad, surface: hangs(x.sku) ? "wall" : x.tabletop ? "product" : null, ...(hangs(x.sku) ? { baseY: x.base_m || 0 } : {}) };
    }
    const o = objOf(hit.id);
    return o && { kind: "object", id: o.object_id, xz: [o.position[0], o.position[2]], yaw: o.yaw_rad };
  };
  const HANG_HINT = "들고 있어요: 벽을 가리키면 그 자리에 걸려요 · 위아래로 움직이면 높이가 바뀌어요 · Esc 취소 · Delete 지우기";
  const pickUp = (hit, point) => {
    const item = poseOf(hit);
    const g = moveSet(hit.id);
    if (g && g.ids.some(isLocked)) { toast(g.group_id ? "그룹 안에 고정한 가구가 있어요. 고정을 풀거나 그룹을 해제하면 옮길 수 있어요" : "고른 것 중에 고정한 가구가 있어요. 고정을 풀면 같이 옮길 수 있어요"); return; }
    const with_ = g && [...g.ids.filter((i) => i !== hit.id).map((id) => ({ kind: "placement", id, hung: hungId(id) })), ...(g.objs || []).filter((i) => i !== hit.id).map((id) => ({ kind: "object", id }))];
    if (g && item && viewer.hold(item, point, with_)) {
      const n = g.ids.length + (g.objs?.length || 0);
      setHint(`${g.group_id ? "그룹을" : `고른 ${n}개를`} 들고 있어요: 놓을 곳을 누르세요 · 간격과 방향 그대로 같이 움직여요${selTemp() ? " · 하나라도 막히면 아무것도 안 옮겨요" : ""} · Esc 취소`); return;
    }
    const mate = !g && hit.type === "placement" && pairOf(hit.id);
    if (mate && item && viewer.hold(item, point, [{ kind: "placement", id: mate }])) {
      setHint("정수기와 하부장을 같이 들고 있어요: 놓을 곳을 누르세요 · R 돌리기 · Esc 취소"); return;
    }
    if (item && viewer.hold(item, point)) setHint(item.surface === "wall" ? HANG_HINT : item.surface === "product"
      ? "들고 있어요: 식탁·아일랜드·하부장 위를 가리키면 그 위로 올라가요 · 바닥을 누르면 내려놓기 · R 돌리기 · Esc 취소 · Delete 지우기"
      : "들고 있어요: 놓을 곳을 누르세요 · R 돌리기(Shift 반대, Alt 15°) · 방향키 살짝 옮기기 · Esc 취소 · Delete 지우기");
  };
  // 저장 응답을 기다리지 않고 화면 상태부터 바꾼다 (바로 다시 집어도 새 자리에서 시작)
  let editSeq = 0; // 화면에서 바꾼 횟수: 읽는 도중 바뀌면 그 응답은 버리고 다시 읽는다
  const applyLocal = (it) => {
    editSeq++;
    if (it.kind === "router") {
      const rt = project.scene_state.router;
      if (rt) { rt.center_xz = [...it.xz]; rt.yaw_rad = it.yaw; }
    } else if (it.kind === "placement") {
      const x = project.scene_state.placements.find((q) => q.placement_id === it.id);
      if (x) { x.center_xz = [...it.xz]; x.yaw_rad = it.yaw; if (it.baseY !== undefined) x.base_m = it.baseY; }
    } else {
      const o = objOf(it.id);
      if (o) { o.position = [it.xz[0], o.position[1], it.xz[1]]; o.yaw_rad = it.yaw; }
    }
  };
  const savePose = guard(async (it) => {
    showHome();
    if(!poseFitsFloor(it)){toast('가구 전체가 도면 안에 들어오는 위치로 옮겨 주세요');draw();return;}
    const kept = undoStack.length, wasShut = it.kind === "placement" && shutsDoor(project.scene_state.placements.find((q) => q.placement_id === it.id));
    if (it.kind === "placement") rememberPlacement(it.id);
    else { const o = objOf(it.id); if (o) remember({ kind: "objPose", id: it.id, pose: (project.scene_state.object_poses || {})[it.id] ? objNow(o) : null }); }
    const back = it.kind === "object" && (project.scene_state.object_poses || {})[it.id] && atHome(objHome(it.id), it.xz, it.yaw);
    applyLocal(it);
    if (it.kind === "router") {
      // 공유기를 내려놓으면 그 자리에서 신호를 다시 계산한다
      project = await put(`/api/projects/${pid}/router`, { center_xz: it.xz, yaw_rad: it.yaw, band });
      wifiKey = "";
      if (simOn("wifi")) await runWifi();
      return;
    }
    if (it.kind === "placement") {
      const x = project.scene_state.placements.find((q) => q.placement_id === it.id);
      const r = await api(`/api/projects/${pid}/placements/${it.id}`, { method: "PATCH", body: JSON.stringify({ center_xz: it.xz, yaw_rad: it.yaw, snap: false, check: "end", ...(x ? slotArg(x.sku, x.size_m, it.xz, it.yaw, it.id) : {}), ...(hungId(it.id) && it.baseY !== undefined ? { base_m: Math.max(0, it.baseY) } : {}) }) });
      if (r?.slot_changes) undoStack.push(withSlot(undoStack.pop(), r));
      if (shutsDoor(r?.placement) && !wasShut && undoStack.length > kept) { // 문 앞으로 옮기면 원래 자리로 돌려놓는다
        await applyStep(undoStack.pop()); syncUndo();
        toast(`${DOOR_SHUT}. 원래 자리로 돌려놨어요`);
      }
    }
    else await put(`/api/projects/${pid}/objects/${it.id}/pose`, { center_xz: it.xz, yaw_rad: it.yaw, check: "end" }); // 길은 끄는 동안 화면이 봤다
    if (back) toast(`${baseLabel(it.id)}${eul(baseLabel(it.id))} 제자리에 넣었어요`);
    await refresh(true);
  });
  // 꺼낸 가구를 한 번에 제자리로 (아래 단추 '제자리로', 오른쪽 판 '원래대로'). 되돌리기로 다시 꺼낼 수 있다
  const putBack = guard(async (id) => {
    const o = objOf(id), by = homeSpot(id)?.taken;
    if (!o) return;
    if (by) { const name = baseLabel(by); toast(`제자리에 ${name}${josa(name, "이")} 있어요. 먼저 옮겨 주세요`, true); return; }
    viewer.cancelHold(); dropNudge(); setHint();
    remember({ kind: "objPose", id, pose: objNow(o) });
    await api(`/api/projects/${pid}/objects/${id}/pose`, { method: "DELETE" });
    await refresh(true);
    toast(`${baseLabel(id)}${eul(baseLabel(id))} 제자리에 넣었어요`);
  });
  // 그룹: 구성원 모두를 같은 만큼. 화면이 끄는 동안 길을 검사해 왔으니 서버는 도착 자리만 다시 본다
  // dy: 벽에 건 구성원만 같은 만큼 올리고 내린다
  const saveGroupMove = guard(async (g, d, dy = 0) => {
    if (Math.hypot(d[0], d[1]) < 1e-5 && Math.abs(dy) < 1e-5) { await refresh(true); return; }
    remember({ kind: "multi", steps: g.ids.map(plOf).filter(Boolean).map(poseStep) });
    editSeq++;
    for (const id of g.ids) { const x = plOf(id); if (x) { x.center_xz = [x.center_xz[0] + d[0], x.center_xz[1] + d[1]]; if (dy && hungId(id)) x.base_m = (x.base_m || 0) + dy; } } // 저장 응답 전에도 그 자리
    const body = { delta_xz: d, ...(Math.abs(dy) >= 1e-5 ? { delta_y: dy } : {}), check: "end" };
    const r = g.group_id ? await post(`/api/projects/${pid}/groups/${g.group_id}/move`, body)
      : await post(`/api/projects/${pid}/move-many`, { ids: g.ids, ...body }); // 묶지 않고 여러 개 고른 것
    if (r?.blocked) blockNote(r.blocked.id, null);
    await refresh(true);
  });
  // 맞춤장 정면도 (붙이기 탭 위, js/cabelev.js): 장을 끌어 벽 왼쪽 끝에서 얼마에 둘지, 거는 장은 바닥에서 얼마에 둘지.
  // 붙이기 단추를 그림에 끌어 놓으면 그 자리에 새 장을 놓고, 고른 장의 세트와 닿으면 그 세트에 넣는다
  let cabArm = null, elevArm = null, elevBusy = false, elevWhole = false; // 놓을 새 장 · 붙이기 단추가 부를 것 · 끄는 중 · 세트째 옮기기
  const wireCabElev = (page, x, pls) => {
    elevArm = null;
    if (cabArm && cabArm.from !== x.placement_id) cabArm = null;
    if (!page || !room) return;
    const wall = elevWall(room, x, project.scene_state.hidden_walls || []); // 한 줄로 이어진 벽 조각은 한 벽 (지예 12-18)
    if (!wall) { page.insertAdjacentHTML("afterbegin", `<p class="cab-sub cab-elev-none">벽에 등을 댄 장만 정면도로 보여요</p>`); return; }
    const items = elevItems(room, pls, wall), me = items.find((m) => m.id === x.placement_id);
    if (!me) return;
    const g = groupOf(x.placement_id), setIds = g ? g.ids : [x.placement_id];
    const labels = Object.fromEntries(items.filter((m) => m.cab).map((m) => [m.id, (cabKind(m.cab.kind)?.label || "").replace(/ ?(자리|형)$/, "")]));
    const hang = (m) => !!(m.cab && cabKind(m.cab.kind)?.hang_mm);
    const L = Math.round(wall.ax.L * 1000);
    const focusOf = (set) => { const a = Math.min(...set.map((q) => q.s0)) - 1500, b = Math.max(...set.map((q) => q.s1)) + 1500; return b - a >= L ? null : [a, b]; }; // 세트 둘레 1.5 m만 크게
    page.insertAdjacentHTML("afterbegin", `<section class="cab-elev" aria-label="벽 정면도">
      ${elevSvg({ wall, items, ops: elevOpenings(room, wall, project.scene_state.hidden_openings || []), sel: x.placement_id, set: setIds, labels, focus: focusOf(items.filter((q) => setIds.includes(q.id))) })}
      <div class="cab-grid">${`<label class="cab-num" title="방 안에서 이 벽을 봤을 때 왼쪽 끝에서 장 왼쪽 끝까지"><span>왼쪽에서</span><input type="number" inputmode="numeric" step="10" data-elev-x value="${me.s0}"><i>mm</i></label>`}${hang(me) ? `<label class="cab-num" title="바닥에서 장 밑면까지"><span>바닥에서</span><input type="number" inputmode="numeric" step="10" data-elev-y value="${me.y0}"><i>mm</i></label>` : ""}</div>
      <div class="seg2 el-whole" role="group" aria-label="끌어 옮길 것"><button data-elev-whole="0" class="${elevWhole ? "" : "on"}" aria-pressed="${!elevWhole}">한 장만</button><button data-elev-whole="1" class="${elevWhole ? "on" : ""}" aria-pressed="${elevWhole}">세트째</button></div>
      <p class="cab-sub" title="장을 끌어 자리를 바꿔요. 아래 붙이기 단추를 누르면 그림에서 놓을 자리를 골라요">끌어서 옮기기 · 붙이기는 그림에서 자리 고르기</p></section>`);
    const svg = page.querySelector(".cab-elev-svg");
    const toMm = (e) => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse()); return [p.x, -p.y]; };
    const along = (ds) => [wall.ax.r[0] * ds / 1000, wall.ax.r[1] * ds / 1000];
    const slide = (grp, ids, ds) => saveGroupMove(grp || { ids }, along(ds)); // 세트면 세트째
    const reach = () => Math.max(SNAP_MM, 14 / (svg.getScreenCTM()?.a || 1)); // 그림에서 14 px 안이면 옆 장에 딱 붙인다
    const rise = () => Math.min(100, reach()); // 긴 벽은 그림이 작아 14 px이 수백 mm다. 높이는 100 mm 안에서만 붙어야 줄에서 뺄 수 있다
    const rowOf = (list) => list.filter((q) => q.cab && (hang(q) || cabKind(q.cab.kind)?.band === "tall")).map((q) => ({ y0: q.y0, y1: q.y1, hung: hang(q) }));
    const rowMark = (y) => { // 맞은 높이 선
      let ln = svg.querySelector(".el-row");
      if (y == null) { ln?.remove(); return; }
      if (!ln) { svg.insertAdjacentHTML("beforeend", `<path class="el-row"/>`); ln = svg.querySelector(".el-row"); }
      ln.setAttribute("d", `M0 ${-y}H${L}`);
    };
    const lift = (id, y) => cabCall(() => { rememberPlacement(id); return api(`/api/projects/${pid}/cabinets/${id}`, { method: "PATCH", body: JSON.stringify({ base_mm: y }) }); });
    // 한 장만 / 세트째 (지예 12-17: 정면도에서 장을 하나씩 자유롭게 옮기기). 한 장만 옮길 때는 같은 높이의 장과 겹치지 않게 비켜 간다
    const sameRow = (m, list) => list.filter((q) => q.y0 < m.y1 && q.y1 > m.y0);
    const moveBy = (m, ids, ds, others) => {
      if (ids.length > 1) return elevSlide(items.filter((q) => ids.includes(q.id)), others, ds, L);
      const w = m.s1 - m.s0, s0 = m.s0 + elevSlide([m], others, ds, L);
      return dropAt(sameRow(m, others), s0 + w / 2, w, m.y0, m.y1 - m.y0, L) - m.s0;
    };
    svg.querySelectorAll(".el-mod[data-eid]").forEach((el) => {
      const id = el.dataset.eid, m = items.find((q) => q.id === id);
      const grp = groupOf(id), ids = elevWhole && grp ? grp.ids : [id];
      const moving = items.filter((q) => ids.includes(q.id)), others = items.filter((q) => !ids.includes(q.id));
      const nodes = moving.map((q) => svg.querySelector(`[data-eid="${CSS.escape(q.id)}"]`));
      let start = null, ds = 0, dy = 0;
      el.addEventListener("pointerdown", (e) => {
        if (cabArm) return; // 놓을 자리를 고르는 중에는 그림 누르기가 놓기
        start = toMm(e); ds = 0; dy = 0; elevBusy = true; el.setPointerCapture(e.pointerId); el.classList.add("drag");
      });
      el.addEventListener("pointermove", (e) => {
        if (!start) return;
        const [px, py] = toMm(e);
        ds = moveBy(m, ids, px - start[0], others);
        const at = hang(m) ? liftSnap(m.y0, m.y1 - m.y0, py - start[1], wall.H, rowOf(others), { hang: cabKind(m.cab.kind).hang_mm, reach: rise() }) : null;
        const ups = moving.filter(hang); // 세트째면 거는 장이 다 같이 (바닥·천장에 먼저 닿는 장까지만)
        dy = at ? Math.max(-Math.min(...ups.map((q) => q.y0)), Math.min(at.y0 - m.y0, wall.H - Math.max(...ups.map((q) => q.y1)))) : 0;
        rowMark(at && at.y0 - m.y0 === dy ? at.y : null);
        nodes.forEach((n, i) => n?.setAttribute("transform", `translate(${ds} ${hang(moving[i]) ? -dy : 0})`));
      });
      const end = async () => {
        if (!start) return;
        start = null; el.classList.remove("drag"); rowMark(null);
        try {
          if (Math.abs(ds) < 1 && Math.abs(dy) < 1) { // 누르기만 하면 그 장을 고른다. 붙이기 탭과 정면도는 그대로
            if (id !== x.placement_id) { selPl = id; cabPage = "set"; elevBusy = false; draw(); renderInspector(); }
            return;
          }
          await saveGroupMove((ids.length > 1 && grp) || { ids }, along(ds), Math.abs(dy) >= 1 ? dy / 1000 : 0);
        } finally { elevBusy = false; }
      };
      el.addEventListener("pointerup", end);
      el.addEventListener("pointercancel", () => { nodes.forEach((n) => n.removeAttribute("transform")); rowMark(null); start = null; elevBusy = false; });
      el.addEventListener("keydown", (e) => { // 키보드: 좌우 화살표 10 mm (Shift 100 mm)
        const k = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
        if (!k) return;
        e.preventDefault();
        const d = moveBy(m, ids, k * (e.shiftKey ? 100 : 10), others);
        if (d) slide(ids.length > 1 ? grp : null, ids, d);
      });
    });
    page.querySelectorAll("[data-elev-whole]").forEach((b) => b.addEventListener("click", () => { elevWhole = b.dataset.elevWhole === "1"; renderInspector(); }));
    page.querySelector("[data-elev-x]")?.addEventListener("change", (e) => {
      const v = Number(e.target.value), ids = elevWhole && g ? g.ids : [x.placement_id];
      if (!Number.isFinite(v)) return;
      const d = moveBy(me, ids, v - me.s0, items.filter((q) => !ids.includes(q.id)));
      if (d) slide(ids.length > 1 ? g : null, ids, d);
    });
    page.querySelector("[data-elev-y]")?.addEventListener("change", (e) => {
      const v = Number(e.target.value);
      if (!Number.isFinite(v)) return;
      const y = liftTo(0, me.y1 - me.y0, v, wall.H);
      if (elevWhole && g) saveGroupMove(g, [0, 0], (y - me.y0) / 1000); else lift(x.placement_id, y);
    });
    // 새 장 놓기 (지예 12-17): 붙이기 단추를 누르면 바로 붙이지 않고 정면도에 미리 보기 장을 띄운다.
    // 마우스를 따라 움직이고(같은 높이의 장과 겹치지 않게), 그림을 누르거나 '여기에 놓기'로 놓는다. 단추를 그림에 끌어 놓아도 된다
    const spec = (v, fit) => { const [kind, style] = String(v).split(":"), k = cabKind(kind); return k && { kind, style, k, w: fit?.w || k.outer_mm.w, h: fit?.h || k.outer_mm.h }; };
    const baseOf = (sp, yc) => (sp.k.hang_mm ? liftSnap(Math.max(0, yc - sp.h / 2), sp.h, 0, wall.H, rowOf(items), { hang: sp.k.hang_mm, reach: rise(), own: false }) : { y0: 0, y: null });
    const place = (v, s0, y0, sku = null, fit = null) => {
      const sp = spec(v, fit);
      if (!sp) return;
      // 깊이(앞면)는 고른 장을 따른다. 옆에 붙이기와 같은 규칙 (따로 단 상부장 옆 바닥 장만 제 깊이). 가전 장은 그 제품 설치 규격 깊이
      const d = fit ? fit.d : cabKind(x.cab.kind)?.hang_mm && !sp.k.hang_mm ? sp.k.outer_mm.d : x.cab.outer_mm.d;
      // 뒷면은 고른 장 뒷면 줄에 (지예 12-19: 벽에서 3 cm 띄우면 벽에 바짝 붙은 옆 장과 앞면이 어긋났다). 벽 속으로는 안 들어간다
      const o = wall.ax.origin, gap = (x.center_xz[0] - o[0]) * wall.ax.v[0] + (x.center_xz[1] - o[1]) * wall.ax.v[1] - x.size_m[2] / 2;
      const back = Math.max(0.0005, gap) + d / 2000, sc = (s0 + sp.w / 2) / 1000, c = [o[0] + wall.ax.r[0] * sc + wall.ax.v[0] * back, o[1] + wall.ax.r[1] * sc + wall.ax.v[1] * back];
      cabArm = null;
      cabCall(async () => {
        const r = await post(`/api/projects/${pid}/cabinets`, { kind: sp.kind, center_xz: c, yaw_rad: Math.atan2(wall.ax.v[1], wall.ax.v[0]), snap: false,
          outer_mm: fit ? { w: fit.w, h: fit.h, d: fit.d } : { d }, ...(sku ? { sku } : {}),
          ...(sp.k.hang_mm ? { base_mm: y0 } : {}), ...(sp.style ? { parts: { style: sp.style } } : {}), finish: x.cab.finish || undefined,
          join: x.placement_id }); // 붙인 장은 늘 같은 세트로, 만들기와 같은 저장에서 (지예 12-17)
        remember({ kind: "remove", id: r.placement.placement_id });
        selPl = r.placement.placement_id; cabPage = "set"; multi = new Set(); // 정면도를 보던 그대로. 예전 세트로 고른 것은 풀어 '선택 n개' 판이 안 뜨게
      }, sku ? `${nameOf(sku)} 설치 규격대로 ${sp.k.label}${eul(sp.k.label)} 놓았어요` : `${(sp.style === "open" ? "오픈 " : "") + sp.k.label}${eul(sp.k.label)} 놓았어요${sp.k.host?.length ? ". 넣을 제품은 제품 탭에서 골라요" : ""}`);
    };
    const ghostAt = (sp, sc, yc) => { const { y0, y } = baseOf(sp, yc); return { s0: dropAt(items, sc, sp.w, y0, sp.h, L, reach()), y0, y }; };
    elevArm = async (v, opener) => { // 붙이기 단추
      const sp = spec(v);
      if (!sp) return;
      if (cabArm?.v === v) { cabArm = null; renderInspector(); return; } // 한 번 더 누르면 그만
      const from = x.placement_id;
      let got = null;
      if (sp.k.host?.length && !sp.style) { // 빌트인 가전 장은 넣을 제품부터 (지예 12-17)
        cabArm = null;
        got = await askCabProduct(sp.kind, opener);
        selPl = from; cabPage = "set";
        if (!got || !plOf(from)) { renderInspector(); return; }
      }
      cabArm = { v, from, sku: got?.sku || null, fit: got?.outer_mm || null }; // 자리는 그릴 때 (세트 오른쪽 끝 옆)
      renderInspector();
    };
    if (cabArm && cabArm.from === x.placement_id) {
      const sp = spec(cabArm.v, cabArm.fit);
      if (cabArm.s0 == null) { // 처음 자리: 세트 오른쪽 끝 옆. 거는 장은 위 끝을 세트에서 가장 높은 장 위 끝에 (지예 12-17)
        const set = items.filter((q) => setIds.includes(q.id)), top = Math.max(...set.map((q) => q.y1));
        const y0 = sp.k.hang_mm ? (top - sp.h >= sp.k.hang_mm ? top - sp.h : sp.k.hang_mm) : 0;
        Object.assign(cabArm, ghostAt(sp, Math.max(...set.map((q) => q.s1)) + sp.w / 2, y0 + sp.h / 2));
      }
      const name = `${sp.style === "open" ? "오픈 " : ""}${sp.k.label}`;
      svg.insertAdjacentHTML("beforeend", `<g class="el-ghost"><rect x="${cabArm.s0}" y="${-(cabArm.y0 + sp.h)}" width="${sp.w}" height="${sp.h}" rx="6"/><text x="${cabArm.s0 + sp.w / 2}" y="${-(cabArm.y0 + sp.h / 2)}">${esc(name)}</text></g>`);
      const gh = svg.querySelector(".el-ghost"), rect = gh.querySelector("rect"), txt = gh.querySelector("text");
      const moveGhost = (e) => {
        const [px, py] = toMm(e), at = ghostAt(sp, px, py);
        Object.assign(cabArm, at);
        rect.setAttribute("x", at.s0); rect.setAttribute("y", -(at.y0 + sp.h));
        txt.setAttribute("x", at.s0 + sp.w / 2); txt.setAttribute("y", -(at.y0 + sp.h / 2));
        rowMark(at.y);
      };
      svg.classList.add("arming");
      svg.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse") moveGhost(e); });
      const put = () => place(cabArm.v, cabArm.s0, cabArm.y0, cabArm.sku, cabArm.fit);
      svg.addEventListener("click", (e) => { moveGhost(e); put(); }); // 휴대폰은 누른 자리에 바로
      page.querySelector(".cab-elev .cab-sub").outerHTML = `<div class="el-arm"><span>${esc(name)}: 그림에서 놓을 자리를 누르세요</span>
        <button class="ghost small" data-arm-cancel>취소</button><button class="small" data-arm-put>여기에 놓기</button></div>`;
      page.querySelector("[data-arm-cancel]").onclick = () => { cabArm = null; renderInspector(); };
      page.querySelector("[data-arm-put]").onclick = put;
      page.querySelector(`[data-attach="${CSS.escape(cabArm.v)}"]`)?.classList.add("on");
    }
    page.querySelectorAll("[data-attach]").forEach((b) => { b.draggable = true; b.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/plain", b.dataset.attach)); });
    svg.addEventListener("dragover", (e) => e.preventDefault());
    svg.addEventListener("drop", (e) => {
      e.preventDefault();
      const v = e.dataTransfer.getData("text/plain"), sp = spec(v);
      if (!sp) return;
      if (sp.k.host?.length && !sp.style) { elevArm(v); return; } // 가전 장은 끌어 놓아도 넣을 제품부터
      const [px, py] = toMm(e), at = ghostAt(sp, px, py);
      place(v, at.s0, at.y0);
    });
    page.querySelector(".cab-side")?.remove(); // 정면도가 있으면 왼쪽·오른쪽은 그림에서 고른다
  };
  const putDown = () => {
    resetPreview(); needKey = "";
    const hh = viewer.held();
    if (hh?.group && selTemp()) { // 고른 것 여러 개: 하나라도 막히면 전부 제자리 (일부만 옮기지 않는다)
      const d = [hh.xz[0] - hh.start[0], hh.xz[1] - hh.start[1]], bad = selMoveCheck(d);
      setHint(); lastBlock = null;
      if (bad.length) { viewer.cancelHold(); selRefused({ blocked: bad }, { shift: d }); return; }
      viewer.dropHold();
      saveSelMove(d);
      return;
    }
    const it = viewer.dropHold(); setHint(); lastBlock = null;
    const set = it?.group && moveSet(it.id);
    if (set) { saveGroupMove(set, [it.xz[0] - it.start[0], it.xz[1] - it.start[1]], it.baseY !== undefined && hungId(it.id) ? it.baseY - (plOf(it.id)?.base_m || 0) : 0); return; }
    const mate = it?.kind === "placement" && pairOf(it.id);
    if (mate) { // 같이 든 하부장(또는 정수기)도 저장 응답 전에 그 자리로 (서버도 같은 만큼 옮긴다)
      const a = plOf(it.id), b = plOf(mate);
      if (a && b) {
        const t = it.yaw - a.yaw_rad, c = Math.cos(t), n = Math.sin(t), dx = b.center_xz[0] - a.center_xz[0], dz = b.center_xz[1] - a.center_xz[1];
        b.center_xz = [it.xz[0] + dx * c - dz * n, it.xz[1] + dx * n + dz * c]; b.yaw_rad += t;
      }
    }
    if (it) savePose(it);
  };
  // 여러 개 고른 것 지우기: 되돌리기 한 번에 다 돌아온다
  const removeMany = guard(async (ids) => {
    viewer.cancelHold();
    const before = undoStack.length;
    ids.forEach(rememberRemoval);
    const steps = undoStack.splice(before);
    if (steps.length) remember({ kind: "multi", steps });
    for (const id of ids) if (plOf(id)) await api(`/api/projects/${pid}/placements/${id}`, { method: "DELETE" }).catch(() => null); // 장과 같이 빠진 것은 이미 없다
    selPl = null; selObj = null; multi = new Set();
    toast(`${ids.length}개를 뺐어요`, false, { label: "되돌리기", run: () => undoBtn.click() });
    setHint();
    await refresh(true);
  });
  const removeSelected = guard(async () => {
    viewer.cancelHold();
    if (selPl) { rememberRemoval(selPl); await api(`/api/projects/${pid}/placements/${selPl}`, { method: "DELETE" }); selPl = null; if (!pdModal.hidden) closeDetail(); toast("제품을 뺐어요", false, { label: "되돌리기", run: () => undoBtn.click() }); } // 뺀 제품의 상세 창이 남지 않게
    else if (selObj) { remember({ kind: "objShow", id: selObj }); await put(`/api/projects/${pid}/objects/${selObj}/hidden`, { hidden: true }); toast("가구를 치웠어요", false, { label: "되돌리기", run: () => undoBtn.click() }); selObj = null; }
    setHint();
    await refresh(true);
  });
  // 맞춤장과 안에 넣은 제품은 따로 지운다 (지예 12-17): 제품만 빼면 빈 장이 남고, 장만 지우면 제품이 그 자리에 남는다
  const inCab = (x) => project.scene_state.placements.find((q) => q.in_cab === x.placement_id) || null;
  const cabAppOut = guard(async (x) => {
    const app = inCab(x);
    if (!app) return;
    remember({ kind: "cabApp", id: x.placement_id, sku: app.sku });
    editSeq++; await put(`/api/projects/${pid}/cabinets/${x.placement_id}/appliance`, { sku: null, resize: false }); editSeq++;
    toast(`${nameOf(app.sku)}${eul(nameOf(app.sku))} 뺐어요. 빈 장에 다른 제품을 넣어 볼 수 있어요`);
    await refresh(true);
  });
  const removeCabOnly = guard(async (x) => {
    const app = inCab(x);
    if (!app) return;
    remember({ kind: "multi", steps: [{ kind: "remove", id: app.placement_id }, cabAddStep(x)] }); // 되돌리면 제품을 장 안으로 다시
    editSeq++; await api(`/api/projects/${pid}/placements/${x.placement_id}?keep_inside=true`, { method: "DELETE" }); editSeq++;
    selPl = app.placement_id; selObj = null;
    toast("장만 지웠어요. 제품은 그 자리에 그대로예요", false, { label: "되돌리기", run: () => undoBtn.click() });
    await refresh(true);
  });
  // 고른 것(들고 있지 않을 때)을 키보드로 바꾸면 잠깐 모았다가 한 번에 저장
  let pendingKey = null, keyTimer = 0, nudgeUp = 0; // nudgeUp: 벽에 건 것을 위아래 방향키로 옮길 높이
  // 그룹 방향키: 구성원 모두 같은 만큼, 하나라도 닿으면 다 같이 멈춘다. 잠깐 모았다가 한 번에 저장
  let groupKey = null, groupTimer = 0;
  const nudgeGroup = (g, dx, dz) => {
    if (g.ids.some(isLocked)) { toast(g.group_id ? "그룹 안에 고정한 가구가 있어요. 고정을 풀거나 그룹을 해제하면 옮길 수 있어요" : "고른 것 중에 고정한 가구가 있어요. 고정을 풀면 같이 옮길 수 있어요"); return; }
    const lead = plOf(selPl);
    if (!lead) return;
    const cur = groupKey?.at || [...lead.center_xz];
    const r = blockMove([selPl, ...g.ids.filter((i) => i !== selPl)], undefined, cur, [cur[0] + dx, cur[1] + dz]);
    blockNote(r.hit, r.normal);
    groupKey = { g, start: groupKey?.start || [...lead.center_xz], at: r.xz };
    const d = [groupKey.at[0] - groupKey.start[0], groupKey.at[1] - groupKey.start[1]];
    viewer.setPlacements(project.scene_state.placements.map((q) => (g.ids.includes(q.placement_id) ? { ...q, center_xz: [q.center_xz[0] + d[0], q.center_xz[1] + d[1]] } : q)), selPl);
    clearTimeout(groupTimer);
    groupTimer = setTimeout(() => { const k = groupKey; groupKey = null; lastBlock = null; saveGroupMove(k.g, [k.at[0] - k.start[0], k.at[1] - k.start[1]]); }, 350);
  };
  // 고른 것 여러 개 방향키: 막혀도 멈추지 않고 모아 두었다가 한 번에 (하나라도 막히면 아무것도 안 옮긴다)
  let selKey = null, selKeyTimer = 0;
  dropNudge = () => { clearTimeout(selKeyTimer); selKey = null; }; // 고른 것이 바뀌면 모아 둔 방향키 이동은 버린다
  cleanup.push(() => { clearTimeout(selKeyTimer); clearTimeout(selBadTimer); });
  const nudgeSel = (dx, dz) => {
    if ([...multi].some(isLocked)) { toast("고른 것 중에 고정한 물건이 있어요. 고정을 풀면 같이 옮길 수 있어요"); return; }
    selKey = [(selKey?.[0] || 0) + dx, (selKey?.[1] || 0) + dz];
    selBad = { blocked: selMoveCheck(selKey), warnings: [], shift: selKey };
    syncOutlines(); drawSelMarks(); renderSelList();
    clearTimeout(selKeyTimer);
    selKeyTimer = setTimeout(() => { const d = selKey; selKey = null; saveSelMove(d); }, 400);
  };
  const nudgeSelected = (dx, dz, dyaw) => {
    if (isLocked(selPl || selObj)) { toast("고정한 물건이에요. 메뉴에서 고정 풀기를 누르면 옮길 수 있어요"); return; }
    const grp = moveSet(selPl || selObj);
    if (grp && selTemp()) { if (!dyaw) nudgeSel(dx, dz); return; }
    if (grp) { if (dyaw) toast(grp.group_id ? "그룹은 돌릴 수 없어요. 그룹을 해제하면 하나씩 돌릴 수 있어요" : "여러 개 고른 채로는 돌릴 수 없어요. 하나만 골라 돌려 주세요"); else nudgeGroup(grp, dx, dz); return; }
    const it = pendingKey || (selPl ? poseOf({ type: "placement", id: selPl }) : selObj ? poseOf({ type: "object", id: selObj }) : null);
    if (!it) return;
    if (it.surface === "wall") { // 벽에 건 것: 돌리지 않고, 좌우는 벽을 따라, 위아래는 높이
      const x = project.scene_state.placements.find((q) => q.placement_id === it.id);
      if (dyaw || !x?.size_m) return;
      const ux = Math.sin(it.yaw), uz = -Math.cos(it.yaw), along = dx * ux + dz * uz;
      const h = hangPose(x.sku, x.size_m, null, null, [it.xz[0] + ux * along, it.xz[1] + uz * along], (it.baseY ?? 0) + nudgeUp, { free: true });
      if (!h) return;
      const r = blockMove([it.id], h.yaw, it.xz, h.xz, h.base);
      blockNote(r.hit, r.normal);
      pendingKey = { ...it, xz: r.xz, yaw: h.yaw, baseY: h.base };
    } else {
      // 방향키도 같은 검사: 다른 가구·벽에 닿으면 그 자리에서 멈춘다 (돌리기만 할 때는 길이 없다)
      const to = [it.xz[0] + dx, it.xz[1] + dz];
      const home = it.kind === "object" && (dx||dz) ? objHome(it.id) : null, gap = (p) => Math.hypot(p[0]-home.xz[0],p[1]-home.xz[1]);
      if (home && Math.hypot(dx,dz) > NUDGE_FINE*1.5 && gap(to) < gap(it.xz) && gap(to) <= NUDGE/2 && Math.abs(Math.atan2(Math.sin(it.yaw-home.yaw),Math.cos(it.yaw-home.yaw))) <= SNAP_YAW) { to[0]=home.xz[0];to[1]=home.xz[1];dyaw=home.yaw-it.yaw; } // 한 번 더 눌러도 못 맞출 만큼 가까우면 쏙. 1 cm씩 옮길 때는 그대로
      const r = dx||dz?(it.kind === "placement"?blockMove([it.id],it.yaw,it.xz,to):blockObjectMove(it.id,it.yaw+dyaw,it.xz,to)):{xz:to,hit:null};
      blockNote(r.hit, r.normal);
      const next={...it,xz:r.xz,yaw:it.yaw+dyaw};
      if(!poseFitsFloor(next)){blockNote('__floor__',null);return;}
      pendingKey = next;
    }
    // 저장은 손을 뗀 뒤 한 번에, 3D는 누를 때마다 바로 (전에는 0.35초 + 저장이 끝나야 움직였다)
    const k = pendingKey;
    if (k.kind === "placement") viewer.setPlacements(project.scene_state.placements.map((q) => (q.placement_id === k.id ? { ...q, center_xz: [...k.xz], yaw_rad: k.yaw, ...(k.baseY !== undefined ? { base_m: Math.max(0, k.baseY) } : {}) } : q)), selPl);
    clearTimeout(keyTimer);
    keyTimer = setTimeout(() => { const p = pendingKey; pendingKey = null; savePose(p); }, 350);
  };
  const rotate = (deg) => {
    const draftPlacement=catalogDraft?.state();if(draftPlacement?.pose){rotateCatalog(deg);return;}
    if (!viewer.held() && selTemp()) { turnSel(deg); return; } // 고른 것 여러 개는 전체 가운데를 기준으로 한 묶음으로 돈다
    const d = (deg * Math.PI) / 180;
    if (viewer.held()) viewer.rotateHeld(d); else nudgeSelected(0, 0, d);
  };
  const CAM_KEYS = ["w", "a", "s", "d", "q", "e"];
  const onKeyUp = (e) => { const k = e.key.length === 1 ? e.key.toLowerCase() : e.key; if (CAM_KEYS.includes(k)) viewer?.camKey(k, false); if (k === "e") viewer?.spinKey(false); };
  const camKeysOff = () => viewer?.camKeysOff();
  document.addEventListener("keyup", onKeyUp);
  window.addEventListener("blur", camKeysOff);
  cleanup.push(() => { document.removeEventListener("keyup", onKeyUp); window.removeEventListener("blur", camKeysOff); });
  const onKey = (e) => {
    const osEl = document.getElementById("orderSheet");
    if (e.key === "Escape" && osEl && !osEl.hidden) { e.preventDefault(); closeOrder(); return; }
    if (e.key === "Escape" && cabPicking) { e.preventDefault(); endCabPick(null); return; }
    if (e.key === "Escape" && cabArm) { e.preventDefault(); cabArm = null; renderInspector(); return; }
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName) || document.activeElement?.isContentEditable) return; // 채팅·검색·치수 입력 중에는 단축키 없음
    if (viewer.walking()) return; // 둘러보기 중에는 걷기 키만 (뷰어가 받는다)
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (document.querySelector(".hp")) return; // 영역·설비 평면도 창이 제 되돌리기·Esc를 한다 (편집기 되돌리기까지 같이 돌지 않게)
    const draftPlacement=catalogDraft?.state();
    if(draftPlacement){
      if(k==='Escape'){e.preventDefault();cancelCatalog();return;}
      if(k==='Enter'){e.preventDefault();catalogDraft.confirm().catch(err=>toast(err.message,true));return;}
      if(['r','.',','].includes(k)){e.preventDefault();rotate(((k===','||e.shiftKey)?-1:1)*(e.altKey?ROT_FINE:ROT_STEP));return;}
      const dir={ArrowUp:[0,1],ArrowDown:[0,-1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[k];
      if(dir&&draftPlacement.pose){
        const {fwd,right}=viewer.screenAxes(),n=e.shiftKey?NUDGE_FINE:NUDGE,from=draftPlacement.pose.center_xz;
        const at=blockCatalog(from,[from[0]+(right[0]*dir[0]+fwd[0]*dir[1])*n,from[1]+(right[1]*dir[0]+fwd[1]*dir[1])*n],draftPlacement.pose.yaw_rad,draftPlacement.base_m);
        updateCatalog({center_xz:at});e.preventDefault();return;
      }
    }
    if (k === "z" && (e.ctrlKey || e.metaKey) && !e.shiftKey && wallDraw?.start) { // 그리던 벽의 시작점만 되돌린다 (앞서 한 일까지 되돌리지 않게)
      e.preventDefault(); wallDraw = {}; setHint("벽을 세울 시작점을 바닥에서 누르세요 · Esc 취소"); if (lastHover) follow(lastHover); return;
    }
    if (k === "z" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
    if (k === "y" && e.ctrlKey) { e.preventDefault(); redo(); return; }
    if ((k === "c" || k === "v") && (e.ctrlKey || e.metaKey) && !e.shiftKey && wallMove?.kind === "op") { // 창·문 모드: 고른 창·문 복사 · 붙여넣기 (제품 복사와 섞지 않는다)
      if (k === "c" ? opCopy() : opPaste()) e.preventDefault();
      return;
    }
    if ((k === "d" || k === "c" || k === "v") && (e.ctrlKey || e.metaKey) && !e.shiftKey && !runEd) { // Ctrl+D 하나 더 놓기, Ctrl+C 기억 · Ctrl+V 그것 하나 더
      const one = selPl && !multi.size && project.scene_state.placements.some((q) => q.placement_id === selPl) ? selPl : null;
      if (k === "c") { if (one) { clip = one; toast("복사했어요. Ctrl+V로 하나 더 놓아요"); } return; } // 고른 게 없으면 글자 복사 그대로
      const id = k === "d" ? one : project.scene_state.placements.some((q) => q.placement_id === clip) ? clip : null;
      if (id) { e.preventDefault(); copyPlacement(id); }
      return;
    }
    if (k === "g" && (e.ctrlKey || e.metaKey) && !runEd) { e.preventDefault(); if (e.shiftKey) ungroupSel(); else makeGroup(); return; } // Ctrl+G 묶기 · Ctrl+Shift+G 풀기
    if (k === "Escape" && lightArm) { lighting?.cancelHold(); return; } // 든 조명 내려놓기
    if (k === "Escape" && wallMatPick) { setWallMatPick(false); return; }
    if (k === "Escape" && paintRoom && roomPicking() && !multi.size && !armed && !armedStart && !armedRouter && !wallPicking && !measuring && !wallDraw && !wallMove && !viewer.held()) { pickPaintRoom(null); return; } // 다른 할 일이 없을 때만 고른 방을 푼다
    if (k === "Escape" && boxRun) { viewer.cancelHold(); viewer.cancelBoxSelection?.(); boxCancel(); return; } // 끄던 사각형만 거둔다
    if (k === "Escape" && (multi.size || selSkip.length || selBad)) { viewer.cancelHold(); selClear(); if (!(armed || armedStart || armedRouter || wallDraw || measuring)) return; } // 고르기만 풀고 물건은 그대로
    if (k === "Escape" && wallMove?.arm) { opArm(null); return; } // 든 창·문만 내려놓고 창·문 모드는 그대로
    if (k === "Escape") { if (armedRouter && project.scene_state.router) { armedRouter = false; viewer.routerFollow(null); wifiCtl(); } if (armedStart && project.scene_state.marks?.start) { armedStart = false; viewer.personFollow(null); flowCtl(); } viewer.cancelHold(); armed = null; ghost(null); if (wallPicking) setWallPick(false); if (measuring) setMeasuring(false); if (wallDraw) setWallDraw(false); if (wallMove) moveWallHandlers.set?.(false); setHint(); renderLib(); return; }
    const in3d = studio.dataset.view !== "plan";
    // 카메라: WASD 이동, Q/E 돌기 (3D가 보일 때)
    if (k === "e" && viewer.held()) { viewer.spinKey(true); e.preventDefault(); return; } // 잡은 물건 돌리기
    if (in3d && !e.ctrlKey && !e.metaKey && CAM_KEYS.includes(k)) { viewer.camKey(k, true); e.preventDefault(); return; } // 누르고 있는 동안 움직인다
    if (armed && hangs(armed) && (k === "r" || k === "." || k === ",")) { e.preventDefault(); return; } // 벽걸이는 벽 방향 그대로
    if (armed && (k === "r" || k === "." || k === ",")) { // 들고 있는 물건 돌리기
      armedYaw += (k === "," || e.shiftKey ? -1 : 1) * (e.altKey ? ROT_FINE : ROT_STEP);
      if (lastHover && hovering) follow(lastHover);
      e.preventDefault(); return;
    }
    const held = viewer.held();
    const opDir = !held && !selPl && !selObj && wallMove?.op && { ArrowUp: [0, 1], ArrowDown: [0, -1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[k];
    if (opDir) { // 고른 창·문: 방향키로 벽을 따라 10 cm (Shift 1 cm)
      const { fwd, right } = viewer.screenAxes(), n = e.shiftKey ? NUDGE_FINE : NUDGE;
      nudgeOpening((right[0] * opDir[0] + fwd[0] * opDir[1]) * n, (right[1] * opDir[0] + fwd[1] * opDir[1]) * n);
      e.preventDefault(); return;
    }
    if (!held && !selPl && !selObj) return;
    const inApp = !held && selPl && !multi.size ? plOf(selPl) : null;
    if (inApp?.in_cab && plOf(inApp.in_cab)) { // 장 안 제품을 고른 채: 지우기는 제품 빼기, 옮기기·돌리기는 장째로
      if (k === "Delete" || k === "Backspace") { e.preventDefault(); cabAppOut(plOf(inApp.in_cab)); return; }
      if (["r", ".", ",", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(k)) selPl = inApp.in_cab;
    }
    // 돌리기: R / . 오른쪽, Shift+R / , 왼쪽, Alt를 같이 누르면 15°
    const step = e.altKey ? ROT_FINE : ROT_STEP;
    if (k === "r") { rotate(e.shiftKey ? -step : step); e.preventDefault(); return; }
    if (k === "." || k === ",") { rotate(k === "." ? step : -step); e.preventDefault(); return; }
    // 방향키: 화면 기준으로 10 cm (Shift 1 cm)
    const dir = { ArrowUp: [0, 1], ArrowDown: [0, -1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[k];
    if (dir) {
      const { fwd, right } = viewer.screenAxes(), n = e.shiftKey ? NUDGE_FINE : NUDGE;
      const dx = (right[0] * dir[0] + fwd[0] * dir[1]) * n, dz = (right[1] * dir[0] + fwd[1] * dir[1]) * n;
      nudgeUp = !held && selPl && hungId(selPl) ? dir[1] * n : 0; // 벽에 건 것은 위아래 키가 높이
      if (held) viewer.moveHeld(dx, dz); else nudgeSelected(nudgeUp ? 0 : dx, nudgeUp ? 0 : dz, 0);
      nudgeUp = 0;
      e.preventDefault();
      return;
    }
    if (k === "Enter" && held) { putDown(); return; }
    if (k === "Delete" || k === "Backspace") { e.preventDefault(); if (delSel()) removeSel(); else removeSelected(); }
  };
  document.addEventListener("keydown", onKey);
  cleanup.push(() => document.removeEventListener("keydown", onKey));

  const makeGroup = guard(async () => {
    const ids = [...multi].filter(plOf);
    if (ids.length < 2) { toast("Ctrl을 누른 채 가구를 두 개 이상 눌러 고른 뒤 묶어 주세요"); return; }
    viewer.cancelHold();
    const r = await post(`/api/projects/${pid}/groups`, { ids });
    remember({ kind: "groupDrop", id: r.group.group_id, gid: r.group.group_id });
    toast(`${ids.length}개를 그룹으로 묶었어요. 하나를 끌면 같이 움직여요`);
    await refresh(true);
    multi = new Set(ids); draw(); renderAct();
  });
  const ungroupSel = guard(async () => {
    const g = groupOf(selPl);
    if (!g) { toast("그룹으로 묶인 가구를 골라 주세요"); return; }
    viewer.cancelHold();
    await api(`/api/projects/${pid}/groups/${g.group_id}`, { method: "DELETE" });
    remember({ kind: "groupMake", ids: [...g.ids], gid: g.group_id });
    toast("그룹을 해제했어요. 자리와 색은 그대로, 이제 하나씩 옮길 수 있어요");
    await refresh(true);
    multi = new Set(); draw(); renderAct();
  });
  // 여러 개 고른 것·그룹 윤곽 (그룹은 진한 빨강)
  const syncOutlines = () => {
    if (!viewer || !project) return;
    if (reviewFurnitureIds !== null) {
      viewer.setPivot?.(null);
      viewer.setOutlines([]);
      return;
    }
    multi = new Set([...multi].filter((i) => plOf(i) || (selObjOf(i) && !objHidden(i)))); // 지워졌거나 치운 것은 고른 데서 뺀다
    const tmp = selTemp();
    viewer.setPivot?.(tmp && !boxRun ? selPivot(tmp) : null);
    if (tmp || boxRun) { // 고른 것(파랑)·사각형 후보(하늘)·막힌 것(빨강). 놓은 것·스캔 가구 모두 충돌 상자 그대로
      viewer.setOutlines(selMarks().map(({ body: b, tone }) => ({ id: b.id, xz: b.xz, yaw: b.yaw, w: b.w, d: b.d, h: Math.max(0.05, b.y1 - b.y0), y0: b.y0, tone })));
      return;
    }
    const ids = new Set(multi);
    groupOf(selPl)?.ids.forEach((i) => ids.add(i));
    viewer.setOutlines(ids.size >= 2 ? [...ids].map(plOf).filter((q) => q?.size_m).map((q) => ({ id: q.placement_id, xz: q.center_xz, yaw: q.yaw_rad,
      w: q.size_m[0], h: q.size_m[1], d: q.size_m[2], y0: q.base_m || 0, group: !!groupOf(q.placement_id) })) : []);
  };

  // ---- 오른쪽 패널 ----
  // 3D 위: 고른 제품의 판정 한 줄, 아래 조작 버튼 (키보드 없이 다 되게)
  const actBar = document.getElementById("actBar"), fitBadge = document.getElementById("fitBadge");
  const BADGE = { fit: "배치가 가능합니다!", conditional: "현장 확인이 필요해요", no_fit: "이 자리에는 안 들어가요", unknown: "판정할 정보가 부족해요" };
  // 알맞은 자리에 놓기는 방 전체를 보던 먼 시점에서 누르니, 놓인 자리로 갈 때 이만큼(m)까지 다가간다
  const LOOK_NEAR_M = 4.5;
  // 방금 놓은 제품의 '놓았어요'를 기억해, 바로 뒤 설비 경고 알림이 덮어도 같이 보이게 한다 (checkUtility)
  let lastPlaced = null;
  const placedToast = (id, text) => { lastPlaced = { id, text }; toast(text); };
  const autoPlace = guard(async (sku, size_m = null) => {
    const mine = heldMine(sku), nm = mine ? mine.label : nameOf(sku); // 든 것이 내 짐이면 짐 크기·이름·번호 그대로
    if (mine) size_m = mine.size_m;
    if (cabKindOf(sku)) { const r = await placeCab(sku, null); viewer.lookAt(r.placement.center_xz, LOOK_NEAR_M); return; }
    toast(`${nm} 놓을 자리를 찾고 있어요…`); // 목록이 닫혀 누른 버튼이 안 보이니, 기다리는 동안 알림으로
    const r = await post(`/api/projects/${pid}/auto-place`, { sku, ...(size_m ? { size_m } : {}), ...(mine ? { mine: { id: mine.id, label: mine.label } } : {}) });
    if (mine) armedMine = null;
    remember(withSlot({ kind: "remove", id: r.placement.placement_id }, r));
    selPl = r.placement.placement_id; selObj = null; armed = null; ghost(null);
    placedToast(r.placement.placement_id, placedText(`${nm}${eul(nm)}`, r.area)); // 'OO에 놓았어요' · 'OO 영역에 자리가 없어 다른 곳에…'
    setHint(); renderLib();
    await refresh(true);
    viewer.lookAt(r.placement.center_xz, LOOK_NEAR_M); // 놓인 자리로 시점을 옮기고 다가가서 어디 놓였는지 바로 보이게
  });
  const catalogBody = s => s?.pose && colBody({placement_id:'catalog-preview',sku:s.sku,center_xz:s.pose.center_xz,
    yaw_rad:s.pose.yaw_rad,size_m:s.size_m,base_m:s.base_m || 0});
  const catalogObstacles = (sku=null) => {
    const ss=project.scene_state,flat=decorOf(sku)?.flat;
    return bodiesFrom(flat?[]:ss.placements,room.walls,flat?[]:room.objects,[],{flat:decorList.filter(d=>d.flat).map(d=>d.sku),
      hidden:[...(ss.hidden_objects || []),...(ss.hidden_walls || [])],openings:passOpenings()});
  };
  const OVERLAP_TEXT='벽이나 다른 가구와 겹쳐요. 빈 곳으로 옮겨 주세요';
  const catalogGeometry = s => {
    if(s?.auto)return {okay:true,label:null}; // 서버가 찾은 자리
    if(s?.pose&&emptyCabAt(s.sku,s.pose.center_xz))return {okay:true,label:null}; // 빈 맞춤장 위: 놓으면 장 안에 넣는다: 장 칸·상판 위는 원래 겹친다 (확정은 auto-place가 장을 잘라 낸다)
    const body=catalogBody(s);if(!body)return {okay:false,label:FLOOR_PROMPT};
    if(!fitsFloor([body],[0,0],floorsFrom(room)))return {okay:false,label:'가구 전체가 도면 안에 들어오도록 옮겨 주세요'};
    if(manualDesignZone&&!fitsFloor([body],[0,0],[manualDesignZone.polygon_m]))return {okay:false,label:'가구 전체가 선택한 설계 영역 안에 들어오도록 옮겨 주세요'};
    const hit=catalogObstacles(s.sku).find(o=>penetration(body,o)[0]>1e-5);
    return hit?{okay:false,label:'벽이나 다른 가구와 겹쳐요. 빈 곳으로 옮겨 주세요'}:{okay:true,label:null}; // 문구는 OVERLAP_TEXT와 같게 (테스트가 이 함수만 떼어 본다)
  };
  const catalogRequiredSurface = sku => {
    if(['decor:door','decor:glassdoor','decor:window'].includes(sku))return 'opening';
    if(prodOf(sku)?.category==='cooktop' || sku==='decor:cab_counter')return 'countertop';
    if(hangs(sku))return 'wall';
    if(decorOf(sku)?.ceiling)return 'ceiling';
    return null;
  };
  const catalogArgs = s => ({sku:s.sku,center_xz:s.pose.center_xz,yaw_rad:s.pose.yaw_rad,base_m:s.base_m || 0,
    snap:false,slot:false,strict:true,...(s.surface?{installation_surface:s.surface}:{}),...(s.size_override?{size_m:s.size_override}:{})});
  const renderCatalogPreview = () => {
    const s=catalogDraft?.state();
    if(!s){viewer.setPlacementPreview?.(null);return;}
    const checked = s.checked, inCabinet = !!checked?.cabinet_id;
    const geo=catalogGeometry(s),verdict=!geo.okay&&!inCabinet?'no_fit':checked?.verdict || 'unknown';
    const res=s.pose?{sku:s.sku,size_m:inCabinet && checked.size_m ? checked.size_m : s.size_m,pose:inCabinet && checked.pose ? checked.pose : s.pose,base_m:inCabinet ? checked.base_m || 0 : s.base_m || 0,hex:s.hex,verdict,floor_preview:!s.surface && !inCabinet,drop_m:s.checked?.drop_m,env_m:s.checked?.env_m,cab:s.checked?.cab,tabletop:tabletop(s.sku) && !s.requiredSurface && !inCabinet}:null; // tabletop: 끌면 장·탁자 윗면을 따라 오르내린다
    viewer.setPlacementPreview?.(res);
    const el=document.getElementById('ghost');
    if(el&&pv)el.innerHTML=res?placedSvg({center_xz:s.pose.center_xz,yaw_rad:s.pose.yaw_rad,size_m:s.size_m,verdict},pv.sw,false,true):'';
  };
  const cancelCatalog = () => {
    if(catalogDraft?.cancel()===false){toast('배치를 저장하고 있어요. 잠시만 기다려 주세요');return false;}
    resetPreview();
    clearTimeout(catalogCheckTimer);catalogSurfacePick=null;catalogFollow=false;viewer.edgeDrag?.(false);viewer.setPlacementPreview?.(null);setHint();return true;
  };
  const updateCatalog = patch => {
    catalogDraft?.update(patch);clearTimeout(catalogCheckTimer);
    catalogCheckTimer=setTimeout(()=>catalogDraft?.validate().catch(()=>{}),120);
  };
  // 미리보기를 벽에 건다. 새 상부장은 깊이도 옆 장을 따르니 크기까지 같이 바꾼다 (늘 제 기본 깊이에서 다시 잰다)
  const hangDraft = (s,o,d,p,base) => {
    const own=cabKindOf(s.sku)&&armedSize(s.sku)?.[2],size=[s.size_m[0],s.size_m[1],own || s.size_m[2]];
    const h=hangPose(s.sku,size,o,d,p,base,{follow:true});if(!h)return null;
    const deep=h.d!=null&&Math.abs(h.d-s.size_m[2])>1e-6?[size[0],size[1],h.d]:null;
    return {wall:h.wall,pose:{center_xz:h.xz,yaw_rad:h.yaw,base_m:h.base,...(deep?{size_m:deep,size_override:deep}:{})}};
  };
  const rotateCatalog = degrees => {
    catalogDraft?.rotate(degrees);clearTimeout(catalogCheckTimer);
    catalogCheckTimer=setTimeout(()=>catalogDraft?.validate().catch(()=>{}),120);
  };
  const blockCatalog = (from,to,yaw,base_m) => {
    const s=catalogDraft?.state();if(!s)return to;
    const body=catalogBody({...s,pose:{center_xz:from,yaw_rad:yaw},base_m});
    // 놓인 제품 끌기와 같이 벽에 막힌 채 포인터가 벽 너머로 멀어지면 건너편으로 넘긴다 (벽에 거는 것은 가리킨 자리만)
    const d=[to[0]-from[0],to[1]-from[1]],ss=project.scene_state;
    const result=moveThrough([body],d,d,catalogObstacles(s.sku),wallLines(room.walls,ss.hidden_walls || [],ss.placements),{search:s.surface?.kind!=='wall',floors:floorsFrom(room)});
    return [from[0]+result.delta[0],from[1]+result.delta[1]];
  };
  const snapCatalog = (to,yaw) => { // 붙는 자리 {xz, yaw} (벽이면 등이 벽을 보게 돈다). 없으면 null
    const s=catalogDraft?.state();if(!s || s.surface)return null;
    const walls=snapWalls();
    const others=project.scene_state.placements.filter(p=>p.size_m).map(p=>({
      xz:p.center_xz, yaw:p.yaw_rad, w:p.size_m[0], d:p.size_m[2], side:sideNeed(p.sku),
      solid:!flatSkus().includes(s.sku) && !flatSkus().includes(p.sku) && (p.base_m||0)<(s.base_m||0)+s.size_m[1]-1e-6 && (p.base_m||0)+p.size_m[1]>(s.base_m||0)+1e-6,
    }));
    // PC에서 들고 다닐 때와 같은 거리에서 붙는다 (빌트인·맞춤장은 멀리서도, 장·가전은 20 cm 안). 붙지 않는 가구는 바짝 댈 때만
    const reach=snapReach(s.sku) ?? (snappable(s.sku)?SNAP_WALL_M:.06);
    const backOff = (placeClear(s.sku)?.back || 0) / 1000;
    const r=snapPose({xz:to,yaw,w:s.size_m[0],d:s.size_m[2],reach,side:sideNeed(s.sku),backOff,solids:flatSkus().includes(s.sku)?[]:snapSolids(s.size_m[1])},walls,others,to);
    return r.wall || (Math.abs(r.yaw-yaw)<1e-6 && Math.hypot(r.xz[0]-to[0],r.xz[1]-to[1])<=reach+.02) ? {xz:r.xz,yaw:r.yaw} : null;
  };
  const moveDraftTo = (s,floor) => { // 미리보기 중 바닥을 누르면 그 자리로 (벽 가까우면 등이 벽을 보게). 설치면이 정해진 제품은 '… 선택'으로
    if(s.pose && s.requiredSurface)return;
    if(!floor){toast(FLOOR_PROMPT);return;}
    const sn=snapCatalog(floor.xz,s.pose?.yaw_rad ?? Math.PI/2);
    updateCatalog({center_xz:sn?.xz || floor.xz,...(sn?{yaw_rad:sn.yaw}:{}),base_m:floor.point[1]});
  };
  let catalogStart=0;
  const beginCatalogPlacement = async (sku,size_override=null,{auto=true,follow=false}={}) => {
    if(!catalogDraft)return;
    const size=size_override || armedSize(sku);
    if(!size){toast('치수가 없어 미리 볼 수 없어요',true);return;}
    if(!cancelCatalog())return;
    lighting?.select(null);curtains?.select(null);
    openingDoors?.close();viewer.cancelHold();armed=null;selPl=null;selObj=null;multi=new Set();
    if(wallPicking)setWallPick(false);if(wallMove)moveWallHandlers.set?.(false);if(wallDraw)setWallDraw(false);
    mode='move';catalogSurfacePick=null;renderInspector();
    const mine=++catalogStart;
    if(studio.dataset.view!=='3d' && !viewer.planOnly){
      setView('3d',true);
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      if(mine!==catalogStart || !studio.isConnected)return;
    }
    const origin=follow?null:viewer.previewOrigin?.() || null; // 따라오기는 화면 가운데에 미리 두지 않는다
    const variant=familyOf(sku)?.variants.find(v=>v.sku===sku);
    const required=catalogRequiredSurface(sku),token=catalogDraft.begin({sku,size_m:size,origin,size_override,hex:variant?.hex || null,requiredSurface:required}).token;
    renderInspector();
    catalogFollow=follow;
    if(!auto && required){catalogSurfacePick=required;setHint(follow?FOLLOW_HINT[required]:'놓을 설치면을 3D에서 눌러 주세요');} // 추천 자리 대신 누른 설치면에 놓는다
    // 맞는 자리(영역·벽·상판·장 칸)를 서버에서 찾아 그 자리로 옮긴다. 기다리지 않고 화면 가운데에서 먼저 보여 준다
    const spot=!auto || manualDesignZone || ['opening','ceiling'].includes(required) ? null
      : await post(`/api/projects/${pid}/auto-spot`,{sku,...(size_override?{size_m:size_override}:{})}).catch(()=>null);
    if(mine!==catalogStart || catalogDraft.state()?.token!==token)return;
    if(spot?.direct){cancelCatalog();autoPlace(sku,size_override);return;}
    if(spot?.found && cabKindOf(sku)){ // 맞춤장은 엄격 확정으로 (장 부재 설정을 같이 저장)
      if(!catalogDraft.state().moved)updateCatalog({center_xz:spot.pose.center_xz,yaw_rad:spot.pose.yaw_rad,base_m:spot.base_m || 0,...(spot.surface?{surface:spot.surface}:{})});
    }else if(spot?.found && catalogDraft.suggest(spot,token))viewer.lookAt?.(spot.pose.center_xz);
    else if(!origin && !follow)toast(FLOOR_PROMPT);
  };
  // 배치하기 (12-15 지예): 추천 자리에 바로 놓지 않는다. PC는 제품이 마우스를 따라오다 누른 자리에 놓이고, 놓은 뒤에는 끌어서 옮긴다.
  // 휴대폰은 화면 가운데에서 시작해 바닥을 누른 곳으로 옮긴다. 상판·천장·문 자리처럼 설치면을 골라야 하는 제품과 영역 설계는 미리보기로
  const startPlace = (sku, mine = null) => { // mine: 내 짐을 들 때 {id, label, size_m, sku} (그 밖의 제품은 늘 비운다)
    armedMine = mine;
    if (prodOf(sku)?.withdrawn) { toast("기존 설계에서 유지하는 모델이에요", true); return; }
    if(!armedSize(sku)){toast('치수가 없어 놓을 수 없어요',true);return;}
    const hover=globalThis.matchMedia?.('(hover: hover)').matches ?? true,surface=catalogRequiredSurface(sku);
    if(hover && !['opening','ceiling','countertop'].includes(surface)){
      if(catalogDraft?.state() && !cancelCatalog())return;
      arm(sku);return;
    }
    beginCatalogPlacement(sku,null,{auto:false,follow:hover}); // PC 상판·문 자리 제품도 가운데에 미리 두지 않고 마우스를 따라온다 (12-17 지예)
  };
  const FOLLOW_HINT = {countertop:'제품이 마우스를 따라와요. 놓을 상판을 누르세요 · R 회전 · Esc 취소',opening:'바꿀 문이나 트인 곳을 누르세요 · Esc 취소',ceiling:'놓을 천장을 누르세요 · Esc 취소'};
  // 따라오는 상판 제품: 마우스가 가리키는 상판 위로 미리보기를 옮긴다 (누른 채 끌 때는 화면 돌리기라 그대로)
  const followCatalog = (e) => {
    if(!catalogFollow || catalogSurfacePick!=='countertop' || e.buttons || !catalogDraft?.state())return;
    const picked=viewer.previewSurfaceAt?.(e,'countertop');
    if(picked)updateCatalog(picked);
  };
  // 따라오던 제품은 설치면을 누르면 바로 놓는다. 못 놓으면 알리고 계속 따라온다
  const dropFollowed = (kind) => {
    clearTimeout(catalogCheckTimer);
    return catalogDraft.confirm().catch(e=>{toast(e.message,true);if(catalogDraft.state()){catalogSurfacePick=kind;setHint(FOLLOW_HINT[kind]);}});
  };
  const renderCatalogActions = s => {
    const checked=s.checked, inCabinet=!!checked?.cabinet_id;
    const geometry=catalogGeometry(s),needs=s.requiredSurface&&!s.surface&&!inCabinet;
    const label={countertop:'상판',wall:'벽',ceiling:'천장',opening:'기존 개구부'}[s.requiredSurface];
    const warnings = placementWarnings(checked);
    const reasons=checked?.reasons || [],reason=s.moved&&!warnings.length?(reasons.find(r=>r.verdict==='no_fit') || reasons.find(r=>r.verdict==='conditional' || r.verdict==='unknown'))?.label:null;
    const status=(catalogFollow&&catalogSurfacePick&&!s.pose?FOLLOW_HINT[catalogSurfacePick]:null) || s.error || (s.auto?spotText(s.auto.area,s.auto.how):null) || (!inCabinet && geometry.label) || (needs?`${label} 설치면을 선택해 주세요`:blocksPlacement(checked)?'이 위치에는 배치할 수 없어요':checked&&checked.verdict!=='fit'?'설치 확인 필요':s.moved?'위치를 정한 뒤 설치 조건을 함께 확인해요':'원하는 위치로 옮겨 주세요');
    actBar.hidden=false;actBar.classList.remove('sizing','colouring');
    // 어디에 어떻게 놓을지가 먼저 읽히게: 위 줄은 자리 한 줄(굵게), 아래는 제품 이름
    actBar.innerHTML=`<span class="draft-info"><b class="draft-status">${esc(status)}${reason?' · '+esc(reason):''}</b><span class="draft-name">${esc(nameOf(s.sku))}</span>
      ${warnings.length ? `<span class="draft-warnings">${warnings.map(w => `<span>${esc(w.text)}</span>`).join("")}</span>` : ""}</span>
      <button class="ghost small" id="draftRotate" ${s.saving?'disabled':''}>회전</button>
      ${s.requiredSurface && s.requiredSurface!=='wall'?`<button class="ghost small" id="draftSurface" ${s.saving?'disabled':''}>${esc(label)} 선택</button>`:''}
      <button class="ghost small" id="draftAlign" ${s.saving?'disabled':''}>벽에 붙이기</button>
      ${s.pose&&!needs&&!inCabinet&&((checked?.verdict==='no_fit'&&fixable(checked.reasons))||geometry.label===OVERLAP_TEXT)?`<button class="ghost small" id="draftFix" ${s.saving?'disabled':''}>맞추기</button>`:''}
      <button class="primary small" id="draftConfirm" ${s.saving||!s.pose||(!geometry.okay&&!inCabinet)||needs||blocksPlacement(checked)?'disabled':''}>${s.saving?'확인 중…':'배치 확정'}</button>
      <button class="ghost small" id="draftCancel" ${s.committing?'disabled':''}>취소</button>`;
    document.getElementById('draftCancel').onclick=cancelCatalog;
    document.getElementById('draftRotate').onclick=()=>s.pose&&rotateCatalog(ROT_STEP);
    document.getElementById('draftSurface')?.addEventListener('click',()=>{catalogSurfacePick=s.requiredSurface;setHint(`${label} 설치면을 3D에서 선택해 주세요`);});
    document.getElementById('draftAlign').onclick=()=>{
      if(!s.pose)return;
      if(s.requiredSurface==='wall'){ // 가장 가까운 벽에 바로 건다 (다른 벽은 끌어서)
        const h=hangDraft(s,null,null,s.pose.center_xz,s.surface?s.base_m:null);
        if(h)updateCatalog({...h.pose,surface:{kind:'wall',id:h.wall}});else toast('이 제품을 걸 수 있는 벽이 없어요');return;
      }
      // 놓인 제품의 '벽에 붙이기'와 같은 자리로 (서버가 가까운 벽을 찾는다. 화면의 끌기 붙임은 20 cm 안만 봐서 '옮긴 뒤 누르라'고만 했다)
      const at=s.token;
      post(`/api/projects/${pid}/align-spot`,{sku:s.sku,center_xz:s.pose.center_xz,yaw_rad:s.pose.yaw_rad,...(s.size_override?{size_m:s.size_override}:{})})
        .then(r=>{if(catalogDraft.state()?.token!==at)return;if(r?.found)updateCatalog({center_xz:r.pose.center_xz,yaw_rad:r.pose.yaw_rad});else toast('이 집에서 붙일 벽 자리를 못 찾았어요',true);})
        .catch(e=>toast(e.message,true));
    };
    document.getElementById('draftConfirm').onclick=()=>catalogDraft.confirm().catch(e=>toast(e.message,true));
    // 맞추기: 놓을 수 있는 가장 가까운 자리로 (늘일 수 있는 장은 틈에 맞게 폭도). 못 맞추면 까닭 한 줄
    document.getElementById('draftFix')?.addEventListener('click',()=>{
      const at=s.token;
      post(`/api/projects/${pid}/fix-spot`,{...catalogArgs(s),size_m:s.size_override || s.size_m,stretch:canFill(s.sku)}).then(r=>{
        if(catalogDraft.state()?.token!==at)return;
        if(!r.found){toast(r.why,true);return;}
        updateCatalog({center_xz:r.pose.center_xz,...(r.resized?{size_m:r.size_m,size_override:r.size_m}:{})});
        toast(r.already?'이미 놓을 수 있는 자리예요':r.resized?`틈에 맞게 폭을 ${mm(Math.round(r.size_m[0]*1000))} mm로 맞췄어요`:'놓을 수 있는 자리로 옮겼어요');
      }).catch(e=>toast(e.message,true));
    });
    fitBadge.hidden=true;showRing(null);
  };
  catalogDraft=createPlacementDraft({
    commitAuto:async s=>{ // 안 옮긴 자동 자리: 배치하기와 같이 auto-place로 (장 칸 내기·인덕션 하부장·영역 안내 그대로)
      if(cabKindOf(s.sku)&&cabSku)return placeCab(s.sku,null); // 제품을 고른 장: 장과 그 제품을 같이
      const r=await post(`/api/projects/${pid}/auto-place`,{sku:s.sku,...(s.size_override?{size_m:s.size_override}:{}),...(s.color?{color:s.color}:{})});
      remember(withSlot({kind:'remove',id:r.placement.placement_id},r));
      placedToast(r.placement.placement_id,placedText(`${nameOf(s.sku)}${eul(nameOf(s.sku))}`,r.area));
      selPl=r.placement.placement_id;selObj=null;setTab('sel');refresh(true).then(()=>renderInspector()).catch(e=>toast(e.message,true));return r;
    },
    check:async s=>{
      const cabinet = s.pose && emptyCabAt(s.sku, s.pose.center_xz);
      if (cabinet) return post(`/api/projects/${pid}/pose-check`, { ...catalogArgs(s), cabinet_id: cabinet.placement_id });
      const geo=catalogGeometry(s);if(!geo.okay)return {verdict:'no_fit',reason:geo.label};
      return post(`/api/projects/${pid}/pose-check`,catalogArgs(s));
    },
    commit:async (body, s, checked)=>{
      if(cabKindOf(body.sku)&&cabSku)return placeCab(body.sku,{xz:body.center_xz,yaw:body.yaw_rad,...(hangs(body.sku)?{base:body.base_m}:{})},true);
      if (checked?.cabinet_id) {
        const into = emptyCabAt(body.sku, body.center_xz);
        if (into?.placement_id !== checked.cabinet_id) throw new Error("맞춤장 상태가 바뀌었어요. 지금 자리를 다시 확인해 주세요");
        return putInCab(into, body.sku);
      }
      const mine=heldMine(body.sku); // 터치 화면에서 든 내 짐도 짐 크기·번호 그대로
      const r=await post(`/api/projects/${pid}/placements`,mine?{...body,size_m:mine.size_m,mine:{id:mine.id,label:mine.label}}:body);
      if(mine)armedMine=null;
      remember(withSlot({kind:'remove',id:r.placement.placement_id},r));
      selPl=r.placement.placement_id;selObj=null;setTab('sel');refresh(true).then(()=>renderInspector()).catch(e=>toast(e.message,true));return r;
    },
    onChange:s=>{
      if(!studio.isConnected)return;
      if(s){const hint=document.getElementById('botHint');if(hint)hint.hidden=true;}
      showGaps(s?.checked);
      renderCatalogPreview();renderAct();
      if(!s)catalogFollow=false;
      document.getElementById('hint').textContent=s?(catalogFollow&&catalogSurfacePick?FOLLOW_HINT[catalogSurfacePick]:s.pose?'원하는 위치로 옮겨 주세요 · R 회전 · 배치 확정 / 취소':FLOOR_PROMPT):HINT[mode];
    },
  });
  cleanup.push(()=>{clearTimeout(catalogCheckTimer);catalogDraft.cancel();});
  let clip = null; // Ctrl+C로 기억한 제품·가구
  const copyPlacement = guard(async (plid) => {
    const r = await post(`/api/projects/${pid}/placements/${plid}/copy`, {});
    remember({ kind: "remove", id: r.placement.placement_id });
    selPl = r.placement.placement_id; selObj = null;
    toast(`${nameOf(r.placement.sku)}${eul(nameOf(r.placement.sku))} 하나 더 놓았어요`);
    await refresh(true);
  });
  // 크기 조절 (꾸미기 가구만): 슬라이더를 놓으면 저장
  // 스캔 가구 크기: 가운데·방향은 그대로 두고 폭·높이·깊이만 (바닥 높이는 서버가 그대로 둔다)
  const resizeObject = guard(async (id, size_m) => {
    const o = objOf(id);
    if (!o) return;
    remember({ kind: "objPose", id, pose: (project.scene_state.object_poses || {})[id] ? objNow(o) : null });
    await put(`/api/projects/${pid}/objects/${id}/pose`, { center_xz: [o.position[0], o.position[2]], yaw_rad: o.yaw_rad, size_m });
    await refresh(true);
  });
  const resizePlacement = guard(async (plid, size_m) => {
    rememberPlacement(plid);
    await api(`/api/projects/${pid}/placements/${plid}`, { method: "PATCH", body: JSON.stringify({ size_m, snap: false }) });
    await refresh(true);
  });
  // 장 끝 손잡이로 늘릴 수 있는 것: 수납장·하부장·키큰장 같은 장과 가벽
  // 아일랜드·아일랜드 식탁은 벽에서 떨어져 있어 앞뒤(깊이)로도 늘린다
  // 식탁·테이블·소파·침대·러그도 같은 손잡이로 늘린다 (어떤 가구인지는 js/stretch.js handlesFor)
  const STRETCH_MIN_M = { w: 0.1, d: 0.3 };
  const stretchOf = (sku) => (f2Of(sku) ? null : handlesFor(sku, decorOf(sku)?.group)); // v2 가구는 크기마다 모델이 따로라 늘이지 않는다
  // 늘리다가 닿으면 멈출 것: 벽과 바닥에 놓인 다른 가구·가전 (가전은 옆 여유만큼 띄운다)
  const stretchStops = (skipId) => {
    const gone = new Set(project.scene_state.hidden_walls || []);
    const box = (c, yaw, w, d) => { const u = [Math.cos(yaw - Math.PI / 2), Math.sin(yaw - Math.PI / 2)], f = [Math.cos(yaw), Math.sin(yaw)];
      return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => [c[0] + (u[0] * a * w) / 2 + (f[0] * b * d) / 2, c[1] + (u[1] * a * w) / 2 + (f[1] * b * d) / 2]); };
    const out = room.walls.filter((w) => !gone.has(w.wall_id)).map((w) => {
      const len = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
      return { pts: box([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2], Math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0]) + Math.PI / 2, len, w.thickness_m || 0.1) };
    });
    if (project.scene_state.placements.find((q) => q.placement_id === skipId)?.sku === "decor:rug") return out; // 러그는 가구 밑으로 들어가도 된다
    const hid = new Set(project.scene_state.hidden_objects || []);
    for (const o of room.objects) { // 바닥에 선 스캔 가구 (옆 수납장·싱크대까지 늘리면 딱 닿게)
      if (o.object_id === skipId || hid.has(o.object_id) || o.position[1] - o.bbox_m.h / 2 > 0.3) continue;
      const it = objectItem(o);
      out.push({ pts: box(it.xz, it.yaw, it.w, it.d) });
    }
    for (const q of project.scene_state.placements) {
      if (q.placement_id === skipId || q.in_cab === skipId || !q.size_m || q.base_m > 0 || q.sku === "decor:rug" || isPurifier(q.sku)) continue;
      out.push({ pts: box(q.center_xz, q.yaw_rad, q.size_m[0], q.size_m[2]), pad: sideNeed(q.sku) });
    }
    return out;
  };
  const stretchSave = guard(async (base, r, axis = "w") => {
    if (base.kind === "object") { // 스캔 가구: 늘리기 전 크기는 base에 있다 (깊이는 90° 돌려 본 장이라 w·d가 바뀌어 있다)
      const o = objOf(base.id);
      if (!o) return;
      const [w0, d0] = axis === "d" ? [base.d, base.w] : [base.w, base.d];
      remember({ kind: "objPose", id: o.object_id, pose: (project.scene_state.object_poses || {})[o.object_id] ? { center_xz: [...base.xz], yaw_rad: o.yaw_rad, size_m: [w0, o.bbox_m.h, d0] } : null });
      await put(`/api/projects/${pid}/objects/${o.object_id}/pose`, { center_xz: r.xz, yaw_rad: o.yaw_rad, size_m: [o.bbox_m.w, o.bbox_m.h, o.bbox_m.d] });
      await refresh(true);
      return;
    }
    const x = project.scene_state.placements.find((q) => q.placement_id === base.id);
    if (!x) return;
    if (x.cab) { // 맞춤장: 외경을 바꾸고, 잡지 않은 끝이 그대로 있게 가운데도 같이
      remember(groupOf(base.id) ? { kind: "multi", steps: [{ kind: "cabPatch", id: base.id, body: { outer_mm: { ...x.cab.outer_mm }, center_xz: [...base.xz] } }, ...cabSnap(setMates([base.id]).filter((i) => i !== base.id)).steps] }
        : { kind: "cabPatch", id: base.id, body: { outer_mm: { ...x.cab.outer_mm }, center_xz: [...base.xz] } }); // 세트면 비켜 선 옆 장도 되돌린다
      const got = await api(`/api/projects/${pid}/cabinets/${base.id}`, { method: "PATCH", body: JSON.stringify({ outer_mm: { [axis]: Math.round(r.w * 1000) }, center_xz: r.xz }) });
      if (got?.held) toast(got.held); // 든 제품 설치 규격에서 멈췄을 때
      await refresh(true);
      return;
    }
    const sized = (len) => (axis === "d" ? [x.size_m[0], x.size_m[1], len] : [len, x.size_m[1], x.size_m[2]]);
    const size_m = sized(r.w);
    remember({ kind: "pose", id: base.id, body: { center_xz: [...base.xz], yaw_rad: x.yaw_rad, size_m: sized(base.w), snap: false, slot: false } });
    await api(`/api/projects/${pid}/placements/${base.id}`, { method: "PATCH", body: JSON.stringify({ center_xz: r.xz, yaw_rad: x.yaw_rad, size_m, snap: false }) });
    await refresh(true);
  });
  const setWallPick = (on) => {
    if (on && measuring) setMeasuring(false);
    wallPicking = on;
    viewer.setWallPick(on);
    document.getElementById("plan")?.classList.toggle("wall-pick", !!(wallMove || on)); // 평면도도 바로: 문짝·여는 호 안을 눌러도 그 문 (다시 그리기 전에도)
    if (on) { selPl = null; selObj = null; armed = null; ghost(null); renderInspector(); setHint("철거할 벽을 누르세요 · 문·창 자리를 누르면 벽과 문·창 중 골라요 · Esc 취소"); }
    else setHint();
    renderDecorLib();
  };
  // 벽 길이 재기: 벽을 누르면 발치에 줄자 선이 그어지고, 잰 길이를 넣으면 그 벽을 기준으로 집 전체 치수를 바로잡는다
  const measureCard = document.getElementById("measureCard"), measureMm = document.getElementById("measureMm");
  const MEASURE_HINT = "줄자로 잴 벽을 3D에서 누르세요 · Esc 취소";
  // 도면이 붙어 있으면 재기 전에 도면 치수로 먼저 맞춰 보라고 권한다 (줄자 없이 집 전체가 맞춰진다)
  // 도면이 붙었는지, 도면에서 자리를 찾았는지에 따라 할 일을 다르게 알린다 (못 찾았는데 '먼저 맞추면 된다'고 하지 않게)
  const MEASURE_ASK = () => {
    const fp = project.floorplan;
    if (fp?.applied?.by === "plan") return "도면 치수로 만든 집이에요 · 잰 값은 이 벽에 적어 둬요";
    if (fp?.place && !fp.place.found && project.scan?.source !== "floorplan_image") return "도면 자리를 아직 못 찾았어요 · 벽 하나를 재면 그 비율로 고쳐요";
    return "줄자로 잴 벽을 누르세요 · 하나만 재도 다른 벽까지 고쳐요";
  };
  const tapedBy = (w) => w.measured?.length_m != null && (w.measured.by === "customer" || w.measured.by === "technician");
  const measureBtn = document.getElementById("measureBtn");
  const setMeasuring = (on) => {
    measuring = on ? { wall: null } : null;
    viewer.setWallPick(false); // 철거 고르기에서 넘어왔으면 붉은 물부터 뺀다
    viewer.setWallPick(!!on, false);
    viewer.setTape(null);
    measureCard.hidden = !on;
    measureCard.classList.remove("at-wall");
    measureCard.style.left = ""; measureCard.style.top = "";
    measureBtn.classList.toggle("on", !!on);
    measureBtn.setAttribute("aria-pressed", !!on);
    if (on) {
      if (wallPicking) { wallPicking = false; renderDecorLib(); }
      if (wallMatPick) setWallMatPick(false);
      if (wallDraw) setWallDraw(false);
      if (walking) setWalking(false);
      if (studio.dataset.view === "plan") setView("3d");
      selPl = null; selObj = null; armed = null; ghost(null); renderInspector(); showExtra(false); setHint(MEASURE_HINT);
      document.getElementById("measureAsk").textContent = MEASURE_ASK();
    } else { setHint(); if (project) renderInspector(); }
  };
  let measureAsked = null; // 30% 넘게 달라 한 번 물어본 '벽:길이'
  measureWall = (wid) => {
    const w = room.walls.find((q) => q.wall_id === wid);
    if (!w) return;
    measuring.wall = wid;
    viewer.setTape(w);
    measureAsked = null; measureCard.querySelector("button[type=submit]").textContent = "맞추기"; measureCard.classList.remove("asking"); document.getElementById("botBtn")?.toggleAttribute("hidden", false);
    document.getElementById("measureAsk").textContent = MEASURE_ASK();
    measureMm.value = tapedBy(w) ? fmtMm(w.measured.length_m) : "";
    measureMm.placeholder = `${room.source === "floorplan_image" ? "도면" : "스캔"} ${fmtMm(w.scanned.length_m)}`;
    document.getElementById("measureClear").hidden = !tapedBy(w);
    measureCard.classList.add("at-wall");
    trackMeasure();
    setHint("줄자로 잰 길이를 넣어 주세요 · 다른 벽을 눌러 바꿀 수 있어요 · Esc 취소");
    measureMm.focus({ preventScroll: true });
    renderInspector();
  };
  const trackMeasure = () => {
    if (!measuring?.wall) return;
    const w = room.walls.find((q) => q.wall_id === measuring.wall);
    if (!w) return;
    const r = canvasEl.getBoundingClientRect(), [sx, sy] = viewer.toScreen([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2], 0);
    const at = cardSpot([sx - r.left, sy - r.top], r, { width: measureCard.offsetWidth, height: measureCard.offsetHeight });
    measureCard.style.left = `${at.left}px`; measureCard.style.top = `${at.top}px`;
  };
  measureCard.onsubmit = guard(async (e) => {
    e.preventDefault();
    const w = room.walls.find((q) => q.wall_id === measuring?.wall);
    if (!w) return;
    const length_m = readLength(measureMm.value, w.scanned.length_m);
    if (length_m == null) { toast("잰 길이를 숫자로 넣어 주세요", true); measureMm.focus(); return; }
    const key = `${w.wall_id}:${length_m}`, go = measureCard.querySelector("button[type=submit]");
    try {
      await put(`/api/projects/${pid}/walls/${w.wall_id}/measured`, { length_m, by: "customer", confirm: measureAsked === key });
    } catch (e) {
      if (e.status !== 409) throw e;
      // 스캔과 30% 넘게 다르면 벽을 제대로 골랐는지 한 번만 묻는다. 같은 값으로 한 번 더 누르면 그대로 고친다
      measureAsked = key;
      document.getElementById("measureAsk").textContent = e.message;
      measureCard.classList.add("asking");
      document.getElementById("botBtn")?.toggleAttribute("hidden", true); // 하우니 얼굴이 묻는 말 끝을 가리지 않게
      go.textContent = "이 벽이 맞아요";
      measureMm.focus();
      return;
    }
    measureAsked = null; go.textContent = "맞추기"; measureCard.classList.remove("asking"); document.getElementById("botBtn")?.toggleAttribute("hidden", false);
    setMeasuring(false);
    await refresh(true);
    const k = project.scene_state.house_scale || 1;
    toast(Math.abs(k - 1) >= 0.0005 ? savedText(project)
      : room.walls.some((q) => q.measured?.by === "reference") ? "잰 벽에 맞춰 집 전체 치수를 바로잡았어요"
      : "이 벽 길이만 고쳤어요. 다른 잰 벽들과 차이가 커서 집 전체 비율에는 쓰지 않았어요");
  });
  measureCard.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); setMeasuring(false); } });
  document.getElementById("measureCancel").onclick = () => setMeasuring(false);
  document.getElementById("measureGo").onclick = () => setMeasuring(true);
  measureBtn.onclick = () => setMeasuring(!measuring);
  document.getElementById("rulerBtn").onclick = guard(() => openMeasureView(pid, () => refresh(true)));
  // 위 '벽 고치기'는 보던 화면 그대로 고치기를 켠다. 벽 카드의 '평면도에서 고치기'는 본 화면만 평면도로 바꾼다 (처음 만들 때 나오는 벽 확인 창은 다시 열지 않는다)
  // 벽은 '벽 고치기', 창·문은 '창·문' 모드에서만 고친다. 기본 화면은 배치·시뮬레이션만 (지예 12-15)
  document.getElementById("wallFixBtn").onclick = () => moveWallHandlers.set(wallMove?.kind !== "wall", "wall");
  document.getElementById("opFixBtn").onclick = () => moveWallHandlers.set(wallMove?.kind !== "op", "op");
  const swapEditView = () => setView(studio.dataset.view === "plan" ? "3d" : "plan");
  // 막 만든 집 첫 안내의 '벽 수정' 단계(도면 집): 처음 만들 때와 같은 벽 확인 창. 평소 벽 고치기는 본 화면에서 한다
  const planWalls = () => project.scan?.source === "floorplan_image" || (project.floorplan?.applied?.by === "plan" && project.floorplan?.place?.found);
  const openPlanEdit = guard(async () => {
    moveWallHandlers.set(false);
    const got = await openWallCheck({ pid, again: true });
    if (got === "skip") toast("도면으로 만든 벽만 여기서 고칠 수 있어요. 스캔한 벽은 3D에서 숨길 수 있어요", true);
    if (got === "saved") { await refresh(true); toast("고친 벽·문·창으로 3D를 다시 그렸어요"); }
  });
  document.getElementById("planFitBtn").onclick = guard(() => openPlanFit(pid, () => refresh(true)));
  document.getElementById("measureClear").onclick = guard(async () => {
    const wid = measuring?.wall;
    if (!wid) return;
    await api(`/api/projects/${pid}/walls/${wid}/measured`, { method: "DELETE" });
    setMeasuring(false);
    await refresh(true);
    toast("잰 값을 지웠어요");
  });
  const renderMeasured = () => {
    const list = document.getElementById("measuredList"), done = room.walls.filter(tapedBy);
    list.innerHTML = done.map((w) => `<li><span>잰 벽 <b>${fmtMm(w.measured.length_m)} mm</b></span><button class="ghost small" data-unmeasure="${esc(w.wall_id)}">지우기</button></li>`).join("");
    list.querySelectorAll("[data-unmeasure]").forEach((b) => (b.onclick = guard(async () => {
      await api(`/api/projects/${pid}/walls/${b.dataset.unmeasure}/measured`, { method: "DELETE" });
      await refresh(true);
      toast("잰 값을 지웠어요");
    })));
    document.getElementById("measureGo").textContent = done.length ? "다른 벽도 재기" : "잴 벽 고르기";
  };
  removeWall = guard(async (wid) => {
    await put(`/api/projects/${pid}/walls/${wid}/hidden`, { hidden: true });
    remember({ kind: "wallShow", id: wid }); // 성공한 뒤에만 되돌리기에 쌓는다
    setWallPick(false);
    // 구조벽인지는 스캔으로 알 수 없다: 화면에서만 바꿔 보는 것이고, 실제 철거는 현장 확인이 필요하다
    toast("벽을 철거해 봤어요 (가상 체험). 실제 철거 가능 여부는 현장에서 확인해요");
    await refresh(true);
  });
  // 벽 제거에서 문·창이 달린 벽을 누르면(어디를 누르든) 벽 / 창 1 / 문 1 … 중 지울 것을 고른다 (지예 12-16). 문·창이 없으면 바로 벽
  removeAt = async (wid, opId, ev) => {
    const hidden = project.scene_state.hidden_openings || [];
    const ops = room.openings.filter((o) => !o.closet && !hidden.includes(o.opening_id) && (o.wall_id === wid || o.opening_id === opId));
    if (!ops.length) return removeWall(wid);
    const markOp = (id) => { // 메뉴에서 가리킨 문·창: 평면도는 칠하고 3D는 테두리 (어느 것이 '창 1'인지)
      document.querySelectorAll("#plan [data-op]").forEach((g) => g.classList.toggle("hot", g.dataset.op === id));
      const o = ops.find((x) => x.opening_id === id), w = o && room.walls.find((x) => x.wall_id === o.wall_id);
      viewer.setEdgeFrame?.(w ? { key: `rm:${id}`, start: w.start, end: w.end, thick: w.thickness_m, rect: opEnds(o), edges: [] } : null);
    };
    const pick = await askRemove({ x: ev.clientX, y: ev.clientY, items: removeItems(ops.map((o) => ({ id: o.opening_id, type: o.type, offset_m: o.offset_m }))), onHover: markOp });
    if (pick === "wall") return removeWall(wid);
    const op = pick && ops.find((o) => o.opening_id === pick);
    if (op) return removeOpening(op);
  };
  const removeOpening = guard(async (op) => {
    await put(`/api/projects/${pid}/openings/${op.opening_id}/hidden`, { hidden: true });
    remember({ kind: "winShow", id: op.opening_id });
    setWallPick(false);
    const name = op.type === "window" ? "창" : op.type === "door" ? "문" : "트인 곳";
    toast(`${name}${josa(name, "을")} 지웠어요`, false, { label: "되돌리기", run: () => undoBtn.click() });
    await refresh(true);
  });
  // 벽 추가: 바닥에서 시작점과 끝점을 차례로 누르면 그 사이에 가벽을 세운다
  const WALL_T = 0.1, WALL_MIN = 0.3;
  const wallH = () => houseHeight(room.walls || []); // 새 벽은 지금 집 높이로 (바꾼 벽 높이·잰 높이까지 따른다)
  const setWallDraw = (on) => {
    if (on && wallMove) moveWallHandlers.set(false);
    wallDraw = on ? {} : null;
    if (on) { selPl = null; selObj = null; armed = null; ghost(null); renderInspector(); setHint("벽을 세울 시작점을 바닥에서 누르세요 · Shift를 누르고 있으면 벽에 딱 붙어요 · Esc 취소"); }
    else setHint();
    renderDecorLib();
  };
  wallPoint = guard(async (p) => {
    if (!wallDraw.start) { wallDraw.start = p; setHint("끝점을 누르세요 · Shift를 누르고 있으면 반듯하게 맞춰져요 · Ctrl+Z 시작점 다시 · Esc 취소"); return; }
    const [a, b] = [wallDraw.start, p], len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len < WALL_MIN) { toast("벽이 너무 짧아요. 30 cm 넘게 떨어진 곳을 눌러 주세요", true); return; }
    setWallDraw(false);
    // 집 벽(room.walls)으로 세운다: 평면도에 보이고 벽 고치기로 고른다 (지예 12-21: 가벽 배치로 세우면 둘 다 안 됐다). 높이는 서버가 옆 벽·지금 집 높이로
    const r = await wallOp("add", { start: a, end: b });
    await refresh(true);
    moveWallHandlers.set(true);
    moveWallHandlers.pick(r.wall_id);
    toast(`벽을 세웠어요 (길이 ${mm(len * 1000)} mm, 높이 ${mm(r.height_m * 1000)} mm). 끌어 옮기거나 높이를 바꿀 수 있어요`);
  });
  // 확장 (발코니 확장): 벽을 골라 수직으로 끌거나 mm로 옮긴다. 닿은 벽이 늘고 주는 것·새시와 합치기는 서버가 한다
  // (worker/wall_edit.move_wall). 같은 카드에서 벽 높이를 바꾸고 이 벽에 창을 낸다. 되돌리기는 서버에 남긴 그 전 집으로
  const MOVE_HINT = "고칠 벽을 누르세요";
  const OP_HINT = "넣을 창·문을 고르거나, 고칠 창·문을 누르세요 · Esc 그만";
  const ARM_HINT = "넣을 벽을 누르세요 · Esc 내려놓기";
  const wallById = (id) => room.walls.find((w) => w.wall_id === id);
  const moveSeg = (w, d) => movedSeg(w, d, room.walls);
  const wallOp = async (path, body, method = "POST") => { // path: '{벽 id}/move' 같은 벽 주소 뒤쪽
    const r = await api(`/api/projects/${pid}/walls/${path}`, { method, body: JSON.stringify(body) });
    remember({ kind: "wallUndo", op: { path, method, body } });
    return r;
  };
  // 옮길 수 있는 범위 안으로: 끝을 넘으면 그 끝에 멈추고 안내 (전에는 놓은 뒤에야 '옆 벽 끝을 넘어가요'로 막혔다)
  const fitMove = (w, d, stop = null) => fitMoveTo(w, d, room.walls, stop);
  const showMove = (d = wallMove?.d || 0, stop = wallMove?.stop) => {
    const w = wallMove?.id && wallById(wallMove.id);
    viewer.setTape(null);
    if (w) {
      const r = moveRange(w, room.walls), n = outward(w, room.walls), H = (x) => x.measured?.height_m || x.scanned?.height_m || 2.4;
      const ws = Math.abs(d) >= 0.001 ? movedWalls(w, d, room.walls).map((x) => { const o = wallById(x.wall_id); return { ...x, height_m: H(o), thickness_m: o.thickness_m }; }) : [];
      viewer.setWallPreview?.({ walls: ws, delta: [n[0] * d, n[1] * d], openings: room.openings.filter((o) => o.wall_id === w.wall_id).map((o) => o.opening_id),
        // 바닥 범위 띠는 옮기는 동안만 (지예: 고르기만 했는데 둘레에 이상한 범위가 보였다)
        band: ws.length ? { start: w.start, end: w.end, n, min: r.min, max: r.max, limit: stop?.kind === "limit" ? stop.end : null } : null });
    } else viewer.setWallPreview?.(null);
    const g = document.getElementById("draft");
    if (g && pv && w && Math.abs(d) >= 0.001) {
      const q = moveSeg(w, d);
      g.innerHTML = `<line class="wm-ghost" x1="${q.start[0]}" y1="${q.start[1]}" x2="${q.end[0]}" y2="${q.end[1]}" stroke-width="${Math.max(w.thickness_m || 0.1, pv.sw(3))}"/>`;
    } else if (g && wallMove) g.innerHTML = "";
    const inp = document.getElementById("wmD"), note = document.getElementById("wmNote");
    if (inp && document.activeElement !== inp) inp.value = Math.round(d * 1000);
    const rng = document.getElementById("wmR");
    if (rng && document.activeElement !== rng) rng.value = Math.round(d * 1000);
    if (note && w) note.textContent = moveNote(w, d, stop);
    const rg = document.getElementById("wmRange");
    if (rg && w) { const r = moveRange(w, room.walls); rg.textContent = `범위 안쪽 ${mm(-r.min * 1000)} · 바깥쪽 ${mm(r.max * 1000)} mm`; rg.title = "끄는 동안 바닥에 옅은 띠로 보여요"; }
  };
  const moveNote = (w, d, stop) => sharedMoveNote(w, d, stop, room.walls);
  const moveTo = guard(async (d) => {
    const w = wallMove?.id && wallById(wallMove.id);
    if (!w) return;
    d = fitMove(w, Math.round(d * 1000) / 1000).d;
    if (Math.abs(d) < 0.001) { toast("옮길 거리를 mm로 적어 주세요", true); return; }
    const r = await wallOp(`${w.wall_id}/move`, { distance_m: d });
    wallMove.d = 0; wallMove.stop = null; peekKey = "";
    if (r.removed?.includes(w.wall_id)) { wallMove.id = null; viewer.markWall(null); } // 합쳐 없어진 벽의 바닥 표시가 남지 않게
    toast(mergedText(r) || `벽을 ${d > 0 ? "바깥쪽" : "안쪽"}으로 ${mm(Math.abs(d) * 1000)} mm 옮겼어요${r.removed?.length ? ` · 짧아져 없어진 벽 ${r.removed.length}개` : ""}`);
    await refresh(true);
    viewer.setWallPreview?.(null);
    if (wallMove) { viewer.setTape(null); renderInspector(); if (!wallMove.id) setHint(wallMove.kind === "op" ? OP_HINT : MOVE_HINT); }
  });
  const PICKED_HINT = "고른 벽을 끌면 옮겨져요 (Alt: 안 붙게) · Esc 그만";
  let peekKey = ""; // 같은 자리 위에서는 안내 글을 다시 쓰지 않는다
  // 창·문 모드 (지예 12-16: 벽 고치기에 넣지 말고 가전·가구 배치처럼 따로). 넣을 창·문을 고르면(arm) 마우스가 가리키는
  // 벽 자리를 따라 테두리로 보이고, 벽을 누르면 거기에 넣는다. 놓은 창·문은 누르면 테두리로 크기, 가운데를 잡고 끌어 자리
  const armSize = (a, w) => { // 든 창·문의 크기 mm {w, sill, h}. 벽보다 넓으면 벽에 맞춘다
    if (a === "clip") return clipSize(opClip, w); // 복사한 창·문 붙여넣기
    const room_ = Math.floor((Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) - 0.3) * 100) * 10, top = wallTopMm(w);
    if (a === "door") return { w: Math.min(900, room_), sill: 0, h: Math.min(2100, top), name: "문" };
    const x = WIN_PRESETS[+a], v = presetMm(x, top);
    return { w: Math.min(x.w, room_), sill: v.sill, h: v.h, style: x.style, name: x.label };
  };
  opGhost = (o, d) => {
    const w = wallMove?.arm && o && hoverWallId && wallById(hoverWallId), g = w && armSize(wallMove.arm, w);
    const off = g && g.w >= OP_MIN.w && g.h >= OP_MIN.h ? newOpeningAt(w, o, d, g.w / 1000, room.walls, liveOps()) : null;
    if (wallMove) wallMove.ghost = off == null ? null : { wall: w.wall_id, off };
    viewer.setEdgeFrame?.(off == null ? null : { key: "new-op", start: w.start, end: w.end, thick: w.thickness_m, rect: { l: off * 1000, r: off * 1000 + g.w, b: g.sill, t: g.sill + g.h }, edges: [] });
  };
  const opArm = (a) => {
    if (!wallMove) return;
    wallMove.arm = a; wallMove.ghost = null;
    if (a) wallMove.op = null;
    viewer.setEdgeFrame?.(null);
    viewer.setWallPick(true, wallMove.arm ? "one" : false); // 든 동안만 가리킨 벽을 옅게
    setHint(a ? ARM_HINT : OP_HINT);
    renderInspector(); draw();
  };
  const liveOps = () => shownOpenings(room.openings, project.scene_state.hidden_openings); // 지운 창·문 자리는 비어 있다 (지예 12-22)
  const opSaved = (id) => (project.scene_state.doors || []).find((d) => d.opening_id === id) || null; // 단 문 디자인
  const opCopy = () => { // 고른 창·문을 복사 (지예 12-17: 다른 벽에 똑같이 붙여넣기)
    const o = wallMove?.kind === "op" && room.openings.find((x) => x.opening_id === wallMove.op);
    if (!o) return false;
    opClip = copyOpening(o, opSaved(o.opening_id));
    toast(`${o.type === "window" ? "창" : "문"}을 복사했어요 · Ctrl+V나 '붙여넣기'를 누르고 벽을 누르면 같은 것이 들어가요`);
    renderInspector();
    return true;
  };
  const opPaste = () => { if (wallMove?.kind === "op" && opClip) { opArm("clip"); return true; } return false; };
  const placeOpening = guard(async (w, off) => {
    const a = wallMove.arm, g = armSize(a, w);
    if (g.w < OP_MIN.w || g.h < OP_MIN.h) { toast(`이 벽에는 ${g.name}${josa(g.name, "이")} 들어갈 자리가 모자라요`, true); return; }
    const paste = a === "clip" ? opClip : null;
    const r = await wallOp(`${w.wall_id}/openings`, paste ? clipBody(paste, g, off) : { type: a === "door" ? "door" : "window", width_m: g.w / 1000, ...(a === "door" ? {} : { height_m: g.h / 1000, sill_m: g.sill / 1000, style: g.style }), ...(off != null ? { offset_m: off } : {}) });
    let lost = false;
    if (paste?.design) { // 복사한 문 디자인도 같이 단다. 이 자리에 못 달면 기본 문으로 둔다
      try { await put(`/api/projects/${pid}/doors/${r.opening_id}`, paste.design); } catch { lost = true; }
    }
    toast(paste ? `${g.name}${josa(g.name, "을")} 붙여넣었어요${lost ? " · 문 디자인은 이 자리에 맞지 않아 기본 문으로 넣었어요" : ""} · Ctrl+V로 또 붙여넣어요`
      : `${g.name}${josa(g.name, "을")} 넣었어요 · 테두리를 끌면 크기, 가운데를 잡고 끌면 자리가 바뀌어요`);
    await refresh(true);
    if (wallMove) { wallMove.arm = null; wallMove.ghost = null; wallMove.op = r.opening_id; viewer.setWallPick(true, false); setHint(OP_HINT); renderInspector(); draw(); }
  });
  const opPick = (id, opId) => { // 창·문을 누르면 그것을 고르고, 든 창·문이 있으면 누른 벽에 넣는다 (마우스가 없으면 벽 가운데)
    const w = wallById(id);
    if (opId && liveOps().some((o) => o.opening_id === opId)) { wallMove.op = opId; if (wallMove.arm) opArm(null); else { renderInspector(); draw(); } return; }
    if (wallMove.arm && w) { placeOpening(w, wallMove.ghost?.wall === id ? wallMove.ghost.off : null); return; }
    wallMove.op = null; setHint(OP_HINT); renderInspector(); draw();
  };
  let opFrame = null; // 고른 창·문 테두리 (다른 벽 위로 끌다가 돌아오면 다시 그린다)
  const opCard = (box) => {
    const gone = project.scene_state.hidden_openings || [], a = wallMove.arm;
    const sel = room.openings.find((o) => o.opening_id === wallMove.op && !gone.includes(o.opening_id)), w = sel && wallById(sel.wall_id);
    if (!w) wallMove.op = null;
    const tab = wallMove.tab || "pos", doorDesign = !!w && sel.type !== "window" && tab === "design";
    if (openingDoors?.active() && (!doorDesign || openingDoors.active() !== sel.opening_id)) { openingDoors.close(); return; } // 닫으면 이 카드를 다시 그린다
    viewer.markWall(null);
    opFrame = null;
    if (!a) viewer.setEdgeFrame?.(null);
    edgeRows = null; edgeNow = null;
    const tileKind = (k) => (k === "door" ? { type: "door" } : k === "clip" ? opClip : { type: "window", ...WIN_PRESETS[+k] }); // 버튼 그림 (지예 12-22: 글만 말고 종류마다 맞춘 선 그림도)
    const tile = (k, label, title) => `<button class="chip op-tile${a === k ? " on" : ""}" data-op-arm="${k}" aria-pressed="${a === k}" title="${esc(title)}">${opIcon(tileKind(k))}<span>${label}</span></button>`;
    const addTip = a ? "벽에 마우스를 올리면 들어갈 자리가 보여요. 누르면 거기에 넣어요. 다시 누르거나 Esc로 내려놓아요." : "넣을 창·문을 고른 뒤 벽을 누르세요. 이미 있는 창·문은 3D나 평면도에서 누르면 고쳐요.";
    const addHtml = (head) => `<section class="wm-sec${head ? "" : " op-add"}" aria-label="넣을 창·문">${head ? `<h3>${head}</h3>` : ""}
          <div class="sz-presets" role="group" aria-label="넣을 창·문" title="${esc(addTip)}">${WIN_PRESETS.map((x, i) => tile(String(i), x.label, `폭 ${mm(x.w)} mm · ${presetTitle(x, wallTopMm(null))}`)).join("")}${tile("door", "문", "폭 900 mm 문")}${opClip ? tile("clip", clipLabel(opClip), "복사한 창·문을 같은 크기·모양으로 넣어요 (Ctrl+V)") : ""}</div>
          </section>`;
    let selHtml = "", selWire = null;
    if (w) {
      const L = Math.round(Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) * 1000), H = Math.round((w.measured?.height_m || w.scanned.height_m) * 1000);
      const win = sel.type === "window", door = !win, e0 = opEnds(sel), span = openingSpan(sel, room.walls, liveOps()), style = sel.style || "auto";
      const lim = { span: span ? span.map((v) => Math.round(v * 1000)) : [0, L], top: H, door };
      const name = win ? "창" : "문";
      const cell = (k, label) => `<label class="sz-f">${label}<input type="number" inputmode="numeric" data-endmm="${k}" step="10" aria-label="${name} ${label} (mm)"></label>`;
      // 위치 조정: 그림 위에 폭, 옆에 높이 (지예 12-16 스케치). 슬라이더는 3D 테두리 끌기 계산에만 쓰고 숨긴다
      const posHtml = `<div class="op-tab" role="tabpanel" aria-labelledby="opTab-pos">
          <div class="op-fig">${cell("w", "폭")}<span></span><div class="op-wall" aria-hidden="true"><div class="op-shape${win ? " win" : ""}"></div></div>${cell("h", "높이")}${win ? cell("s", "창 아래") : ""}</div>
          <p class="sz-unit op-unit">단위 mm</p>
          ${endsHtml("x", "", [0, L], [e0.l, e0.r], { names: ["왼쪽 끝", "오른쪽 끝"] })}
          ${endsHtml("y", door ? "높이" : "아래·위", [0, H], [e0.b, e0.t], { keys: ["b", "t"], only: door ? "t" : null, names: ["아래 끝", "위 끝"] })}
          ${door && sel.operation !== "sliding" ? `<h3 class="op-sub">여는 쪽</h3><div class="sz-presets"><button class="chip" data-wm-flip="swing">안팎 바꾸기</button>${sel.hinge === "both" ? "" : `<button class="chip" data-wm-flip="hinge">경첩 바꾸기</button>`}</div>` : ""}</div>`;
      const designHtml = `<div class="op-tab" role="tabpanel" aria-labelledby="opTab-design">${win
        ? `<h3 class="op-sub">창 종류</h3><div class="sz-presets" role="group" aria-label="창 종류">${WIN_STYLES.map(([k, t]) => `<button class="chip${k === style ? " on" : ""}" data-wm-style="${k}" aria-pressed="${k === style}">${t}</button>`).join("")}</div>`
        : `<div id="opDesign" class="op-design"></div>`}</div>`;
      const info = openingInfo(sel, door ? opSaved(sel.opening_id) : null, openingDoors?.modelName);
      selHtml = `<section class="wm-sec op-sel" aria-label="고른 ${name}" data-orig="op:${esc(sel.opening_id)}">
          <dl class="op-info">${info.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>
          <div class="seg2 op-tabs" role="tablist" aria-label="고른 ${name} 고치기" style="--n:3">${[["pos", "위치 조정", "3D에서 가운데를 잡고 끌면 자리가 바뀌어요. 다른 벽 위로 끌어 놓으면 그 벽으로 가요. 테두리의 점을 끌면 크기가 바뀌어요."], ["design", "디자인"], ["add", "더 넣기", "다른 창·문을 벽에 더 넣어요"]].map(([k, t, tip]) => `<button type="button" role="tab" id="opTab-${k}" data-op-tab="${k}" class="${k === tab ? "on" : ""}" aria-selected="${k === tab}"${tip ? ` title="${esc(tip)}"` : ""}>${t}</button>`).join("")}</div>
          ${tab === "add" ? addHtml("") : `${tab === "design" ? designHtml : posHtml}
          <div class="op-acts"><button class="ghost small" id="wmOpCopy" title="Ctrl+C · 다른 벽에 같은 ${name}${josa(name, "을")} 붙여넣어요">복사</button><button class="danger small op-del" id="wmOpGone">삭제</button></div>`}</section>`;
      selWire = () => {
        let cur = e0;
        const fig = box.querySelector(".op-shape");
        const shape = (e) => { if (!fig) return; const f = opFigure(door ? { ...e, b: 0 } : e, H); Object.assign(fig.style, { width: `${f.w}px`, height: `${f.h}px`, bottom: `${f.b}px` }); };
        shape(e0);
        const saveOp = guard(async (e) => {
          if (["l", "r", "b", "t"].every((k) => Math.abs(e[k] - e0[k]) < 5)) return;
          const before = opBody(sel);
          await put(`/api/projects/${pid}/openings/${sel.opening_id}/size`, opFromEnds(door ? { ...e, b: 0 } : e));
          remember({ kind: "opSize", id: sel.opening_id, body: before });
          await refresh(true);
        });
        box.querySelectorAll("[data-op-tab]").forEach((b) => (b.onclick = () => { wallMove.tab = b.dataset.opTab; renderInspector(); }));
        if (tab === "pos") {
          wireEnds(box, e0, lim, { onInput: (e) => { cur = e; shape(e); }, onCommit: saveOp });
          const thumb = (row, k) => box.querySelector(`[data-ends="${row}"] [data-end="${k}"]`);
          edgeRows = { l: thumb("x", "l"), r: thumb("x", "r"), b: thumb("y", "b"), t: thumb("y", "t") };
          edgeNow = () => ({ ...cur });
        }
        opFrame = { key: sel.opening_id, start: w.start, end: w.end, thick: w.thickness_m, rect: { ...e0 }, edges: ["l", "r", "b", "t"].filter((k) => edgeRows?.[k]) };
        if (!a) viewer.setEdgeFrame?.(opFrame);
        box.querySelectorAll("[data-wm-flip]").forEach((b) => (b.onclick = () => turnDoor(sel, b.dataset.wmFlip)));
        box.querySelectorAll("[data-wm-style]").forEach((b) => (b.onclick = () => b.dataset.wmStyle !== style && resizeOpening(sel, { w: Math.round(sel.width_m * 1000), h: Math.round(sel.height_m * 1000), style: b.dataset.wmStyle })));
        if (box.querySelector("#wmOpCopy")) box.querySelector("#wmOpCopy").onclick = opCopy;
        if (box.querySelector("#wmOpGone")) box.querySelector("#wmOpGone").onclick = guard(async () => {
          await put(`/api/projects/${pid}/openings/${sel.opening_id}/hidden`, { hidden: true });
          remember({ kind: "winShow", id: sel.opening_id });
          wallMove.op = null;
          await refresh(true);
          if (wallMove) renderInspector();
          toast(`${name}${josa(name, "을")} 지웠어요`, false, { label: "되돌리기", run: () => undoBtn.click() });
        });
        // 문 디자인: 따로 창을 띄우지 않고 이 탭 안에 (지예 12-16). 처음 열면 문 패널이 이 카드를 다시 그린다
        if (doorDesign && openingDoors) { if (openingDoors.active() === sel.opening_id) openingDoors.panel(box.querySelector("#opDesign"), { embed: true }); else openingDoors.open(sel.opening_id); }
      };
    }
    box.innerHTML = `<div class="wm edge3d">
        <div class="wm-head"><h2 class="insp-name">${w ? `고른 ${sel.type === "window" ? "창" : "문"}` : "창·문"}</h2><button class="ghost small" id="wmClose" aria-label="창·문 그만">닫기</button></div>
        ${w ? selHtml : addHtml("넣기")}</div>`;
    box.querySelector("#wmClose").onclick = () => moveWallHandlers.set(false);
    box.querySelectorAll("[data-op-arm]").forEach((b) => (b.onclick = () => opArm(wallMove.arm === b.dataset.opArm ? null : b.dataset.opArm)));
    selWire?.();
  };
  // ---- 집 천장 높이 (벽 고치기 > 천장 탭). 조명·커튼·맞춤장 판은 숫자만 보이고 '바꾸기'를 누르면 여기로 온다 ----
  const loadCeil = async () => {
    try { ceilInfo = await api(`/api/projects/${pid}/ceiling`); } catch { ceilInfo = null; }
    if (wallMove?.kind === "wall") renderInspector();
  };
  const ceilSecHtml = (cur) => {
    const b = ceilInfo?.base, v = b?.mm > 0 ? Math.round(b.mm) : "";
    return `<section class="wm-sec" ${paneAttr("ceil", cur)} aria-label="천장 높이" data-orig="ceil">
      <p class="wm-meta" title="${esc(CEIL_TIP)}">${ceilInfo ? esc(ceilingLine(b)) : "천장 높이 읽는 중"}</p>
      <div class="sz-row"><label class="sz-f"><input type="number" inputmode="numeric" id="wmCeil" min="1800" max="4000" step="10" value="${v}" placeholder="2400" aria-label="천장 높이 (mm)"></label><span class="sz-unit">mm</span><button class="primary small" id="wmCeilGo">저장</button></div>
      ${v && !b.confirmed ? `<div class="sz-presets"><button class="chip" id="wmCeilOk" title="스캔한 높이가 맞으면 확인해 둬요">${mm(v)} mm가 맞아요</button></div>` : ""}</section>`;
  };
  const saveCeil = guard(async (mmv, src = "reported") => {
    if (!Number.isFinite(mmv) || mmv < 1800 || mmv > 4000) { toast("천장 높이는 1,800~4,000 mm로 넣어 주세요", true); return; }
    const r = await api(`/api/projects/${pid}/ceiling`, { method: "PUT", body: JSON.stringify({ base_mm: Math.round(mmv), base_source: src, base_confirmed: true }) });
    ceilInfo = { ...ceilInfo, ...r };
    project.scene_state = r.scene_state;
    toast(`천장 높이를 ${mm(mmv)} mm로 저장했어요`);
    lighting?.refreshContext?.(); curtains?.refresh?.();
    await refresh(true);
  });
  const wireCeil = (box) => {
    const inp = box.querySelector("#wmCeil");
    if (!inp) return;
    inp.onkeydown = (e) => { e.stopPropagation(); if (e.key === "Enter") saveCeil(+inp.value); };
    box.querySelector("#wmCeilGo").onclick = () => saveCeil(+inp.value);
    const ok = box.querySelector("#wmCeilOk");
    if (ok) ok.onclick = () => saveCeil(ceilInfo.base.mm, ceilInfo.base.src === "measured" ? "measured" : "scan");
  };
  // 다른 판(조명·커튼·맞춤장)에서 '천장 높이 바꾸기': 벽 고치기를 천장 탭으로 연다
  const openCeilEdit = () => {
    if (wallMove?.kind !== "wall") moveWallHandlers.set(true, "wall");
    wallMove.wtab = "ceil";
    renderInspector();
  };
  moveWallHandlers = {
    set: (on, kind = "wall") => { // kind "wall": 벽 고치기, "op": 창·문
      if (on) {
        if (wallPicking) setWallPick(false);
        if (wallDraw) setWallDraw(false);
        if (measuring) setMeasuring(false);
        selPl = null; selObj = null; armed = null; ghost(null);
      }
      if (openingDoors?.active()) openingDoors.close(); // 문 디자인 창은 창·문 카드에서 연다. 켜고 끌 때 닫는다
      viewer.setEdgeFrame?.(null); edgeRows = null; edgeNow = null;
      wallMove = on ? { id: null, d: 0, stop: null, kind } : null;
      if (on && kind === "wall") loadCeil();
      for (const [b, k] of [["wallFixBtn", "wall"], ["opFixBtn", "op"]]) { const el = document.getElementById(b), is = !!on && kind === k; el?.classList.toggle("on", is); el?.setAttribute("aria-pressed", String(is)); }
      viewer.setWallPick(!!on, kind === "op" ? false : "one"); // 벽 고치기는 누른 벽 하나만 (같은 줄로 이어진 옆 벽까지 잡지 않게). 창·문 모드는 벽에 색을 입히지 않는다
      viewer.setTape(null);
      viewer.setWallPreview?.(null);
      viewer.markWall(null);
      setHint(on ? (kind === "op" ? OP_HINT : MOVE_HINT) : undefined);
      renderDecorLib(); renderInspector(); draw();
    },
    pick: (id, opId) => {
      if (!wallMove || !wallById(id)) return;
      if (wallMove.kind === "op") { opPick(id, opId); return true; } // 창·문 모드: 벽은 고르지 않는다
      // 벽 고치기: 창·문 자리를 눌러도 그 벽 (창·문은 '창·문' 모드에서)
      // 다른 벽을 누르면 그 벽을 고르기만 한다. 옮기기는 잡고 끌 때만 (지예 12-16: 누른 자리로 옮겨지는 게 불편. 나란한 벽 줄에는 끄는 동안 붙는다)
      wallMove.id = id; wallMove.d = 0; wallMove.stop = null; wallMove.op = null; peekKey = "";
      showMove();
      setHint(PICKED_HINT);
      renderInspector(); draw();
    },
    // 마우스를 올린 자리: 위에 한 줄로 알려 준다 (고른 벽 위면 끌어서 옮기기, 다른 벽 위면 고르기)
    hover: (p) => {
      const w = wallMove?.kind === "wall" && wallMove.id && wallById(wallMove.id);
      if (!w) return;
      // 안내 글만 바꾼다. 고른 벽을 커서 자리로 옮겨 그리지 않는다 (지예 12-11: 벽이 마우스를 따라오는 것 빼기)
      const key = !p || !hoverWallId ? "" : hoverWallId === w.wall_id ? "grab" : "pick";
      if (key === peekKey) return;
      peekKey = key;
      setHint(key === "grab" ? "이 벽을 누른 채 끌면 옮겨져요" : key === "pick" ? "누르면 이 벽을 골라요" : PICKED_HINT);
    },
    drag: (p, o = {}) => {
      const w = wallMove?.kind === "wall" && wallMove.id && wallById(wallMove.id);
      if (!w || !p) return;
      const s0 = snapMove(w, pullDistance(w, p, room.walls), room.walls, o), r = fitMove(w, s0.d, s0.stop);
      wallMove.d = r.d; wallMove.stop = r.stop;
      showMove();
    },
    drop: (p, o) => { moveWallHandlers.drag(p, o); if (wallMove?.id) moveTo(wallMove.d); },
    card: (box) => {
      const opk = wallMove.kind === "op";
      if (opk) { opCard(box); return; } // 창·문은 벽 고치기 카드가 아니라 따로 (지예 12-16)
      const w = wallMove.id && wallById(wallMove.id), title = "벽 고치기";
      wallMove.op = null; // 벽 고치기에서는 창·문을 고르지 않는다
      viewer.setEdgeFrame?.(null); edgeRows = null; edgeNow = null;
      const planBtn = viewer.planOnly ? "" : `<button class="ghost small" id="wmPlan" title="벽 고치기를 켠 채 보는 화면만 바꿔요">${studio.dataset.view === "plan" ? "3D에서 고치기" : "평면도에서 고치기"}</button>`;
      if (!w) { // 아직 벽을 안 골랐다: 3D에서 누르라고 하고, 평면도로 바꿔 고칠 수도 있게 (지예: 3D 그대로 고치거나 평면도로 바꿔 고치기)
        wallMove.id = null;
        const t0 = wallMove.wtab === "ceil" ? "ceil" : "draw";
        box.innerHTML = `<div class="wm"><div class="wm-head"><h2 class="insp-name">${title}</h2><button class="ghost small" id="wmClose" aria-label="${title} 그만">닫기</button></div>
          ${paneTabs("벽 고치기", [["draw", "벽", "3D나 평면도에서 벽을 눌러 골라요"], ["ceil", "천장", CEIL_TIP]], t0)}
          <div class="sz-presets" ${paneAttr("draw", t0)}>${planBtn}<button class="ghost small" id="wmDraw" title="바닥에서 시작점과 끝점을 눌러 벽을 세워요">새 벽 그리기</button></div>
          ${ceilSecHtml(t0)}</div>`;
        wirePaneTabs(box, (k) => (wallMove.wtab = k));
        wireCeil(box);
        box.querySelector("#wmClose").onclick = () => moveWallHandlers.set(false);
        const pb = box.querySelector("#wmPlan"); if (pb) pb.onclick = swapEditView;
        const dr = box.querySelector("#wmDraw"); if (dr) dr.onclick = () => setWallDraw(true);
        return;
      }
      viewer.markWall(w);
      const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), H = w.measured?.height_m || w.scanned.height_m;
      const sash = sashDistance(w, room.walls), top = Math.round(Math.max(...room.walls.map((q) => q.measured?.height_m || q.scanned.height_m)) * 1000);
      const gone = project.scene_state.hidden_openings || [];
      const ops = room.openings.filter((o) => o.wall_id === w.wall_id && !gone.includes(o.opening_id)).length, rng = moveRange(w, room.walls);
      // 단면: 벽 앞모습에 문·창(그림만). 벽 높이·길이는 3D 테두리나 mm 칸으로 (창·문은 '창·문' 모드에서)
      const wsOps = room.openings.filter((o) => o.wall_id === w.wall_id && !gone.includes(o.opening_id));
      // 벽 길이: 양 끝에 붙은 수직 벽을 옮겨 늘이고 줄인다 (지예: 벽 길이도 양 옆으로)
      const Lmm = Math.round(L * 1000), lenE = lengthEnds(w, room.walls, room.openings);
      const wsRow = (k, label, [lo, hi], v, aria = label) => `<div class="ws-row${label ? "" : " bare"}">${label ? `<label for="ws_${k}">${label}</label>` : ""}<input type="range" id="ws_${k}" data-ws="${k}" min="${lo}" max="${hi}" step="1" value="${v}" aria-label="${aria}"><input type="number" inputmode="numeric" data-wsn="${k}" min="${lo}" max="${hi}" step="1" value="${v}" aria-label="${aria} (mm)"><span class="sz-unit">mm</span></div>`;
      const wtab = wallMove.wtab || "move"; // 고른 탭은 다른 벽을 골라도 그대로 (다시 그려도)
      // 크기는 3D에서 테두리를 잡고 끌어 바꾼다. 슬라이더는 안 보이고(손잡이가 그 값을 쓴다) mm 칸만 (지예 12-15: 슬라이더 금지)
      box.innerHTML = `<div class="wm edge3d">
        <div class="wm-head"><h2 class="insp-name">${title}</h2><span>${planBtn}<button class="ghost small" id="wmClose" aria-label="${title} 그만">닫기</button></span></div>
        <p class="wm-meta">길이 ${mm(L * 1000)} · 높이 ${mm(H * 1000)} · 두께 ${mm((w.thickness_m || 0.1) * 1000)} mm${ops ? ` · 문·창 ${ops}개` : ""}</p>
        ${paneTabs("벽 고치기", [["move", "옮기기", "벽을 누른 채 끌거나, 맞추고 싶은 나란한 벽을 누르면 그 줄까지 옮겨요. 닿은 벽은 따라 늘고 줄어요."], ["size", "길이·높이", "3D에서 벽 테두리의 동그라미를 잡고 끌어도 바뀌어요"], ["remove", "철거", "3D에서 이 벽을 없애 봐요. Ctrl+Z로 다시 세워요."], ["ceil", "천장", CEIL_TIP]], wtab)}
        <section class="wm-sec" ${paneAttr("size", wtab)} aria-label="길이·높이" data-orig="wall:${esc(w.wall_id)}">
          <div class="ws-box"><div id="wsBox"></div></div>
          <div>${lenE.a || lenE.b ? endsHtml("len", "길이", [Math.min(0, lenE.a?.lo ?? 0), Math.max(Lmm, lenE.b?.hi ?? Lmm)], [0, Lmm], { keys: ["a", "b"], only: !lenE.a ? "b" : !lenE.b ? "a" : null, names: ["시작 쪽 끝", "끝 쪽 끝"] }) : ""}
          ${wsRow("h", "", wallHeightLimits(), Math.round(H * 1000), "벽 높이")}
          <div class="sz-presets"><button class="chip" data-wm-h="900">난간벽 900</button><button class="chip" data-wm-h="1200">허리벽 1,200</button><button class="chip" data-wm-h="${ceilInfo?.base?.mm || top}">천장까지 ${mm(ceilInfo?.base?.mm || top)}</button></div></div>
          </section>
        <section class="wm-sec" ${paneAttr("move", wtab)} aria-label="옮기기" data-orig="wall:${esc(w.wall_id)}">
          <input type="range" class="wm-range" id="wmR" min="${Math.round(rng.min * 1000)}" max="${Math.round(rng.max * 1000)}" step="10" value="${Math.round((wallMove.d || 0) * 1000)}" aria-label="옮길 거리 (왼쪽 안쪽, 오른쪽 바깥쪽)">
          <div class="sz-row"><label class="sz-f"><input type="number" inputmode="numeric" id="wmD" step="10" min="${Math.round(rng.min * 1000)}" max="${Math.round(rng.max * 1000)}" value="${Math.round((wallMove.d || 0) * 1000)}" aria-label="바깥쪽으로 옮길 거리 (mm, 안쪽은 -)"></label><span class="sz-unit">mm</span><button class="primary small" id="wmGo">옮기기</button></div>
          <div class="sz-presets"><button class="chip" data-wm-step="-100">안쪽 100</button><button class="chip" data-wm-step="100">바깥쪽 100</button>${sash && sash <= rng.max + 0.001 ? `<button class="chip" id="wmSash" title="나란한 바깥 벽까지 밀어 하나로 합쳐요">새시까지 ${mm(sash * 1000)}</button>` : ""}</div>
          <p class="hint-sm wm-range-t" id="wmRange"></p>
          <p class="wm-note" id="wmNote" aria-live="polite"></p></section>
        <section class="wm-sec" ${paneAttr("remove", wtab)} aria-label="철거">
          <button class="ghost small" id="wmRemove" title="Ctrl+Z로 다시 세워요">이 벽 철거하기</button></section>
        ${ceilSecHtml(wtab)}
        <p class="wm-warn" title="실제 공사 전에 꼭 확인하세요. 내력벽은 옮기거나 없앨 수 없고, 발코니 확장은 관리주체 동의와 행위 신고가 필요할 수 있어요.">공사 전 확인: 내력벽은 못 옮겨요 · 확장은 신고가 필요할 수 있어요</p></div>`;
      wirePaneTabs(box, (k) => (wallMove.wtab = k));
      wireCeil(box);
      const $ = (id) => box.querySelector(`#${id}`);
      $("wmClose").onclick = () => moveWallHandlers.set(false);
      if ($("wmPlan")) $("wmPlan").onclick = swapEditView;
      // 벽 제거 (지예 12-15: 본 화면 벽 고치기에 없었다). 철거 타일과 같은 removeWall: 숨기기 + 되돌리기. 벽 고치기는 켠 채로 다음 벽을 고른다
      $("wmRemove").onclick = async () => {
        const id = w.wall_id;
        Object.assign(wallMove, { id: null, d: 0, stop: null, op: null });
        viewer.markWall(null); viewer.setWallPreview?.(null); viewer.setTape(null);
        await removeWall(id);
        if (wallMove) { viewer.setWallPick(true, "one"); setHint(MOVE_HINT); renderInspector(); }
      };
      const dIn = $("wmD");
      dIn.oninput = () => { Object.assign(wallMove, fitMove(w, (+dIn.value || 0) / 1000)); showMove(); };
      dIn.onchange = () => { dIn.value = Math.round(wallMove.d * 1000); }; // 범위 밖으로 적었으면 끝 값으로 고쳐 보인다
      dIn.onkeydown = (e) => { e.stopPropagation(); if (e.key === "Enter") moveTo(wallMove.d); };
      $("wmGo").onclick = () => moveTo(wallMove.d);
      const rIn = $("wmR"); // 옮길 거리 슬라이더: 끄는 동안 3D에 미리 보이고, 놓으면 옮긴다
      rIn.oninput = () => { Object.assign(wallMove, fitMove(w, (+rIn.value || 0) / 1000)); showMove(); };
      rIn.onchange = () => moveTo(wallMove.d);
      rIn.onkeydown = (e) => e.stopPropagation();
      box.querySelectorAll("[data-wm-step]").forEach((b) => (b.onclick = () => { Object.assign(wallMove, fitMove(w, Math.round((wallMove.d || 0) * 1000 + +b.dataset.wmStep) / 1000)); showMove(); }));
      $("wmSash")?.addEventListener("click", () => moveTo(sash));
      const setH = guard(async (h) => {
        if (!Number.isFinite(h) || h < 100 || h > 5000) { toast("벽 높이는 100 ~ 5,000 mm로 적어 주세요", true); return; }
        const r = await wallOp(`${w.wall_id}/height`, { height_m: h / 1000 }, "PUT");
        toast(`벽 높이를 ${mm(h)} mm로 바꿨어요${r.openings_removed?.length ? ` · 들어갈 자리가 없는 문·창 ${r.openings_removed.length}개는 뺐어요` : ""}`);
        await refresh(true);
      });
      box.querySelectorAll("[data-wm-h]").forEach((b) => (b.onclick = () => setH(+b.dataset.wmH)));
      const val = (k) => Math.round(+box.querySelector(`[data-wsn="${k}"]`)?.value);
      let len = { a: 0, b: Lmm }; // 벽 길이 양 끝 (끄는 중)
      const drawSection = () => {
        // 길이를 끄는 중이면 늘고 준 벽으로 그린다 (문·창은 제자리)
        const u = [(w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L], at = (mmv) => [w.start[0] + (u[0] * mmv) / 1000, w.start[1] + (u[1] * mmv) / 1000];
        const wd = len.a || len.b !== Lmm ? { ...w, start: at(len.a), end: at(len.b) } : w;
        const od = len.a ? wsOps.map((o) => ({ ...o, offset_m: o.offset_m - len.a / 1000 })) : wsOps;
        $("wsBox").innerHTML = sectionSvg(wd, od, { heightMm: val("h"), was: wd === w ? null : { x: -len.a, w: Lmm } });
      };
      const lenRow = box.querySelector('[data-ends="len"]');
      lenRow?.querySelectorAll("[data-end]").forEach((inp) => {
        const k = inp.dataset.end, e = lenE[k];
        inp.oninput = () => {
          const v = Math.min(Math.max(+inp.value, e.lo), e.hi);
          len = { ...len, [k]: k === "a" ? Math.min(v, len.b - 300) : Math.max(v, len.a + 300) };
          inp.value = len[k]; endsBand(lenRow, len.a, len.b); drawSection();
          setHint(`벽 ${k === "a" ? "시작" : "끝"} 쪽 끝을 ${mm(Math.abs(len[k] - (k === "a" ? 0 : Lmm)))} mm ${(k === "a" ? -len.a : len.b - Lmm) >= 0 ? "늘여요" : "줄여요"} · 그 끝에 붙은 벽이 같이 옮겨져요`);
        };
        inp.onchange = guard(async () => {
          const m = lengthMove(w, e, len[k]);
          if (Math.abs(m.d) < 0.01) { len = { a: 0, b: Lmm }; inp.value = k === "a" ? 0 : Lmm; endsBand(lenRow, 0, Lmm); drawSection(); setHint(PICKED_HINT); return; } // 제자리로 돌려놓았으면 그대로
          await wallOp(`${m.wall_id}/move`, { distance_m: m.d });
          toast(`벽 길이를 ${mm(len.b - len.a)} mm로 바꿨어요 (끝에 붙은 벽을 옮겼어요)`);
          await refresh(true);
          if (wallMove) renderInspector();
        });
        inp.onkeydown = (ev) => ev.stopPropagation();
        inp.onpointerdown = (ev) => ev.stopPropagation();
      });
      const commit = () => setH(val("h"));
      box.querySelectorAll("[data-ws]").forEach((r) => {
        const n = box.querySelector(`[data-wsn="${r.dataset.ws}"]`);
        r.oninput = () => { n.value = r.value; drawSection(); };
        r.onchange = () => commit();
        r.onkeydown = (e) => e.stopPropagation();
        n.oninput = () => { r.value = n.value; drawSection(); };
        n.onkeydown = (e) => e.stopPropagation(); // 칸에 적는 동안 편집기 단축키 없음. Enter·칸을 떠나면 change로 저장
        n.onchange = () => commit();
      });
      drawSection();
      // 3D 테두리 손잡이 (지예 12-15: 슬라이더 말고 테두리를 잡고 끌어서). 벽 양 끝(길이)·위(높이)
      const thumb = (row, k) => box.querySelector(`[data-ends="${row}"] [data-end="${k}"]`);
      edgeRows = { l: thumb("len", "a"), r: thumb("len", "b"), t: box.querySelector('[data-ws="h"]') };
      edgeNow = () => ({ l: len.a, r: len.b, b: 0, t: val("h") });
      viewer.setEdgeFrame?.({ key: w.wall_id, start: w.start, end: w.end, thick: w.thickness_m, rect: edgeNow(), edges: ["l", "r", "t"].filter((k) => edgeRows[k]) });
      showMove();
    },
  };
  const autoAlign = guard(async (plid) => {
    rememberPlacement(plid);
    await post(`/api/projects/${pid}/placements/${plid}/auto-align`, {});
    toast("벽에 맞춰 정렬했어요");
    await refresh(true);
  });
  const ICON = {
    door: '<path d="M6 3h8v18H6zM14 5l5 2v12l-5 2"/><path d="M11 11v2"/>',
    move: '<path d="M12 3v18M3 12h18M12 3l-3 3M12 3l3 3M12 21l-3-3M12 21l3-3M3 12l3-3M3 12l3 3M21 12l-3-3M21 12l-3 3"/>',
    rotate: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
    align: '<path d="M4 4v16"/><rect x="8" y="6" width="10" height="5" rx="1"/><rect x="8" y="13" width="7" height="5" rx="1"/>',
    del: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
    size: '<path d="M4 9V4h5M20 15v5h-5M4 4l7 7M20 20l-7-7"/>',
    color: '<path d="M12 3.5c3 3.6 5.5 6.4 5.5 9.6a5.5 5.5 0 0 1-11 0c0-3.2 2.5-6 5.5-9.6z"/>',
    fill: '<path d="M4 4v16M20 4v16M8 12h8M8 12l3-3M8 12l3 3M16 12l-3-3M16 12l-3 3"/>',
    back: '<path d="M4 4v16M20 4v16"/><path d="M12 4v9M8.5 9.5 12 13l3.5-3.5"/><path d="M7 19h10"/>',
    fix: '<path d="M3 5v14M21 5v14"/><rect x="7" y="8" width="10" height="8" rx="1"/><path d="M5 12h2M17 12h2"/>',
    lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    group: '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/><path d="M11 7h4a2 2 0 0 1 2 2v4"/>',
    ungroup: '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/><path d="m14 6 4 4m0-4-4 4"/>',
    unlock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 7.5-2"/>',
    close: '<path d="M6 6l12 12M18 6L6 18"/>',
    cab: '<rect x="4" y="3" width="16" height="18" rx="1"/><rect x="7" y="9" width="10" height="9" rx="1"/><path d="M4 6.5h16"/>',
  };
  // 조작 메뉴는 고른 제품 바로 위에 따라붙는다 (큰 화면). 앱 배치는 아래 고정
  let actRaf = 0;
  // 도면 위에 지금 3D에서 보고 있는 방향을 부채꼴로
  let camSeen = "";
  // 보는 쪽으로 퍼지는 시야: 선 자리에서 진하고 멀어질수록 옅어진다 (테두리 선 없이)
  const FAN_M = 2.6, FAN_HALF = 0.55, FAN_STEPS = 8;
  const viewFan = (x, z, a) => {
    const g = document.getElementById("camFade");
    if (g) { g.setAttribute("cx", x); g.setAttribute("cy", z); g.setAttribute("r", FAN_M); }
    const arc = Array.from({ length: FAN_STEPS + 1 }, (_, i) => { const t = a - FAN_HALF + (2 * FAN_HALF * i) / FAN_STEPS; return `${x + FAN_M * Math.cos(t)},${z + FAN_M * Math.sin(t)}`; });
    return `${x},${z} ${arc.join(" ")}`;
  };
  const trackCam = () => {
    const m = document.getElementById("camMark"), d = document.getElementById("camDot");
    if (!m || !viewer || studio.dataset.view !== "3d") return;
    if (walking) { // 걸어 보기: 지금 선 자리에서 보는 쪽으로 부채꼴, 들를 곳 가까이 가면 줄에도 표시
      const w = viewer.walkInfo(), x = w.pos[0], z = w.pos[2], a = Math.atan2(-Math.cos(w.yaw), -Math.sin(w.yaw));
      camSeen = "";
      m.setAttribute("points", viewFan(x, z, a));
      d.setAttribute("cx", x); d.setAttribute("cy", z);
      if (!w.gliding) { const n = nearestStop(stops, [x, z]); if (n !== stopAt) markStop(n); }
      if (photoOn) { // 들르는 곳에 그 방향 그대로 서 있을 때만 실사. 움직이거나 고개를 돌리면 3D로 돌아간다
        const st = stops[stopAt], turn = st ? Math.abs(Math.atan2(Math.sin(w.yaw - st.yaw), Math.cos(w.yaw - st.yaw))) : 9;
        const still = st && !w.gliding && Math.hypot(st.pos[0] - x, st.pos[1] - z) < 0.06 && turn < 0.06;
        if (still) showPhoto(st).catch((e) => toast(e.message, true)); else if (photoAt) hidePhoto();
      }
      return;
    }
    const c = viewer.camera(), key = `${c.pos}|${c.target}`;
    if (key === camSeen && m.getAttribute("points") !== "0,0 0,0 0,0") return;
    camSeen = key;
    // 궤도 시점은 카메라가 방 밖에 있으니, 보는 곳 바로 앞에 꼭짓점을 두고 보는 쪽으로 부채꼴을 편다
    const [cx, , cz] = c.pos, [tx, , tz] = c.target;
    const a = Math.atan2(tz - cz, tx - cx);
    const px = tx - Math.cos(a) * 1.1, pz = tz - Math.sin(a) * 1.1;
    m.setAttribute("points", viewFan(px, pz, a));
    d.setAttribute("cx", px); d.setAttribute("cy", pz);
  };
  // 제품 옆에 붙어 있던 메뉴를 3D 아래 가운데로 되돌린다. 자리(left/top)를 남겨 두면 들고 있을 때
  // 메뉴가 그 자리부터 아래까지 길게 늘어나 바닥 클릭을 가로채서 물건이 안 놓였다.
  // ---- 설치 여유가 모자란 방향에 현재 거리와 모델 기준을 표시한다 ----
  const gapBox = document.getElementById("gapTags");
  let gapInfo = null, guideInfo = null; // guideInfo: 실측 대상 가전의 '잴 곳' (installflow.js)
  const drawTags = () => {
    gapBox.innerHTML = (gapInfo || []).map((t) => `<span class="gap-tag ${t.status === "check" ? "review" : "bad"}"><b>${esc(t.headline)}</b> <small>${esc(t.detail)}</small></span>`).join("")
      + (guideInfo || []).map((t) => `<span class="gap-tag measure">${esc(t.text)}</span>`).join("");
  };
  const showGuide = (s) => {
    const pls = project.scene_state.placements, sel = pls.find((q) => q.placement_id === selPl);
    const x = sel?.cab ? pls.find((q) => q.in_cab === sel.placement_id) : sel; // 장을 고르면 그 안 가전의 단계
    guideInfo = s?.guide && x?.measure?.stage === "measure" ? s.guide.map((g) => ({ text: GUIDE_KO[g.key], xz: g.xz, y: g.y })) : null;
    drawTags();
  };
  const showGaps = (r) => {
    const g = r?.gaps, size = r?.size_m;
    gapInfo = null;
    if (g && size && r.pose) {
      const base = r.base_m || 0, c = r.pose.center_xz;
      const mid = (ln) => [(ln[0][0] + ln[1][0]) / 2, (ln[0][1] + ln[1][1]) / 2];
      const warnings = placementWarnings(r);
      const onModel = warnings.filter(n => n.line || n.detail);
      const visible = onModel.length || catalogDraft?.state() ? onModel : warnings.slice(0, 1);
      const tags = visible.map(n => ({ ...n, xz: n.line ? mid(n.line) : c,
        y: base + (n.key === "top" ? size[1] + 0.1 : n.key === "back" ? size[1] : Math.min(size[1] * 0.55, 1.0)) }));
      if (tags.length) gapInfo = tags;
    }
    drawTags();
  };
  const trackGaps = () => {
    const tags = [...(gapInfo || []), ...(guideInfo || [])];
    const off = !tags.length || walking || studio.dataset.view !== "3d";
    gapBox.hidden = off;
    if (off) return;
    const r = canvasEl.getBoundingClientRect();
    const pts = tags.map((t) => { const [x, y] = viewer.toScreen(t.xz, t.y); return { x, y, w: Math.max((t.headline || t.text).length, t.detail?.length || 0) * 13 + 24 }; });
    const ys = spreadTags(pts, gapInfo?.length ? 42 : 26); // 멀리서 보면 폭·높이 글자가 한자리에 모인다: 겹치면 아래로 비킨다
    [...gapBox.children].forEach((el, i) => {
      if (!tags[i]) return;
      el.style.transform = `translate(${Math.round(pts[i].x - r.left)}px, ${Math.round(ys[i] - r.top)}px) translate(-50%, -50%)`;
    });
  };
  const unNear = () => { if (actBar.classList.contains("near")) { actBar.classList.remove("near", "under"); actBar.style.left = ""; actBar.style.top = ""; } };
  const trackAct = () => {
    actRaf = requestAnimationFrame(trackAct);
    trackCam();
    trackGaps();
    trackFlowX();
    trackFurnX();
    trackMeasure();
    if (!actBar.hidden && studio.classList.contains("app")) { // 폰: 버튼이 화면 밖으로 나가지 않게 3D 칸 폭 안에서 두 줄로
      const cw = canvasEl.getBoundingClientRect().width;
      Object.assign(actBar.style, { width: "max-content", maxWidth: `${Math.max(220, cw - 16)}px`, flexWrap: "wrap", justifyContent: "center", rowGap: "6px" });
    }
    // 색·크기 조절은 물건 위가 아니라 3D 오른쪽에 붙여 띄운다 (지예 12-09: 3D 가운데를 가리지 않게)
    const dock = !actBar.hidden && !studio.classList.contains("app") && actBar.matches(".colouring, .sizing");
    actBar.classList.toggle("docked", dock);
    if (dock || actBar.hidden || armed || studio.classList.contains("app") || studio.dataset.view !== "3d") { unNear(); return; }
    const x = selPl && project?.scene_state.placements.find((q) => q.placement_id === selPl);
    const o = !x && selObj && room?.objects.find((q) => q.object_id === selObj);
    const held = viewer.held?.();
    const xz = held ? held.xz : x ? x.center_xz : o ? [o.position[0], o.position[2]] : null;
    if (!xz) { unNear(); return; }
    const top = x ? (x.size_m?.[1] ?? 1) : o ? o.bbox_m.h : 1;
    // 가구 위에 올려 둔 것은 그 높이만큼 위에 (안 그러면 메뉴가 물건을 가려 놓을 자리를 못 누른다)
    const base = held ? (held.kind === "placement" ? held.y : 0) : x ? x.base_m || 0 : 0;
    const [sx, sy] = viewer.toScreen(xz, top + base), r = canvasEl.getBoundingClientRect();
    const w = actBar.offsetWidth, h = actBar.offsetHeight;
    // 오른쪽에 맞춤장 패널이 떠 있으면 그 패널 밑으로 들어가지 않게 패널 왼쪽까지만
    const sideBody = studio.matches(".cab-sel, .alt-sel, .laundry-sel, .wall-sel") && studio.querySelector(".side .side-body");
    const sideLeft = sideBody ? sideBody.getBoundingClientRect().left - r.left : 0; // 판이 3D 왼쪽 칸에 붙어 있으면(넓은 화면 도구 판) 0 이하
    const rightEdge = sideLeft > 0 ? Math.min(r.width, sideLeft) : r.width;
    const left = Math.min(Math.max(sx - r.left, w / 2 + 8), rightEdge - w / 2 - 8);
    // 위에 자리가 없으면(물건이 화면 위쪽에 있을 때) 물건을 덮지 않게 발밑으로 내린다
    // 회전 고리도 가리지 않게: 고리의 화면 위·아래 끝을 같이 본다
    const sz = x ? [x.size_m?.[0], x.size_m?.[2]] : o ? [o.bbox_m.w, o.bbox_m.d] : null;
    const ringYs = !held && sz?.[0] ? [0, 1, 2, 3, 4, 5, 6, 7].map((i) => { const a = (i * Math.PI) / 4, rr = ringRadius(sz[0], sz[1]);
      return viewer.toScreen([xz[0] + rr * Math.sin(a), xz[1] + rr * Math.cos(a)], base)[1]; }) : [];
    const above = Math.min(sy, ...ringYs) - r.top - h - 14, below = Math.max(viewer.toScreen(xz, base)[1], ...ringYs) - r.top + 14;
    const under = above < 8 && below + h <= r.height - 8;
    const topPx0 = under ? below : Math.min(Math.max(above, 8), r.height - h - 8);
    // 하우니 단추·말풍선·구매·설치·맞추기 카드·미니맵 밑으로 들어가지 않게 그 위로 (물건이 3D 아래쪽 구석에 있을 때)
    const pr = (actBar.offsetParent || canvasEl).getBoundingClientRect(); // 막대 left·top의 기준 상자 (3D 칸보다 8px 아래일 수 있다)
    const floats = [...document.querySelectorAll(".bot-btn, .bot-hint, .side .order-bar, .setup-guide, .canvas .minimap")].map((e) => e.getBoundingClientRect())
      .filter((q) => q.width && q.height).map((q) => ({ left: q.left - pr.left, right: q.right - pr.left, top: q.top - pr.top, bottom: q.bottom - pr.top }));
    const topPx = Math.max(8, liftAbove({ left: left - w / 2, right: left + w / 2, top: topPx0, height: h }, floats));
    actBar.classList.add("near");
    actBar.classList.toggle("under", under);
    actBar.style.left = `${left}px`; actBar.style.top = `${topPx}px`;
  };
  actRaf = requestAnimationFrame(trackAct);
  cleanup.push(() => cancelAnimationFrame(actRaf));
  const actBtn = (id, icon, label, cls = "") => `<button class="act ${cls}" id="${id}"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICON[icon]}</svg><span>${label}</span></button>`;
  // 크기 조절: 3D 메뉴가 치수 입력으로 바뀐다. 폭·높이·깊이를 mm로 바로 적거나, 실제 제품 치수(프리셋)를 누른다
  let sizing = null;
  const SIZE_MIN = { w: 100, h: 100, d: 20 }, SIZE_MAX = { w: 8000, h: 3000, d: 3000 };
  const OBJ_SIZE_MIN = { w: 50, h: 20, d: 50 }, OBJ_SIZE_MAX = { w: 8000, h: 3500, d: 8000 }; // 스캔 가구 (서버 Service.OBJ_SIZE_*)
  const sizeBar = (x, o = null) => {
    const d = x && decorOf(x.sku), long = x && LONG.has(x.sku);
    const sz = x ? x.size_m : [o.bbox_m.w, o.bbox_m.h, o.bbox_m.d], lo = x ? SIZE_MIN : OBJ_SIZE_MIN, hi = x ? SIZE_MAX : OBJ_SIZE_MAX;
    const cur = { w: Math.round(sz[0] * 1000), h: Math.round(sz[1] * 1000), d: Math.round(sz[2] * 1000) };
    const names = long ? { w: "길이", h: "높이", d: "두께" } : { w: "폭", h: "높이", d: "깊이" };
    const dims = x && (x.sku === DOOR_SKU || WALL_SKUS.has(x.sku)) ? ["w", "h"] : ["w", "h", "d"]; // 문·창은 두께가 벽을 따라간다
    const same = (p) => p.size_mm.w === cur.w && p.size_mm.h === cur.h && p.size_mm.d === cur.d;
    const presets = d?.presets || [];
    actBar.classList.add("sizing");
    actBar.innerHTML = `${presets.length ? `<div class="sz-presets" role="group" aria-label="실제 제품 치수">${presets.map((p, i) =>
      `<button class="chip${same(p) ? " on" : ""}" data-preset="${i}" title="${mm(p.size_mm.w)} × ${mm(p.size_mm.h)} × ${mm(p.size_mm.d)} mm (폭 × 높이 × 깊이)">${esc(p.label)}</button>`).join("")}</div>` : ""}
      <div class="sz-row" data-orig="${esc(x ? `pl:${x.placement_id}` : `obj:${o.object_id}`)}">${dims.map((k) => `<label class="sz-f">${names[k]}<input type="number" inputmode="numeric" data-dim="${k}" min="${lo[k]}" max="${hi[k]}" step="10" value="${cur[k]}" aria-label="${names[k]} (mm)"></label>`).join("")}
        <span class="sz-unit">mm</span><button class="primary small" id="szDone">완료</button></div>`;
    const apply = (v) => (x ? resizePlacement(x.placement_id, [v.w / 1000, v.h / 1000, v.d / 1000]) : resizeObject(o.object_id, [v.w / 1000, v.h / 1000, v.d / 1000]));
    actBar.querySelectorAll("[data-dim]").forEach((inp) => {
      inp.onchange = () => {
        const k = inp.dataset.dim, n = Math.round(+inp.value);
        if (!Number.isFinite(n) || !inp.value) { inp.value = cur[k]; return; }
        const v = Math.min(Math.max(n, lo[k]), hi[k]);
        inp.value = v;
        if (v !== cur[k]) apply({ ...cur, [k]: v });
      };
      inp.onkeydown = (e) => { e.stopPropagation(); if (e.key === "Enter") inp.blur(); };
    });
    actBar.querySelectorAll("[data-preset]").forEach((b) => (b.onclick = () => apply(presets[+b.dataset.preset].size_mm)));
    document.getElementById("szDone").onclick = () => { sizing = null; renderAct(); };
  };
  // 스캔·도면에서 읽은 문·창: 눌러 고르면 폭·높이를 mm로 적어 바꾼다 (가운데는 그대로, 옆 문·창에 닿으면 조금 비켜난다)
  const OP_MIN = { w: 400, h: 300 }, OP_MAX = { w: 6000, h: 3000 };
  const opBody = (op) => ({ wall_id: op.wall_id, width_m: op.width_m, height_m: op.height_m, sill_m: op.sill_m || 0, style: op.style || "auto", offset_m: op.offset_m });
  // 창·문을 벽 따라 옮기기: 끄는 동안·방향키는 3D에서만 옮겨 보이고, 손을 떼면 저장 (벽 끝·닿은 벽·옆 문·창 5 cm 앞에서 멈춘다)
  const slideShow = (id, dt, o = {}) => {
    const op = room.openings.find((q) => q.opening_id === id), w = op && room.walls.find((x) => x.wall_id === op.wall_id);
    if (!w) return null;
    const step = o.fine ? 0.001 : 0.01, off = slideOpening(op, Math.round((op.offset_m + dt) / step) * step, room.walls, liveOps());
    if (off == null) return null;
    const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) || 1, d = off - op.offset_m;
    viewer.setOpeningPreview(id, [(w.end[0] - w.start[0]) / L * d, (w.end[1] - w.start[1]) / L * d]);
    return off;
  };
  // 창·문을 끌다가 다른 벽 위로 가면 그 벽에 들어갈 자리를 테두리로 보여 주고, 놓으면 그 벽으로 옮긴다 (지예 12-16: 옆벽 문이 앞뒤로만 움직였다)
  const hopShow = (op, o = {}) => {
    const w = o.wall && o.wall !== op.wall_id && !(project.scene_state.hidden_walls || []).includes(o.wall) && wallById(o.wall);
    const off = w ? newOpeningAt(w, o.o, o.d, op.width_m, room.walls, liveOps().filter((q) => q.opening_id !== op.opening_id)) : null;
    if (off == null) return null;
    const b = Math.round((op.sill_m || 0) * 1000);
    viewer.setEdgeFrame?.({ key: "hop", start: w.start, end: w.end, thick: w.thickness_m, rect: { l: off * 1000, r: (off + op.width_m) * 1000, b, t: b + op.height_m * 1000 }, edges: [] });
    return { wall: w.wall_id, off };
  };
  const hopTo = guard(async (op, hop) => {
    const before = opBody(op);
    try {
      await put(`/api/projects/${pid}/openings/${op.opening_id}/size`, { wall_id: hop.wall, offset_m: hop.off });
      remember({ kind: "opSize", id: op.opening_id, body: before });
    } finally { await refresh(true); if (wallMove) renderInspector(); }
  });
  const slideTo = guard(async (op, off) => {
    const before = opBody(op);
    try {
      await put(`/api/projects/${pid}/openings/${op.opening_id}/size`, { offset_m: off });
      remember({ kind: "opSize", id: op.opening_id, body: before });
      await refresh(true);
    } finally { viewer.setOpeningPreview(null); }
  });
  let opNudge = null, opTimer = 0; // 방향키로 옮기는 중인 창·문 {id, dt}
  const nudgeOpening = (dx, dz) => {
    const op = room.openings.find((q) => q.opening_id === wallMove?.op), w = op && room.walls.find((x) => x.wall_id === op.wall_id);
    if (!w) return;
    const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) || 1, along = (dx * (w.end[0] - w.start[0]) + dz * (w.end[1] - w.start[1])) / L;
    if (Math.abs(along) < 1e-4) { toast("이 창·문은 벽을 따라서만 옮겨요. 다른 방향키를 눌러 보세요"); return; }
    if (opNudge?.id !== op.opening_id) opNudge = { id: op.opening_id, dt: 0 };
    const off = slideShow(op.opening_id, opNudge.dt + along, { fine: true });
    if (off == null) return;
    opNudge.dt = off - op.offset_m;
    clearTimeout(opTimer);
    opTimer = setTimeout(() => { const n = opNudge; opNudge = null; const q = room.openings.find((x) => x.opening_id === n.id); if (q && Math.abs(n.dt) >= 0.001) slideTo(q, q.offset_m + n.dt); }, 350);
  };
  const resizeOpening = guard(async (op, v) => {
    const before = opBody(op);
    await put(`/api/projects/${pid}/openings/${op.opening_id}/size`, { width_m: v.w / 1000, height_m: v.h / 1000, ...(v.sill != null ? { sill_m: v.sill / 1000 } : {}), ...(v.off != null ? { offset_m: v.off / 1000 } : {}), ...(v.style ? { style: v.style } : {}) });
    remember({ kind: "opSize", id: op.opening_id, body: before });
    await refresh(true);
  });
  // 여닫이문 여는 쪽 뒤집기: 지금 그려진 모양(정하지 않았으면 집 가운데 쪽으로 열린 모양)에서 안팎이나 경첩 끝만 바꾼다
  const turnDoor = guard(async (op, what) => {
    const before = hangOf(room, op);
    if (!before) return;
    await put(`/api/projects/${pid}/openings/${op.opening_id}/hang`, flipHang(before, what));
    remember({ kind: "opHang", id: op.opening_id, body: before });
    await refresh(true);
  });
  // 색 고르기: 3D 메뉴가 색 점 줄로 바뀐다. 누르면 바로 입혀진다 (놓은 가구도, 스캔한 가구도)
  let closets = {}, closetTab = "set"; // 도면 붙박이장 디자인 (서버 /closets)과 보던 탭
  let colouring = null;
  const paintOf = (x, o) => (x ? x.sku.slice(x.sku.indexOf(":") + 1) : o ? lookOfObject(o, ceilingOf(room), ROOMS.bath_sinks || []) : null);
  // 설치한 LG 가전의 색: 그 모델에 실제로 있는 색만 (같은 사양에서 색만 다른 모델로 바꾼다)
  const lgColours = (x) => {
    const f = x && !isDecor(x.sku) && familyOf(x.sku);
    if (!f) return [];
    const mine = f.variants.find((v) => v.sku === x.sku), same = (v) => JSON.stringify(v.options || {}) === JSON.stringify(mine?.options || {});
    const pool = f.variants.filter((v) => v.color && v.hex && (v.sku === x.sku || f.demo_only || sellable(v)));
    const names = [...new Set(pool.map((v) => v.color))];
    const list = names.map((n) => { const v = pool.find((q) => q.color === n && q.sku === x.sku) || pool.find((q) => q.color === n && same(q)) || pool.find((q) => q.color === n); return { name: n, hex: v.hex, sku: v.sku }; });
    return list.length > 1 ? list : [];
  };
  // 가구는 부위별로 고른다 (상판·다리·쿠션 등). 3D에서 그 부위를 눌러도 바뀐다
  let colourPart = null;
  const savedColours = (x, o) => (x ? partColours(paintOf(x, null), x.hex, x.part_colors, x.top_hex)
    : partColours(paintOf(null, o), (project.scene_state.object_colors || {})[o.object_id], (project.scene_state.object_part_colors || {})[o.object_id]));
  const colourBar = (x, o) => {
    const lg = lgColours(x);
    const parts = lg.length ? [] : partsOf(paintOf(x, o));
    const part = parts.find((q) => q.key === colourPart) || parts[0];
    const saved = lg.length ? {} : savedColours(x, o);
    const list = lg.length ? lg : part.colours;
    const cur = lg.length ? lg.find((c) => c.sku === x.sku)?.hex || null : saved[part.key] || null;
    actBar.classList.add("colouring");
    const tabs = parts.length > 1 ? `<div class="cl-parts" role="tablist" aria-label="색을 바꿀 곳">${parts.map((q) =>
      `<button class="cl-part${q === part ? " on" : ""}" data-part="${q.key}" role="tab" aria-selected="${q === part}">${saved[q.key] ? `<i style="--c:${esc(saved[q.key])}"></i>` : ""}${esc(q.label)}</button>`).join("")}</div>` : "";
    actBar.innerHTML = `${tabs}<div class="cl-row" role="radiogroup" aria-label="${esc(part ? part.label + " 색" : "색")}">${list.map((c) =>
      `<button class="cl-dot${cur === c.hex ? " on" : ""}${c.tex === "wood" ? " wood" : ""}${c.metal ? " metal" : ""}" data-hex="${c.hex}" role="radio" aria-checked="${cur === c.hex}" aria-label="${esc(c.name)}" title="${esc(c.name)}" style="--c:${c.hex}"></button>`).join("")}</div>
      <div class="cl-foot"><span class="cl-name">${esc(list.find((c) => c.hex === cur)?.name || (cur ? "고른 색" : "원래 색"))}</span><span class="spacer"></span>
        ${cur && !lg.length ? `<button class="ghost small" id="clReset">원래 색으로</button>` : ""}<button class="primary small" id="clDone">완료</button></div>`;
    const apply = guard(async (hex) => {
      const which = part && part !== parts[0] ? { part: part.key } : {}; // 맨 앞 부위는 대표 색 자리에 그대로
      if (lg.length) { // 색이 다른 같은 모델로 바꾼다 (가격이 다르면 합계도 바뀐다)
        const to = lg.find((c) => c.hex === hex);
        if (!to || to.sku === x.sku) return;
        rememberPlacement(x.placement_id);
        await api(`/api/projects/${pid}/placements/${x.placement_id}`, { method: "PATCH", body: JSON.stringify({ sku: to.sku }) });
        const vs = familyOf(x.sku).variants, was = vs.find((v) => v.sku === x.sku)?.price_krw, now = vs.find((v) => v.sku === to.sku)?.price_krw;
        if (typeof now === "number" && now !== was) toast(`${to.name}은 ${now.toLocaleString("ko-KR")}원이에요`); // 색에 따라 값이 다르면 알려 준다
      } else if (x) await api(`/api/projects/${pid}/placements/${x.placement_id}`, { method: "PATCH", body: JSON.stringify(part.field ? { [part.field]: hex || "" } : { hex: hex || "", ...which }) });
      else for (const oid of runOf(room.objects, o.object_id, ceilingOf(room))) await put(`/api/projects/${pid}/objects/${oid}/color`, { hex: hex || null, ...which }); // 붙어 있는 한 줄은 같이
      await refresh(true);
    });
    actBar.querySelectorAll("[data-part]").forEach((b) => (b.onclick = () => { colourPart = b.dataset.part; renderAct(); }));
    actBar.querySelectorAll("[data-hex]").forEach((b) => (b.onclick = () => apply(b.dataset.hex)));
    document.getElementById("clReset")?.addEventListener("click", () => apply(null));
    document.getElementById("clDone").onclick = () => { colouring = null; colourPart = null; renderAct(); focusDocked("#actColor"); };
  };
  // 3D에서 누른 면이 어느 부위인지 (의자 등받이, 침대 헤드 등). 색을 고르는 중이면 그 부위로 바로 넘어간다
  const partHit = (hit) => {
    const x = hit.type === "placement" && project.scene_state.placements.find((q) => q.placement_id === hit.id);
    const o = hit.type === "object" && room.objects.find((q) => q.object_id === hit.id);
    if ((x && !isDecor(x.sku)) || (!x && !o)) return null;
    return partOfMaterial(paintOf(x || null, o), hit.mat)?.key || null;
  };
  // 빈틈에 맞추기: 장·가벽을 양옆 벽·가전 사이에 꽉 차게 (가전이 요구하는 옆 여유는 남긴다)
  const fitGap = guard(async (plid) => {
    rememberPlacement(plid);
    const r = await post(`/api/projects/${pid}/placements/${plid}/fit-gap`, {});
    toast(`빈틈에 맞췄어요 (폭 ${mm(Math.round(r.placement.size_m[0] * 1000))} mm)`);
    await refresh(true);
  });
  // 맞추기 (지예, 12-16): 눈으로는 들어갔는데 '안 들어가요'일 때 가장 가까운 놓을 수 있는 자리로. 늘일 수 있는 장은 틈에 맞게 폭도.
  // 못 맞추면 서버가 까닭 한 줄('틈이 598 mm라 … 2 mm 모자라요')로 거절한다 (guard가 알림으로 띄운다)
  // 옮기면 풀릴 수 있는 까닭만 '맞추기'를 띄운다 (천장 낮음·설치면 미선택은 옮겨도 그대로. 서버 service_fix.MOVABLE과 같게)
  const MOVABLE = new Set(["hits_wall", "overlaps_object", "overlaps_placement", "clearance_blocked", "front_blocked", "door_blocked",
    "outside_room", "needs_wall", "not_on_wall", "geometry_overlap", "outside_floor", "surface_overhang", "covers_window"]);
  // 설비 핀 없음(utility_missing)은 옮겨서 풀 일이 아니라 맞추기 판단에서 뺀다
  const fixable = (reasons) => { const bad = (reasons || []).filter((r) => r.verdict === "no_fit" && r.code !== "utility_missing"); return bad.length > 0 && bad.every((r) => MOVABLE.has(r.code)); };
  const fixSel = guard(async (plid) => {
    const x = plOf(plid);
    if (!x) return;
    rememberPlacement(plid);
    const r = await post(`/api/projects/${pid}/placements/${plid}/fix`, { stretch: canFill(x.sku) });
    const f = r.fix || {};
    toast(f.already ? "이미 놓을 수 있는 자리예요" : f.resized ? `틈에 맞게 폭을 ${mm(Math.round(f.size_m[0] * 1000))} mm로 맞췄어요`
      : `놓을 수 있게 ${f.moved_mm < 1 ? "1 mm 안으로" : `${mm(Math.round(f.moved_mm))} mm`} 옮겼어요`);
    await refresh(true);
  });
  // 3D 오른쪽에 붙는 창을 열고 닫을 때 키보드 포커스가 body로 사라지지 않게 (ui-ux-pro-max 검토)
  const focusDocked = (sel) => requestAnimationFrame(() => actBar.querySelector(sel)?.focus({ preventScroll: true }));
  const canFill = (sku) => ["storage", "structure"].includes(decorOf(sku)?.group) && sku !== "decor:island" && sku !== "decor:door" && !HOOD_SKUS.has(sku) && !f2Of(sku); // v2 가구는 크기마다 모델이 따로라 빈틈 맞춤 안 함
  // 고른 문·창을 평면도에서도 알아보게
  const markOp = () => svg.querySelectorAll("[data-op]").forEach((g) => g.classList.toggle("sel", !!wallMove?.op && g.dataset.op === wallMove.op));
  renderAct = () => {
    markOp();
    if (!project) return;
    const draftPlacement=catalogDraft?.state();
    if(draftPlacement){renderCatalogActions(draftPlacement);return;}
    actBar.classList.remove("sel-temp");
    const x = selPl && project?.scene_state.placements.find((q) => q.placement_id === selPl);
    fitBadge.hidden = !x || walking;
    if (x) {
      // 안 들어가거나 현장 점검이 필요하면 이유와 해결 안내까지 한 줄로 보여 준다
      const checked = needCheck?.selection === x.placement_id ? needCheck.result : null;
      const current = checked ? { ...x, verdict: checked.verdict, reasons: checked.reasons || x.reasons } : x;
      const warnings = placementWarnings(checked);
      const review = x.cab ? cabinetBadgeReview(x, shownVerdict(x.verdict, x.reasons))
        : { verdict: shownVerdict(current.verdict, current.reasons), summary: null };
      const sv = review.verdict;
      const r = sv === "no_fit"
        ? badReasons(current)[0]
        : (sv === "conditional" ? (current.reasons || []).find((q) => q.verdict === "conditional" && !SOFT_FIT_NOTES.has(q.code)) : null);
      fitBadge.className = `fit-badge v-${sv}`;
      const doorShut = x.sku === DOOR_SKU && r?.code === "front_blocked"; // 문은 열리는지부터 말해 준다
      const blocksDoor = r?.code === "door_blocked";
      const head = x.sku === DOOR_SKU && !r ? "문이 잘 열려요" : doorShut ? "문이 안 열려요" : blocksDoor ? DOOR_SHUT : BADGE[sv] || BADGE.unknown;
      const why = doorShut ? "앞에 문짝만큼 비워 주세요. R로 돌리면 반대쪽으로 열려요" : blocksDoor ? FIX.door_blocked : r ? `${r.label} · ${FIX[r.code] || "다른 자리로 옮겨 보세요"}` : "";
      // 안 들어가면 까닭을 한 줄 더 (툴팁은 휴대폰에서 안 보인다). 고치는 건 아래 '맞추기'
      const precise = warnings.find(w => w.status === "blocked") || warnings[0];
      const detail = precise?.text || (sv === "no_fit" && r && !doorShut && !blocksDoor ? r.label : "");
      fitBadge.innerHTML = `<b>${esc(head)}</b>${detail ? `<span>${esc(detail)}</span>` : ""}`;
      fitBadge.title = review.summary || why;
      if (warnings.length) fitBadge.title = warnings.map(w => w.text).join("\n");
      const open = sv === "fit" && x.sku !== DOOR_SKU ? clearanceOpen(current.reasons) : null; // 이격 자료 없음: 초록 '가능' 대신 확인 필요
      if (open && !precise) {
        fitBadge.className = "fit-badge v-conditional";
        fitBadge.innerHTML = `<b>${esc(CLEARANCE_OPEN.head)}</b>`; fitBadge.title = `${CLEARANCE_OPEN.why} · ${open.label}`;
      }
      // 인덕션은 자리가 맞아도 설치 조건이 남아 있으면 초록으로 말하지 않는다
      const cook = x.verdict !== "no_fit" && project.scene_state.cooktops?.[x.placement_id]?.review;
      if (!precise && cook && cook.verdict !== "candidate") {
        fitBadge.className = `fit-badge v-${cook.verdict === "fail" ? "no_fit" : "unknown"}`;
        fitBadge.innerHTML = `<b>놓을 자리는 괜찮아요</b>`; fitBadge.title = `설치 조건은 ${cook.verdict_ko}`;
      }
    }
    actBar.classList.remove("sizing", "colouring");
    if (walking) { actBar.hidden = true; showRing(null); return; }
    if (armed) {
      showRing(null);
      actBar.hidden = false;
      actBar.innerHTML = `<span class="act-tag">${esc(heldMine(armed)?.label || nameOf(armed))}</span>
        <button class="primary small" id="actAuto">알맞은 자리에 놓기</button><button class="ghost small" id="actCancel">취소</button>`;
      document.getElementById("actAuto").onclick = () => autoPlace(armed);
      document.getElementById("actCancel").onclick = () => { armed = null; cabSku = null; cabFit = null; ghost(null); setHint(); renderLib(); };
      return;
    }
    if (lightArm) { // 든 조명: 어디를 누르면 되는지(못 놓는 까닭 포함)와 취소
      showRing(null); actBar.hidden = false;
      actBar.innerHTML = `<span class="act-tag" title="${esc(lightHint)}">${esc(lightHint)}</span><button class="ghost small" id="actCancel">취소</button>`;
      document.getElementById("actCancel").onclick = () => lighting?.cancelHold();
      return;
    }
    const target = x ? { type: "placement", id: x.placement_id } : selObj ? { type: "object", id: selObj } : null;
    actBar.hidden = !target;
    const locked = target && isLocked(target.id);
    const grp = x && groupOf(x.placement_id), set = x && moveSet(x.placement_id);
    showRing(locked || set ? null : target, x); // 그룹·여러 개는 돌리지 않는다 (간격·방향 그대로 평행 이동만)
    if (!target) { sizing = null; colouring = null; return; }
    const tmp = selTemp();
    if (tmp) fitBadge.hidden = true; // 여러 개 고른 동안은 한 제품 판정 줄을 숨긴다 (설치 조건은 목록에서)
    if (tmp) { // 여러 개 고름(임시 묶음): 같이 옮기기·돌리기·지우기·묶기. 하나라도 막히면 아무것도 안 바꾼다
      showRing(null);
      const n = multi.size, anyLocked = [...multi].some(isLocked);
      actBar.classList.add("sel-temp"); // 좁은 화면에서는 개수·해제를 목록 머리줄에 맡기고 한 줄로
      actBar.innerHTML = `<span class="act-tag">${n}개 고름</span>`
        + (anyLocked ? "" : actBtn("actMove", "move", "같이 이동") + (selHung() ? "" : actBtn("actRotL", "rotate", "⟲ 90°") + actBtn("actRotR", "rotate", "⟳ 90°")))
        + (tmp.ids.length >= 2 && !tmp.objects.length ? actBtn("actGroup", "group", `그룹 만들기 (${n})`) : "")
        + actBtn("actDel", "del", `선택한 ${n}개 삭제`, "danger") + actBtn("actUnsel", "close", "선택 해제");
      if (!anyLocked) {
        document.getElementById("actMove").onclick = () => pickUp(target || { type: "object", id: [...multi].find((i) => !plOf(i)) });
        document.getElementById("actRotL")?.addEventListener("click", () => turnSel(-90));
        document.getElementById("actRotR")?.addEventListener("click", () => turnSel(90));
      }
      document.getElementById("actGroup")?.addEventListener("click", () => makeGroup());
      document.getElementById("actDel").onclick = () => removeSel();
      document.getElementById("actUnsel").onclick = () => selClear();
      return;
    }
    if (x && isDecor(x.sku) && sizing === x.placement_id) { sizeBar(x); return; }
    if (!x && selObj && sizing === selObj && objOf(selObj)) { sizeBar(null, objOf(selObj)); return; }
    const deco = x && isDecor(x.sku), hung = x && hangs(x.sku);
    const obj = !x && room.objects.find((q) => q.object_id === selObj);
    const paintable = x && !deco ? lgColours(x).length > 0 : (deco || obj) && partsOf(paintOf(deco ? x : null, obj)).length > 0;
    if (paintable && !obj?.plan_builtin && colouring === target.id) { colourBar(x || null, obj); return; }
    if (colouring !== target.id) colouring = null;
    // v2 가구(f2)는 카탈로그 motions가 있으면 문 열기 (rigs/furniture2.js), 크기는 S·M·L 모델로만 (늘이지 않음)
    const f2 = x && f2Of(x.sku);
    const doorKind = x && !deco ? doorSupport(prodOf(x.sku)?.category, !!viewer.doorsOf(x.placement_id)) : f2 && viewer.doorsOf(x.placement_id) ? "rig" : "none";
    // 고정한 물건은 옮기는 버튼을 빼고 '고정 풀기'만 앞에 둔다
    if (x?.in_cab && plOf(x.in_cab)) { // 장 안 제품: 문 열기·상세와 장 고르기·빼기만 (옮기기·돌리기는 장을 골라서)
      const host = plOf(x.in_cab);
      actBar.innerHTML = `<span class="act-tag">맞춤장 안</span>`
        + (doorKind !== "none" ? actBtn("actDoor", "door", viewer.doorsOf(x.placement_id)?.open ? "문 닫기" : "문 열기") : "")
        + (paintable ? actBtn("actColor", "color", "색") : "") + actBtn("actInfo", "info", "상세")
        + actBtn("actHost", "cab", "장 고르기") + (isLocked(host.placement_id) ? "" : actBtn("actAppOut", "cab", "제품 빼기", "danger"));
      document.getElementById("actDoor")?.addEventListener("click", () => { const m = toggleDoorsNow(viewer, x.placement_id, doorCtx(x.placement_id).category); if (m) toast(m); renderAct(); renderInspector(); focusDocked("#actDoor"); });
      document.getElementById("actColor")?.addEventListener("click", () => { colouring = target.id; renderAct(); focusDocked("[data-hex], #clDone"); });
      document.getElementById("actInfo").onclick = () => openDetail(x.sku, x);
      document.getElementById("actHost").onclick = () => { selPl = host.placement_id; selObj = null; multi = new Set(); draw(); renderInspector(); };
      document.getElementById("actAppOut")?.addEventListener("click", () => cabAppOut(host));
      return;
    }
    const canGroup = multi.size >= 2 && !(grp && multi.size === grp.ids.length && [...multi].every((i) => grp.ids.includes(i)));
    actBar.innerHTML = (canGroup ? actBtn("actGroup", "group", `그룹 만들기 (${multi.size})`) : "") + (grp ? `<span class="act-tag">그룹 ${grp.ids.length}개</span>` + actBtn("actUngroup", "ungroup", "그룹 해제") : "")
      + (!locked && x && !grp && !x.in_cab && !x.cab?.run && !x.stack_on && shownVerdict(x.verdict, x.reasons) === "no_fit" && fixable(x.reasons) ? actBtn("actFix", "fix", "맞추기", "primary") : "")
      + (!locked && obj && room.object_homes?.[obj.object_id] && (project.scene_state.object_poses || {})[obj.object_id] ? actBtn("actHome", "back", "제자리로", "primary") : "")
      + (locked ? actBtn("actLock", "unlock", "고정 풀기") : actBtn("actMove", "move", "이동") + (hung || grp ? "" : actBtn("actRot", "rotate", "회전")))
      + (obj?.plan_builtin ? (closets[obj.object_id] ? actBtn("actDesign", "color", "디자인") : "") : paintable ? actBtn("actColor", "color", "색") : "")
      + (locked ? "" : deco ? (f2 ? "" : actBtn("actSize", "size", "크기 조절")) + (canFill(x.sku) ? actBtn("actFill", "fill", "빈틈 맞춤") : "") : x && !hung ? actBtn("actAlign", "align", "벽에 붙이기") : obj ? actBtn("actSize", "size", "크기 조절") : "")
      + (doorKind !== "none" ? actBtn("actDoor", "door", viewer.doorsOf(x.placement_id)?.open ? "문 닫기" : "문 열기") : "")
      + (x && !locked && !deco && !x.in_cab && !x.cab && cabHostKind(prodOf(x.sku)) && cabPresets ? actBtn("actCab", "cab", "맞춤장") : "")
      + (x?.cab && inCab(x) && !locked ? actBtn("actAppOut", "cab", "제품 빼기") + actBtn("actCabOnly", "del", "장만 삭제") : "")
      + (x ? actBtn("actCopy", "copy", "복사") : "") + (x && !deco ? actBtn("actInfo", "info", "상세") : "")
      + (locked ? "" : actBtn("actLock", "lock", "고정")) + actBtn("actDel", "del", multi.size >= 2 ? `${multi.size}개 삭제` : "삭제", "danger");
    document.getElementById("actLock").onclick = () => setLocked(target.id, !locked);
    document.getElementById("actGroup")?.addEventListener("click", () => makeGroup());
    document.getElementById("actUngroup")?.addEventListener("click", () => ungroupSel());
    document.getElementById("actInfo")?.addEventListener("click", () => openDetail(x.sku, x));
    // 문 열기·닫기는 누르자마자 모든 문을 한 번에 (지예 12-16: 따로 창 없이)
    document.getElementById("actDoor")?.addEventListener("click", () => { const m = toggleDoorsNow(viewer, x.placement_id, doorCtx(x.placement_id).category); if (m) toast(m); renderAct(); renderInspector(); focusDocked("#actDoor"); });
    document.getElementById("actCopy")?.addEventListener("click", () => copyPlacement(x.placement_id));
    document.getElementById("actCab")?.addEventListener("click", () => cabForProduct(prodOf(x.sku), x));
    document.getElementById("actAppOut")?.addEventListener("click", () => cabAppOut(x));
    document.getElementById("actCabOnly")?.addEventListener("click", () => removeCabOnly(x));
    document.getElementById("actSize")?.addEventListener("click", () => { sizing = target.id; renderAct(); actBar.querySelector("[data-dim]")?.select(); });
    document.getElementById("actColor")?.addEventListener("click", () => { colouring = target.id; renderAct(); focusDocked("[data-hex], #clDone"); });
    document.getElementById("actDesign")?.addEventListener("click", () => { closetTab = "set"; renderInspector(); document.querySelector("#insp .cd-tile")?.focus(); });
    document.getElementById("actFill")?.addEventListener("click", () => fitGap(x.placement_id));
    document.getElementById("actHome")?.addEventListener("click", () => putBack(obj.object_id));
    document.getElementById("actFix")?.addEventListener("click", () => fixSel(x.placement_id));
    if (!locked) document.getElementById("actMove").onclick = () => { const it = poseOf(target); if (it && viewer.hold(it)) setHint(it.surface === "wall" ? HANG_HINT : it.surface === "product" ? "옮길 자리를 누르세요 · 식탁·아일랜드·하부장 위를 가리키면 그 위로 올라가요 · Esc 취소" : "옮길 자리를 누르세요 · Esc 취소"); };
    if (!locked && !hung && !grp) document.getElementById("actRot").onclick = () => rotate(90); // 버튼은 직각으로. 조금씩 돌리는 건 키보드(R)로
    document.getElementById("actAlign")?.addEventListener("click", () => autoAlign(x.placement_id));
    document.getElementById("actDel").onclick = () => (delSel() ? removeSel() : removeSelected()); // 그룹을 통째로 골랐으면 그룹 전부
  };
  // 고른 물건 둘레 회전 고리 (문·창처럼 벽에 붙은 것과 공유기는 빼고)
  const showRing = (target, x) => {
    const it = target && poseOf(target);
    const o = target?.type === "object" && objOf(target.id);
    const size = x ? [x.size_m?.[0], x.size_m?.[2]] : o?.bbox_m ? [o.bbox_m.w, o.bbox_m.d] : null;
    const onWall = x && (WALL_SKUS.has(x.sku) || hangs(x.sku));
    viewer.setRotateRing(it && size?.[0] && !onWall ? { kind: it.kind, id: it.id, xz: it.xz, yaw: it.yaw, r: +ringRadius(size[0], size[1]).toFixed(3), y: x?.base_m || 0 } : null);
    const oh = it && o && objectHandles(o.category), oBase = o && o.position[1] - o.bbox_m.h / 2;
    const sh = x && (x.cab ? { deep: true } : stretchOf(x.sku)); // 맞춤장은 폭·깊이 모두 끌어 바꾼다 (지예 12-17)
    viewer.setStretch(it && sh && !(x.base_m > 0) ? { id: x.placement_id, xz: [...x.center_xz], yaw: x.yaw_rad, w: x.size_m[0], d: x.size_m[2], y: 0, deep: sh.deep }
      : oh && oBase < 0.3 ? { kind: "object", id: o.object_id, ...objectItem(o), y: Math.max(0, oBase), deep: oh.deep } : null); // 벽에 건 장은 바닥 손잡이 대신 숫자로
  };
  const OPT_SHORT = (p) => {
    const o = p.options || {};
    return o.capacity_l ? `${o.capacity_l}L` : o.wash_kg ? `세탁 ${o.wash_kg}kg` : o.screen_cm ? `${o.screen_cm}cm` : o.capacity ? `${o.capacity}` : "";
  };
  // 맞춤장 패널: 만드는 방법 · 넣을 가전 · LG 공식 판정 · 3D 문 열림 · 치수·부재 · 마감
  const cabCall = guard(async (fn, msg) => { editSeq++; await fn(); editSeq++; if (msg) toast(msg); await refresh(true); });
  // 문 열어 보기 (doorpanel.js): 전달받은 냉장고 25개·식기세척기 21개는 문·서랍마다, 문 있는 다른 모델은 '준비 중', 문 없는 제품은 안 보인다.
  // 맞춤장 안 가전이면 그 장의 문 간섭 근사 결과(doorReports)를 같이 보여 준다
  const doorCtx = (id) => {
    const q = project?.scene_state.placements.find((z) => z.placement_id === id);
    return { category: q && prodOf(q.sku)?.category, report: (q?.in_cab && doorReports.get(q.in_cab)) || null,
      rigReport: inspectSelectedRig(q), generic: !!(q && f2Of(q.sku)) };
  };
  // 3D 모델이 아직 안 왔으면 문 자료가 없어 '준비 중'만 뜬다: 모델이 오면 판을 다시 그려 문 열기 단추를 보인다 (지예 12-17: 붙인 식기세척기에 단추 없음)
  const doorWait = new Set();
  const doorRowHtml = (id) => {
    if (viewer.planOnly || !id) return "";
    const doors = viewer.doorsOf(id), q = plOf(id);
    if (!doors && q && !doorWait.has(id)) {
      doorWait.add(id);
      modelReady(q.sku).then(() => setTimeout(() => {
        doorWait.delete(id);
        if (viewer.doorsOf(id) && (selPl === id || (q.in_cab && selPl === q.in_cab))) renderInspector();
      }, 300));
    }
    return doorPanelHtml({ ...doorCtx(id), doors });
  };
  const wireDoorRow = (box, id) => wireDoorPanel(box, id, viewer, { ...doorCtx(id), after: renderAct });
  const renderCabPanel = (box, x) => {
    if (elevBusy && box.querySelector(".cab-elev")) return; // 정면도에서 끄는 중에는 다시 그리지 않는다 (끊김)
    document.getElementById("plBox").hidden = true;
    document.getElementById("chkBox").hidden = true;
    studio.classList.add("has-sel", "cab-sel");
    const pls = project.scene_state.placements;
    const app = pls.find((q) => q.in_cab === x.placement_id) || null;
    const product = app ? prodOf(app.sku) : null;
    const others = pls.filter((q) => q.cab && q.placement_id !== x.placement_id).map((q) => ({ id: q.placement_id, label: cabKind(q.cab.kind)?.label || q.cab.kind }));
    cabAlso = cabAlso.filter((id) => others.some((o) => o.id === id));
    const approximateReport = doorReports.get(x.placement_id) || null;
    const sweep = inspectSelectedRig(app);
    const report = approximateReport && sweep ? {...approximateReport,rigSweep:sweep} : approximateReport;
    if (cabInner.id !== x.placement_id) cabInner = { id: x.placement_id };
    const innerSt = cabInner;
    showInside(x);
    const scroller = box.closest(".side-body"), keep = scroller && scroller.dataset.cab === x.placement_id ? scroller.scrollTop : 0;
    const open = [...box.querySelectorAll("details")].map((d) => d.open);
    const backFocus = holdFocus(box);
    box.innerHTML = cabPanelHtml({ x, app, product, kind: cabKind(x.cab.kind), finishes: cabInfo.finishes, candidates: cabCandidates(x.cab.kind, x.cab.mode), others, report, pick: cabAlso, page: cabPage, side: cabSide, inner: cabInner });
    const pageOf = (k) => box.querySelector(`.cab-page[data-pane="${k}"]`);
    if (app && pageOf("product")) { // 문 열어 보기는 판정 카드 위에 (판정은 맨 밑)
      const v = pageOf("product").querySelector(".cab-fold");
      v ? v.insertAdjacentHTML("beforebegin", doorRowHtml(app.placement_id)) : pageOf("product").insertAdjacentHTML("beforeend", doorRowHtml(app.placement_id));
      wireDoorRow(box, app.placement_id);
    }
    // 검사 치수: 장 본체와 본체 밖 부재(손잡이·천장 마감판·수전), 장에 든 가전은 그 모델과 견준다 (⑥)
    pageOf("size")?.querySelector(".ci-fig")?.insertAdjacentHTML("afterend", dimsHtml(dimsBasis(x, null, null), cabExtras(x.cab)));
    // 장 안 가전의 설치 판정 단계 한 줄과 3D 잴 곳 (장 안쪽 폭·높이·깊이, installflow.js)
    if (app?.measure) for (const k of ["product", "size"]) pageOf(k)?.insertAdjacentHTML("afterbegin", flowStepHtml(app.measure, app.verdict));
    // 설비 경고: 장 안 가전은 그 가전 것, 싱크대 장은 장 것 (근처에 표시한 콘센트·급수·배수가 없을 때)
    const uw = [...(app?.utility_warn || []), ...(x.utility_warn || [])];
    if (uw.length) (pageOf("product") || pageOf("size"))?.insertAdjacentHTML("afterbegin", utilityWarnHtml(uw));
    showGuide(app?.measure?.guide ? { guide: app.measure.guide } : null);
    if (app) pageOf("product")?.insertAdjacentHTML("afterbegin", dimsHtml(dimsBasis(app, product, viewer.drawnBox?.(app.placement_id))).replace("<b>검사 치수</b>", "<b>제품 검사 치수</b>"));
    pageOf("finish")?.insertAdjacentHTML("beforeend", addonPanelHtml({ cab: x.cab, catalog: cabAddons, view: addonView }));
    box.querySelectorAll("[data-ad-toggle]").forEach((el) => el.addEventListener("change", () => cabCall(
      () => post(`/api/projects/${pid}/cabinets/${x.placement_id}/addons`, { addon: el.dataset.adToggle, on: el.checked }),
      el.checked ? "추가 부품을 붙였어요 (검사용 데모 치수)" : "추가 부품을 뗐어요").catch(() => renderInspector())));
    const setView = (patch) => { addonView = { ...addonView, ...patch }; viewer.setAddonView(addonView); renderInspector(); };
    box.querySelector("[data-ad-volumes]")?.addEventListener("change", (e) => setView({ volumes: e.target.checked }));
    box.querySelector("[data-ad-open]")?.addEventListener("change", (e) => setView({ open: e.target.checked ? 1 : 0 }));
    wireCabPanel(box, x, {
      close: () => { selPl = null; draw(); renderInspector(); renderPlacements(); },
      patch: (body) => cabCall(async () => { if (body.outer_mm || body.inside_mm || body.parts) remember(cabSnap(body.parts && !body.outer_mm && !body.inside_mm ? [x.placement_id] : setMates([x.placement_id]))); else rememberPlacement(x.placement_id); const got = await api(`/api/projects/${pid}/cabinets/${x.placement_id}`, { method: "PATCH", body: JSON.stringify(body) }); if (got?.held) toast(got.held); }),
      appliance: (sku, resize) => cabCall(() => { // 되돌리면 제품과 장 크기·자리를 세트 옆 장까지 그때대로
        const back = { kind: "cabApp", id: x.placement_id, sku: app?.sku || null };
        remember(resize ? { kind: "multi", steps: [back, ...cabSnap(setMates([x.placement_id])).steps] } : back);
        return put(`/api/projects/${pid}/cabinets/${x.placement_id}/appliance`, { sku, resize }); },
        resize ? `${nameOf(sku)} 설치 규격대로 장 크기를 맞췄어요` : sku ? `${nameOf(sku)}${eul(nameOf(sku))} 장에 넣었어요. 장 크기는 그대로예요` : "제품을 뺐어요. 빈 장에 다른 제품을 넣어 볼 수 있어요"),
      appSku: () => app?.sku || null,
      cabOnly: () => removeCabOnly(x),
      finish: (part, finish) => cabCall(() => post(`/api/projects/${pid}/cabinets/finish`, { ids: [x.placement_id, ...cabAlso], part, finish })),
      also: (ids) => { cabAlso = ids; },
      page: (k) => { cabPage = k; showInside(plOf(x.placement_id)); },
      inner: { st: innerSt, toast, view: () => { if (selPl === x.placement_id) showInside(plOf(x.placement_id)); },
        save: (inner) => cabCall(() => { remember(cabSnap([x.placement_id])); return api(`/api/projects/${pid}/cabinets/${x.placement_id}`, { method: "PATCH", body: JSON.stringify({ parts: { inner } }) }); }),
        done: () => { if (selPl === x.placement_id) renderInspector(); } },
      side: (v) => { cabSide = v; renderInspector(); },
      attach: async (v, side, opener) => { // 정면도가 있으면 그림에서 자리부터 고른다
        if (elevArm) return elevArm(v, opener);
        const [kind, style] = v.split(":"), k = cabKind(kind), from = x.placement_id;
        let got = null;
        if (k?.host?.length && !style) { // 빌트인 가전 장은 넣을 제품부터
          got = await askCabProduct(kind, opener);
          selPl = from;
          if (!got || !plOf(from)) { renderInspector(); return; }
        }
        cabCall(async () => {
          const r = await post(`/api/projects/${pid}/cabinets/${from}/beside`, { kind, side, ...(style ? { parts: { style } } : {}), ...(got?.sku ? { sku: got.sku } : {}) });
          remember({ kind: "remove", id: r.placement.placement_id }); // 지우면 세트에서도 빠진다
          selPl = r.placement.placement_id; multi = new Set();
        }, `${k?.label || "장"}${eul(k?.label || "장")} ${side < 0 ? "왼쪽" : "오른쪽"}에 붙였어요. 한 세트로 같이 움직여요`);
      },
    });
    wireCabElev(box.querySelector('.cab-page[data-pane="set"]'), x, pls);
    // 벽면 세트 장이면 세트 편집으로, 아일랜드면 서랍을 연 통로를 같이 보여 준다
    const run = x.cab.run && (project.scene_state.cab_runs || []).find((r) => r.run_id === x.cab.run.id);
    const head = box.querySelector(".cab-head");
    if (run && head) {
      head.insertAdjacentHTML("afterend", `<button class="run-cta slim" id="cabRunEdit"><span><b>벽면 세트 편집</b><small>순서·폭·색을 정면도에서 바꿔요</small></span></button>`);
      box.querySelector("#cabRunEdit").onclick = () => openRun({ run });
    }
    if (x.cab.kind === "island_storage" && head) {
      const r = islandPassage(x, pls, room, { walls: project.scene_state.hidden_walls || [], objects: project.scene_state.hidden_objects || [] });
      if (r) (pageOf("size") || head).insertAdjacentHTML("afterbegin", `<section class="cab-door ${r.ok ? "ok" : "bad"}" aria-label="서랍을 연 통로"><h3>서랍을 연 통로 <span>${r.ok ? "지나갈 수 있음" : "좁음"}</span></h3>
        <p>${esc(r.text)}</p><small>서랍을 끝까지 뺀 끝에서 벽·가구까지 잰 3D 근사예요. 통로 ${r.need_mm} mm는 일반 기준값이에요</small></section>`);
    }
    // 숫자를 고칠 때마다 다시 그려도 보던 자리·펼친 칸은 그대로 (같은 장일 때만)
    if (scroller) {
      if (keep) box.querySelectorAll("details").forEach((d, i) => { if (open[i] !== undefined) d.open = open[i]; });
      scroller.scrollTop = keep; scroller.dataset.cab = x.placement_id;
    }
    backFocus();
  };
  // ---- 대안 추천: 불가·조건부 제품을 고르면 같은 자리에 들어가는 같은 종류 제품을 보여 주고, 고르면 서버가 같은 자리에 바꿔 놓는다 ----
  // 오른쪽 칸은 자주 다시 그려지므로(새로고침·할인 불러오기) 불러온 추천을 기억했다가 다시 그릴 때마다 붙인다.
  // 제품·자리·판정이 바뀌면 다른 추천이 되므로 버린다.
  let altShown = null; // { key, data }
  const altKey = (x) => [x.placement_id, x.sku, x.verdict, ...(x.center_xz || []), x.yaw_rad].join("|");
  const showAlternatives = (box, x, data) => {
    const altBox = box.querySelector("#altBox");
    if (!altBox) return;
    altBox.innerHTML = altPanelHtml(data);
    altBox.scrollIntoView({ block: "nearest", behavior: "smooth" }); // 아래 신청 막대에 가리지 않게
    altBox.querySelectorAll("[data-alt-apply]").forEach((b) => (b.onclick = guard(async () => {
      b.disabled = true;
      try {
        const r = await post(`/api/projects/${pid}/placements/${x.placement_id}/alternatives/apply`, { sku: b.dataset.altApply });
        altShown = null;
        // 되돌리기: 새 제품을 지우고 원래 제품을 원래 자리에 다시 놓는다
        remember({ kind: "multi", steps: [{ kind: "remove", id: r.placement.placement_id },
          { kind: "add", id: x.placement_id, body: { sku: x.sku, center_xz: [...x.center_xz], yaw_rad: x.yaw_rad, snap: false, slot: false, ...sizeArgs(x), ...mineArg(x), ...(x.hung ? { base_m: x.base_m || 0 } : {}), ...(x.color ? { color: x.color } : {}) } }] });
        selPl = r.placement.placement_id;
        toast(r.placement.verdict === "fit" ? "같은 자리에 바꿔 놓았어요" : "바꿔 놓았어요. 남은 설치 전 확인을 봐 주세요");
        await refresh(true);
      } finally { if (b.isConnected) b.disabled = false; }
    })));
  };
  const wireAlternatives = (box, x) => {
    if (altShown?.key === altKey(x)) { showAlternatives(box, x, altShown.data); return; }
    const btn = box.querySelector("#altOpen");
    if (!btn) return;
    btn.onclick = guard(async () => {
      btn.disabled = true; btn.textContent = "같은 자리에 맞는 제품을 찾는 중…";
      try {
        const data = await api(`/api/projects/${pid}/placements/${x.placement_id}/alternatives`);
        altShown = { key: altKey(x), data };
      } finally { if (btn.isConnected) { btn.disabled = false; btn.textContent = "다시 찾기"; } }
      const cur = project.scene_state.placements.find((q) => q.placement_id === selPl);
      if (cur && altKey(cur) === altShown.key) showAlternatives(document.getElementById("insp"), cur, altShown.data);
    });
  };
  const renderPlanBuiltinReviews = () => {
    const reviews = room.plan_builtin_reviews || [], box = document.getElementById("planBuiltinReviews");
    if (!box) return;
    box.hidden = !reviews.length;
    box.innerHTML = reviews.length ? `<h3>붙박이장 확인사항</h3><ul>${reviews.map(r => `<li>${esc(r.message)}</li>`).join("")}</ul>` : "";
    const reviewBtn = document.getElementById("planBuiltinReviewBtn");
    if (reviewBtn) { reviewBtn.hidden = !reviews.length; reviewBtn.textContent = `붙박이장 확인 ${reviews.length}`; }
    for (const id of ["extraBtn", "extraBtn2"]) {
      const btn = document.getElementById(id);
      if (btn) btn.textContent = `도면·실측${reviews.length ? ` · 확인 ${reviews.length}` : ""}`;
    }
  };
  let inspTab = "fit"; // 고른 제품 판에서 마지막으로 본 탭
  const renderInspector = () => {
    laundryPanel?.dispose();laundryPanel=null;
    studio.classList.remove("cab-sel", "plan-builtin-sel"); // 해당 가구 패널을 띄웠을 때만 다시 붙인다
    const box = document.getElementById("insp");
    if (openingDoors?.active() && wallMove?.kind !== "op") {
      studio.classList.remove('alt-sel','wall-sel','laundry-sel');
      studio.classList.add('has-sel','cab-sel');
      document.getElementById('plBox').hidden = true;
      document.getElementById('chkBox').hidden = true;
      openingDoors.panel(box); renderAct(); return;
    }
    if (!runEd && (cabPage !== "inner" || !plOf(selPl)?.cab)) showInside(null); // 세트 편집 중에는 wallrun이 정한다
    if (cabPicking && (selPl || selObj || wallMove)) endCabPick(null); // 3D에서 다른 것을 고르면 고르기는 그만
    if (cabPicking) { renderCabPick(box); return; }
    const sel0 = selPl && project.scene_state.placements.find((q) => q.placement_id === selPl);
    // 지예: 가구·가벽을 골라도 오른쪽은 그대로. 조절은 3D 위 메뉴에서만 (이동·회전·크기·복사·삭제)
    const x = sel0 && !isDecor(sel0.sku) ? sel0 : null;
    const builtinSelected = !!(selObj && room.objects.find(o => o.object_id === selObj)?.plan_builtin);
    studio.classList.toggle("plan-builtin-sel", builtinSelected);
    studio.classList.toggle('laundry-sel',!!x&&['washer','dryer','washer_dryer','wash_tower'].includes(prodOf(x.sku)?.category));
    // 넓은 화면은 오른쪽 패널이 없어서, 불가·조건부 제품을 고르면 대안 추천 칸만 카드로 띄운다
    // 실측 대상(실측 필요·구매 보류)도 같은 카드: 단계 한 줄과 잴 값 칸이 보여야 한다 (installflow.js)
    studio.classList.toggle("alt-sel", builtinSelected || (!!x && (wantsAlternatives(x) || ["measure", "final_hold", "consult"].includes(x.measure?.stage))));
    studio.classList.toggle("wall-sel", !!(wallMove && !x && !selObj)); // 넓은 화면엔 오른쪽 패널이 없어 확장 카드를 3D 오른쪽에 띄운다
    renderAct(); // 카드 클래스를 정한 뒤에 메뉴 자리를 잡는다 (카드 밑에 깔리지 않게)
    document.getElementById("plBox").hidden = !!(x || selObj || wallMove);
    document.getElementById("chkBox").hidden = !!(x || selObj || wallMove?.id);
    studio.classList.toggle("has-sel", !!(x || selObj || measuring?.wall || wallMove?.id));
    if (wallMove && !x && !selObj) { moveWallHandlers.card?.(box); return; }
    if (sel0?.cab) { renderCabPanel(box, sel0); return; }
    if (sel0 && !x) { box.innerHTML = ""; return; }
    if (x) {
      const p = prodOf(x.sku) || { name: x.sku, cmf_options: [] };
      const fv = familyOf(x.sku)?.variants.find((q) => q.sku === x.sku);
      // 판 하나에 다 쌓지 않고 판정·자리 실측·문 열기를 위 탭으로 (지예 12-17)
      const doorRow = doorRowHtml(x.placement_id), laundry = ['washer','dryer','washer_dryer','wash_tower'].includes(p.category);
      const itabs = [["fit", "판정"], ["site", "자리 실측", "가전 자리를 줄자로 잰 폭·높이·깊이를 넣어요"], ...(doorRow ? [["door", "문 열기"]] : []), ...(laundry ? [["laundry", "적층"]] : [])];
      const itab = itabs.some(([k]) => k === inspTab) ? inspTab : "fit";
      box.innerHTML = `
        <div class="insp-photo" style="background-color:${safeHex(x.hex || fv?.hex, "#fff")}">${fv?.thumb ? `<img src="${esc(fv.thumb)}" alt="${esc(p.name)}">` : ""}
          <button class="ghost small insp-close" id="inspClose" aria-label="선택 풀기">닫기</button></div>
        <h2 class="insp-name">${esc(p.name)}</h2>
        ${p.demo_only ? `<p class="insp-meta"><span class="badge demo">가상 데이터 · 실제 제품 아님</span></p>` : ""}
        ${typeof fv?.price_krw === "number" ? `<p class="insp-price" title="LGE.COM 판매가${fv.benefit?.status === "적용" ? " · 쿠폰 적용" : ""}${needsCheck(fv.benefit) ? ` · ${esc(fv.benefit.reason)}` : ""}">${priceTagHtml(fv.price_krw, fv.benefit)}</p>` : ""}
        ${paneTabs("고른 제품", itabs, itab)}
        <div class="insp-pane" ${paneAttr("fit", itab)}>
        ${flowStepHtml(x.measure, x.verdict)}
        ${utilityWarnHtml(x.utility_warn)}
        ${altButtonHtml(x)}
        <div class="insp-benefit" id="inspBenefit"></div>
        <div id="placementFitCard" data-placement-id="${esc(x.placement_id)}">${project.scene_state.cooktops?.[x.placement_id] && x.verdict !== "no_fit" && needCheck?.selection !== x.placement_id ? "" : fitCardHtml(x, null, needCheck?.selection === x.placement_id ? needCheck.result : null)}</div>
        ${dimsHtml(dimsBasis(x, p, viewer.drawnBox?.(x.placement_id)))}
        <p class="insp-links"><button class="linklike" id="inspDetail">제품 상세</button>${safeHref(p.source_url) && !p.demo_only ? `<a href="${esc(safeHref(p.source_url))}" target="_blank" rel="noopener">LGE.COM에서 보기 ↗</a>` : ""}</p></div>
        <div class="insp-pane" ${paneAttr("site", itab)}><div id="siteBox"></div></div>
        ${doorRow ? `<div class="insp-pane" ${paneAttr("door", itab)}>${doorRow}</div>` : ""}
        ${laundry ? `<div class="insp-pane" ${paneAttr("laundry", itab)}><div id="laundryPanel"></div></div>` : ""}`;
      wirePaneTabs(box, (k) => (inspTab = k));
      box.querySelector("#inspDetail").onclick = () => openDetail(x.sku);
      wireDoorRow(box, x.placement_id);
      if (!x.zone_id) mountSiteMeasure(box.querySelector("#siteBox"), { api, pid, plid: x.placement_id, toast, remember, guide: showGuide, changed: () => { needKey = ""; return refresh(true); } }); // 잰 뒤 틈 안내도 새로
      const laundryHost=box.querySelector('#laundryPanel');
      if(laundryHost)laundryPanel=mountLaundryPanel(laundryHost,{
        pid,api,toast,nameOf,placements:()=>project.scene_state.placements,
        ownedSkus:()=>[...(homeInfo?.owned||[]),...(homeInfo?.profile?.owned||[])].map(o=>o.sku).filter(Boolean),
        restore:restoreLaundryPreview,
        onScene:async response=>{
          if(response.applied){laundryRealState=null;project.scene_state=response.scene_state;previewStyle();draw();await refresh(true);}
          else if(response.scene_state){laundryRealState ||= project.scene_state;project.scene_state=response.scene_state;previewStyle();draw();}
        },
      },x);
      wireAlternatives(box, x);
      box.querySelector("#inspClose").onclick = () => { selPl = null; draw(); renderInspector(); renderPlacements(); };
      if (!p.demo_only) {
        const curSku = x.sku;
        const seq = ++inspBenefitSeq;
        const effAff = benefitIssuer === "NONE" ? false : benefitIncludeAffiliate;
        loadBenefitEstimate([x], benefitIssuer, effAff).then((data) => {
          const ib = document.getElementById("inspBenefit");
          const curPl = project?.scene_state.placements.find((q) => q.placement_id === selPl);
          if (seq !== inspBenefitSeq || !ib || !ib.isConnected || selPl !== x.placement_id || curPl?.sku !== curSku) return;
          ib.innerHTML = compactBenefitHtml(data);
          ib.querySelectorAll("[data-benefit-sku]").forEach((btn) => (btn.onclick = () => openDetail(btn.dataset.benefitSku)));
        });
      }
      const cook = project.scene_state.cooktops?.[x.placement_id];
      if (cook) renderHoodCard(box, x, cook);
      return;
    }
    const o = selObj && room.objects.find((q) => q.object_id === selObj);
    if (o) {
      const gone = (project.scene_state.hidden_objects || []).includes(o.object_id);
      const pose = (project.scene_state.object_poses || {})[o.object_id], moved = !!pose;
      const builtin = o.plan_builtin, fields = { height_mm: "높이", depth_mm: "깊이", width_mm: "폭", height_m: "높이", depth_m: "깊이", width_m: "폭", height: "높이", depth: "깊이", width: "폭", door_count: "문짝 수", position: "위치" };
      const estimated = (builtin?.estimated_fields || []).map(k => fields[k] || k);
      const basis = builtin && estimated.length ? `<p class="hint-sm" title="도면에서 읽은 겉 크기예요. 만들기 전에 실제 치수와 설치 여유를 확인해 주세요.">추정 치수 ${esc(estimated.join("·"))}</p>` : "";
      const spot = `<div class="tool-row">${gone ? "" : `<button class="small ghost" id="orl" title="왼쪽으로 45° (Shift+R)">⟲ 45°</button><button class="small ghost" id="orr" title="오른쪽으로 45° (R)">⟳ 45°</button>`}
          ${moved ? `<button class="small ghost" id="oreset" title="스캔한 자리·크기로">원래대로</button>` : ""}<span class="spacer"></span><button class="small danger" id="hide" title="Delete">${gone ? "되돌리기" : "치우기"}</button></div>
        ${basis}${utilityWarnHtml(project.scene_state.object_warn?.[o.object_id])}<p class="hint-sm" title="크기는 '크기 조절'이나 끝 손잡이로 바꿔요. 바꾼 가구는 판정·동선에도 반영되고, 원래 ${builtin ? "도면" : "스캔"}은 그대로 남습니다.">끌거나 '이동'을 눌러 옮겨요</p>`;
      const look = builtin && !gone && closets[o.object_id];
      if (look) { // 도면 붙박이장은 디자인을 고르는 판으로 (지예 12-19)
        studio.classList.add("cab-sel");
        const all = room.objects.filter((q) => closets[q.object_id] && !(project.scene_state.hidden_objects || []).includes(q.object_id)).map((q) => q.object_id);
        const scroller = box.closest(".side-body"), keep = scroller?.scrollTop || 0;
        const at = box.contains?.(document.activeElement) ? focusKey(document.activeElement) : "";
        box.innerHTML = closetPanelHtml({ name: objName(o), size: o.bbox_m, d: look, tab: closetTab, finishes: cabInfo.finishes, count: all.length, same: all.every((id) => sameLook(closets[id], look)), spot });
        if (scroller) scroller.scrollTop = keep;
        const mine = () => (project.scene_state.object_designs || {})[o.object_id];
        const save = guard(async (designs) => { remember(await saveClosets(designs)); renderInspector(); await refresh(true); });
        wireClosetPanel(box, {
          tab: (k) => (closetTab = k), busy: () => closetSaving > 0,
          pick: (patch) => save({ [o.object_id]: nextDesign(mine(), patch) }),
          preset: (design) => save({ [o.object_id]: design }),
          all: () => save(Object.fromEntries(all.filter((id) => id !== o.object_id).map((id) => [id, shareable(look)]))),
          reset: () => save({ [o.object_id]: null }),
          close: () => { selObj = null; draw(); renderInspector(); },
        });
        if (at) box.querySelector(at)?.focus({ preventScroll: true });
      } else box.innerHTML = `<div class="verdict-strip v-object"><span>${builtin ? "도면에서 만든 가구" : "스캔된 가구"}</span><em>${builtin ? "도면 윤곽 기준" : esc(o.object_id)}${pose?.size_m ? " · 크기 바꿈" : moved ? " · 옮김" : ""}</em></div>
        <h2 class="insp-name">${esc(objName(o) || o.category)}</h2>
        <p class="insp-meta">${o.bbox_m.w.toFixed(2)} × ${o.bbox_m.d.toFixed(2)} m · 높이 ${o.bbox_m.h.toFixed(2)} m</p>
        ${spot}`;
      box.querySelector("#hide").onclick = guard(async () => {
        viewer.cancelHold(); setHint();
        await put(`/api/projects/${pid}/objects/${o.object_id}/hidden`, { hidden: !gone });
        remember({ kind: gone ? "objHide" : "objShow", id: o.object_id });
        if (!gone) selObj = null;
        await refresh(true);
      });
      box.querySelector("#orl")?.addEventListener("click", () => rotate(-ROT_STEP));
      box.querySelector("#orr")?.addEventListener("click", () => rotate(ROT_STEP));
      box.querySelector("#oreset")?.addEventListener("click", () => putBack(o.object_id));
      return;
    }
    const mw = measuring?.wall && room.walls.find((q) => q.wall_id === measuring.wall);
    if (mw) { // 벽 재기에서 고른 벽: 가전 없이도 그 벽 앞 자리(빈 벽감·벽 구간)를 잰다. 방 쪽은 카메라가 있는 쪽
      const eye = viewer.camera().pos;
      box.innerHTML = `<div id="siteBox"></div>`;
      mountSiteMeasure(box.firstChild, { api, pid, wall: mw.wall_id, at: wallSpot(mw, [eye[0], eye[2]]), toast, remember,
        changed: () => { needKey = ""; return refresh(true); } });
      return;
    }
    box.innerHTML = "";
  };
  // ---- 구매 및 설치 신청: 놓은 제품과 판정을 모아 보여 주고, 구매는 LGE.COM, 설치는 방문 신청으로 잇는다 ----
  const orderSheet = document.getElementById("orderSheet");
  const BENEFIT_CACHE_TTL_MS = 60_000;
  const benefitCache = new Map();
  let inspBenefitSeq = 0;
  let orderBenefitSeq = 0;
  let barBenefitSeq = 0;
  let lastOrderTrigger = null;
  const inFlightBenefits = new Map();
  let benefitIssuer = "";
  let benefitIncludeAffiliate = false;
  const loadBenefitEstimate = async (pls, issuer = benefitIssuer, includeAffiliate = benefitIncludeAffiliate) => {
    const skus = pls.map((x) => x.sku).filter(Boolean);
    if (!skus.length) return null;
    const effIssuer = issuer || "";
    const effAff = effIssuer === "NONE" ? false : Boolean(includeAffiliate);
    const key = `${skus.slice().sort().join(",")}|${effIssuer}|${effAff ? 1 : 0}`;
    const cached = benefitCache.get(key);
    if (cached && (Date.now() - cached.at) < BENEFIT_CACHE_TTL_MS) return cached.data;
    if (cached) benefitCache.delete(key);
    if (inFlightBenefits.has(key)) return inFlightBenefits.get(key);
    const req = (async () => {
      try {
        const data = await fetchProjectBenefits(post, pid, {
          models: skus.length > 20 ? null : skus,
          preferred_card_issuer: effIssuer || null,
          include_affiliate_cards: effAff,
        });
        if (data && data.available && !data.fallback_used) {
          if (benefitCache.size >= 50) benefitCache.delete(benefitCache.keys().next().value);
          benefitCache.set(key, { data, at: Date.now() });
        }
        return data;
      } catch {
        return null;
      } finally {
        inFlightBenefits.delete(key);
      }
    })();
    inFlightBenefits.set(key, req);
    return req;
  };
  const updateOrderBenefitSub = (pls) => {
    if (!pls.length) return;
    const reqKey = `${pls.map((x) => x.sku).filter(Boolean).sort().join(",")}|${benefitIssuer}|${benefitIncludeAffiliate ? 1 : 0}`;
    const seq = ++barBenefitSeq;
    loadBenefitEstimate(pls, benefitIssuer, benefitIncludeAffiliate).then((data) => {
      const sub = document.getElementById("orderBenefitSub");
      if (seq !== barBenefitSeq || !sub || !sub.isConnected) return;
      const curKey = `${lgOnly(project.scene_state.placements).map((x) => x.sku).filter(Boolean).sort().join(",")}|${benefitIssuer}|${benefitIncludeAffiliate ? 1 : 0}`;
      if (curKey !== reqKey) return;
      const html = benefitsBarHtml(data);
      if (html) { sub.innerHTML = html; sub.hidden = false; } else { sub.innerHTML = ""; sub.hidden = true; }
    });
  };
  const closeOrder = () => {
    orderBenefitSeq += 1;
    studio?.classList.remove("order-open");
    orderSheet.hidden = true;
    orderSheet.removeAttribute("aria-modal");
    orderSheet.innerHTML = "";
    const ret = lastOrderTrigger;
    lastOrderTrigger = null;
    if (ret?.isConnected) ret.focus({ preventScroll: true });
  };
  const openOrder = () => {
    if (orderSheet.hidden && document.activeElement instanceof HTMLElement) lastOrderTrigger = document.activeElement;
    const pls = lgOnly(project.scene_state.placements); // 가구·소품은 꾸미기용이라 신청에 넣지 않는다
    const bad = pls.filter((x) => shownVerdict(x.verdict, x.reasons) === "no_fit").length;
    const warn = pls.filter((x) => {
      const sv = shownVerdict(x.verdict, x.reasons);
      return sv === "conditional" || sv === "unknown";
    }).length;
    const priceOf = (x) => (prodOf(x.sku) || {}).price_krw;
    const known = pls.map(priceOf).filter((n) => typeof n === "number");
    const sum = known.reduce((a, b) => a + b, 0);
    const sumStatus = bad
      ? ` · <b class="bad">${bad}개는 지금 자리에 설치하기 어려워요</b>`
      : (warn ? ` · <b class="cond">${warn}개는 현장 점검 또는 정보 보완이 필요해요</b>` : ""); // 전원·급배수는 아래 제품별 확인에서 따로 본다
    orderSheet.innerHTML = `
      <div class="order-head"><h2>구매 및 설치 신청</h2><button class="ghost small" id="orderClose">닫기</button></div>
      ${pls.length ? `<p class="order-sum" title="제품마다 공간 판정과 전원·급배수 판정을 따로 보여 드려요. 눌러서 남은 확인 항목을 볼 수 있어요.">놓은 제품 <b>${pls.length}개</b>${sumStatus}</p>
      <div id="ucBox"><p class="hint-sm">연결 조건을 확인하는 중…</p></div>
      <ul class="order-list">${pls.map((x) => { const p = prodOf(x.sku) || { name: x.sku }; const link = safeHref(p.source_url); return `<li class="${x.verdict === "no_fit" ? "nofit" : ""}">
        <i class="dot" style="background:${safeHex(x.hex, "#fff")}"></i>
        <span class="nm">${esc(p.name)}<small>${esc(x.sku)}${x.color ? ` · ${esc(x.color)}` : ""}</small></span>
        ${typeof p.price_krw === "number" ? `<b class="order-price">${priceTagHtml(p.price_krw, p.benefit)}</b>` : ""}
        ${x.verdict === "no_fit" && x.measure?.stage !== "final_hold" ? `<button class="btn small order-fix" data-fix="${esc(x.placement_id)}">자리 옮기기</button>` : ""}
        ${orderStepHtml(x)}
        ${link && !p.demo_only && canBuy(x) ? `<a class="btn ghost small" href="${esc(link)}" target="_blank" rel="noopener">LGE.COM에서 구매</a>` : ""}${x.measure && !canBuy(x) && x.verdict !== "no_fit" ? `<small class="order-why">잰 치수로 최종 판정을 받은 뒤 구매할 수 있어요</small>` : ""}</li>`; }).join("")}</ul>
      ${known.length ? `<p class="order-all"><span>합계</span><b>${sum.toLocaleString("ko-KR")}원</b></p>` : ""}
      <div class="order-benefits" id="orderBenefits" aria-busy="true"><p class="hint-sm">할인 혜택을 확인하고 있어요…</p></div>
      <p class="order-note">구매는 LGE.COM 제품 페이지에서 해요. 공사 여부와 비용은 현장 확인 뒤 정해져요. 지금 있는 가전(보유 가전)은 합계에 넣지 않았어요.</p>
      <details class="order-ic"><summary>설치 조건 자세히 · 확인 자료 넣기</summary><div id="orderInstallCheck" aria-live="polite"></div></details><div class="order-actions ir-box" id="irBox"></div>
      <div class="order-actions"><button class="btn ghost small" id="orderHandover">설치·시공 담당에게 보내기</button></div>`
      : `<p class="order-sum order-empty">아직 놓은 제품이 없어요.</p><p class="order-note">제품을 3D에 놓으면 설치 검사 결과와 함께 여기서 신청할 수 있어요.</p>`}`;
    orderSheet.setAttribute("aria-modal", "true");
    orderSheet.hidden = false;
    studio?.classList.add("order-open");
    const renderOrderBenefits = async (issuer = benefitIssuer, includeAffiliate = benefitIncludeAffiliate) => {
      const box = document.getElementById("orderBenefits");
      const curPls = lgOnly(project.scene_state.placements);
      if (!box || !curPls.length) return;
      const effIssuer = issuer || "";
      const effAff = effIssuer === "NONE" ? false : Boolean(includeAffiliate);
      const seq = ++orderBenefitSeq;
      const prevFocusId = box.contains(document.activeElement) ? document.activeElement.id : "";
      box.setAttribute("aria-busy", "true");
      const selEl = box.querySelector("#benefitIssuer");
      if (selEl) selEl.disabled = true;
      const affEl = box.querySelector("#benefitAffiliate");
      if (affEl) affEl.disabled = true;
      const data = await loadBenefitEstimate(curPls, effIssuer, effAff);
      if (seq !== orderBenefitSeq || !box.isConnected) return;
      const curActive = document.activeElement;
      const shouldRestoreFocus = Boolean(prevFocusId) && (!curActive || curActive === document.body || box.contains(curActive));
      const openSelectors = [...box.querySelectorAll("details[open]")]
        .map((d) => [...d.classList].find((c) => c.startsWith("benefit-")))
        .filter(Boolean);
      box.setAttribute("aria-busy", "false");
      box.innerHTML = orderBenefitsHtml(data, effIssuer, effAff);
      openSelectors.forEach((cls) => box.querySelector(`details.${cls}`)?.setAttribute("open", ""));
      if (shouldRestoreFocus) box.querySelector(`#${CSS.escape(prevFocusId)}`)?.focus({ preventScroll: true });
      const syncViews = () => {
        const latestPls = lgOnly(project.scene_state.placements);
        updateOrderBenefitSub(latestPls);
        if (selPl) renderInspector();
      };
      const sel = box.querySelector("#benefitIssuer");
      if (sel) sel.onchange = () => {
        benefitIssuer = sel.value;
        renderOrderBenefits(benefitIssuer, benefitIncludeAffiliate);
        syncViews();
      };
      const aff = box.querySelector("#benefitAffiliate");
      if (aff) aff.onchange = () => {
        benefitIncludeAffiliate = aff.checked;
        renderOrderBenefits(benefitIssuer, benefitIncludeAffiliate);
        syncViews();
      };
      const retryBtn = box.querySelector("#benefitRetry");
      if (retryBtn) retryBtn.onclick = () => renderOrderBenefits(benefitIssuer, benefitIncludeAffiliate);
      box.querySelectorAll("[data-benefit-sku]").forEach((btn) => (btn.onclick = () => { closeOrder(); openDetail(btn.dataset.benefitSku); }));
    };
    if (pls.length) renderOrderBenefits(benefitIssuer, benefitIncludeAffiliate);
    const ucBox = document.getElementById("ucBox");
    if (ucBox) api(`/api/projects/${pid}/utility-check`).then((chk) => {
      if (!ucBox.isConnected) return;
      ucBox.innerHTML = utilityOrderHtml(chk, nameOf);
      wireUtilityOrder(ucBox, chk, nameOf);
    }).catch((e) => { if (ucBox.isConnected) ucBox.innerHTML = `<p class="hint-sm bad">연결 조건을 못 불러왔어요: ${esc(e.message)}</p>`; });
    const checkBox = document.getElementById("orderInstallCheck");
    if (checkBox) installCheck(checkBox, pid).catch((e) => { if (checkBox.isConnected) checkBox.innerHTML = `<p class="hint-sm bad">설치 조건을 못 불러왔어요: ${esc(e.message)}</p>`; });
    // 방문 설치 신청: 놓은 제품과 설치 전 확인 목록을 그대로 기사에게 넘긴다
    const irBox = document.getElementById("irBox");
    if (irBox) installRequestBox(irBox, pid, project, () => refresh(true).then(() => { if (!orderSheet.hidden) openOrder(); }));
    const ho = document.getElementById("orderHandover");
    if (ho) ho.onclick = guard(() => { closeOrder(); return openHandover(pid, () => refresh(true)); });
    document.getElementById("orderClose").onclick = closeOrder;
    orderSheet.querySelectorAll("[data-fix]").forEach((b) => (b.onclick = () => { closeOrder(); focusPlacement(b.dataset.fix); }));
    orderSheet.querySelectorAll("[data-measure]").forEach((b) => (b.onclick = () => { closeOrder(); focusMeasure(b.dataset.measure); }));
    // 구매 보류: 아래 설치 신청 칸(방문 설치 상담)으로
    orderSheet.querySelectorAll("[data-consult]").forEach((b) => (b.onclick = () => { const ir = document.getElementById("irBox"); ir?.scrollIntoView({ block: "center", behavior: "smooth" }); ir?.querySelector("button, input, select, textarea")?.focus({ preventScroll: true }); }));
    // 결제 수단·제휴카드를 바꾸면 신청 창과 오른쪽 합계를 같은 기준으로 다시 그린다
    const repay = (sel) => { openOrder(); renderPlacements(); orderSheet.querySelector(sel)?.focus({ preventScroll: true }); };
    const pm = orderSheet.querySelector("[data-bn-method]"), pa = orderSheet.querySelector("[data-bn-aff]");
    if (pm) pm.onchange = () => { payPref.method = pm.value; repay("[data-bn-method]"); };
    if (pa) pa.onchange = () => { payPref.affiliate = pa.checked; repay("[data-bn-aff]"); };
    document.getElementById("orderClose").focus({ preventScroll: true });
  };
  orderSheet.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); closeOrder(); } });
  document.getElementById("orderBtn").onclick = openOrder;
  // ---- 설비·기존 가전 ----
  // 영역·설비: 영역 꼭짓점·핀은 3D가 아니라 2D 평면도 창에서만 찍는다 (지예 12-15: 3D에서는 점 대신 벽이 잡혔다).
  // 평면도 창이 화면을 덮으니 그동안 벽·문·가구는 고를 수 없다. first면 도면 방 이름으로 영역을 미리 채운다 (막 만든 집 안내)
  const pinBtn = document.getElementById("pinBtn");
  const setPinOn = (on) => { pinBtn.classList.toggle("on", on); pinBtn.setAttribute("aria-pressed", String(on)); };
  const openPlanPanel = (first = false, tab = null) => {
    if (!room) return Promise.resolve();
    if (wallMove) moveWallHandlers.set(false);
    if (measuring) setMeasuring(false);
    if (wallPicking) setWallPick(false);
    if (wallDraw) setWallDraw(false);
    if (wallMatPick) setWallMatPick(false);
    if (furnPick) furnBtn.click();
    selPl = null; selObj = null; armed = null; ghost(null); multi = new Set();
    setPinOn(true); renderInspector(); draw();
    return openHomePanel({ pid, room, placements: project.scene_state.placements, first, fill: first || !uiState(pid).zoneFill, onFill: markZoneFill, viewDeg: viewTurnDeg(project, room), initial: { home: homeInfo, zones }, tab, onChange: () => refresh(true) }).done
      .then(() => { setPinOn(false); return refresh(true); });
  };
  pinBtn.onclick = () => openPlanPanel();
  // 판정 카드의 설비 경고 줄 '콘센트 찍기'(installflow.js utilityWarnHtml): 영역·설비 창을 그 설비 탭으로 바로 연다
  studio.addEventListener("click", (e) => { const b = e.target.closest?.("[data-pin-kind]"); if (b && studio.contains(b)) openPlanPanel(false, b.dataset.pinKind); });
  // ---- 막 만든 집 첫 맞추기 안내 (setupguide.js): 벽 수정 → 영역·설비 (지예 12-15, 우리 집 질문은 12-17에 뺐다) ----
  // 예전엔 '3D로 만들기' 뒤 본 화면 전에 창 세 개를 띄웠다. 이제 3D를 먼저 보여 주고 이 카드에서 하나씩 연다
  const guideBox = document.createElement("aside");
  guideBox.className = "setup-guide";
  guideBox.setAttribute("aria-label", "우리 집 맞추기");
  const setupMark = (patch) => saveUiState(pid, { setup: { ...uiState(pid).setup, ...patch } });
  const guideDone = (key) => { setupMark({ [key]: true }); renderGuide(); };
  renderGuide = () => {
    const g = guideState(uiState(pid), homeInfo, { scanOnly: !!project && !planWalls() && !project.floorplan });
    if (!g.show) {
      if (guideBox.isConnected) { guideBox.remove(); if (tourLater) { const t = tourLater; tourLater = null; setTimeout(t, 400); } }
      return false;
    }
    if (!uiState(pid).setup?.open) setupMark({ open: true });
    const html = guideHtml(g);
    if (guideBox.dataset.html !== html) { guideBox.innerHTML = html; guideBox.dataset.html = html; }
    if (!guideBox.isConnected) studio.querySelector(".canvas").append(guideBox);
    return true;
  };
  guideBox.onclick = (e) => {
    if (e.target.closest("[data-guide-close]")) { setupMark({ closed: true }); renderGuide(); return; }
    const k = e.target.closest("[data-guide-step]")?.dataset.guideStep;
    if (k === "wall") {
      if (planWalls()) openPlanEdit().then(() => guideDone("wall"));
      // 도면 없는 스캔 집: 평면도 치수 재기 창에서 잰 벽 길이를 넣어 집 전체 크기부터 맞춘다 (지예 12-15)
      else openMeasureView(pid, () => refresh(true), { start: "wall" }).then((v) => v?.done).then(() => guideDone("wall"), (e) => toast(e.message, true));
    } else if (k === "zone") openPlanPanel(true).then(() => guideDone("zone"));
  };
  document.getElementById("orderMini").onclick = openOrder;
  // 구매·설치 카드 접기 (지예 12-09): 기본은 접어 둔 합계 알약. 펼친 상태는 집마다 기억한다
  const orderFold = document.getElementById("orderFold");
  orderFold.onclick = () => {
    const open = document.getElementById("orderBar").classList.toggle("folded") === false;
    orderFold.setAttribute("aria-expanded", String(open));
    saveUiState(pid, { orderOpen: open });
  };

  // 놓은 제품 하나를 골라 3D 시점을 그 자리로 (목록·체크리스트·도면에서 누를 때)
  const focusPlacement = (id) => {
    const x = project.scene_state.placements.find((q) => q.placement_id === id);
    if (!x) return;
    multi = new Set(groupOf(id)?.ids || []); // 3D에서 누를 때와 같이 세트는 세트 전체
    selPl = id; selObj = null; setTab("sel"); draw(); renderInspector(); renderPlacements();
    viewer.lookAt(x.center_xz);
  };
  // 잴 곳 보기·실측 먼저 (installflow.js): 장 안 가전은 그 장의 치수 칸(장 안쪽 실측), 나머지는 그 가전의 자리 실측 칸
  const focusMeasure = (id) => {
    const g = measureGoal(project.scene_state.placements.find((q) => q.placement_id === id));
    if (g.cab) cabPage = "size"; else inspTab = "site";
    focusPlacement(g.id);
    document.querySelector(g.cab ? "#insp [data-mw]" : "#insp #siteBox")?.scrollIntoView({ block: "center" }); // 휴대폰은 판 아래쪽이라 입력 칸까지
  };
  // 설치 체크: 안 되는 것만, 왜 안 되는지와 어떻게 하면 되는지를 같이. 누르면 그 제품으로 간다
  const FIX = {
    hits_wall: "벽에서 조금 떼거나 '벽에 붙이기'를 눌러 보세요", outside_room: "방 안쪽으로 옮겨 주세요",
    overlaps_object: "가구를 옮기거나 '가구 치우기'로 치워 보세요", overlaps_placement: "다른 제품과 겹쳐요. 한쪽을 옮겨 주세요",
    not_on_wall: "벽이나 가벽 가까이를 누르면 벽에 달려요",
    no_window_wall: "창이 있던 벽으로 옮겨 주세요",
    needs_wall: "벽 가까이 가져가면 착 붙어요",
    surface_overhang: "올려 둔 가구보다 커서 밖으로 나와요. 더 넓은 가구 위나 바닥에 놓아 보세요",
    needs_counter: "인덕션은 주방 하부장이나 아일랜드 위에 놓아야 해요",
    front_blocked: "문을 열 앞 공간이 막혀요. 앞을 비우거나 돌려 보세요", passage_narrow: "지나갈 길이 좁아져요. 벽 쪽으로 붙여 보세요",
    door_blocked: "문 앞을 비우게 옆으로 옮겨 주세요", entry_narrow: "방문보다 제품이 커서 들여오기 어려워요",
    covers_window: "창을 가려요. 창이 없는 벽으로 옮겨 보세요", ceiling_low: "천장보다 높아요. 더 낮은 제품을 골라 보세요",
    clearance_blocked: "옆·뒤 여유가 모자라요. 조금 떼어 주세요", tight: "딱 맞아서 여유가 없어요. 조금 옮겨 보세요",
    dims_unknown: "치수 정보가 없어서 판정을 못 해요",
  };
  const badReasons = (x) => (x.reasons || []).filter((r) => r.verdict === "no_fit");
  const warnReasons = (x) => (x.reasons || []).filter((r) => r.verdict === "conditional" && !SOFT_FIT_NOTES.has(r.code));
  // 도면에만 있는 벽 앞: 스캔이 못 본 곳이라 실제 길이를 재야 확정된다 (2026-12-03)
  const onPlanWall = (x) => (x.reasons || []).find((r) => r.code === "plan_only");
  const checkHtml = (pls) => {
    const need = pls.filter((x) => x.verdict !== "no_fit" && onPlanWall(x));
    return need.length ? `<p class="chk-head need"><span class="mk need" aria-hidden="true">!</span><b>확인이 필요한 제품 ${need.length}개</b></p>
      <ul class="chk-list need">${need.map((x) => `<li><button data-chk-measure="${esc(onPlanWall(x).ref || "")}" data-chk-pl="${esc(x.placement_id)}">
        <b>${esc(prodOf(x.sku)?.name || x.sku)}</b><span>${esc(onPlanWall(x).label)}</span>
        <em>스캔하거나 벽을 재면 확정돼요</em><i aria-hidden="true">벽 재기 ›</i></button></li>`).join("")}</ul>` : "";
  };
  // 배치 화면의 전원·급배수 연결: 놓거나 옮길 때마다 서버 판정을 다시 받는다 (늦게 온 예전 결과는 버린다)
  let ucSeq = 0;
  const refreshUtilitySide = () => {
    const seq = ++ucSeq;
    api(`/api/projects/${pid}/utility-check`).then((chk) => {
      const box = document.getElementById("ucSide");
      if (seq !== ucSeq || !box) return;
      box.innerHTML = utilitySideHtml(chk, (sku) => prodOf(sku)?.name);
      box.querySelectorAll("[data-uc-pl]").forEach((li) => (li.onclick = () => focusPlacement(li.dataset.ucPl)));
    }).catch(() => { if (seq === ucSeq) document.getElementById("ucSide")?.replaceChildren(); });
  };
  const renderCheck = (pls) => {
    const box = document.getElementById("chkBox");
    if (!pls.length) { box.innerHTML = ""; return; }
    const bad = pls.filter((x) => shownVerdict(x.verdict, x.reasons) === "no_fit");
    const warn = pls.filter((x) => {
      const sv = shownVerdict(x.verdict, x.reasons);
      return (sv === "conditional" || sv === "unknown") && !onPlanWall(x);
    });
    const need = checkHtml(pls);
    const warnHtml = warn.length ? `<p class="chk-head"><span class="mk" aria-hidden="true">!</span><b>현장 점검이 필요한 제품 ${warn.length}개</b></p>
        <ul class="chk-list">${warn.map((x) => { const r = warnReasons(x)[0]; return `<li><button data-chk="${esc(x.placement_id)}">
          <b>${esc(prodOf(x.sku)?.name || x.sku)}</b><span>${esc(r?.label || "치수·여유 공간 확인이 필요해요")}</span>
          <em>${esc(FIX[r?.code] || "자리를 다시 확인해 주세요")}</em><i aria-hidden="true">찾아가기 ›</i></button></li>`; }).join("")}</ul>` : "";
    box.innerHTML = (!bad.length
      ? (need || warnHtml ? "" : `<p class="chk-ok"><span class="mk" aria-hidden="true">✓</span><span><b>설치하기 어려운 자리는 없어요</b><small>조건부 항목은 '구매 및 설치 신청'에서 제품별로 봐요</small></span></p>`)
      : `<p class="chk-head"><span class="mk bad" aria-hidden="true">✕</span><b>설치하기 어려운 제품 ${bad.length}개</b></p>
        <ul class="chk-list">${bad.map((x) => { const r = badReasons(x)[0]; return `<li><button data-chk="${esc(x.placement_id)}">
          <b>${esc(prodOf(x.sku)?.name || x.sku)}</b><span>${esc(r?.label || "이 자리에는 안 들어가요")}</span>
          <em>${esc(FIX[r?.code] || "다른 자리로 옮겨 보세요")}</em><i aria-hidden="true">찾아가기 ›</i></button></li>`; }).join("")}</ul>`) + warnHtml + need + `<div id="ucSide"></div>`;
    refreshUtilitySide();
    box.querySelectorAll("[data-chk]").forEach((b) => (b.onclick = () => focusPlacement(b.dataset.chk)));
    box.querySelectorAll("[data-chk-measure]").forEach((b) => (b.onclick = () => {
      focusPlacement(b.dataset.chkPl);
      if (!b.dataset.chkMeasure) return;
      setMeasuring(true);
      measureWall(b.dataset.chkMeasure);
    }));
  };
  const renderPlacements = () => {
    const every = project.scene_state.placements, pls = lgOnly(every);
    document.getElementById("plCount").textContent = every.length;
    document.getElementById("orderMini").hidden = !pls.length;
    renderCheck(pls);
    // 신청 버튼 위에 합계를 같이: 놓은 제품이 있어야 버튼이 강조된다
    const price = (x) => familyOf(x.sku)?.variants.find((q) => q.sku === x.sku)?.price_krw;
    const known = pls.map(price).filter((v) => typeof v === "number"), tot = document.getElementById("orderTotal");
    tot.hidden = !pls.length;
    tot.innerHTML = pls.length ? `<span>LG 가전 ${pls.length}개</span><b>${known.length ? `${known.reduce((a, b) => a + b, 0).toLocaleString("ko-KR")}원` : "가격 정보 없음"}</b>${known.length < pls.length ? `<small>가격 정보가 없는 ${pls.length - known.length}개는 빼고 더했어요</small>` : ""}<span class="order-benefit-sub" id="orderBenefitSub" hidden></span>` : "";
    updateOrderBenefitSub(pls);
    const sum = known.length ? `${known.reduce((a, b) => a + b, 0).toLocaleString("ko-KR")}원` : "";
    document.getElementById("orderFoldText").innerHTML = pls.length ? `LG 가전 ${pls.length}개${sum ? ` · <b>${sum}</b>` : ""}` : "구매·설치";
    const ob = document.getElementById("orderBtn");
    ob.classList.toggle("primary", pls.length > 0); ob.classList.toggle("ghost", !pls.length);
    document.getElementById("pls").innerHTML = every.length ? every.map((x) => { const sv = shownVerdict(x.verdict, x.reasons); return `
      <li data-sel="${esc(x.placement_id || "")}" class="${x.placement_id === selPl ? "on" : ""}" tabindex="0" role="button">
        <i class="dot" style="background:${safeHex(x.hex, "#fff")}"></i><span style="flex:1">${esc(nameOf(x.sku))}</span>${x.verdict !== "no_fit" && onPlanWall(x) ? `<span class="badge conditional">확인 필요</span>` : sv === "fit" ? "" : `<span class="badge ${sv}">${LABEL[sv] || LABEL[x.verdict]}</span>`}</li>`; }).join("")
      : `<li class="muted">아직 없어요. 왼쪽에서 가전이나 가구를 골라 3D에 놓아 보세요.</li>`;
    document.querySelectorAll("#pls [data-sel]").forEach((li) => {
      li.onclick = () => focusPlacement(li.dataset.sel);
      li.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); focusPlacement(li.dataset.sel); } };
    });
    const gone = project.scene_state.hidden_objects || [];
    if (gone.length) document.getElementById("pls").insertAdjacentHTML("beforeend", `<li class="muted" style="font-size:12px">치운 기존 가구 ${gone.length}개 <span class="spacer"></span><button class="small ghost" id="restore">모두 되돌리기</button></li>`);
    const walls = project.scene_state.hidden_walls || [];
    if (walls.length) document.getElementById("pls").insertAdjacentHTML("beforeend", `<li class="muted" style="font-size:12px">철거한 벽 ${walls.length}개 <span class="spacer"></span><button class="small ghost" id="wallBack">모두 다시 세우기</button></li>`);
    const wins = project.scene_state.hidden_openings || [];
    if (wins.length) document.getElementById("pls").insertAdjacentHTML("beforeend", `<li class="muted" style="font-size:12px">없앤 창문 ${wins.length}개 <span class="spacer"></span><button class="small ghost" id="winBack">모두 되돌리기</button></li>`);
    const nb = document.getElementById("winBack");
    if (nb) nb.onclick = guard(async () => { for (const w of wins) await put(`/api/projects/${pid}/openings/${w}/hidden`, { hidden: false }); await refresh(true); });
    const wb = document.getElementById("wallBack");
    if (wb) wb.onclick = guard(async () => { for (const w of walls) await put(`/api/projects/${pid}/walls/${w}/hidden`, { hidden: false }); await refresh(true); });
    const rb = document.getElementById("restore");
    if (rb) rb.onclick = guard(async () => { await put(`/api/projects/${pid}/objects/hidden`, { hidden: false }); await refresh(true); });
    const furnEl = document.getElementById("furn");
    if (!furnEl) return; // 화면을 떠난 뒤 늦게 온 응답
    furnEl.hidden = room.objects.length === 0;
    drawFurnX();
  };
  // 실사로 보기: 지금 3D 시점 + LG 제품 마스크 → 서버의 이미지 AI가 벽·바닥·빛만 사진처럼 (제품은 3D 그대로)
  const showShot = (url, cap) => {
    const img = document.getElementById("renderImg");
    img.src = url;
    document.getElementById("renderSave").href = url;
    document.getElementById("renderCap").textContent = cap;
    document.getElementById("renderBox").hidden = false;
  };
  const takeShot = () => {
    viewer.cancelHold(); armed = null; ghost(null);
    const keepSel = selPl; selPl = null; draw(); // 고른 표시 없이 찍는다
    const shot = { ...viewer.snapshot(), camera: viewer.cameraPose() };
    // 실사도 채광과 같은 해로: 집 방향을 알면 채광 시간 바의 날짜·시각을 보낸다 (안 켰으면 오늘 정오 무렵)
    if (project.site?.north_deg != null) shot.daylight = { date: simState.date, time: simState.time };
    selPl = keepSel; draw();
    return shot;
  };
  const activePhotoRender = () => {
    if (!realState || project.scene_state === realState || !runEd?.photoPreviewActive?.()) return null;
    const reference = renderPhotoReferences.get(runEd.photoPreviewSource?.());
    return reference?.editor === runEd ? reference : null;
  };
  const photoRenderInput = async (shot, reference) => {
    if (!reference) return shot;
    const scene = project.scene_state;
    const skus = new Map(scene.placements.map(p => [p.placement_id, p.sku]));
    const objects = (shot.objects || []).map(item => {
      const sku = skus.get(item.ref);
      return sku && /^(decor:)?[A-Za-z0-9_.-]{2,40}$/.test(sku) ? { ...item, sku } : item;
    });
    const reference_image = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error("원본 참고 사진을 읽지 못했어요. 사진을 다시 첨부해 주세요."));
      reader.readAsDataURL(reference.original);
    });
    if (project.scene_state !== scene || activePhotoRender() !== reference) return null;
    return { ...shot, objects, reference_image };
  };
  document.getElementById("render").onclick = guard(async (e) => {
    const b = e.currentTarget, reference = activePhotoRender();
    if (walking && !reference) { // 사진 설계가 아니면 둘러보기 실사를 켜고 끈다
      setPhotoOn(!photoOn);
      if (photoOn && !viewer.walkInfo().gliding) { // 들르는 곳이 아니면 가장 가까운 곳으로 가서 보여 준다
        const here = herePos();
        let near = 0;
        stops.forEach((x, i) => { if (Math.hypot(x.pos[0] - here[0], x.pos[1] - here[1]) < Math.hypot(stops[near].pos[0] - here[0], stops[near].pos[1] - here[1])) near = i; });
        goStop(near);
      }
      return;
    }
    const scene = project.scene_state, shot = takeShot();
    const label = b.querySelector("span");
    b.disabled = true; b.classList.add("busy"); label.textContent = "만드는 중";
    const waitEl = document.getElementById("renderWait"); // 잠깐 뜨는 알림 대신 끝날 때까지 화면에 남긴다
    waitEl.hidden = false;
    try {
      const body = await photoRenderInput(shot, reference);
      if (!body) return;
      const r = await post(`/api/projects/${pid}/photoreal`, body);
      if (reference && (activePhotoRender() !== reference || project.scene_state !== scene)) return;
      const caption = r.note || (reference ? "첨부 사진의 재질을 참고해 현재 3D 배치를 실사풍으로 보여 드려요."
        : r.model === "blender" ? "지금 집과 놓은 제품을 치수 그대로 빛을 계산해 그린 이미지예요."
          : "AI가 만든 참고 이미지예요. LG 제품은 실제 제품 사진을 보고 그렸고 치수·색은 그대로예요.");
      showShot(apiUrl(r.url), caption);
    } catch (err) {
      if (err.status !== 503 && err.status !== 429) throw err;
      toast(err.message, true);
    } finally { waitEl.hidden = true; b.disabled = false; b.classList.remove("busy"); label.textContent = "실사"; }
  });
  document.getElementById("renderClose").onclick = () => (document.getElementById("renderBox").hidden = true);

  // ---- 벽지·바닥: 색깔만 고른다 (왼쪽 ‘벽지·바닥’ 탭). 상표·품명은 보여 주지 않는다 ----
  function renderFinishes() {
    if (libTab !== "finish") return;
    const box = document.getElementById("decorLib");
    const { places, zoned } = PL();
    if (paintRoom && !places.some((r) => r.room_id === paintRoom)) paintRoom = null; // 벽을 헐거나 영역을 지워 칠할 곳이 바뀌었다
    const many = manyPlaces(), painted = roomFin(), floored = roomFloor();
    // 칠할 곳: 집 전체 / 영역(없으면 방) 하나. 같은 종류(침실 1·2·3)는 한 묶음으로. 칩에는 그곳 벽지 색을 작게
    const groups = many ? roomGroups(places, zones || []) : [];
    const chip = (i, cls = "chip") => { const on = i.room_id === paintRoom, tone = painted[i.room_id]?.tone || floored[i.room_id]?.tone; return `<button class="${cls}${on ? " on" : ""}" data-room="${esc(i.room_id)}" role="radio" aria-checked="${on}" title="${esc(i.name)}">${tone ? `<i class="room-dot" style="background:${esc(tone)}"></i>` : ""}${esc(i.short)}</button>`; };
    const where = many ? `<div class="room-pick" role="radiogroup" aria-label="칠할 곳" title="3D나 평면도에서 ${zoned ? "영역" : "방"} 안 아무 곳(벽·가구 포함)을 눌러도 그 ${zoned ? "영역" : "방"} 전체가 골라져요">
        <button class="chip${paintRoom ? "" : " on"}" data-room="" role="radio" aria-checked="${!paintRoom}">집 전체</button>
        ${groups.map((g) => (g.items.length === 1 ? chip(g.items[0]) : `<span class="room-seg" role="group" aria-label="${esc(g.label)}"><span class="room-seg-l">${esc(g.label)}</span>${g.items.map((i) => chip(i, "room-seg-b")).join("")}</span>`)).join("")}
      </div>${paintRoom ? `<p class="room-tip" title="다시 누르거나 Esc로 풀어요">${esc(roomLabel(paintRoom))} 벽과 바닥만 칠해요</p>` : ""}` : "";
    // 벽지와 바닥은 위 탭으로 하나씩 (지예 12-17: 한 판에 다 쌓지 않기)
    box.innerHTML = (many ? `<section class="dsec"><h3>칠할 곳</h3>${where}</section>` : "") + paneTabs("벽지·바닥", FIN_KIND, finTab) + FIN_KIND.map(([kind, title]) => `<section class="dsec fin-pane" ${paneAttr(kind, finTab)} aria-label="${title}">
      <div class="fin-sws" role="radiogroup" aria-label="${title} 색깔">${FIN.filter((f) => f.kind === kind).flatMap((f) => f.tones.map((t) => finChip(f, t))).join("")}</div></section>`).join("");
    wirePaneTabs(box, (k) => (finTab = k));
    box.querySelectorAll("[data-room]").forEach((b) => (b.onclick = () => pickPaintRoom(b.dataset.room || null)));
    box.querySelectorAll("[data-fin]").forEach((b) => (b.onclick = guard(() => paintFinish(b.dataset.fin, b.dataset.tone, paintRoom))));
    markPaintRoom();
  }
  // 벽지·바닥 칠하기 (색 칩과 하우니가 같이 쓴다): 되돌리기 한 번에 칠하기 전으로 (서버 asm_history)
  const paintFinish = async (fid, tone, rid) => {
    const f = finById(fid);
    await post(`/api/projects/${pid}/finishes`, { finish_id: f.id, tone, remember: true, ...(rid ? { room_id: rid } : {}) });
    remember({ kind: "asmUndo" });
    const name = rid && roomLabel(rid), what = f.kind === "wall" ? "벽지" : "바닥";
    toast(name ? `${name} ${what} 색을 바꿨어요` : manyPlaces() ? `집 전체 ${what} 색을 바꿨어요` : `${what} 색을 바꿨어요`);
    await refresh(true);
  };
  // 칠할 곳 이름: 영역 이름, 영역이 없으면 방 이름 (roomGroups)
  const roomLabel = (rid) => roomGroups(PL().places, zones || []).flatMap((g) => g.items).find((i) => i.room_id === rid)?.name || "";
  const pickPaintRoom = (rid) => {
    paintRoom = rid;
    renderFinishes();
    const r = PL().places.find((q) => q.room_id === rid);
    if (r) viewer.lookAt([r.polygon.reduce((a, p) => a + p[0], 0) / r.polygon.length, r.polygon.reduce((a, p) => a + p[1], 0) / r.polygon.length]);
  };
  const AI_EX = ["따뜻한 오크 마루에 회벽 느낌", "대리석 바닥에 차분한 그레이지", "밝은 화이트 미니멀", "린넨 느낌 벽에 그린 포인트", "어둡고 시크한 모던"];

  // ---- LG 봇: 구석의 도우미. 누르면 말로 꾸미기 대화창 ----
  const bot = document.getElementById("bot"), botBtn = document.getElementById("botBtn"), botLog = document.getElementById("botLog");
  const botForm = document.getElementById("botForm"), botIn = document.getElementById("botIn");
  const say = (who, html) => {
    const prompt = document.getElementById("hdRegionPrompt");
    prompt.insertAdjacentHTML("beforebegin", `<div class="msg ${who}">${html}</div>`);
    botLog.scrollTop = botLog.scrollHeight;
    return prompt.previousElementSibling;
  };
  // ---- 하우니로 주방 만들기 (kitchenplan.js): 미리 보기는 화면에만, '이 안 적용'해야 저장 ----
  let kitReal = null; // 미리 보기 전 장면
  const kitBar = document.getElementById("kitBar");
  const kit = kitchenFlow({
    pid, api, say, log: botLog, toast,
    thumb: (sku) => familyOf(sku)?.variants.find((v) => v.sku === sku)?.thumb || null,
    preview: (ss) => { if (!kitReal) kitReal = project.scene_state; selPl = null; selObj = null; multi = new Set(); project.scene_state = ss; studio.classList.add("kit-on"); draw(); renderInspector(); },
    restore: () => { if (kitReal) project.scene_state = kitReal; kitReal = null; studio.classList.remove("kit-on"); draw(); },
    applied: async () => { kitReal = null; studio.classList.remove("kit-on"); await refresh(true); },
    openRun: (start) => openRun(start),
    remember: (step) => remember(step), undo: () => undo(),
    closeBot: () => openBot(false), openBot: () => openBot(true), bar: kitBar,
    look: (wid) => { const w = room?.walls.find((q) => q.wall_id === wid); if (w) viewer.lookAt([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2]); },
  });
  // ---- 하우니 꾸미기 설계안 (designplan.js): 주방+거실 2~3안, 미리 보기는 화면에만 (주방 만들기와 같은 막대·되돌리기) ----
  const design = designFlow({
    pid, api, say, toast, bar: kitBar,
    preview: (ss) => { if (!kitReal) kitReal = project.scene_state; selPl = null; selObj = null; multi = new Set(); project.scene_state = ss; studio.classList.add("kit-on"); draw(); renderInspector(); },
    restore: () => { if (kitReal) project.scene_state = kitReal; kitReal = null; studio.classList.remove("kit-on"); draw(); },
    applied: async () => { kitReal = null; studio.classList.remove("kit-on"); await refresh(true); },
    openRun: (start) => openRun(start), remember: (step) => remember(step), undo: () => undo(),
    closeBot: () => openBot(false), openBot: () => openBot(true),
    // 직접 놓은 장을 바꾸게 되면 대화창에서 한 번 묻는다
    confirm: (msg) => new Promise((ok) => {
      openBot(true);
      const m = say("hb", `<p>${esc(msg)}</p><div class="chips"><button type="button" class="chip" data-yes>바꾸기</button><button type="button" class="chip" data-no>그대로 두기</button></div>`);
      const done = (v) => { m.querySelector(".chips")?.remove(); ok(v); };
      m.querySelector("[data-yes]").onclick = () => done(true);
      m.querySelector("[data-no]").onclick = () => done(false);
    }),
  });
  kitBar.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); kit.cancel(); design.cancel(); } });
  window.__lgbKit = () => ({ previewing: kit.previewing() || design.previewing(), real: !!kitReal });
  const openBot = (open) => {
    if (!open && mainPreview) {
      if (mainApplying) return;
      clearMainPreview();
    }
    bot.classList.toggle("open", open);
    botBtn.setAttribute("aria-expanded", open);
    document.getElementById("botPanel").hidden = !open;
    if (open) { botIn.focus(); bot.classList.remove("nudge"); document.getElementById("botHint").hidden = true; }
  };
  botBtn.onclick = () => openBot(!bot.classList.contains("open"));
  // ---- 하우니가 직접 놓기 (hauniact.js): 지금 집에서 갈리는 것만 묻고, 가상 커서로 목록에서 찾아 3D 자리에 놓는다 ----
  const shown = (el) => { const r = el?.getBoundingClientRect(); return r && r.width && r.height ? el : null; };
  // 커서가 가리킬 3D 점: 시점을 옮겼으면 다 옮길 때까지 기다린 뒤 잰다 (전에는 0.5초만 기다려 시점이 도는 중에 재서 어긋났다)
  const settle = async () => { for (let t = 0; t < 2500 && viewer.gliding?.(); t += 50) await new Promise((ok) => setTimeout(ok, 50)); };
  const lookSettled = async (xz) => { viewer.lookAt?.(xz); await settle(); };
  const screenOf = async (xz, y = 0, turn = true) => { // 안 보이면 그쪽으로 돌려 본다. 그래도 안 보이면 null (커서는 움직이지 않는다)
    let at = viewer.toScreen(xz, y, true);
    if (!at && turn) { await lookSettled(xz); at = viewer.toScreen(xz, y, true); }
    return at;
  };
  const midY = (x) => (x.base_m || 0) + (x.size_m?.[1] || 0) / 2; // 물건 가운데 높이 (바닥이 아니라)
  let spaceHold = false; // 하우니 공간 꾸미기가 단계 장면을 보여 주는 동안은 저장된 장면으로 덮지 않는다
  // 여러 단계를 되돌리기 한 번으로 묶는다 (하우니 커서가 한 일)
  const undoBatch = async (fn) => { const steps = []; captureSteps = steps; try { await fn(); } finally { captureSteps = null; if (steps.length) remember({ kind: "multi", steps: steps.reverse() }); } };
  const agent = agentFlow({
    alive: () => studio.isConnected, openBot, botOpen: () => bot.classList.contains("open"), name: nameOf,
    scroll: () => { botLog.scrollTop = botLog.scrollHeight; },
    spots: (sku, replace) => post(`/api/projects/${pid}/agent-spots`, { sku, replace }),
    libTab: () => shown(document.querySelector('#libTabs [data-tab="lg"]')),
    openCatalog: () => { if (libTab !== "lg") setLibTab("lg", { reveal: true }); else openLib(true); },
    searchBox: () => shown(qEl),
    search: (t) => { const was = qEl.value; qEl.value = t; renderLib(); return was; },
    card: (sku) => shown(document.querySelector(`#lib li.prod[data-sku="${CSS.escape(sku)}"]`) || document.querySelector("#lib li.prod")),
    spotScreen: (xz) => screenOf(xz, 0.4),
    placed: (id) => { const x = plOf(id); return x ? screenOf(x.center_xz, midY(x)) : null; },
    remove: async (id) => { rememberRemoval(id); await api(`/api/projects/${pid}/placements/${id}`, { method: "DELETE" }); if (selPl === id) selPl = null; await refresh(true); },
    place: async (sku, s) => {
      const r = await post(`/api/projects/${pid}/placements`, { sku, center_xz: s.pose.center_xz, yaw_rad: s.pose.yaw_rad, snap: false, ...(s.base_m ? { base_m: s.base_m } : {}) });
      remember(withSlot({ kind: "remove", id: r.placement.placement_id }, r));
      selPl = r.placement.placement_id; selObj = null; await refresh(true); renderInspector();
      return r.placement;
    },
    // 뺀 것·놓은 것을 되돌리기 한 번에 (놓은 것부터 빼고 원래 것을 다시 놓게 거꾸로)
    // 벽지 칠하기 (포인터로 고른 벽·영역): 벽지·바닥 탭 → 칠할 곳 → 벽지/바닥 → 색
    finishTab: () => shown(document.querySelector('#libTabs [data-tab="finish"]')),
    openFinish: () => { if (libTab !== "finish") setLibTab("finish", { reveal: true }); else openLib(true); },
    placeChip: (rid) => shown(document.querySelector(`#decorLib [data-room="${CSS.escape(rid)}"]`)),
    pickPlace: (rid) => { if (paintRoom !== rid && PL().places.some((r) => r.room_id === rid)) pickPaintRoom(rid); },
    kindTab: (kind) => shown(document.querySelector(`#decorLib [data-pane-tab="${kind}"]`)),
    showKind: (kind) => { if (finTab !== kind) document.querySelector(`#decorLib [data-pane-tab="${kind}"]`)?.click(); },
    swatch: (fid, hex) => shown(document.querySelector(`#decorLib [data-fin="${CSS.escape(fid)}"][data-tone="${CSS.escape(hex)}"]`)),
    paint: (fid, hex, rid) => paintFinish(fid, hex, rid),
    batch: undoBatch,
    // 맞춤장 짜기 (포인터로 고른 벽): 양쪽 중 고른 쪽으로 다시 묻기 → 서버가 짠 안 → 설계 창 → '변경 저장'
    cabAgain: (c, toward) => post(`/api/projects/${pid}/assist`, { prompt: c.prompt, kitchen_active: kit.active(),
      aim_at: Object.fromEntries([...c.prompt.matchAll(/#([0-9a-f]{4,8})(?![0-9a-z])/gi)].slice(0, 8).map((m) => [m[1].toLowerCase(), toward])) }),
    cabPlan: (wall_id, toward_xz, answers) => post(`/api/projects/${pid}/agent-cabinet`, { wall_id, ...(toward_xz ? { toward_xz } : {}), answers }),
    setCab: (c) => { cabSession = c; studio.classList.toggle("cab-talk", !!c && !!runEd); }, // 설계 창 옆에 대화창을 남긴다
    openPlan: (plan) => openCabPlan(plan),
    // 커서가 장을 하나씩 놓는 자리: 벽 가운데(눈높이)·장 가운데. 벽은 한 번 돌려 보고, 장은 카메라를 그대로 둔다
    wallScreen: async (wid) => { const w = room?.walls.find((q) => q.wall_id === wid); if (!w) return null; const xz = [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2]; await lookSettled(xz); return viewer.toScreen(xz, 1.2, true); },
    screenAt: (spot) => screenOf(spot.xz, spot.y), // 화면 밖이면 그 자리로 돌려 본다 (커서가 보이는 곳에서 놓게)
    stepPlan: (plan) => runEd?.applyPlan?.(plan, { step: true }),
    verdictBox: async () => { // 판정 줄('들어가요?')을 설계 창에서 보이게 올린 뒤 가리킨다
      const el = shown(document.querySelector("#runEd .re-results section:nth-of-type(2)")) || shown(document.querySelector("#runEd .re-results"));
      if (!el) return null;
      el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      await new Promise((ok) => setTimeout(ok, 400));
      return el;
    },
    planReady: () => runEd?.ready?.(),
    planBlock: () => runEd?.saveBlock?.() || null,
    clearObjects: async (ids) => { for (const id of ids) { remember({ kind: "objShow", id }); await put(`/api/projects/${pid}/objects/${id}/hidden`, { hidden: true }); } await refresh(true); },
    otherWall: (text) => { openBot(true); botIn.value = text ? ` ${text}` : ""; botIn.focus(); botIn.setSelectionRange(0, 0); if (aimBtn.getAttribute("aria-pressed") !== "true") aimBtn.click(); },
    editing: (wid) => runEd?.wallId?.() === wid,
    say: (text) => void ask(text),
    saveButton: () => shown(document.getElementById("reOk")),
    saveRun: async () => {
      if (!runEd?.wallId?.() || !await runEd.ready()) return { ok: false, reason: "설계 창이 닫혔어요" };
      const why = runEd.saveBlock();
      if (why) return { ok: false, reason: why };
      if (!runEd.dirty()) return { ok: true };
      return (await runEd.saveNow()) ? { ok: true } : { ok: false, reason: "저장하지 못했어요" };
    },
  });
  // ---- 하우니로 공간 꾸미기 (haunispace.js): 고른 벽 + '주방 꾸며 줘' → 스타일 → 서버가 치우고 장·마감 → 빈 가전 칸 고르기 ----
  const space = spaceFlow({
    alive: () => studio.isConnected, openBot, botOpen: () => bot.classList.contains("open"),
    scroll: () => { botLog.scrollTop = botLog.scrollHeight; },
    state: () => project.scene_state,
    design: (body) => post(`/api/projects/${pid}/space-design`, body),
    hold: (on) => { spaceHold = on; },
    frame: async (wid, pts, dir) => { // 치울 것과 놓을 장이 다 보이게, 장 앞쪽에서 한 번만 옮긴다 (단계마다 돌리면 어지럽다)
      const w = room?.walls.find((q) => q.wall_id === wid);
      if (pts?.length && viewer.lookAtAll) { viewer.lookAtAll(pts, dir); await settle(); } else if (w) await lookSettled([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2]);
    },
    screenOf: (xz, y) => screenOf(xz, y, false), // 단계마다 시점을 돌리지 않는다 (벽을 한 번 보여 준 그대로)
    show: (ss) => { selPl = null; selObj = null; multi = new Set(); project.scene_state = ss; draw(); },
    remember: () => remember({ kind: "asmUndo" }),
    refresh: () => refresh(true),
    setBay: async (id, sku) => {
      const r = await put(`/api/projects/${pid}/cabinets/${id}/appliance`, { sku, resize: true });
      const app = (r.scene_state?.placements || []).find((x) => x.in_cab === id);
      await refresh(true);
      return { verdict: app?.verdict || "unknown", reason: (app?.reasons || []).find((x) => x.verdict && x.verdict !== "fit")?.label || "" };
    },
    otherWall: () => { openBot(true); botIn.value = " 주방 꾸며 줘"; botIn.focus(); botIn.setSelectionRange(0, 0); if (aimBtn.getAttribute("aria-pressed") !== "true") aimBtn.click(); },
  });
  // ---- 하우니가 창 고치기 (hauniwin.js): 고른 벽 + '창문 지우고 통창으로' → 서버가 계산한 대로 커서가 창을 지우고 통창을 끌어 넣는다 ----
  // 일은 창·문 모드와 같은 API로 (지우기 = 3D '제거하기', 넣기 = 창·문 넣기), 되돌리기 한 번에 원래대로
  const winFlow = windowFlow({
    alive: () => studio.isConnected, openBot, botOpen: () => bot.classList.contains("open"),
    scroll: () => { botLog.scrollTop = botLog.scrollHeight; },
    frame: async (wid, pts) => {
      const w = room?.walls.find((q) => q.wall_id === wid);
      if (pts?.length && viewer.lookAtAll) { viewer.lookAtAll(pts); await settle(); } else if (w) await lookSettled([(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2]);
    },
    screenOf: (xz, y) => screenOf(xz, y, false),
    hide: async (id) => { await put(`/api/projects/${pid}/openings/${id}/hidden`, { hidden: true }); remember({ kind: "winShow", id }); await refresh(true); },
    add: async (wid, body) => { await wallOp(`${wid}/openings`, body); await refresh(true); },
    batch: undoBatch,
    refresh: () => refresh(true),
    undo: () => undoBtn.click(),
  });
  // 하우니와 설계하기 중에는 대화창 X·Esc도 모드 전체를 닫는다 (대화창만 닫으면 오른쪽 칸이 빈 채로 남는다)
  const closeBot = () => {
    if (runEd?.cabinetPhotoState?.()) {
      if (runEd.writing()) return;
      runEd.cancelCabinetPhoto();
    } else if (studio.classList.contains('hd-on') && runEd?.requestClose) {
      runEd.requestClose();
      return;
    }
    openBot(false); botBtn.focus();
  };
  document.getElementById("botClose").onclick = closeBot;
  bot.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); closeBot(); } });
  document.querySelector('#botEx [data-act="design"]').onclick = () => void openHauniDesign();
  document.querySelectorAll("[data-say]").forEach((b) => (b.onclick = () => { botIn.value = b.dataset.say; botForm.requestSubmit(); }));
  const DOTS = `<span class="dots" aria-label="생각하는 중"><i></i><i></i><i></i></span>`;
  // 추천 배치 미리보기: 조합을 놓았을 때의 모습을 3D에서 한 장 찍는다 (화면은 그대로)
  const shootCombo = (cb) => viewer.previewShot(
    [...project.scene_state.placements.filter((x) => !x.combo), ...cb.items.map((it, i) => ({ ...it, placement_id: `pv-${cb.combo_id}-${i}`, verdict: "fit" }))],
    cb.items.map((it) => it.center_xz), { wall: cb.finishes?.wall?.tone, floor: cb.finishes?.floor?.tone });
  let lastCombos = null; // 방금 보여 준 조합 카드 묶음 ("2번"이라고 말로 골라도 되게)
  const showCombos = (box, d) => {
    box.innerHTML = `<p>${esc(d.message)}</p>${comboCardsHtml(d)}`;
    bindComboCards(box, pid, () => refresh(true), { combos: d.combos, shoot: shootCombo });
    if (d.combos?.length) lastCombos = box;
  };
  const hint = document.getElementById("botHint");
  let pendingMeasure = null;
  // ---- 실측 대상 알림 (installflow.js): 놓은 가전이 장 안·빌트인·벽 사이·바짝 붙은 자리면 하우니가 한 번 알리고, 누르면 그 가전과 잴 곳으로 ----
  const tellMeasure = (x) => {
    const m = x.measure, text = hauniMeasureText(CATEGORY[prodOf(x.sku)?.category] || "이 가전", m);
    const box = say("hb", `<p>${esc(text)} 3D에 표시한 폭·높이·깊이를 줄자로 재서 넣어 주시면 잰 치수로 최종 판정해 드려요.</p><button class="chip" data-measure-go="${esc(x.placement_id)}">잴 곳 보기</button>`);
    box.querySelector("[data-measure-go]").onclick = () => { if (studio.classList.contains("app")) openBot(false); focusMeasure(x.placement_id); };
    return text;
  };
  // ---- 설비 경고 (installflow.js): 놓거나 옮긴 것 근처에 표시한 콘센트·급수·배수가 없으면 한 번 알린다 ----
  const checkUtility = () => {
    const told = new Set(uiState(pid).utilityTold || []);
    const fresh = newUtilityWarns(project.scene_state.placements, project.scene_state.object_warn, told);
    if (!fresh.length) return;
    fresh.forEach((r) => told.add(r.key));
    saveUiState(pid, { utilityTold: [...told].slice(-80) });
    const r = fresh[fresh.length - 1], pl = project.scene_state.placements.find((x) => x.placement_id === r.id);
    const o = !pl && room?.objects.find((q) => q.object_id === r.id);
    const a = utilityWarnAct(r.line); // 알림에서 바로 찍으러 간다 (어디서 찍는지 찾지 않게)
    toast(utilityToast(lastPlaced, { ...r, line: a ? a.short : r.line }, pl ? nameOf(pl.sku) : o ? objName(o) || o.category : "놓은 것"), false, a ? { label: a.label, run: () => openPlanPanel(false, a.kind) } : null);
  };
  const checkMeasure = () => {
    const told = new Set(uiState(pid).measureTold || []);
    const fresh = newTargets(project.scene_state.placements, told);
    if (!fresh.length) return;
    fresh.forEach((x) => told.add(toldKey(x)));
    saveUiState(pid, { measureTold: [...told].slice(-50) });
    const x = fresh[fresh.length - 1], text = tellMeasure(x);
    if (bot.classList.contains("open")) return;
    pendingMeasure = x.placement_id;
    hint.hidden = !!catalogDraft?.state();
    hint.querySelector('span').textContent = `${text} 잴 곳을 알려 드릴게요.`;
  };
  const dismissMeasureHint = () => { pendingMeasure = null; hint.hidden = true; };
  hint.querySelector("[data-open]").onclick = () => {
    const target = pendingMeasure;
    dismissMeasureHint();
    if (target) focusMeasure(target);
  };
  hint.querySelector("[data-pass]").onclick = dismissMeasureHint;
  // 사진 한 장으로 꾸미기: 긴 변 1024px JPEG로 줄여서 보낸다 (서버는 AI에 한 번 보내고 버린다)
  const PHOTO_MAX = 1024, PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
  const photoPrev = document.getElementById("botPhotoPrev"), photoIn = document.getElementById("botPhoto");
  const setPhoto = (url, original = null) => {
    photoLoad++;
    botPhoto = url;
    botPhotoOriginal = original;
    waitingPhoto = null;
    photoEpoch++;
    delete botForm.dataset.hdPhoto;
    photoPrev.hidden = !url;
    photoPrev.innerHTML = url ? `<img src="${url}" alt="붙인 사진"><span data-photo-target>이 사진 느낌으로 꾸며 볼게요</span><button type="button" class="bot-x" id="botPhotoX" aria-label="사진 빼기">×</button>` : "";
    if (url) {
      document.getElementById("botPhotoX").onclick = () => { setPhoto(null); botIn.focus(); };
    }
    botIn.placeholder = url ? "더 하고 싶은 말 (없어도 돼요)" : "예) 거실 의자를 오른쪽으로 30cm 옮겨 줘";
    syncHauniPrompt();
  };
  const shrinkPhoto = async (file) => {
    if (!PHOTO_TYPES.includes(file.type)) throw new Error("jpg, png, webp 사진만 붙일 수 있어요");
    if (file.size > 20 * 1024 * 1024) throw new Error("사진이 너무 커요 (20MB 안)");
    const bmp = await createImageBitmap(file);
    const k = Math.min(1, PHOTO_MAX / Math.max(bmp.width, bmp.height));
    const cv = document.createElement("canvas");
    cv.width = Math.round(bmp.width * k); cv.height = Math.round(bmp.height * k);
    cv.getContext("2d").drawImage(bmp, 0, 0, cv.width, cv.height);
    bmp.close?.();
    return cv.toDataURL("image/jpeg", 0.85);
  };
  const takePhoto = async (file) => {
    if (!file) return;
    const editor = runEd;
    const loading = ++photoLoad;
    photoEpoch++;
    try {
      const url = await shrinkPhoto(file);
      if (loading !== photoLoad || runEd !== editor) return;
      setPhoto(url, file);
      botIn.focus();
    } catch (err) {
      if (loading === photoLoad) toast(err.message || "사진을 못 읽었어요", true);
    }
  };
  photoIn.onchange = () => { takePhoto(photoIn.files[0]); photoIn.value = ""; };
  botIn.addEventListener("paste", (e) => { const f = [...(e.clipboardData?.files || [])].find((x) => x.type.startsWith("image/")); if (f) { e.preventDefault(); takePhoto(f); } });
  document.getElementById("botPanel").addEventListener("dragover", (e) => e.preventDefault());
  document.getElementById("botPanel").addEventListener("drop", (e) => { const f = e.dataTransfer?.files?.[0]; if (f) { e.preventDefault(); takePhoto(f); } });
  // 메인 하우니의 포인터는 한 대상을 다음 대화에 넘긴다. 기존 사진·설계 포인터는 입력란에 번호를 넣는다.
  const aimBtn = document.getElementById("botAim");
  const aimSelection = document.getElementById('botAimSelection');
  const setMainFocus = focus => {
    if (!focus && mainFocus) {
      const mark = new RegExp(`#${mainFocus.hash}(?![0-9a-z])`, 'i').exec(botIn.value);
      if (mark) botIn.setRangeText('', mark.index, mark.index + mark[0].length, 'preserve');
    }
    mainFocus = focus;
    aimSelection.hidden = !focus;
    aimSelection.querySelector('span').textContent = focus ? `선택한 대상 · ${focus.label}` : '';
  };
  aimSelection.querySelector('button').onclick = () => { setMainFocus(null); botIn.focus(); };
  botIn.addEventListener('input', () => {
    if (mainFocus && !new RegExp(`#${mainFocus.hash}(?![0-9a-z])`, 'i').test(botIn.value)) setMainFocus(null);
  });
  const hashOf = (kind, id) => houseHashes([
    ...project.scene_state.placements.map((x) => ["placement", x.placement_id]), ...room.objects.map((o) => ["object", o.object_id]),
    ...room.openings.map((o) => ["opening", o.opening_id]), ...room.walls.map((w) => ["wall", w.wall_id]),
    ...(zones || []).map((z) => ["zone", z.zone_id]), ...(project.scene_state.ceiling_lights || []).map((x) => ["light", x.light_id]),
    ...(project.scene_state.curtains || []).map((x) => ["curtain", x.curtain_id]), ...(project.scene_state.groups || []).map((g) => ["group", g.group_id]),
    ...(homeInfo?.owned || []).map((o) => ["owned", o.id]),
  ]).get(`${kind}:${id}`);
  const aimTarget = (hit, point) => {
    if (hit?.type === "placement" || hit?.type === "object" || hit?.type === "light" || hit?.type === "curtain" || hit?.type === "opening") return [hit.type, hit.id];
    if (hit?.type === "wall") return hit.opening ? ["opening", hit.opening] : ["wall", hit.id];
    const z = point && (zones || []).filter((q) => inPoly(point, q.polygon_m)).sort((a, b) => Math.abs(polyArea(a.polygon_m)) - Math.abs(polyArea(b.polygon_m)))[0];
    return z ? ["zone", z.zone_id] : null;
  };
  const aimLabel = (kind, id) => kind === "zone" ? zoneName((zones || []).find((z) => z.zone_id === id) || {}) || "영역"
    : kind === "placement" ? nameOf(plOf(id)?.sku) || "놓은 것" : ({ wall: "벽", opening: "문·창", object: "가구", group: "세트", light: "조명", curtain: "커튼", owned: "가진 가전" })[kind] || "";
  const polyArea = (poly) => poly.reduce((a, [x, y], i) => { const [u, v] = poly[(i + 1) % poly.length]; return a + x * v - u * y; }, 0) / 2;
  const aimEsc = (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); stopAim(); } };
  const stopAim = () => {
    aimPick = null; aimBtn.setAttribute("aria-pressed", "false"); studio.classList.remove("aiming"); viewer.setAimWalls(false);
    document.removeEventListener("keydown", aimEsc, true); setHint(); syncZones(); botIn.focus();
  };
  aimBtn.onclick = () => {
    if (aimPick) { stopAim(); return; }
    if (mainApplying) { toast('변경이 끝난 뒤 대상을 골라 주세요'); return; }
    const single = !runEd?.hauni?.();
    aimBtn.setAttribute("aria-pressed", "true"); studio.classList.add("aiming"); viewer.setAimWalls(true);
    document.addEventListener("keydown", aimEsc, true);
    setHint(single ? '하우니에게 알려 줄 대상을 누르세요 · 벽·창문·바닥(영역)도 골라져요 · Esc 취소'
      : '하우니에게 알려 줄 대상을 누르세요 · 벽도 골라져요 · 붙인 장은 세트로, Ctrl+클릭은 하나만 · Esc 취소');
    aimPick = (hit, point, e) => {
      // 메인 화면에서 놓은 제품은 메인 하우니가 고칠 대상(포커스) 하나. 벽·창문·영역·스캔 가구는 아래처럼 번호만 넣는다
      // (놓은 게 없는 집은 이것들이 전부라, 막으면 포인터로 아무것도 안 골라졌다)
      if (single && hit?.type === 'placement') {
        const item = hit?.type === 'placement' ? plOf(hit.id) : null;
        if (!item || (homeInfo?.owned || []).some(o => o.placement_id === item.placement_id)
          || !(item.cab || prodOf(item.sku) || ['furniture', 'storage'].includes(decorOf(item.sku)?.group))) {
          setHint('직접 놓은 제품·장·가구만 번호로 고를 수 있어요 · Esc 취소');
          return;
        }
        const hash = hashOf('placement', hit.id);
        if (!hash) return;
        const prior = mainFocus && new RegExp(`#${mainFocus.hash}(?![0-9a-z])`, 'i').exec(botIn.value);
        const start = prior?.index ?? botIn.selectionStart ?? botIn.value.length;
        const end = prior ? start + prior[0].length : botIn.selectionEnd ?? start;
        const prefix = !prior && start && !/\s$/.test(botIn.value.slice(0, start)) ? ' ' : '';
        botIn.setRangeText(`${prefix}#${hash}${prior ? '' : ' '}`, start, end, 'end');
        setMainFocus({ hash, label: aimLabel('placement', hit.id) });
        stopAim();
        return;
      }
      // 붙이기로 묶인 장은 세트 전체. 그냥 누르기와 같이 Ctrl(⌘)을 누르면 그 장 하나만
      const set = hit?.type === "placement" && !(e?.ctrlKey || e?.metaKey) ? aimSet(hit.id, project.scene_state) : null;
      const t = set ? ["group", set.group_id] : aimTarget(hit, point), h = t && hashOf(...t);
      if (!h) { setHint('선택할 대상이 없는 곳이에요. 가구·가전·벽·문을 누르세요 · Esc 취소'); return; }
      const xz = t[0] === "wall" || t[0] === "opening" ? hit?.xz || point || null : null; // 벽을 누른 쪽 (3D는 벽 면 앞, 평면도는 누른 점)
      if (xz) aimAt[h] = xz; else delete aimAt[h];
      aimKind[h] = t[0];
      const sideZone = xz && aimTarget(null, xz);
      const at = botIn.selectionStart ?? botIn.value.length, end = botIn.selectionEnd ?? at;
      const pre = botIn.value.slice(0, at), tag = `${pre && !/\s$/.test(pre) ? " " : ""}#${h} `;
      botIn.setRangeText(tag, at, end, "end");
      stopAim();
      toast(`#${h} ${aimLabel(...t)}${sideZone ? ` (${aimLabel(...sideZone)} 쪽)` : ""} 골랐어요`); // 보내기 전에 무엇이 골라졌는지 (벽을 눌렀는데 옆 영역이 잡히면 바로 보이게)
      if (set && !runEd && !kitReal) { multi = new Set(set.ids); selPl = hit.id; selObj = null; draw(); renderInspector(); renderPlacements(); } // 3D에서도 세트가 골라진 게 보이게
    };
    syncZones(); // 빈 바닥을 누르면 그 영역이 대상이라 영역을 보여 준다
  };
  // 하우니가 짠 맞춤장을 설계 창에 띄운다. 같은 벽을 여는 중이면 그 창에 바로, 아니면 그 벽으로 연다
  // (대화창은 커서가 끝난 뒤 hauniact가 열려 있던 대로 되돌린다. 계산 중에 닫았으면 닫힌 채로)
  // 열린 설계 창에 저장 안 한 다른 변경이 있으면 버리지 않고 그 창의 '저장하지 않은 변경' 물음을 띄운다
  const openCabPlan = async (plan) => {
    if (runEd?.wallId?.() === plan.wall_id && runEd.applyPlan(plan)) return true;
    if (runEd?.dirty?.()) { runEd.requestClose(); return false; }
    if (studio.dataset.view !== "3d") setView("3d");
    const ok = await openRun({ wall_id: plan.wall_id, toward_xz: plan.inward_xz, room: plan.room, plan });
    return !!ok && runEd?.wallId?.() === plan.wall_id;
  };
  botForm.onsubmit = (e) => {
    e.preventDefault();
    const prompt = botIn.value.trim(), image = botPhoto;
    if ((!prompt && !image) || botForm.dataset.busy) return;
    if (mainApplying) { toast('하우니가 변경을 적용하고 있어요. 잠시 뒤 다시 보내 주세요'); return; }
    if (designTextTurn?.flow?.busy) { toast('미리보기 또는 적용을 마친 뒤 다시 보내 주세요'); return; }
    const textEditor = !image && runEd?.hauni?.() ? runEd : null;
    const mainInput = !runEd?.hauni?.();
    botIn.value = "";
    if (!image || !runEd?.designSummary?.()?.area_first) setPhoto(null);
    if (!image && /^(?:다\s*(?:했어요|골랐어요)|치울\s*가구\s*없어요)[.!]?$/.test(prompt)
        && runEd?.finishFurnitureReview?.()) {
      say("me", esc(prompt));
      return;
    }
    // "2번", "2번으로 해 줘": 방금 보여 준 조합 가운데 그 번호를 바로 놓는다
    const no = !mainInput && !image && prompt.match(/^([1-3])\s*번?(\s*(으로|로))?(\s*(해|꾸며|놓아|배치)\S*(\s*(줘|주세요))?)?$/);
    const pickBtn = no && lastCombos?.querySelector(`[data-no="${no[1]}"]`);
    if (pickBtn) { say("me", esc(prompt)); pickBtn.click(); say("hb", `<p>${no[1]}번 배치로 놓을게요.</p>`); return; }
    // 모델 고르기·꾸미기·지금 것 고치기는 서버가 의도로 나눈다 (core/hauni_intent.py). 스타일·예산 말이 '모델 고르기'로 새지 않게
    ask(prompt, image, {}, null, textEditor, mainInput);
  };
  function restoreDesignTextScene(turn) {
    if (turn.scene && runEd === turn.editor && realState && project.scene_state === turn.scene) {
      const sameDraft = turn.current();
      setRunScene(sameDraft ? turn.beforeScene : realState);
      if (sameDraft && turn.beforeReviewIds?.length) markReviewFurniture(turn.beforeReviewIds, turn.beforeReviewPicking);
      draw();
    }
    turn.scene = null;
  }
  function clearDesignTextTurn() {
    const previous = designTextTurn;
    if (!previous) return;
    designTextTurn = null;
    restoreDesignTextScene(previous);
    previous.box.querySelectorAll('[data-fs-preview],[data-fs-apply],[data-fs-cancel]').forEach(button => { button.disabled = true; });
    const actions = previous.box.querySelector('[data-fs-actions]');
    if (actions) actions.hidden = true;
  }
  function syncHauniPrompt(){
    const summary=runEd?.designSummary?.(),root=document.getElementById('botLog');if(!root)return;
    if (summary?.area_first) {
      const label = document.querySelector('[data-photo-target]');
      if (label) label.textContent = summary.zone_id ? `적용할 공간 · ${zoneName({name:summary.zone_name,purpose:summary.zone_purpose})}` : '적용할 영역을 골라 주세요';
      if (summary.zone_id && summary.zone_id !== waitingPhoto?.notZone && waitingPhoto?.editor === runEd && !botForm.dataset.busy) {
        const pending = waitingPhoto;
        waitingPhoto = null;
        queueMicrotask(() => {
          const zid = runEd?.designSummary()?.zone_id;
          if (pending.editor === runEd && pending.epoch === photoEpoch && zid && zid !== pending.notZone)
            void ask(pending.prompt, pending.image, pending.extra, pending.reply);
        });
      }
    }
    const welcome=document.getElementById('botWelcome');if(welcome)welcome.hidden=!!summary;
    const continued=!!(summary?.needs||summary?.skus?.length||summary?.existing||summary?.scope==='wall');
    const designWelcome=document.getElementById('botDesignWelcome');if(designWelcome)designWelcome.hidden=!summary||continued;
    const quick=document.getElementById('botEx');if(quick)quick.hidden=!!summary?.area_first;
    const panel = document.getElementById('hdRegionPrompt');
    const cabinetPhoto = runEd?.cabinetPhotoState?.();
    if (cabinetPhoto) {
      const editor = runEd;
      studio.classList.add('hd-photo-only');
      panel.classList.add('hd-photo-actions');
      panel.hidden = false;
      panel.innerHTML = cabinetPhotoControlsHtml(cabinetPhoto);
      const apply = panel.querySelector('[data-photo-finish-apply]');
      if (apply) apply.onclick = () => editor.applyCabinetPhoto();
      panel.querySelector('[data-photo-finish-cancel]').onclick = () => editor.cancelCabinetPhoto();
      botIn.placeholder = '원하는 마감을 말해 주세요';
      return;
    }
    if (panel.classList?.contains('hd-photo-actions')) {
      studio.classList.remove('hd-photo-only');
      panel.classList.remove('hd-photo-actions');
    }
    // 영역을 고르기 전에는 설계 패널에서 먼저 공간을 고른다.
    const photoContext = document.getElementById('botForm')?.dataset?.hdPhoto;
    const photoActive = summary?.area_first && !!summary.zone_id && (
      (photoContext && photoContext === runEd.photoContext?.()) || runEd.photoPreviewActive?.()
    );
    const appliancePrep = document.querySelector('#runEd [data-hd-appliance-prep]');
    if (appliancePrep) appliancePrep.hidden = !!photoActive;
    panel.hidden = !summary || !!photoActive || !!(summary.area_first && (!summary.zone_id || runEd?.pickingDesignZone?.()));
    if (panel.hidden) {
      panel.replaceChildren();
      if (summary?.area_first && !photoActive) botIn.placeholder = '3D 화면에서 꾸밀 영역을 골라 주세요';
      return;
    }
    const followLatest = root.scrollHeight - root.clientHeight - root.scrollTop <= 12;
    const questions = runEd?.kitchenQuestions?.() || [];
    if (questions.length) {
      const firstCheck = !panel.querySelector('.hd-kitchen-check');
      panel.innerHTML = kitchenCheckHtml(questions);
      wireKitchenCheck(panel, (key, action) => runEd?.answerKitchenCheck?.(key, action));
      if (followLatest || firstCheck) root.scrollTop = root.scrollHeight;
      return;
    }
    const result=summary.guided_kitchen&&runEd?.designPlanState?.();
    const failedPlan=summary.guided_kitchen&&runEd?.designPlanFailure?.();
    if (failedPlan) {
      panel.innerHTML=`<b>${esc(failedPlan.message)}</b>${failedPlan.reasons?.length?`<ul>${failedPlan.reasons.slice(0,3).map(reason=>`<li>${esc(reason)}</li>`).join('')}</ul>`:''}<p>설치 조건을 통과한 배치안이 없어 3D에는 놓지 않았어요. 조건을 확인하거나 다시 시도해 주세요.</p><div class="chips"><button type="button" class="chip" data-chat-plan-details>조건·실패 이유 보기</button><button type="button" class="chip" data-chat-plan-retry>다시 배치안 만들기</button></div>`;
      const owner=runEd,zone=summary.zone_id;
      const current=()=>runEd===owner&&owner.designSummary?.()?.zone_id===zone;
      panel.querySelector('[data-chat-plan-details]').onclick=()=>{if(current())owner.showDesignPlan?.();};
      panel.querySelector('[data-chat-plan-retry]').onclick=()=>{if(current())owner.retryDesignPlan?.();};
      botIn.placeholder='예) 냉장고 문 앞 동선을 넓혀서 다시 배치해 줘';
      if (followLatest) root.scrollTop=root.scrollHeight;
      return;
    }
    const reviewStep = runEd?.reviewConditionStep?.();
    if (reviewStep === 'construction' || reviewStep === 'finish') {
      if (reviewStep === 'construction') {
        panel.innerHTML = `<b>공사 범위를 골라 주세요.</b><div class="chips">${CONSTRUCTION.map(([key, label]) =>
          `<button type="button" class="chip" data-chat-construction="${key}">${label}</button>`).join('')}</div>`;
        panel.querySelectorAll('[data-chat-construction]').forEach(button => {
          button.onclick = () => {
            if (runEd?.chooseReviewConstruction?.(button.dataset.chatConstruction, false)) say('me', button.textContent);
          };
        });
        botIn.placeholder = '예) 가구만 바꿔 줘';
      } else {
        panel.innerHTML = '<b>스타일·마감을 골라 주세요.</b><p>왼쪽에서 고르거나 채팅으로 원하는 스타일·마감을 적어 주세요.</p><div class="chips"><button type="button" class="chip" data-chat-review-finishes>왼쪽에서 마감 고르기</button></div>';
        panel.querySelector('[data-chat-review-finishes]').onclick = showHauniDesignFinishes;
        botIn.placeholder = '예) 모던한 화이트에 우드';
      }
      if (followLatest) root.scrollTop = root.scrollHeight;
      return;
    }
    const confirmFurniture = runEd?.canFinishFurnitureReview?.();
    if (confirmFurniture || (runEd?.furnitureReviewStage?.() && !summary.needs_wall && summary.asked !== 'finish_profiles' && !result)) {
      const hasButton = !!panel.querySelector('[data-chat-furniture-done]');
      if (!panel.querySelector('[data-chat-furniture-guide]') || hasButton !== !!confirmFurniture) {
        panel.innerHTML = '<p data-chat-furniture-guide>3D 화면에서 치울 가구를 선택해 주세요. 빌트인 가구도 고를 수 있어요.</p>' +
          (confirmFurniture ? '<div class="chips"><button type="button" class="chip" data-chat-furniture-done>다 했어요.</button></div>' : '');
        const button = panel.querySelector('[data-chat-furniture-done]');
        if (button) button.onclick = () => {
          if (runEd?.finishFurnitureReview?.()) say('me', '다 했어요.');
        };
        if (followLatest) root.scrollTop = root.scrollHeight;
      }
      botIn.placeholder = '예) 동선을 넓게 해 줘';
      return;
    }
    const selected=!!summary.zone_id||summary.scope==='wall',question=summary.scope==='wall'?'벽 한 면 설계를 이어서 볼까요?':summary.asked==='finish_profiles'?areaChatQuestion(summary):result==='ready'?'첫 배치안을 만들었어요. 미리보기에서 확인해 보세요.':result==='review'?'배치 조건을 확인해 주세요.':areaChatQuestion(summary),selection=!summary.no_appliances&&['recommend','manual'].includes(summary.appliance_mode);
    const options=result&&summary.asked!=='finish_profiles'?[{label:'미리보기 보기',action:'show-plan'}]:areaChatChoices(summary);
    const survey = summary.guided_kitchen && summary.appliance_mode && !summary.needs_wall && !result && summary.asked !== 'finish_profiles' ? surveyStep(summary) : null;
    if (survey === 'budget' && panel.previousElementSibling?.dataset?.photoDesignResult) {
      panel.hidden = true;
      panel.replaceChildren();
      return;
    }
    // 추천으로 넘어가는 버튼은 답변 말풍선에 있다. 답을 마친 설문 박스는 닫는다.
    if (summary.guided_kitchen && summary.guide_survey && !summary.needs_wall && (!survey || survey === 'budget') && !result && summary.asked === 'appliance_selection') {
      panel.hidden = true;
      panel.replaceChildren();
      botIn.placeholder = '예) 더 저렴한 모델도 보여줘';
      return;
    }
    const showPeopleInput = survey === 'people';
    const previousPeople = showPeopleInput && panel.querySelector('[data-chat-people]');
    const previousCount = previousPeople?.dataset?.zone === summary.zone_id ? previousPeople.querySelector('input') : null;
    const restoreCountFocus = previousCount && document.activeElement === previousCount;
    const choices = options.length ? `<div class="chips">${options.map((o,i)=>`<button type="button" class="chip" data-chat-intent="${i}">${esc(o.label)}</button>`).join('')}</div>` : '';
    const peopleControl = showPeopleInput
      ? `<form class="hd-people-form" data-chat-people data-zone="${esc(summary.zone_id)}">
           <input type="number" min="1" max="12" step="1" inputmode="numeric" aria-label="가구원 수" placeholder="예: 5" required>
           <span aria-hidden="true">명</span><button type="submit" class="chip">확인</button>
         </form>`
      : '';
    const answer = choices + peopleControl;
    panel.innerHTML=`${continued?`<p class="hint-sm" data-hd-resume-summary>${esc(needsSummary(summary.needs))}${summary.skus?.length?` · 담은 가전 ${summary.skus.length}대 (${esc([...new Set(summary.skus)].join(' · '))})`:''}</p>`:''}<b>${selected&&!selection?`${esc(zoneName({name:summary.zone_name,purpose:summary.zone_purpose}))} · `:''}${esc(question)}</b>${selected?`${summary.zone_purpose==='kitchen'&&summary.skus?.length?`<p class="hint-sm" data-hd-chat-picked>${[...new Set(summary.skus)].map(s=>`${esc(nameOf(s))} ${summary.skus.filter(x=>x===s).length}대`).join(' · ')}</p>`:'<p class="hint-sm">왼쪽 내 설계와 같은 영역을 편집해요.</p>'}${answer}`:''}`;
    if (showPeopleInput) {
      const form = panel.querySelector('[data-chat-people]');
      const count = form.querySelector('input');
      count.value = previousCount?.value ?? '';
      if (restoreCountFocus) count.focus({preventScroll:true});
      form.onsubmit = e => {
        e.preventDefault();
        const people = count.valueAsNumber;
        if (!form.reportValidity() || !Number.isInteger(people) || people < 1 || people > 12) return;
        void ask(`${people}명이 같이 살아요`);
      };
    }
    if (followLatest) root.scrollTop = root.scrollHeight;
    panel.querySelectorAll('[data-chat-intent]').forEach(b=>b.onclick=()=>{const option=options[+b.dataset.chatIntent],mode=applianceChoiceMode(option);if(mode)showHauniAppliances(mode);else if(option.action==='prepare')runEd?.prepareAppliances(option.mode);else if(option.action==='complete-appliances')runEd?.completeAppliances();else if(option.action==='base-wall')runEd?.startBaseWallPick();else if(option.action==='show-plan')runEd?.showDesignPlan();else if(option.action==='finish-profiles')showHauniDesignFinishes();else if(option.action==='finishes'){showHauniDesignFinishes();const detail=document.querySelector('[data-panel-section="area-finishes"]');if(detail&&!detail.closest('[data-panel-section="design-style"]')){revealPane(detail);detail.open=true;detail.scrollIntoView({block:'nearest'});}}else if(option.action==='browse')runEd?.browseCatalog?.(option.tab);else if(option.say)ask(option.say);});
    botIn.placeholder=!selected?'예) 주방을 꾸며 줘':survey==='products'?'예) 냉장고 1대와 인덕션을 새로 살래요':summary.zone_purpose==='kitchen'?'예) 기존 가전 유지하고 가구와 마감만 바꿔 줘':summary.zone_purpose==='living'?'예) 소파는 유지하고 TV장을 추가하고 싶어':'예) 침대는 유지하고 책상을 고르고 싶어';
  }
  const readMainContext = () => {
    const saved = hauniDraft.load(), selection = currentAppliances();
    const available = zones || [];
    const zone = comparisonZone(homeInfo?.profile || {}, available) || available.find(z => z.zone_id === saved?.zone_id);
    const shared = zone?.purpose === 'kitchen' && hasConfirmedAppliances(selection)
      ? { zone_id: zone.zone_id, skus: [...selection.skus] } : null;
    const scene = realState || project.scene_state;
    const inventory = ({ zone_id, polygon_m }) => ({
      placed: existingAppliances(scene.placements, [], {
        category: sku => prodOf(sku)?.category, polygon: polygon_m, scene, zoneId: zone_id,
      }).target.map(item => item.id),
      owned: (homeInfo?.owned || []).filter(item => item.keep !== false
        && (item.place?.zone_id || item.confirmed_zone_id) === zone_id).map(item => item.id),
    });
    return { shared, drafts: mainChatDrafts(saved, available, shared, inventory) };
  };
  const changeMainPreview = next => {
    const before = mainPreview?.scene || project.scene_state;
    mainPreview = next;
    studio.classList.toggle('main-preview-on', !!next);
    const scene = next?.scene || project.scene_state;
    const surfaces = ss => JSON.stringify([ss.finish_ids, ss.materials, ss.room_finishes, ss.room_floors, ss.wall_colors,
      ss.object_colors, ss.object_part_colors]);
    if (surfaces(before) !== surfaces(scene)) {
      viewer.setObjects(room.objects, scene.object_colors, scene.object_part_colors, objectLooks(room.objects, ROOMS.bath_sinks));
      viewer.setFinishes(finishSet(scene));
      viewer.load(apiUrl(`/api/projects/${pid}/files/scene.glb`));
    }
    draw();
  };
  const clearMainPreview = owner => {
    if (!mainPreview || (owner && owner !== mainPreview.owner)) return;
    const { owner: box } = mainPreview;
    changeMainPreview(null);
    box.querySelector('[data-main-preview-actions]')?.remove();
    box.querySelector('[data-main-preview-note]')?.remove();
  };
  const showMainPreview = (owner, scene) => {
    if (!room || !Array.isArray(scene?.placements) || runEd || drag || drag3d || catalogDraft?.state()
        || kitReal || lightRealState || laundryRealState || curtains?.busy()) return false;
    if (walking) setWalking(false);
    mainPreview?.owner.querySelector('[data-main-preview-actions]')?.remove();
    changeMainPreview({ owner, scene });
    if (studio.dataset.view !== '3d') setView('3d');
    return true;
  };
  const showMainReply = async (wait, d, { current, retry, clearFocus, guidedEditor = null }) => {
    wait.dataset.mainHauni = d.status;
    const head = `<p>${esc(d.message).replace(/\n/g, '<br>')}</p>`;
    const warnings = (d.warnings || []).map(w => typeof w === 'string' ? w : [w.label, w.reason || w.message].filter(Boolean).join(' · '));
    wait.innerHTML = head;
    if (d.status === 'retry') {
      wait.insertAdjacentHTML('beforeend', '<button type="button" class="ghost small" data-main-retry>다시 시도</button>');
      wait.querySelector('[data-main-retry]').onclick = retry;
      return;
    }
    if (d.status === 'design_handoff') {
      if (runEd?.dirty?.()) {
        wait.innerHTML += '<p>열린 편집기의 변경을 저장하거나 닫은 뒤 설계를 이어가 주세요.</p>';
        return;
      }
      const stage = await openHauniDesign() && runEd?.resumeDesignHandoff(d, readMainContext().shared);
      if (!stage) {
        wait.innerHTML += '<p>지금 설계를 열지 못했어요. 영역을 확인해 주세요.</p>';
      } else {
        clearFocus?.();
        wait.dataset.mainStage = stage;
        if (stage !== d.stage) {
          const note = {
            area: '설계할 영역을 골라 주세요.', wall: '선택한 영역에서 먼저 기준 벽을 골라 주세요.',
            appliances: '이 영역에 쓸 가전 선택을 이어갈게요.', furniture: '기존 가구를 검토하는 단계에서 이어갈게요.',
            construction: '가전 선택을 이어받았어요. 공사 범위를 확인해 주세요.', finish: '이어서 스타일과 마감을 고를게요.',
          }[stage];
          if (note) wait.innerHTML = `<p>${note}</p>`;
        }
      }
      return;
    }
    if (d.status === 'clarify' && d.choices?.length) {
      wait.innerHTML += `<ul class="fs-kept">${d.choices.map(choice => `<li>${esc(choice.label)}</li>`).join('')}</ul>`;
      return;
    }
    if (d.status === 'blocked' && warnings.length) {
      wait.innerHTML += `<ul class="fs-kept">${warnings.map(line => `<li>${esc(line)}</li>`).join('')}</ul>`;
      return;
    }
    const preview = d.status === 'preview';
    if ((!preview && d.status !== 'edit_confirmation') || !d.turn_token) return;
    if (preview && !showMainPreview(wait, d.scene_state)) {
      wait.innerHTML += '<p>현재 창에서 미리보기를 열지 못했어요. 다른 편집을 마친 뒤 다시 요청해 주세요.</p>';
      return;
    }
    const turn = mainTurnNumber, action = d.edit_action;
    const bulkLabel = d.bulk_scope === 'appliances' ? '가전 치우기' : '가구·가전 치우기';
    const label = preview ? '이대로 바꾸기' : ({ remove: '이 가구 치우기', bulk_remove: bulkLabel, undo: '이 작업 되돌리기', clear_scene: '모두 치우기' }[action] || '이 변경 적용');
    const details = [...(d.targets || []).map(target => target.label), ...(d.changes || []).map(change => change.label), ...warnings, ...(d.unknowns || [])];
    if (details.length) wait.innerHTML += `<ul class="fs-kept">${details.map(line => `<li>${esc(line)}</li>`).join('')}</ul>`;
    if (preview) wait.innerHTML += '<p class="hint-sm" data-main-preview-note>3D 미리보기 · 적용 전에는 저장하지 않아요.</p>';
    const applyButton = d.can_apply === false ? '' : `<button type="button" class="primary small" data-main-apply>${label}</button>`;
    wait.innerHTML += `<div class="chips"${preview ? ' data-main-preview-actions' : ''}>${applyButton}<button type="button" class="ghost small" data-main-cancel>${preview ? '미리보기 취소' : '취소'}</button></div>`;
    wait.querySelector('[data-main-cancel]').onclick = () => {
      if (mainApplying) return;
      if (preview) clearMainPreview(wait);
      clearFocus?.();
      wait.innerHTML = '<p>변경을 취소했어요.</p>';
    };
    const apply = wait.querySelector('[data-main-apply]');
    if (!apply) return;
    apply.onclick = async () => {
      if (botForm.dataset.busy || mainApplying) return;
      if (!current() || turn !== mainTurnNumber) {
        if (preview) clearMainPreview(wait);
        wait.innerHTML = '<p>편집 상태가 바뀌었어요. 변경할 내용을 다시 말씀해 주세요.</p>';
        return;
      }
      if (runEd && (runEd !== guidedEditor || runEd.writing?.())) {
        toast('열린 편집기의 작업을 마친 뒤 변경할 내용을 다시 말씀해 주세요');
        return;
      }
      mainApplying = true;
      apply.disabled = true;
      try {
        const result = await post(`/api/projects/${pid}/assist/main/apply`, { token: d.turn_token });
        if (preview) clearMainPreview(wait);
        clearFocus?.();
        wait.innerHTML = `<p>${esc(result.message)}</p>`;
        if (result.changed) {
          if (result.undo) remember({ kind: 'asmUndo' });
          else if (action === 'undo' && undoStack.at(-1)?.kind === 'asmUndo') {
            undoStack.pop(); redoStack.push({ kind: 'asmRedo' }); syncUndo();
          }
          if (guidedEditor && runEd === guidedEditor && result.scene_state) {
            clearDesignTextTurn();
            saveRunScene(result);
            guidedEditor.refreshPlanningContext?.();
            draw();
          } else await refresh(true);
        }
      } catch {
        if (preview) clearMainPreview(wait);
        wait.innerHTML = '<p>변경을 적용하지 못했어요. 현재 편집기에서 다시 요청해 주세요.</p>';
      } finally { mainApplying = false; }
    };
  };
  const scopeOf = (prompt) => post("/api/hauni/scope", { prompt }).catch(() => null); // 범위 밖이면 out_of_scope (규칙만, AI 안 부름)
  const showScope = (box, d) => { // 범위 밖 질문 안내 카드 (js/hauniscope.js). 칩을 누르면 그 말로 다시 묻는다
    box.innerHTML = scopeCardHtml(d);
    box.querySelectorAll("[data-scope-say]").forEach((b) => (b.onclick = () => { if (!botForm.dataset.busy) void ask(b.dataset.scopeSay, null, {}, null, null, true); }));
  };
  const ask = async (prompt, image = null, extra = {}, reply = null, textEditor = null, mainInput = false) => {
    // 포인터로 고른 벽에 '주방 꾸며 줘'는 하우니가 대화 카드로 꾸민다(haunispace.js), 맞춤장 말은 하우니가 묻고 짠다(service_cabagent).
    // 이 둘은 메인 하우니 모델이 아니라 /assist의 aim_at 길로 간다
    const marks = [...prompt.matchAll(/#([0-9a-f]{4,8})(?![0-9a-z])/gi)].map((m) => m[1].toLowerCase());
    const aimed = !image && marks.some((h) => aimAt[h]);
    // 포인터로 고른 벽·창·영역·스캔 가구는 메인 하우니가 고치는 목록(놓은 것)에 없어, 그 모델로 보내면 무슨 말이든
    // "번호로 고른 물건은 지우기, 옮기기, 돌리기…"만 돌아왔다 (지예 12-22 '가구장 넣기'·'통창'). 말이 아니라 고른 것으로 길을 고른다
    const picked = !image && marks.some((h) => aimKind[h] && aimKind[h] !== "placement");
    // 장 이름 (서버 core/ai_target.py CABINET과 같은 낱말)
    const cabWords = /(맞춤\s*(장|가구)|수납장|붙박이|빌트인|(^|\s)장|가구\s*장|(냉장고|오븐|가전|키\s*큰|팬트리|신발|스타일러|세탁기|워시타워|상부|하부|싱크|장식|TV|티비)\s*장)/i.test(prompt);
    const spaceTalk = aimed && /(주방|부엌|키친)/.test(prompt);
    const modelFirst = !!(mainInput && (prompt || image) && !runEd?.hauni?.() && !picked);
    if (botForm.dataset.busy || (textEditor && designTextTurn?.flow?.busy) || (modelFirst && mainApplying)) return;
    botForm.dataset.busy = "1"; bot.classList.add("thinking");
    if (!reply) say("me", `${image ? `<img class="msg-photo" src="${image}" alt="붙인 사진">` : ""}${prompt ? esc(prompt) : ""}`);
    const wait = reply || say("hb", DOTS);
    if (reply) wait.innerHTML = DOTS;
    // 서버·키·다른 고객 정보·집과 상관없는 말은 어느 길(설계 창·맞춤장·마감·/assist)로도 보내지 않는다 (core/hauni_scope.py)
    let scope = prompt ? scopeOf(prompt) : null;
    if (scope?.then) scope = await scope;
    if (isOutOfScope(scope)) {
      showScope(wait, scope);
      delete botForm.dataset.busy; bot.classList.remove("thinking"); botLog.scrollTop = botLog.scrollHeight;
      return;
    }
    // 포인터로 고른 벽에 맞춤장('#벽 냉장고장 짜 줘')이나 짜던 맞춤장 고치기는 하우니가 묻고 짠다: 설계 모드를 열면 그 창이 대화창을 닫는다
    const aim = Object.fromEntries(marks.filter((h) => aimAt[h]).slice(0, 8).map((h) => [h, aimAt[h]]));
    const focus = modelFirst ? mainFocus : null;
    const cabNow = !modelFirst && !image && cabSession && (!runEd || runEd.wallId?.() === cabSession.wall_id) ? cabSession : null;
    const cabTalk = cabNow || (marks.length && cabWords);
    if(!modelFirst&&!image&&!runEd?.hauni?.()&&!cabTalk&&!spaceTalk&&/(꾸며|꾸미|설계|리모델링|냉장고장|TV장|티비장)/i.test(prompt))await openHauniDesign();
    // 하우니와 설계하기 중이면 지금 초안을 같이 보낸다. 답이 늦게 오면 그 사이 왼쪽에서 바꾼 것은 덮지 않는다 (sentRev)
    const ed = runEd?.hauni?.() ? runEd : null, sentRev = ed ? ed.draftRev() : 0,sentRegion=ed?.regionToken?.();
    const draft = ed?.designSummary?.(), areaPhoto = !!(image && draft?.area_first);
    const designText = !!(ed && ed === textEditor && prompt && !image && draft?.area_first && !draft.guided_kitchen);
    const sentVersion = designText ? project?.version : null;
    const mainEditor = modelFirst ? runEd : null, mainVersion = modelFirst ? project.version : null;
    const mainCurrent = () => studio.isConnected && runEd === mainEditor && project.version === mainVersion && mainFocus === focus
      && (!image || photoEpoch === requestPhotoEpoch);
    const clearMainFocus = () => { if (focus && mainFocus === focus) setMainFocus(null); };
    const textCurrent = () => studio.isConnected && runEd === ed && ed.regionToken() === sentRegion
      && ed.draftRev() === sentRev && project.version === sentVersion;
    const requestPhotoEpoch = photoEpoch;
    const sentPhoto = areaPhoto ? {
      epoch: photoEpoch, context: ed.photoContext(),
      original: ed.photoPreviewSource && image === botPhoto ? botPhotoOriginal : null,
    } : null;
    const photoCurrent = () => runEd === ed && sentPhoto?.epoch === photoEpoch && ed.photoContext() === sentPhoto.context;
    let awaitingPhotoChoice = false;
    if (areaPhoto && draft.zone_id) {
      botForm.dataset.hdPhoto = sentPhoto.context;
      syncHauniPrompt();
    } else if (botForm.dataset.hdPhoto) {
      delete botForm.dataset.hdPhoto;
      syncHauniPrompt();
    }
    const offerPhotoRetry = message => {
      wait.innerHTML = `<p>${esc(message)}</p><button type="button" class="ghost small" data-hd-retry>다시 시도</button>`;
      wait.querySelector('[data-hd-retry]').onclick = () => {
        if (areaPhoto ? photoCurrent() : requestPhotoEpoch === photoEpoch) void ask(prompt, image, extra, wait);
        else toast('현재 초안에서 사진 요청을 다시 보내 주세요');
      };
    };
    try {
      if(ed?.writing?.()){wait.innerHTML='<p>설계를 적용하고 있어요. 완료된 뒤 다음 요청을 말해 주세요.</p>';return;}
      const useDesignText = designText && (scope?.design_text_enabled !== false || scope?.guided_clear);
      if (ed?.kitchenStyleActive?.() && (image || prompt && !useDesignText && !cabTalk && !marks.length)) {
        const styleCurrent = image ? photoCurrent
          : () => runEd === ed && ed.regionToken() === sentRegion && ed.draftRev() === sentRev;
        let styleImage = image;
        const original = sentPhoto?.original;
        // Send small originals unchanged. The photo-specific samples depend on its exact bytes.
        if (original && original.size <= 2_200_000 && /^image\/(jpeg|png|webp)$/.test(original.type)) {
          styleImage = await new Promise(resolve => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result || image);
            reader.onerror = () => resolve(image);
            reader.onabort = () => resolve(image);
            reader.readAsDataURL(original);
          });
        }
        if (!styleCurrent()) {
          wait.innerHTML = '<p>설계 조건이 바뀌었어요. 현재 마감에서 다시 요청해 주세요.</p>';
          return;
        }
        const style = await ed.requestKitchenStyle(prompt, styleImage, styleCurrent);
        if (style.status === 'ready') {
          if (style.design_intent === 'finish_only') {
            const message = style.preview ? `가전·가구를 제자리에 두고 ‘${style.label}’ 마감만 입혔어요. 3D에서 확인하고 적용해 주세요.` : style.message;
            wait.innerHTML = `<p>${esc(message)}</p><button type="button" class="ghost small" data-hd-change-layout>배치도 바꾸기</button>`;
            wait.querySelector('[data-hd-change-layout]').onclick = () => {
              if (runEd !== ed || ed.regionToken() !== sentRegion || !ed.kitchenStyleActive()) {
                toast('현재 주방 마감 단계에서 배치 변경을 요청해 주세요');
                return;
              }
              void ask(image ? '가전·가구 배치까지 이 사진처럼 다시 짜 줘' : '이 스타일로 가전·가구 배치도 다시 짜 줘');
            };
          } else {
            wait.innerHTML = `<p>‘${esc(style.label)}’ ${style.generated?"디자인을 새로 구성했어요.":"마감을 골랐어요."} ${style.preview
              ? '선택한 가전으로 배치안을 만들고 있어요.'
              : '왼쪽에서 세부 조건을 바꾸거나 미리보기를 눌러 주세요.'}</p>${style.rationale?`<p>${esc(style.rationale)}</p>`:''}`;
          }
          if (image && image === botPhoto && sentPhoto.epoch === photoEpoch) setPhoto(null);
        } else if (image && style.status === 'retry' && photoCurrent()) {
          offerPhotoRetry(style.message);
        } else {
          wait.innerHTML = `<p>${esc(style.message)}</p>`;
        }
        return;
      }
      if (areaPhoto && !draft.zone_id) {
        waitingPhoto = {editor:ed, prompt, image, extra, epoch:photoEpoch, reply:wait};
        wait.innerHTML = '<p>3D 화면에서 사진을 적용할 영역을 눌러 주세요.</p>';
        ed.showAreaSelection?.();
        return;
      }
      const textOptions = designText ? {
        design_text: {
          previous_turn: designTextTurn?.current() ? designTextTurn.token : null,
          existing: ed.designTextExisting(),
        },
      } : {};
      const mainOptions = modelFirst ? { main_chat: {
        previous_turn: mainPreviousTurn,
        drafts: readMainContext().drafts,
        ...(focus && marks.includes(focus.hash) ? { focus_hash: focus.hash } : {}),
      } } : {};
      const d = await post(`/api/projects/${pid}/assist`, { prompt, ...(image ? { image } : {}), kitchen_active: kit.active(), ...(draft && (!image || areaPhoto) ? { design: draft } : {}), ...(Object.keys(aim).length ? { aim_at: aim } : {}), ...(cabNow && !marks.length ? { cab: cabNow } : {}), ...extra, ...textOptions, ...mainOptions });
      if (isOutOfScope(d)) { showScope(wait, d); return; }
      if (designText && d.guided_clear && d.type === 'main_hauni') {
        if (!textCurrent()) { wait.innerHTML = '<p>영역이나 설계 조건이 바뀌었어요. 현재 초안에서 다시 요청해 주세요.</p>'; return; }
        if (d.status !== 'retry') mainTurnNumber++;
        await showMainReply(wait, d, { current: textCurrent, guidedEditor: ed, retry: () => {
          if (textCurrent()) void ask(prompt, null, extra, wait, ed);
          else toast('영역이나 설계 조건이 바뀌었어요. 현재 초안에서 다시 요청해 주세요');
        } });
        return;
      }
      if (modelFirst) {
        if (!mainCurrent()) { wait.innerHTML = '<p>편집 상태가 바뀌었어요. 현재 상태에서 다시 요청해 주세요.</p>'; return; }
        if (d.status !== 'retry') {
          mainTurnNumber++;
          if (d.status !== 'preview') clearMainPreview();
        }
        if (typeof d.turn_token === 'string') mainPreviousTurn = d.turn_token;
        if (d.type === 'main_hauni') {
          await showMainReply(wait, d, { current: mainCurrent, clearFocus: clearMainFocus, retry: () => {
            if (mainCurrent()) void ask(prompt, image, extra, wait, null, true);
            else toast('편집 상태가 바뀌었어요. 현재 상태에서 다시 요청해 주세요');
          } });
          return;
        }
        if (d.type !== 'products') {
          wait.innerHTML = '<p>지금 요청은 메인 하우니에서 처리할 수 없어요.</p>';
          return;
        }
        clearMainFocus();
      }
      if(ed?.writing?.()){wait.innerHTML='<p>현재 설계를 저장 중이어서 대기 중이던 답은 반영하지 않았어요.</p>';return;}
      if(ed&&(runEd!==ed||ed.regionToken?.()!==sentRegion)){wait.innerHTML='<p>설계 영역이 바뀌어 이전 영역의 답은 반영하지 않았어요.</p>';return;}
      if (designText && d.type !== 'design_text') clearDesignTextTurn();
      if (designText && d.type === 'design_text') {
        if (!textCurrent()) { wait.innerHTML = '<p>설계가 바뀌었어요. 현재 초안에서 다시 요청해 주세요.</p>'; return; }
        wait.dataset.designText = d.status;
        if (d.status === 'retry' || d.status === 'stale') {
          if (d.status === 'stale') {
            clearDesignTextTurn();
            if (!botIn.value) botIn.value = prompt;
          }
          wait.innerHTML = `<p>${esc(d.message)}</p><button type="button" class="ghost small" data-hd-retry>다시 시도</button>`;
          wait.querySelector('[data-hd-retry]').onclick = () => {
            if (textCurrent()) void ask(prompt, null, extra, wait, textEditor);
            else toast('설계가 바뀌었어요. 현재 초안에서 다시 요청해 주세요');
          };
          return;
        }
        if (d.status === 'needs_zone') {
          wait.innerHTML = `<p>${esc(d.message)}</p><button type="button" class="ghost small" data-hd-retry>영역을 고른 뒤 다시 시도</button>`;
          wait.querySelector('[data-hd-retry]').onclick = () => {
            if (runEd === ed && ed.designSummary()?.zone_id) void ask(prompt, null, extra, wait, textEditor);
            else toast('3D 화면에서 설계할 영역을 골라 주세요');
          };
          ed.showAreaSelection?.();
          return;
        }
        if (d.zone_id !== draft.zone_id) { wait.innerHTML = '<p>선택한 영역의 답을 받지 못했어요. 다시 요청해 주세요.</p>'; return; }
        wait.innerHTML = furnitureCardsHtml(d);
        if (d.status !== 'ready') {
          if (d.status === 'done' && !d.products?.length) clearDesignTextTurn();
          return;
        }
        clearDesignTextTurn();
        const turn = { editor: ed, box: wait, token: d.turn_token ?? null, scene: null, current: textCurrent };
        designTextTurn = turn;
        const same = () => designTextTurn === turn && turn.current() && !ed.writing() && realState
          && (!turn.scene || project.scene_state === turn.scene);
        turn.flow = bindFurnitureCards(wait, d, {
          pid, post, current: same, available: () => !botForm.dataset.busy,
          show: (scene) => {
            if (!same()) return false;
            if (!turn.scene) {
              turn.beforeScene = project.scene_state;
              turn.beforeReviewIds = reviewFurnitureIds;
              turn.beforeReviewPicking = !document.getElementById('reviewFurnitureStatus').hidden;
            }
            turn.scene = scene;
            turn.token = d.turn_token;
            markReviewFurniture(null);
            setRunScene(scene);
            draw();
            if (studio.dataset.view !== '3d') setView('3d');
            return true;
          },
          restore: () => restoreDesignTextScene(turn),
          cancelled: () => { turn.token = null; },
          applied: (resp) => {
            if (designTextTurn === turn) designTextTurn = null;
            if (Number.isInteger(resp.version)) project.version = resp.version;
            if (runEd) realState = resp.scene_state;
            if (!runEd || runEd === ed) { setRunScene(resp.scene_state); draw(); }
            remember({ kind: 'asmUndo' });
            document.dispatchEvent(new Event('lgb:changed'));
          },
        });
        return;
      }
      if (image && !areaPhoto && d.type === 'photo_retry') { offerPhotoRetry(d.message); return; }
      if (image && !areaPhoto && d.type === 'photo_pick_area') {
        wait.innerHTML = `<p>${esc(d.message)}</p>${photoPinsHtml(image, d.photo_pins)}<button type="button" class="ghost small" data-pick-photo-area>공간 고르기</button>`;
        wait.querySelector('[data-pick-photo-area]').onclick = async () => {
          if (await openHauniDesign()) { setPhoto(image); runEd?.showAreaSelection?.(); }
        };
        return;
      }
      if (image && !areaPhoto && d.type === 'design_photo' && d.status === 'ready') {
        if (requestPhotoEpoch !== photoEpoch || !(await openHauniDesign()) ||
            requestPhotoEpoch !== photoEpoch || !runEd?.previewPhotoInZone?.(d)) {
          offerPhotoRetry('사진을 입힐 영역을 확인한 뒤 다시 시도해 주세요.');
          return;
        }
        wait.innerHTML = d.area_action === 'cabinet_finishes'
          ? photoPinsHtml(image, d.reference?.photoPins, { compact: true }) || '<p>사진 마감</p>'
          : `<p><strong>적용할 공간 · ${esc(zoneName({name:d.zone_name}))}</strong></p><p>${esc(d.message)}</p>${photoPinsHtml(image, d.reference?.photoPins)}`;
        return;
      }
      if (d.type === 'furniture_style') { // 상세 가구 고르기·바꾸기 (js/furniturestyle.js, core/service_furniture_style.py)
        if (d.status === 'needs_zone') { // 영역을 고르면 같은 말(사진 포함)로 이어서 묻는다. 사진과 다른 방(d.zone_id)을 다시 고르면 기다린다
          const target = ed || ((await openHauniDesign()) ? runEd : null);
          if (!target) { wait.innerHTML = `<p>설계 창을 열지 못했어요. '하우니와 설계하기'를 연 뒤 다시 말해 주세요.</p>`; return; }
          waitingPhoto = { editor: target, prompt, image, extra, epoch: photoEpoch, reply: wait, notZone: d.zone_id || null };
          wait.innerHTML = `<p>${esc(d.message)}</p>`;
          target.showAreaSelection?.();
          return;
        }
        const editor = ed || (d.status === 'ready' && (await openHauniDesign()) ? runEd : null);
        const region = ed ? sentRegion : editor?.regionToken?.();
        wait.innerHTML = furnitureCardsHtml(d);
        const same = () => !!editor && runEd === editor && editor.regionToken?.() === region && !editor.writing?.();
        bindFurnitureCards(wait, d, {
          pid, post, current: same,
          say: (text) => { wait.querySelector('.chips')?.remove(); void ask(text, image, extra, wait); },
          show: (ss) => { if (!same() || !realState) return false; markReviewFurniture(null); setRunScene(ss); draw(); if (studio.dataset.view !== '3d') setView('3d'); return true; },
          restore: () => { if (realState && runEd === editor) { setRunScene(realState); draw(); } },
          applied: (resp) => { realState = resp.scene_state; setRunScene(realState); if (Number.isInteger(resp.version)) project.version = resp.version; draw(); remember({ kind: 'asmUndo' }); document.dispatchEvent(new Event('lgb:changed')); },
        });
        if (areaPhoto && d.status !== 'needs_scope') setPhoto(null);
      } else if (areaPhoto) {
        if (!photoCurrent()) { wait.innerHTML = '<p>사진을 읽는 동안 초안이 바뀌었어요. 현재 선택으로 사진 요청을 다시 보내 주세요.</p>'; return; }
        if (d.type === 'design_photo' && d.status === 'needs_confirmation' && d.zone_id === draft.zone_id
            && d.clarification_token && Array.isArray(d.choices) && d.choices.length
            && d.choices.every(choice => typeof choice?.target_id === 'string' && typeof choice.label === 'string')) {
          awaitingPhotoChoice = true;
          wait.innerHTML = `<p>${esc(d.message)}</p><div class="chips">${d.choices.map(choice =>
            `<button type="button" class="chip" data-hd-photo-choice>${esc(choice.label)}</button>`).join('')}</div>`;
          wait.querySelectorAll('[data-hd-photo-choice]').forEach((button, index) => {
            button.onclick = () => {
              if (photoCurrent()) return ask(prompt, image, {
                ...extra, photo_confirmation: { token: d.clarification_token, target_id: d.choices[index].target_id },
              }, wait);
              wait.innerHTML = '<p>지금 초안이 바뀌었어요. 현재 선택으로 사진 요청을 다시 보내 주세요.</p>';
              if (botForm.dataset.hdPhoto === sentPhoto.context) delete botForm.dataset.hdPhoto;
              syncHauniPrompt();
            };
          });
          return;
        }
        if (d.type !== 'design_photo' || d.status !== 'ready' || d.zone_id !== draft.zone_id) {
          offerPhotoRetry(d.type === 'design_photo' ? d.message : '사진 해석을 받지 못했어요. 다시 시도하거나 글로 알려 주세요.');
          return;
        }
        if (!['remove_ids','remove_skus','keep_labels','remove_labels'].every(key =>
          Array.isArray(d.object_changes?.[key]) && d.object_changes[key].every(value => typeof value === 'string'))) {
          offerPhotoRetry('사진 요청의 유지·제외 내용을 확인하지 못했어요. 다시 시도해 주세요.');
          return;
        }
        const preview = ed.previewPhoto(d);
        if (!preview) { offerPhotoRetry('현재 설계 조건을 확인한 후 사진으로 다시 미리 봐 주세요.'); return; }
        const previewSource = ed.photoPreviewSource?.();
        if (previewSource && sentPhoto.original) {
          renderPhotoReferences.set(previewSource, { editor: ed, original: sentPhoto.original });
        }
        if (d.area_action === 'cabinet_finishes') {
          wait.innerHTML = photoPinsHtml(image, d.reference?.photoPins, { compact: true }) || '<p>사진 마감</p>';
          setPhoto(null);
          return;
        }
        const message = d.mode === 'layout' && preview === 'finishes' && !d.object_changes?.remove_labels?.length ? '현재 가전 위치를 유지한 채 사진 마감을 미리 보여 드려요. 배치까지 보려면 가전을 담거나 기존 가전의 이동을 허용해 주세요.' : d.message;
        const canRenderPhoto = previewSource && sentPhoto.original;
        const pins = d.reference?.photoPins?.length ? photoPinsHtml(image, d.reference.photoPins) : "";
        wait.innerHTML = `<p><strong>적용할 공간 · ${esc(d.zone_name)}</strong></p><p>${esc(message)}</p>${pins}<div class="chips"><button type="button" class="ghost small" data-hd-photo-preview>미리보기 보기</button>${canRenderPhoto ? '<button type="button" class="ghost small" data-hd-photo-render>실사 미리보기</button>' : ''}</div>`;
        wait.querySelector('[data-hd-photo-preview]').onclick = () => {
          if (runEd === ed && ed.regionToken() === sentRegion) setHauniView('mine');
          else toast('현재 영역에서 사진 요청을 다시 보내 주세요');
        };
        if (canRenderPhoto) wait.querySelector('[data-hd-photo-render]').onclick = () => {
          const renderButton = document.getElementById('render');
          if (activePhotoRender() !== renderPhotoReferences.get(previewSource)) {
            toast('이 사진의 3D 미리보기를 먼저 열어 주세요');
            return;
          }
          if (renderButton && !renderButton.disabled) renderButton.click();
        };
        setPhoto(null);
      } else if (d.type === "design_draft" || d.type === "design_mode") {
        let target = ed && runEd === ed ? ed : null, rev = sentRev;
        if (d.type === "design_mode" && !target && (await openHauniDesign())) { target = runEd; rev = runEd.draftRev(); }
        if (!target) { wait.innerHTML = `<p>설계 창이 닫혀 있어 반영하지 않았어요. '하우니와 설계하기'를 다시 열어 주세요.</p>`; return; }
        const targetArea=target.designSummary?.();
        if(targetArea?.zone_picker_3d&&!d.patch?.reset&&Object.hasOwn(d.patch||{},'zone_id')&&d.patch.zone_id!==targetArea.zone_id){
          target.showAreaSelection?.();
          wait.innerHTML = '<p>3D 화면에서 바꿀 영역을 눌러 주세요.</p>';
          return;
        }
        if (d.home) homeInfo = d.home; // 대화에서 읽은 가구원 수는 서버가 집 정보에 저장했다. 왼쪽 추천 기준도 같은 값으로
        const r = (target.applyResponse?target.applyResponse(d, rev,ed?sentRegion:undefined):target.applyPatch(d.patch||{}, rev,ed?sentRegion:undefined)) || { kept: [], actions: [] };
        if (r.ready && r.actions.includes('preview') && target.checksKitchenAppliances?.()) {
          wait.innerHTML = '<p>주방 배치 전에 선택한 가전을 확인할게요.</p>';
          return;
        }
        target.asked(d.ask?.key);
        if(d.ask?.key==='zone'&&targetArea?.zone_picker_3d)target.showAreaSelection?.();
        const responseRegion=target.regionToken?.();
        const KEPT = { scope: "공간", skus: "가전", construction: "공사 범위", priority: "배치 우선순위", finish: "색·마감", budget_krw: "예산", needs: "품목 조건", reset: "처음부터 다시" };
        const kept = [...new Set(r.kept)].map((k) => KEPT[k]).filter(Boolean);
        wait.innerHTML = `<p>${esc(d.message).replace(/\n/g, "<br>")}</p>${kept.length ? `<p class="bot-sub">다만 그 사이 왼쪽에서 바꾼 ${esc(kept.join("·"))}이(가) 먼저라 왼쪽 것을 그대로 뒀어요.</p>` : ""}${d.ask?.choices?.length ? `<div class="chips">${d.ask.choices.map((c, i) => {const zone=(zones||[]).find(z=>z.zone_id===c.zone_id);return `<button type="button" class="chip" data-hd-say="${i}">${esc(zone?designZoneLabel(zone,zones):c.label)}</button>`;}).join("")}</div>` : ""}`;
        wait.querySelectorAll("[data-hd-say]").forEach((b) => (b.onclick = () => { if(runEd!==target||target.regionToken?.()!==responseRegion){toast('영역이 바뀌었어요. 현재 영역에서 다시 골라 주세요');return;}const c=d.ask.choices[+b.dataset.hdSay],mode=applianceChoiceMode(c);if(mode)showHauniAppliances(mode);else if(c.action==='finish-profiles')showHauniDesignFinishes();else if(typeof c.say==='string'){wait.querySelector('.chips')?.remove();ask(c.say);} }));
        if(r.actions.includes('catalog'))setHauniView('mine');
        else if(r.actions.includes('recommend')||r.actions.includes('manual'))showHauniAppliances(r.actions.includes('manual')?'manual':'recommend');
      } else if (d.type === "scene_clear") {
        wait.innerHTML = `<p>${esc(d.message)}</p><div class="chips"><button type="button" class="chip" data-clear-scene>모두 치우기</button><button type="button" class="chip" data-cancel-clear>취소</button></div>`;
        wait.querySelector("[data-clear-scene]").onclick = () => {
          if (runEd?.hauni?.()) {
            wait.innerHTML = "<p>메인 화면에서 다시 요청해 주세요.</p>";
            return;
          }
          void ask(prompt, null, { clear_scene_version: d.version }, wait);
        };
        wait.querySelector("[data-cancel-clear]").onclick = () => {
          wait.innerHTML = "<p>전체 치우기를 취소했어요.</p>";
        };
      } else if (d.type === "agent") { // '냉장고 넣어 줘': 묻는 동안에도 다른 말은 받게 기다리지 않는다
        void agent.start(wait, d);
      } else if (d.type === "space_design") { // 고른 벽 + '주방 꾸며 줘': 스타일 → 치우고 꾸미기 → 빈 가전 칸 (core/service_space.py)
        void space.start(wait, d);
      } else if (d.type === "window_edit") { // 고른 벽·창 + '창 지우고 통창으로': 커서가 창·문 모드로 고친다 (core/service_window.py)
        void winFlow.start(wait, d);
      } else if (d.type === "message") {
        wait.innerHTML = `<p>${esc(d.message)}</p>`;
      } else if (d.type === "target_edit") { // '#번호'로 집은 대상만 고쳤다 (core/service_target.py)
        wait.innerHTML = `<p>${esc(d.message)}</p>`;
        if (d.changed) { if (d.undo) remember({ kind: "asmUndo" }); await refresh(true); }
      } else if (d.type === "kitchen") {
        // 주방 만들기 중 모델·품목 이야기: 카드로 고른 것과 같은 상태로 (서버가 말 → 고른 상태로만 바꿨다)
        wait.remove();
        kit.take(d.kitchen, d.message, prompt);
      } else if (d.type === "clarify") {
        wait.innerHTML = `<p>${esc(d.message)}</p><div class="chips">${d.choices.map((c, i) => `<button type="button" class="chip" data-choice="${i}">${esc(c.label)}</button>`).join("")}</div>`;
        wait.querySelectorAll("[data-choice]").forEach((b) => (b.onclick = () => { wait.querySelector(".chips")?.remove(); ask(d.choices[+b.dataset.choice].say); }));
      } else if (d.type === "design") {
        design.show(wait, d);
        if (image && d.photo_pins?.length) wait.insertAdjacentHTML("afterbegin", photoPinsHtml(image, d.photo_pins));
        if (image && d.design?.plans?.length) {
          wait.dataset.photoDesignResult = '1';
          syncHauniPrompt();
        }
      } else if (d.type === "edit") {
        design.edit(wait, d);
      } else if (d.type === "combos") {
        showCombos(wait, d);
      } else if (d.type === "life") {
        // 생활 이야기: 가전마다 하나 + 한 줄 이유(LGE.COM 구매 가이드 기준) → 넣어 보기, 이어서 배치 추천
        const row = (it) => `<li class="best"><span class="ph">${it.thumb ? `<img src="${esc(it.thumb)}" alt="" loading="lazy">` : ""}</span>
          <span class="nm"><b>${esc(it.family_name || it.product.name)}</b>${it.product.price_krw ? `<small>${priceTagHtml(it.product.price_krw, prodOf(it.product.sku)?.benefit)}</small>` : ""}
          <small>${esc(it.need.why)}${it.need.source_url ? ` · <a href="${esc(it.need.source_url)}" target="_blank" rel="noopener">LGE.COM 기준</a>` : ""}</small></span>
          <button class="small primary" data-try="${esc(it.product.sku)}">넣어 보기</button></li>`;
        wait.innerHTML = `<p>${esc(d.message)}</p>${d.items.length ? `<ul class="bot-prods">${d.items.map(row).join("")}</ul>` : ""}
          ${d.extras?.length ? `<p class="bot-sub">함께 보면 좋은 가전</p><ul class="bot-prods">${d.extras.map(row).join("")}</ul>` : ""}
          ${d.items.length ? `<div class="chips"><button class="chip" data-life-combo>이 가전으로 배치 추천 받기</button></div>` : ""}`;
        wait.querySelectorAll("[data-try]").forEach((b) => (b.onclick = () => {
          const sku = b.dataset.try;
          if (!prodOf(sku)) return;
          openBot(false);
          if (walking) setWalking(false);
          startPlace(sku);
        }));
        const more = wait.querySelector("[data-life-combo]");
        if (more) more.onclick = async () => {
          more.disabled = true;
          const w2 = say("hb", `<span class="dots" aria-label="생각하는 중"><i></i><i></i><i></i></span>`);
          try {
            const c = await post(`/api/projects/${pid}/assist`, { prompt, categories: d.categories, life: d.life, ...(d.budget ? { budget: d.budget } : {}) });
            showCombos(w2, c);
          } catch { w2.innerHTML = `<p>앗, 지금은 배치를 못 만들었어요. 잠시 뒤 다시 눌러 주세요.</p>`; more.disabled = false; }
          botLog.scrollTop = botLog.scrollHeight;
        };
      } else {
        const [best, ...alt] = d.items || [];
        const row = (it, big) => {
          const p = it.product, dimensions = p.product_dims_mm;
          const size = dimensions && [dimensions.w, dimensions.h, dimensions.d];
          const measured = size?.every(value => Number.isFinite(value) && value > 0)
            ? `폭·높이·깊이 ${size.join(' × ')} mm` : '';
          return `<li class="${big ? "best" : ""}"><span class="ph">${it.thumb ? `<img src="${esc(it.thumb)}" alt="" loading="lazy">` : ""}</span>
          <span class="nm"><b>${esc(it.family_name || it.product.name)}</b>${it.product.price_krw ? `<small>${priceTagHtml(it.product.price_krw, prodOf(it.product.sku)?.benefit)}</small>` : ""}
          ${modelFirst ? `<small>${[p.sku, OPT_SHORT(p), p.cmf_options?.[0]?.color, measured].filter(Boolean).map(esc).join(' · ')}</small>` : ''}
          ${big && it.reasons?.length ? `<small>${esc(it.reasons.slice(0, 2).join(" · "))}</small>` : ""}</span>
          ${modelFirst ? `<button type="button" class="ghost small" data-main-product="${esc(it.product.sku)}">제품 상세</button>`
            : `<button class="small ${big ? "primary" : "ghost"}" data-try="${esc(it.product.sku)}">넣어 보기</button>`}</li>`;
        };
        wait.innerHTML = `<p>${esc(d.message)}</p>${best ? `<ul class="bot-prods">${row(best, true)}${alt.map((it) => row(it, false)).join("")}</ul>` : ""}`;
        if (modelFirst) {
          wait.querySelectorAll('[data-main-product]').forEach(button => { button.onclick = () => openDetail(button.dataset.mainProduct); });
          return;
        }
        wait.querySelectorAll("[data-try]").forEach((b) => (b.onclick = () => {
          const sku = b.dataset.try;
          if (!prodOf(sku)) return;
          openBot(false);
          if (walking) setWalking(false);
          startPlace(sku);
        }));
      }
    } catch (err) {
      if (areaPhoto && photoCurrent()) { offerPhotoRetry('사진을 처리하지 못했어요. 다시 첨부하거나 원하는 마감을 글로 알려 주세요.'); return; }
      if (modelFirst && mainCurrent()) {
        await showMainReply(wait, { status: 'retry', message: '하우니가 요청을 처리하지 못했어요. 다시 시도해 주세요.' }, {
          current: mainCurrent, retry: () => { if (mainCurrent()) void ask(prompt, image, extra, wait, null, true); },
        });
        return;
      }
      wait.innerHTML = ed?'<p>요청을 처리하지 못했어요. 기존 선택은 그대로예요.</p>':'<p>앗, 지금은 해석이 안 됐어요. 잠시 뒤 다시 말해 주세요.</p>';
      if(ed&&runEd===ed&&ed.regionToken?.()===sentRegion){
        wait.insertAdjacentHTML('beforeend','<button type="button" class="ghost small" data-hd-retry>다시 시도</button>');
        wait.querySelector('[data-hd-retry]').onclick=()=>{if(runEd===ed&&ed.regionToken?.()===sentRegion)ask(prompt,image,extra,null,textEditor);else toast('영역이 바뀌었어요. 현재 영역에서 다시 요청해 주세요');};
      }
    } finally {
      delete botForm.dataset.busy; bot.classList.remove("thinking"); botLog.scrollTop = botLog.scrollHeight;
      if (areaPhoto && !awaitingPhotoChoice && botForm.dataset.hdPhoto === sentPhoto.context) delete botForm.dataset.hdPhoto;
      if (areaPhoto || waitingPhoto) syncHauniPrompt();
    }
  };
  if (!saved.botSeen) { bot.classList.add("nudge"); saveUiState(pid, { botSeen: true }); }
  // 첫 화면의 '하우니로 시작'은 저장된 하우니 설계로 연다.
  const startQ = new URLSearchParams(location.hash.split("?")[1] || "");
  if (startQ.get("start") === "hauni") {
    startQ.delete("start");
    history.replaceState(null, "", `${location.hash.split("?")[0]}${startQ.size ? `?${startQ}` : ""}`);
    void openHauniDesign();
  }
  api("/api/finishes").then((r) => { FIN = r.finishes; renderFinishes(); lastSceneKey = null; refresh(true).catch(() => {}); }).catch(() => {});

  const draw = () => {
    syncOutlines();
    if (!project || !room) return; // 집을 다 받기 전에 3D를 누른 경우
    renderPlanBuiltinReviews();
    const renderScene = furnitureReviewScene(mainPreview?.scene || project.scene_state);
    const draftBase = mainPreview ? project.scene_state : realState;
    const draftRoom = draftBase && draftBase !== renderScene
      ? previewObjectPoses(room, renderScene.object_poses, draftBase.object_poses) : { room, offsets: {} };
    pv = planView(svg, draftRoom.room, { selectedWall: wallMove?.id || undefined, zones: planZones(), placements: renderScene.placements, hidden: renderScene.hidden_objects, hiddenOpenings: renderScene.hidden_openings,
      selectedPl: selPl, selectedMany: multi.size >= 2 ? [...multi] : [], selectedObj: selObj, overlay: overlay + diningHintSvg(project.scene_state.kitchen_assembly?.dining_reservation), viewDeg: viewTurnDeg(project, room), edgePx: dims?.available ? DIM_EDGE_PX : undefined, northDeg: simOn("daylight") ? project.site?.north_deg ?? 0 : null, northKnown: northInfo(project.site).known, hoodCandidates: hoodCands(), pins: homeInfo?.pins });
    svg.classList.toggle("wall-pick", !!(wallMove || wallPicking)); // 벽 고르기: 문짝·여는 호를 눌러도 그 문의 벽 (style.css)
    planView2d?.drawn();
    drawDraft();
    pv.layer.insertAdjacentHTML("beforeend", dimChainSvg(pv, room, dims, viewTurnDeg(project, room))); // 도면처럼 네 변 밖 치수줄 (도면으로 만든 집)
    pv.layer.insertAdjacentHTML("beforeend", `<g id="stopDots"></g><defs><radialGradient id="camFade" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1"><stop offset="0" stop-color="#a50034" stop-opacity=".5"/><stop offset=".55" stop-color="#a50034" stop-opacity=".2"/><stop offset="1" stop-color="#a50034" stop-opacity="0"/></radialGradient></defs><polygon class="cam-mark" id="camMark" points="0,0 0,0 0,0" style="fill:url(#camFade);stroke:none"/><circle class="cam-dot" id="camDot" r="${pv.sw(5)}"/>`);
    drawStopDots();
    pv.layer.insertAdjacentHTML("beforeend", `<g id="selMarks" class="sel-marks"></g>`);
    drawSelMarks(); renderSelList();
    markOp();
    viewer.setSceneVisibility?.(renderScene);
    viewer.setObjectOffsets(draftRoom.offsets);
    if(catalogDraft?.state())renderCatalogPreview();
    openingDoors?.sync();
    openingDoors?.plan(pv.layer,pv.sw);
    if (!drag3d) viewer.setPlacements(renderScene.placements, selPl);
    viewer.setAssembly(renderScene.kitchen_assembly || null, renderScene.placements);
    viewer.setCeilingLights(renderScene.ceiling_lights||[],lightModels);
    viewer.setCurtains(renderScene.curtains||[],curtainModels);
    viewer.selectCeilingLight(selectedLightId);
    viewer.setHoodCandidates(drag3d ? [] : hoodCands());
    syncBanner();
    syncDoors();
    syncNeed();
  };
  // ---- 인덕션과 후드 (docs/specs/cooktop-hood.md): 후보는 미리 보기만, '후드 추가'를 눌러야 놓인다 ----
  const CAND_KEY = "lgb.hoodcand.hide";
  let hideCand = false;
  try { hideCand = localStorage.getItem(CAND_KEY) === "1"; } catch { /* 저장소를 못 쓰면 켠 채로 */ }
  const cookPlans = () => Object.values(project?.scene_state.cooktops || {});
  const hoodCands = () => (hideCand ? [] : cookPlans().filter((c) => c.candidate?.state === "ok").map((c) => ({ id: c.cooktop_id, ...c.candidate })));
  const syncBanner = () => {
    const el = document.getElementById("needBanner");
    const miss = cookPlans().find((c) => c.review.banner);
    el.hidden = !miss || walking;
    if (miss) { el.textContent = miss.review.banner; el.onclick = () => focusPlacement(miss.cooktop_id); el.title = "후드가 필요한 인덕션 보기"; }
  };
  const hoodOpen = new Set(); // 펼쳐 둔 칸 (다시 그려도 그대로)
  const renderHoodCard = (box, x, plan) => {
    studio.classList.add("cab-sel");
    box.querySelector(".insp-photo")?.classList.add("slim"); // 카드가 길어서 사진은 낮게
    const scroller = box.closest(".side-body"), keep = scroller && scroller.dataset.cook === x.placement_id ? scroller.scrollTop : 0;
    box.insertAdjacentHTML("beforeend", hoodCardHtml(plan, { hidden: hideCand }));
    box.querySelectorAll(".hc-sec").forEach((d) => {
      d.open = hoodOpen.has(d.dataset.sec);
      d.addEventListener("toggle", () => { if (d.open) hoodOpen.add(d.dataset.sec); else hoodOpen.delete(d.dataset.sec); });
    });
    const cook = `projects/${pid}/cooktops/${x.placement_id}`;
    wireHoodCard(box, plan, {
      patch: (body) => cabCall(() => api(`/api/${cook}/install`, { method: "PATCH", body: JSON.stringify(body) })),
      add: (use) => cabCall(() => post(`/api/${cook}/hood`, use ? { use } : {}), use ? "이 후드를 인덕션의 후드로 정했어요" : "후드를 놓았어요"),
      hide: () => { hideCand = !hideCand; try { localStorage.setItem(CAND_KEY, hideCand ? "1" : "0"); } catch { /* 이번만 적용 */ } draw(); renderInspector(); },
      look: (id) => focusPlacement(id),
    });
    if (scroller) { scroller.scrollTop = keep; scroller.dataset.cook = x.placement_id; }
  };
  // 맞춤장 안 가전의 문 열림 3D 근사 검사 (3°마다). 걸리면 3D에 빨간 문짝, 고른 장이면 열린 모습도 옅게
  const syncDoors = () => {
    doorReports.clear();
    const pls = project.scene_state.placements, warn = [];
    const hidden = { walls: project.scene_state.hidden_walls || [], objects: project.scene_state.hidden_objects || [] };
    for (const cab of pls) {
      if (!cab.cab) continue;
      const app = pls.find((q) => q.in_cab === cab.placement_id);
      const r = app && doorReport({ cab, app, product: prodOf(app.sku), placements: pls, room, hidden });
      if (!r) continue;
      const actual=(selPl===cab.placement_id||selPl===app.placement_id) ? inspectSelectedRig(app) : null;
      if(actual)r.rigSweep=actual;
      doorReports.set(cab.placement_id, r);
      if(!actual){
        warn.push(...r.warn);
        if (cab.placement_id === selPl && r.clear) warn.push(...r.show);
      }
    }
    viewer.setDoorWarn(warn);
  };
  // 고른 제품이 차지하는 공간(본체 + 문 여는 공간)을 3D 바닥에 표시. 판정과 같은 계산(pose-check)을 그대로 쓴다
  let needKey = "", needCheck = null, needRevision = 0;
  const syncNeed = async () => {
    const placements = project.scene_state.placements;
    const selected = placements.find(q => q.placement_id === selPl);
    const x = selected?.cab ? placements.find(q => q.in_cab === selPl) || selected : selected;
    const interacting = () => armed || drag || drag3d || viewer.held() || catalogDraft?.state();
    if (interacting()) return;
    const key = x ? JSON.stringify([version, selPl, x.placement_id, x.sku, x.center_xz, x.yaw_rad,
      x.base_m, x.size_m, x.in_cab, x.installation_surface, placements.length]) : "";
    if (key === needKey) return;
    const revision = ++needRevision;
    needKey = key;
    needCheck = null;
    const oldCard = document.getElementById("placementFitCard");
    if (x && oldCard?.dataset?.placementId === selPl) {
      const cook = project.scene_state.cooktops?.[x.placement_id];
      oldCard.innerHTML = cook && x.verdict !== "no_fit" ? "" : fitCardHtml(x);
    }
    document.getElementById("needTag").hidden = true;
    viewer.setNeed(null);
    showGaps(null);
    if (!x) { guideInfo = null; return; }

    const selection = selPl;
    try {
      const r = await post(`/api/projects/${pid}/pose-check`, { sku: x.sku, center_xz: x.center_xz,
        yaw_rad: x.yaw_rad, base_m: x.base_m || 0, snap: false, placement_id: x.placement_id, size_m: x.size_m,
        ...(x.in_cab ? { cabinet_id: x.in_cab, strict: true } : {}),
        ...(x.installation_surface ? { installation_surface: x.installation_surface, strict: true } : {}) });
      if (!studio.isConnected || revision !== needRevision || needKey !== key || selPl !== selection) return;
      if (interacting()) { needKey = ""; return; }
      showGaps(r);
      if (x.kind !== "decor") viewer.setNeed(r.required, r.base_m || 0);
      if (x.kind !== "decor" && !x.cab) {
        needCheck = { selection, result: r };
        renderAct();
        const card = document.getElementById("placementFitCard");
        if (card?.dataset?.placementId === selection) {
          const cook = project.scene_state.cooktops?.[x.placement_id];
          card.innerHTML = cook && x.verdict !== "no_fit" && !placementWarnings(r).length ? "" : fitCardHtml(x, null, r);
        }
      }
    } catch {
      if (revision === needRevision && needKey === key) { needKey = ""; viewer.setNeed(null); }
    }
  };
  const overlays = { wifi: "", flow: "" }, planOnly = { wifi: "", flow: "" };
  // plan: 평면도에만 그릴 것 (3D 바닥에는 따로 그리는 와이파이 히트맵)
  const setOverlay = (key, html, plan = "") => {
    overlays[key] = html; planOnly[key] = plan;
    html = overlays.wifi + overlays.flow;
    overlay = planOnly.wifi + html;
    const g = document.getElementById("overlay");
    if (g) g.innerHTML = overlay;
    viewer.setOverlay(html, pv?.worldBox); // 평면도는 돌려 그려도 3D 바닥 그림은 집 좌표 범위 그대로
  };

  // ---- 살아 보기: 채광 ----
  // 하루 해 경로(5분 간격)를 한 번 받아 두고 그 사이를 이어서 쓴다: 시간을 움직여도 서버를 기다리지 않고 바로, 끊김 없이
  let sunPath = { key: null, pts: null };
  const toMin = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
  const hhmm = (v) => `${String(Math.floor(v / 60)).padStart(2, "0")}:${String(Math.floor(v % 60)).padStart(2, "0")}`;
  let simMin = toMin(simState.time);
  const timeKo = (v) => { const h = Math.floor(v / 60), m = Math.floor(v % 60); return `${h < 12 ? "오전" : "오후"} ${h % 12 || 12}:${String(m).padStart(2, "0")}`; };
  // 시간 바는 해가 떠 있는 동안만 (해 뜰 때 ~ 질 때). 경로를 아직 못 받았으면 6시 ~ 19시
  const dayRange = () => {
    const up = (sunPath.pts || []).filter((q) => q.altitude_deg > 0).map((q) => q.minute);
    return up.length ? [Math.ceil(Math.min(...up) / 10) * 10, Math.floor(Math.max(...up) / 10) * 10] : [360, 1140];
  };
  const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const sunAt = (min) => {
    const pts = sunPath.pts;
    if (!pts?.length) return null;
    const step = pts[1].minute - pts[0].minute;
    const f = Math.max(0, Math.min(pts.length - 1, (min - pts[0].minute) / step));
    const i = Math.min(pts.length - 2, Math.floor(f)), t = f - i, a = pts[i], b = pts[i + 1];
    const mix = (x, y) => x + (y - x) * t;
    const dir = a.direction.map((v, k) => mix(v, b.direction[k]));
    const n = Math.hypot(...dir) || 1;
    const [ra, ga, ba] = hexRgb(a.color), [rb, gb, bb] = hexRgb(b.color);
    const alt = mix(a.altitude_deg, b.altitude_deg);
    let daz = b.azimuth_deg - a.azimuth_deg; if (daz > 180) daz -= 360; if (daz < -180) daz += 360;
    return { direction: dir.map((v) => v / n), up: alt > 0, altitude_deg: alt, azimuth_deg: (a.azimuth_deg + daz * t + 360) % 360,
      color: "#" + [mix(ra, rb), mix(ga, gb), mix(ba, bb)].map((v) => Math.round(v).toString(16).padStart(2, "0")).join(""),
      kelvin: Math.round(mix(a.kelvin, b.kelvin)), intensity: mix(a.intensity, b.intensity), sky: mix(a.sky, b.sky) };
  };
  let addrTyped = null; // 주소 칸에는 적은 말을 그대로 둔다 (찾은 곳의 긴 지도 이름으로 바꾸지 않는다)
  const runDaylight = async () => {
    const box = resOf("daylight");
    if (!box) return;
    if (project.site?.north_deg == null) { viewer.setSun(null); box.innerHTML = `<p class="sim-line">창이 없어 방향을 짐작할 수 없어요. 평면의 나침반을 돌리거나 북쪽 각도를 적어 주세요.</p>`; return; }
    const pathKey = JSON.stringify([simState.date, project.site]);
    const needPath = sunPath.key !== pathKey;
    const d = await api(`/api/projects/${pid}/sim/daylight?date=${simState.date}&time=${simState.time}&heatmap=false&path=${needPath}`);
    if (!simOn("daylight") || !box.isConnected) return;
    if (needPath && d.path) sunPath = { key: pathKey, pts: d.path };
    // 3D: 그 시각 해 방향·색·세기로 비추고 창으로 볕이 든다
    const [lo, hi] = dayRange();
    simMin = Math.max(lo, Math.min(hi, simMin)); simState.time = hhmm(simMin);
    viewer.setSun(sunAt(simMin) || d.sun);
    const main = (d.facings || [])[0];
    // 적은 곳을 지도에서 못 찾아 동네까지만 찾았으면 어디 기준인지 한 줄로 알려 준다
    const near = project.site?.approx ? `<p class="sim-line">${esc(project.site.area || String(project.site.address || "").split(",")[0])} 근처 기준이에요</p>` : "";
    // 향 한 줄 아래에 시간 바: 끌면 그 시각의 볕으로 바로 바뀐다
    // 집 방향은 도면 방위표나 직접 맞춘 나침반으로만 확정한다. 주소는 해 위치만 바꾼다
    // 향(또는 방위 미정 한 줄) 오른쪽에 북쪽 각도 숫자만. 설명은 툴팁으로
    const nf = northInfo(project.site);
    box.innerHTML = `<div class="north-line">${!nf.known ? `<p class="sim-line north-unknown" title="${esc(nf.tip)}">${esc(nf.line)}</p>`
      : `<p class="facing">${main ? `<b>${esc(main.label)}</b> 집이에요` : ""}</p>`}
      <label class="north-num" title="${esc(nf.tip)}">북 <input type="number" id="northDeg" min="0" max="359" step="1" inputmode="numeric" value="${nf.deg ?? ""}" aria-label="북쪽 각도 (평면 위쪽에서 시계 방향)">°</label></div>` + near + `
      <div class="time-bar"><span class="tb-end">${timeKo(lo)}</span>
        <input type="range" id="sunTime" min="${lo}" max="${hi}" step="10" value="${Math.round(simMin / 10) * 10}" aria-label="시각" aria-valuetext="${timeKo(simMin)}">
        <span class="tb-end">${timeKo(hi)}</span><b class="tb-now" id="sunNow">${timeKo(simMin)}</b></div>`;
    // 북쪽 숫자: 고치면 직접 맞춘 북쪽으로 저장한다 (평면 나침반을 끌어 돌려도 같은 값)
    document.getElementById("northDeg").onchange = guard(async (e) => {
      const v = Number(e.target.value);
      if (e.target.value === "" || !Number.isFinite(v)) return;
      await setNorth(((Math.round(v) % 360) + 360) % 360);
    });
    const bar = document.getElementById("sunTime");
    const paint = () => bar.style.setProperty("--p", `${((bar.value - lo) / Math.max(1, hi - lo)) * 100}%`);
    paint();
    bar.oninput = () => {
      simMin = +bar.value; simState.time = hhmm(simMin);
      const sun = sunAt(simMin); if (sun) viewer.setSun(sun);
      document.getElementById("sunNow").textContent = timeKo(simMin); bar.setAttribute("aria-valuetext", timeKo(simMin));
      paint();
    };
  };
  // 북쪽을 직접 맞춘다 (평면 나침반·숫자칸). 채광·실사·렌더·하우니가 모두 이 값을 쓴다
  const setNorth = async (deg) => {
    project = await put(`/api/projects/${pid}/site`, { north_deg: deg });
    sunPath = { key: null, pts: null };
    draw(); await daylightCtl();
  };
  // 평면(또는 미니맵) 나침반을 끌어 돌리면 북쪽이 그쪽으로. 다른 평면 누름(고르기·옮기기)보다 먼저 잡는다
  svg.addEventListener("pointerdown", (e) => {
    const g = e.target.closest?.(".compass");
    if (!g || !simOn("daylight") || walking) return;
    e.stopPropagation(); e.preventDefault();
    const ring = g.querySelector("circle").getBoundingClientRect();
    const cx = ring.left + ring.width / 2, cy = ring.top + ring.height / 2, view = Number(g.dataset.view) || 0;
    const at = (ev) => compassNorth(cx, cy, ev.clientX, ev.clientY, view);
    const turn = (deg) => g.setAttribute("transform", `rotate(${deg + view} ${g.dataset.cx} ${g.dataset.cy})`);
    let deg = null;
    const move = (ev) => { deg = at(ev); turn(deg); const n = document.getElementById("northDeg"); if (n) n.value = deg; };
    const up = (ev) => {
      svg.removeEventListener("pointermove", move); svg.removeEventListener("pointerup", up); svg.removeEventListener("pointercancel", up);
      g.classList.remove("turning");
      if (ev.type === "pointerup") { deg = at(ev); guard(() => setNorth(deg))(); }
      else draw();
    };
    g.classList.add("turning");
    svg.setPointerCapture?.(e.pointerId);
    svg.addEventListener("pointermove", move); svg.addEventListener("pointerup", up); svg.addEventListener("pointercancel", up);
  }, true);
  // 채광: 주소는 해 위치만, 집 방향은 도면 방위표·평면 나침반으로. 그 아래 시간 바로 하루 볕을 본다
  const daylightCtl = async () => {
    // 스캔에는 나침반이 없다 → 북쪽을 안 정했으면 가장 큰 창이 남쪽을 본다고 보고 임시로 잡는다 ('방위 미정'으로 알린다)
    if (project.site?.north_deg == null) { try { project = await put(`/api/projects/${pid}/site`, { auto_north: true }); draw(); } catch { /* 창이 없으면 안내문 */ } }
    const site = project.site || {}, ctl = ctlOf("daylight");
    if (!ctl) return;
    ctl.innerHTML = `
      <div class="sim-row">
        <input type="search" id="addr" placeholder="우리 집 주소 (해 위치를 맞춰요)" value="${esc(addrTyped ?? site.address ?? "")}" maxlength="200" autocomplete="street-address" aria-label="우리 집 주소">
        <button class="small primary" id="addrGo">찾기</button>
      </div>`;
    // 주소 → 위도·경도 (서버가 찾는다). 건물 방향을 알면 북쪽도 같이 잡힌다
    const findAddr = guard(async () => {
      const q = document.getElementById("addr").value.trim();
      if (!q) { document.getElementById("addr").focus(); return; }
      const b = document.getElementById("addrGo"); b.disabled = true; b.textContent = "찾는 중…";
      try {
        project = await put(`/api/projects/${pid}/site`, { address: q });
        addrTyped = q;
        sunPath = { key: null, pts: null };
        draw(); await daylightCtl();
      } catch (e) {
        // 못 찾았으면 예전 결과를 그대로 두지 않고 그 자리에 알려 준다 (잠깐 떴다 사라지는 알림만으로는 놓친다)
        const box = resOf("daylight");
        if (box) box.innerHTML = `<p class="sim-line warn" role="alert">${esc(e.message)}</p>`;
      } finally { const x = document.getElementById("addrGo"); if (x) { x.disabled = false; x.textContent = "찾기"; } }
    });
    document.getElementById("addrGo").onclick = findAddr;
    document.getElementById("addr").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); findAddr(); } };
    if (project.site?.north_deg == null) draw();
    await runDaylight();
  };
  // ---- 살아 보기: 와이파이 ----
  // 거리·벽 재질·문틈·가구·반사·회절·간섭까지 계산해서 (js/wifi/) 바닥에 끊김 없는 색과 등고선으로 보여 준다.
  // 계산은 Worker에서: 공유기를 끄는 동안 0.3 m 미리보기, 내려놓으면 0.1 m. 바닥에 마우스를 올리면 왜 약한지 막대로
  armedRouter = false; band = "5"; wallMatPick = false; wifiSpots = []; probeAt = null; probeRaf = 0;
  const WIFI_DEF = { mode: "dbm", causes: Object.fromEntries(WIFI_CAUSES.map(([k]) => [k, true])), rxH: 1.0, congestion: 0, microwaveOn: false };
  let wifiView = { ...WIFI_DEF, ...(saved.wifi || {}), causes: { ...WIFI_DEF.causes, ...(saved.wifi?.causes || {}) } };
  const saveWifi = () => saveUiState(pid, { wifi: wifiView });
  const wifiC = wifiClient();
  cleanup.push(() => wifiC.dispose());
  let wifiScn = null, wifiKey = "", wifiTurn = 0, lastWifi = null;
  const wifiTip = document.createElement("div");
  wifiTip.className = "wifi-tip"; wifiTip.hidden = true; wifiTip.setAttribute("role", "status");
  document.body.append(wifiTip); // 3D 위 다른 패널(주문 칸)보다 위에 뜨게
  cleanup.push(() => wifiTip.remove());
  let tipXY = [0, 0];
  const onTipMove = (e) => { tipXY = [e.clientX, e.clientY]; };
  document.getElementById("viewer").addEventListener("pointermove", onTipMove);
  viewerEl.addEventListener("pointermove", followCatalog);
  hideProbe = () => { probeAt = null; wifiTip.hidden = true; viewer.setWifiProbe(null); };
  // 집이 바뀌었을 때만 Worker에 다시 보낸다 (공유기만 옮기면 그대로)
  const ensureWifiScene = () => {
    const ss = project.scene_state;
    const key = JSON.stringify([room.walls.length, room.objects.map((o) => [o.object_id, o.position, o.yaw_rad]), ss.placements.map((x) => [x.placement_id, x.sku, x.center_xz, x.yaw_rad, x.size_m, x.base_m]),
      ss.hidden_walls, ss.hidden_openings, ss.hidden_objects, ss.wall_materials, ss.object_poses]);
    if (key === wifiKey && wifiScn) return wifiScn;
    wifiKey = key;
    const cats = {};
    for (const x of ss.placements) { const c = prodOf(x.sku)?.category; if (c) cats[x.sku] = c; }
    wifiScn = wifiC.setScene(room, ss, cats);
    return wifiScn;
  };
  const wifiOpts = (preview) => ({ rxH: wifiView.rxH, causes: wifiView.causes, interference: { microwaveOn: wifiView.microwaveOn, congestion: wifiView.congestion },
    cell: preview ? 0.3 : 0.1, preview, bounds: wifiScn.bounds });
  const routerNow = (over) => {
    const r = { ...wifiScn.router, ...(over || {}) };
    if (over?.surfaceY != null) r.h = over.surfaceY + ANTENNA_UP_M;
    return r;
  };
  // 평면도(작은 지도)에는 같은 결과를 그림으로 깐다
  const planHeat = (f, values, mode) => {
    const cv = document.createElement("canvas"); cv.width = f.nx; cv.height = f.ny;
    const g = cv.getContext("2d"), img = g.createImageData(f.nx, f.ny), r = WIFI_RANGES[mode];
    for (let k = 0; k < f.nx * f.ny; k++) {
      const v = values[k], c = mode === "diff" ? diffColorAt(v) : colorAt(mode === "mbps" ? -30 + ((v - r.top) / (r.bottom - r.top)) * -60 : v);
      img.data.set([c[0] * 255, c[1] * 255, c[2] * 255, 150], k * 4);
    }
    g.putImageData(img, 0, 0);
    const clip = wifiScn.outline ? `<clipPath id="wifiClip"><polygon points="${wifiScn.outline.map((p) => p.join(",")).join(" ")}"/></clipPath>` : "";
    return `${clip}<image href="${cv.toDataURL()}" x="${f.origin[0]}" y="${f.origin[1]}" width="${f.nx * f.cell}" height="${f.ny * f.cell}" preserveAspectRatio="none"${clip ? ' clip-path="url(#wifiClip)"' : ""}/>`;
  };
  const routerSym = (xz, yaw) => {
    const ants = [-0.1, -0.045, 0.045, 0.1].map((x) => `M${x} 0.06v0.05`).join("");
    return `<g class="router-sym" transform="translate(${xz[0]} ${xz[1]}) rotate(${(-(yaw ?? 0) * 180) / Math.PI})"><rect x="-0.1305" y="-0.0672" width="0.261" height="0.1345" rx="0.012"/><path d="${ants}" style="stroke-width:0.018px;stroke-linecap:round"/></g>`;
  };
  // preview: 끄는 중 (굵게 빨리), over: {xz, surfaceY} 아직 저장 안 한 자리
  const runWifi = async (preview = false, over = null) => {
    const box = resOf("wifi");
    if (!box) return;
    const rt = project.scene_state.router;
    if (!rt && !over) { setOverlay("wifi", ""); viewer.setRouter(null); viewer.setWifiHeat(null); box.innerHTML = ""; return; }
    ensureWifiScene();
    if (!wifiScn.router && !over) return;
    const turn = ++wifiTurn, mode = wifiView.mode;
    const router = over && !wifiScn.router ? { xz: over.xz, h: (over.surfaceY ?? 0) + ANTENNA_UP_M, band } : routerNow(over);
    if (mode === "diff") router.band = "5";
    const f = await wifiC.field(router, wifiOpts(preview), mode === "diff" ? "2.4" : null);
    if (!f || turn !== wifiTurn || !simOn("wifi") || !box.isConnected) return;
    const values = mode === "dbm" ? f.rssi : mode === "mbps" ? f.mbps.map(mbpsValue) : f.rssi.map((v, k) => v - f.alt[k]);
    const r = WIFI_RANGES[mode];
    const labels = preview ? [] : contourLabels(values, f.nx, f.ny, f.origin, f.cell, r.bold, { inside: wifiScn.inside }).map((l) => ({ xz: l.xz, text: wifiLabel(mode, l.level) }));
    viewer.setWifiHeat(f, values, { outline: wifiScn.outline, bounds: wifiScn.bounds, range: r, mode, opacity: simOn("daylight") ? 0.5 : 0.62, labels });
    if (preview) return;
    lastWifi = { f, router };
    setOverlay("wifi", "", planHeat(f, values, mode) + (rt ? routerSym(rt.center_xz, rt.yaw_rad) : ""));
    if (rt) viewer.setRouter(rt);
    const s = wifiSummary(f, wifiC.sc, wifiScn.walls, wifiScn.inside);
    box.innerHTML = `${wifiLegend(mode)}${wifiSumHtml(s, HOVERS)}
      <div class="sim-row wifi-row">
        <div class="seg3" role="group" aria-label="무엇을 볼까요">${WIFI_MODES.map(([k, t]) => `<button data-wmode="${k}" class="${mode === k ? "on" : ""}" aria-pressed="${mode === k}">${t}</button>`).join("")}</div>
        <button class="small ghost" id="wifiBest">좋은 자리 3곳</button>
      </div>
      ${wifiSpots.length ? `<div class="wifi-spots" role="group" aria-label="추천 자리">${wifiSpots.map((p, i) => `<button class="small ghost" data-spot="${i}">${i + 1}번 자리 · ${Math.round(p.share * 100)}%</button>`).join("")}</div>` : ""}
      <details class="wifi-more" id="wifiMore"${wifiMoreOpen ? " open" : ""}><summary>왜 약한지 · 설정</summary>
        <p class="sim-note">원인을 하나씩 꺼 보면 그게 얼마나 영향을 주는지 바로 보여요. 바닥에 마우스를 올리면 그 자리 이유가 나와요.</p>
        <div class="chips wifi-causes" role="group" aria-label="계산에 넣을 원인">${WIFI_CAUSES.map(([k, t]) => `<button class="chip ${wifiView.causes[k] ? "on" : ""}" data-cause="${k}" aria-pressed="${!!wifiView.causes[k]}">${t}</button>`).join("")}</div>
        <div class="wifi-set">
          <label>공유기 둔 곳<span class="seg3 sm" role="group">${Object.entries(ENCLOSURE).map(([k, v]) => `<button data-encl="${k}" class="${(rt?.enclosure || "open") === k ? "on" : ""}">${v.ko}</button>`).join("")}</span></label>
          <label>채널 폭<span class="seg3 sm" role="group">${WIDTHS_MHZ.map((w) => `<button data-width="${w}" class="${(rt?.channel_mhz || DEFAULT_WIDTH_MHZ[band]) === w ? "on" : ""}">${w}</button>`).join("")}</span></label>
          <label>휴대폰 높이 <output>${wifiView.rxH.toFixed(1)} m</output><input type="range" id="wRx" min="0.3" max="1.8" step="0.1" value="${wifiView.rxH}"></label>
          <label>이웃 와이파이 붐빔 <output>${wifiView.congestion ? `+${wifiView.congestion} dB` : "없음"}</output><input type="range" id="wBusy" min="0" max="10" step="1" value="${wifiView.congestion}"></label>
          <label class="wifi-mw"><span>전자레인지 켜 보기</span>${wifiScn.input.objects.some((o) => o.kind === "microwave") ? `<button class="simsw ${wifiView.microwaveOn ? "on" : ""}" id="wMw" role="switch" aria-checked="${wifiView.microwaveOn}"><span class="sw-track" aria-hidden="true"><i></i></span></button>` : `<span class="muted">전자레인지를 놓으면 켜 볼 수 있어요</span>`}</label>
          <button class="small ghost" id="wWall" aria-pressed="${wallMatPick}">${wallMatPick ? "바꿀 벽을 누르세요" : "벽 재질 바꾸기"}</button>
        </div>
        <p class="sim-note">공간 평균값이라 실제와 ±6 dB쯤 다를 수 있어요. 순간 흔들림·습도·문 여닫음은 넣지 않았어요. 벽 재질은 고르지 않으면 바깥벽 철근콘크리트, 안쪽 벽 콘크리트로 봐요.</p>
      </details>`;
    bindWifiPanel(box);
  };
  let wifiMoreOpen = false;
  const bindWifiPanel = (box) => {
    const more = box.querySelector("#wifiMore");
    if (more) more.ontoggle = () => { wifiMoreOpen = more.open; };
    box.querySelectorAll("[data-wmode]").forEach((b) => (b.onclick = () => { wifiView.mode = b.dataset.wmode; saveWifi(); guard(runWifi)(); }));
    box.querySelectorAll("[data-cause]").forEach((b) => (b.onclick = () => { wifiView.causes[b.dataset.cause] = !wifiView.causes[b.dataset.cause]; saveWifi(); hideProbe(); guard(runWifi)(); }));
    const setRt = guard(async (extra) => { const rt = project.scene_state.router; project = await put(`/api/projects/${pid}/router`, { center_xz: rt.center_xz, yaw_rad: rt.yaw_rad, band, ...extra }); wifiKey = ""; await runWifi(); });
    box.querySelectorAll("[data-encl]").forEach((b) => (b.onclick = () => setRt({ enclosure: b.dataset.encl })));
    box.querySelectorAll("[data-width]").forEach((b) => (b.onclick = () => setRt({ channel_mhz: +b.dataset.width })));
    const slide = (id, key, fmt) => {
      const el = box.querySelector(id);
      if (!el) return;
      el.oninput = () => { wifiView[key] = +el.value; el.previousElementSibling.textContent = fmt(+el.value); guard(runWifi)(true); };
      el.onchange = () => { saveWifi(); guard(runWifi)(); };
    };
    slide("#wRx", "rxH", (v) => `${v.toFixed(1)} m`);
    slide("#wBusy", "congestion", (v) => (v ? `+${v} dB` : "없음"));
    const mw = box.querySelector("#wMw");
    if (mw) mw.onclick = () => { wifiView.microwaveOn = !wifiView.microwaveOn; saveWifi(); if (wifiView.microwaveOn && band !== "2.4") toast("전자레인지 잡음은 2.4 GHz에만 영향을 줘요"); guard(runWifi)(); };
    box.querySelector("#wWall").onclick = () => setWallMatPick(!wallMatPick);
    box.querySelector("#wifiBest").onclick = guard(async () => {
      const b = box.querySelector("#wifiBest"); b.disabled = true; b.textContent = "찾는 중…";
      wifiSpots = await wifiC.best(routerNow(), { ...wifiOpts(false), bounds: wifiScn.bounds, inside: wifiScn.inside });
      viewer.setWifiPins(wifiSpots.map((p, i) => ({ xz: p.xz, text: `${i + 1} · ${Math.round(p.share * 100)}%` })));
      await runWifi();
    });
    box.querySelectorAll("[data-spot]").forEach((b) => (b.onclick = guard(async () => {
      const p = wifiSpots[+b.dataset.spot];
      project = await put(`/api/projects/${pid}/router`, { center_xz: p.xz, band });
      wifiSpots = []; viewer.setWifiPins([]);
      await runWifi();
    })));
  };
  const setWallMatPick = (on) => {
    if (on && measuring) setMeasuring(false);
    wallMatPick = on;
    viewer.setWallPick(on);
    setHint(on ? "재질을 바꿀 벽을 3D에서 누르세요 · Esc 취소" : undefined);
    const b = document.getElementById("wWall");
    if (b) { b.textContent = on ? "바꿀 벽을 누르세요" : "벽 재질 바꾸기"; b.setAttribute("aria-pressed", on); }
  };
  // 벽을 누르면 그 자리에 재질 고르기
  const chooseWallMat = (wid) => {
    setWallMatPick(false);
    const box = resOf("wifi");
    if (!box) return;
    const cur = wifiScn?.walls.find((w) => w.id === wid);
    box.querySelector(".wifi-wallpick")?.remove();
    const el = document.createElement("div");
    el.className = "wifi-wallpick";
    el.innerHTML = `<p class="sim-line">이 벽은 <b>${esc(WIFI_MATERIALS[cur?.material]?.ko || "콘크리트 벽")}</b>${cur?.guessed ? "으로 보고 있어요 (추정)" : "이에요"}. 실제 재질을 골라 주세요</p>
      <div class="chips">${WIFI_WALL_CHOICES.map((k) => `<button class="chip ${cur?.material === k && !cur?.guessed ? "on" : ""}" data-mat="${k}">${WIFI_MATERIALS[k].ko.replace(/ 벽$/, "")}</button>`).join("")}${cur && !cur.guessed ? `<button class="chip" data-mat="">모름</button>` : ""}</div>`;
    box.prepend(el);
    el.querySelectorAll("[data-mat]").forEach((b) => (b.onclick = guard(async () => {
      project = await put(`/api/projects/${pid}/walls/${wid}/material`, { material: b.dataset.mat || null });
      await runWifi();
    })));
  };
  // 커서 탐침: 그 점까지 직접 경로 + 가장 센 반사·회절 1~2개를 3D 선으로, 지나간 벽·가구에 배지, 옆에 막대
  probeWifi = (p) => {
    if (!simOn("wifi") || !project.scene_state.router || !wifiScn?.router || armed || armedRouter || armedStart || wallMatPick || viewer.held() || mode !== "move") { if (probeAt) hideProbe(); return; }
    probeAt = p;
    if (probeRaf) return;
    probeRaf = requestAnimationFrame(() => {
      probeRaf = 0;
      if (!probeAt) return;
      const router = routerNow(), opts = wifiOpts(false);
      const t = wifiC.probe(router, probeAt, opts);
      if (!t) return;
      const extra = t.paths.slice(1).filter((x) => x.db > t.rssi - 15).slice(0, 2);
      viewer.setWifiProbe({ paths: [t.paths[0], ...extra], badges: wifiBadges(t), at: [probeAt[0], 0, probeAt[1]] });
      wifiTip.innerHTML = wifiProbeHtml(t, { tx: 20, band: router.band, width: router.width || DEFAULT_WIDTH_MHZ[router.band] });
      wifiTip.hidden = false;
      const w = wifiTip.offsetWidth, h = wifiTip.offsetHeight, W = innerWidth, H = innerHeight;
      let x = tipXY[0] + 18, y = tipXY[1] + 18;
      if (x + w > W - 8) x = tipXY[0] - w - 18;
      if (y + h > H - 8) y = Math.max(8, tipXY[1] - h - 18);
      wifiTip.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    });
  };
  const wifiCtl = async () => {
    const ctl = ctlOf("wifi");
    if (!ctl) return;
    if (project.scene_state.router?.band) band = project.scene_state.router.band;
    const BANDS = [["5", "빠름"], ["2.4", "멀리"], ["6", "최신"]];
    ctl.innerHTML = `
      <div class="sim-row">
        <div class="seg3 band" role="group" aria-label="공유기 주파수">${BANDS.map(([k, t]) => `<button data-band="${k}" class="${band === k ? "on" : ""}" aria-pressed="${band === k}">${k} GHz <span class="n">${t}</span></button>`).join("")}</div>
        <button class="small ghost${armedRouter ? " on" : ""}" id="putRouter" aria-pressed="${armedRouter}">${project.scene_state.router ? "공유기 옮기기" : "공유기 놓기"}</button>
      </div>`;
    if (armedRouter !== routerHint) { routerHint = armedRouter; setHint(armedRouter ? "놓을 자리를 눌러 주세요" : undefined); }
    document.querySelectorAll("[data-band]").forEach((b) => (b.onclick = guard(async () => {
      band = b.dataset.band;
      const rt = project.scene_state.router;
      if (rt) { project = await put(`/api/projects/${pid}/router`, { center_xz: rt.center_xz, yaw_rad: rt.yaw_rad, band }); wifiKey = ""; }
      wifiCtl();
    })));
    document.getElementById("putRouter").onclick = () => {
      armedRouter = !armedRouter;
      if (!armedRouter) viewer.routerFollow(null);
      else if (armedStart) { armedStart = false; viewer.personFollow(null); if (simOn("flow")) flowCtl(); } // 손에는 하나만 든다
      armed = null; mode = "move"; syncMode(); hideProbe(); wifiCtl();
    };
    if (armedRouter) { armed = null; mode = "move"; syncMode(); }
    await runWifi();
  };
  // ---- 가구 치우기: 버튼을 켜고 가구나 창문에 마우스를 올리면 그것에만 ✕가 뜬다. 누르면 치운다 ----
  // (터치 화면은 올려 둘 마우스가 없어서 전부 띄운다)
  const X_SVG = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>`;
  const furnBtn = document.getElementById("furn"), furnX = document.getElementById("furnX"), furnAll = document.getElementById("furnAll");
  const HOVERS = globalThis.matchMedia?.("(hover: hover)").matches ?? true, X_LINGER_MS = 700;
  let furnShown = [], furnHot = null, furnCool = 0;
  const winTop = (op) => {
    const w = room.walls.find((x) => x.wall_id === op.wall_id);
    if (!w) return null;
    const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) || 1, u = (op.offset_m + op.width_m / 2) / L;
    return [w.start[0] + (w.end[0] - w.start[0]) * u, op.sill_m + op.height_m, w.start[1] + (w.end[1] - w.start[1]) * u];
  };
  // 치울 수 있는 놓은 가구: 가구·수납·소품 (서버 GroupMixin._clearable과 같게). 벽·문·창·파티션, 맞춤장 세트, 가전에 딸린 장, 고정한 것은 빼고
  const CLEAR_GROUPS = new Set(["furniture", "storage", "decor"]);
  const clearablePl = (x) => isDecor(x.sku) && CLEAR_GROUPS.has(decorOf(x.sku)?.group) && !isLocked(x.placement_id) && !x.cab && !x.run && !x.host_of && !x.in_cab && x.size_m;
  const clearables = () => {
    const gone = project.scene_state.hidden_objects || [], shut = project.scene_state.hidden_openings || [];
    return [...room.objects.filter((o) => !gone.includes(o.object_id)).map((o) => ({ type: "object", id: o.object_id, top: [o.position[0], o.position[1] * 2, o.position[2]] })),
      ...project.scene_state.placements.filter(clearablePl).map((x) => ({ type: "placement", id: x.placement_id, top: [x.center_xz[0], (x.base_m || 0) + x.size_m[1], x.center_xz[1]] })),
      ...room.openings.filter((o) => o.type === "window" && !shut.includes(o.opening_id)).map((o) => ({ type: "window", id: o.opening_id, top: winTop(o) })).filter((x) => x.top)];
  };
  const coolDown = () => { clearTimeout(furnCool); furnCool = setTimeout(() => { furnHot = null; drawFurnX(); }, X_LINGER_MS); };
  function drawFurnX() {
    const all = furnPick ? clearables() : [];
    if (furnHot && !all.some((x) => x.id === furnHot.id)) furnHot = null;
    furnShown = HOVERS ? (furnHot ? [all.find((x) => x.id === furnHot.id)] : []) : all;
    furnX.innerHTML = furnShown.map((x) => { const t = x.type === "window" ? "창문 없애기" : "가구 치우기";
      return `<button class="flow-x soft" data-id="${esc(x.id)}" data-type="${x.type}" title="${t}" aria-label="${t}">${X_SVG}</button>`; }).join("");
    furnX.querySelectorAll("button").forEach((b) => {
      b.onmouseenter = () => clearTimeout(furnCool);
      b.onmouseleave = coolDown;
      b.onclick = guard(async (e) => {
        e.stopPropagation();
        b.disabled = true;
        const id = b.dataset.id, win = b.dataset.type === "window";
        if (b.dataset.type === "placement") { // 놓은 가구는 뺀다 (되돌리기로 다시 놓인다)
          rememberRemoval(id);
          await api(`/api/projects/${pid}/placements/${id}`, { method: "DELETE" });
          if (selPl === id) selPl = null;
          multi.delete(id);
          furnHot = null;
          await refresh(true);
          return;
        }
        remember({ kind: win ? "winShow" : "objShow", id });
        await put(`/api/projects/${pid}/${win ? "openings" : "objects"}/${id}/hidden`, { hidden: true });
        if (selObj === id) selObj = null;
        furnHot = null;
        await refresh(true);
        if (win) toast("창문을 없앴어요. 되돌리기로 다시 살릴 수 있어요");
      });
    });
    // 모두 치우기: 스캔 가구 + 놓은 가구를 한 번에 (가전·벽·문·창은 남긴다). 되돌리기 한 번이면 그대로 돌아온다
    // 서버와 같게: 고정한 것, LG 가전이 올라앉은 장·스캔 가구는 모두 치우기에서 빠진다
    const hosts = new Set(project.scene_state.placements.filter((x) => x.on && !isDecor(x.sku)).map((x) => x.on));
    const stash = (project.scene_state.cleared || []).at(-1), left = all.some((x) => x.type !== "window" && !hosts.has(x.id) && !isLocked(x.id));
    furnAll.hidden = !furnPick || studio.dataset.view !== "3d" || (!left && !stash);
    furnAll.textContent = left ? "모두 치우기" : "모두 되돌리기";
    furnAll.onclick = guard(async () => {
      furnAll.disabled = true;
      try {
        if (left) {
          const r = await post(`/api/projects/${pid}/furniture/clear`, {});
          remember({ kind: "furnClear", token: r.cleared.token });
          if (selPl && !r.scene_state?.placements?.some((q) => q.placement_id === selPl)) selPl = null;
          selObj = null; multi = new Set();
          toast(`가구 ${r.cleared.placements + r.cleared.objects}개를 치웠어요. 가전과 벽·문·창은 그대로예요 · 되돌리기로 한 번에 돌아와요`);
        } else {
          await post(`/api/projects/${pid}/furniture/restore`, { token: stash.token });
          remember({ kind: "furnReclear" });
          toast("치운 가구를 다시 놓았어요");
        }
        await refresh(true);
      } finally { furnAll.disabled = false; }
    });
    trackFurnX();
  }
  furnHover = (h) => {
    if (!h) { if (furnHot) coolDown(); return; }
    clearTimeout(furnCool);
    if (furnHot?.id === h.id) return;
    furnHot = h;
    drawFurnX();
  };
  furnBtn.onclick = () => {
    furnPick = !furnPick; furnHot = null;
    furnBtn.classList.toggle("on", furnPick); furnBtn.setAttribute("aria-pressed", furnPick);
    if (furnPick && HOVERS) toast("치울 가구나 창문에 마우스를 올리면 ✕가 떠요 · 한 번에 비우려면 '모두 치우기'");
    drawFurnX();
  };
  trackFurnX = () => {
    if (!furnShown.length) return;
    const r = canvasEl.getBoundingClientRect();
    furnShown.forEach((x, i) => {
      const b = furnX.children[i];
      if (!b) return;
      const [sx, sy] = viewer.toScreen([x.top[0], x.top[2]], x.top[1]);
      b.style.transform = `translate(${Math.round(sx - r.left)}px, ${Math.round(sy - r.top)}px)`;
    });
  };

  // ---- 살아 보기: 동선 ----
  // 처음에 "어디서 출발할까요?"를 묻고, 마우스를 따라오는 사람을 놓은 자리에서 가전 앞까지 걸어 본다.
  // 길이 막혀 못 가는 제품에는 3D에 ✕가 뜨고, 누르면 그 제품을 뺀다. 싱크대는 가구(수납)에서 놓는다.
  armedStart = false; flowBlocked = [];
  leaveProbe = () => { hideProbe(); if (armed) ghost(null); if (armedRouter) viewer.routerFollow(null); if (armedStart) viewer.personFollow(null); };
  const flowX = document.getElementById("flowX");
  const clearFlowX = () => { flowBlocked = []; flowX.innerHTML = ""; };
  const drawFlowX = (ids) => {
    flowBlocked = ids.map((id) => project.scene_state.placements.find((x) => x.placement_id === id)).filter(Boolean);
    flowX.innerHTML = flowBlocked.map((x) => `<button class="flow-x" data-id="${esc(x.placement_id)}" title="길이 막혀 못 가요. 누르면 빼요" aria-label="${esc(nameOf(x.sku))} 빼기"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>`).join("");
    flowX.querySelectorAll(".flow-x").forEach((b) => (b.onclick = guard(async (e) => {
      e.stopPropagation();
      const id = b.dataset.id;
      b.disabled = true;
      rememberRemoval(id);
      await api(`/api/projects/${pid}/placements/${id}`, { method: "DELETE" });
      if (selPl === id) selPl = null;
      toast("길을 막던 제품을 뺐어요 · 되돌리기로 다시 놓을 수 있어요");
      await refresh(true);
    })));
  };
  // ✕는 제품 오른쪽 위 모서리를 따라다닌다 (매 프레임, trackAct에서 부른다)
  trackFlowX = () => {
    if (!flowBlocked.length) return;
    const r = canvasEl.getBoundingClientRect();
    flowBlocked.forEach((x, i) => {
      const b = flowX.children[i];
      if (!b) return;
      const [w, h] = x.size_m, u = x.yaw_rad - Math.PI / 2, top = (x.base_m || 0) + h;
      const ends = [1, -1].map((k) => viewer.toScreen([x.center_xz[0] + Math.cos(u) * k * w / 2, x.center_xz[1] + Math.sin(u) * k * w / 2], top));
      const [sx, sy] = ends[0][0] >= ends[1][0] ? ends[0] : ends[1];
      b.style.transform = `translate(${Math.round(sx - r.left)}px, ${Math.round(sy - r.top)}px)`;
    });
  };
  const runFlow = async () => {
    const box = resOf("flow");
    if (!box) return;
    if (armedStart || !project.scene_state.marks?.start) { setOverlay("flow", ""); viewer.setWalkers([]); clearFlowX(); box.innerHTML = ""; return; }
    const f = await api(`/api/projects/${pid}/sim/flow`);
    if (!simOn("flow") || armedStart || !box.isConnected) return;
    // 사람은 한 명: 가전마다 차례로 걸어가고, 바닥에는 지금 걷는 길 하나만 그린다 (여러 길이 겹치면 지저분하다)
    const legs = [], paths = [], blocked = [];
    const lw = pv.sw(2);
    for (const [k, r] of Object.entries(f.routes)) {
      if (!r.reachable) { if (k !== "sink") blocked.push(k); continue; }
      paths.push(r.path);
      const one = [`<polyline class="route" points="${r.path.map((p) => p.join(",")).join(" ")}" style="stroke-width:${lw}px;stroke-dasharray:${pv.sw(6)} ${pv.sw(5)}"/>`];
      // 좁은 곳: 바닥에 얇은 빨간 고리 (0.9 m보다 좁음)
      for (const n of r.narrow) one.push(`<circle class="narrow" cx="${n[0]}" cy="${n[1]}" r="0.18" style="stroke-width:0.03px"/>`);
      legs.push({ svg: one.join(""), name: CATEGORY[f.cats?.[k]] || f.names?.[k] || "" });
    }
    const dot = f.start ? `<circle class="start-dot" cx="${f.start[0]}" cy="${f.start[1]}" r="0.16"/>` : "";
    const showLeg = (i) => {
      if (!simOn("flow") || armedStart) return;
      setOverlay("flow", (legs[i]?.svg || "") + dot);
      const now = document.getElementById("flowNow");
      if (now && legs[i]?.name) now.textContent = `${legs[i].name} 앞까지 걸어가요`;
    };
    showLeg(0);
    viewer.setWalkers(paths, showLeg); // 실제 크기(170 cm) 사람 한 명이 출발 자리에서 가전 앞까지 차례로 걷는다
    drawFlowX(blocked);
    box.innerHTML = Object.keys(f.routes).length ? "" : `<p class="sim-line">가전을 놓으면 출발 자리에서 걸어가 볼게요.</p>`;
  };
  const flowCtl = async () => {
    const hasStart = !!project.scene_state.marks?.start, ctl = ctlOf("flow");
    if (!ctl) return;
    if (!hasStart && !armedRouter) armedStart = true; // 처음이면 바로 묻는다 (공유기를 들고 있으면 그것부터)
    ctl.innerHTML = `
      <div class="sim-row">
        ${armedStart ? `<p class="sim-ask"><b>어디서 출발할까요?</b><span>사람을 놓을 자리를 눌러 주세요</span></p>${hasStart ? `<button class="small ghost" id="reStart">취소</button>` : ""}`
          : `<p class="sim-ask"><span id="flowNow">${hasStart ? "출발 자리에서 가전 앞까지 걸어 봐요" : "사람이 출발할 자리를 정해 주세요"}</span></p><button class="small ghost" id="reStart">${hasStart ? "출발 자리 바꾸기" : "출발 자리 놓기"}</button>`}
      </div>`;
    const re = document.getElementById("reStart");
    if (re) re.onclick = () => {
      armedStart = !armedStart;
      if (!armedStart) viewer.personFollow(null);
      else if (armedRouter) { armedRouter = false; viewer.routerFollow(null); if (simOn("wifi")) wifiCtl(); } // 손에는 하나만 든다
      flowCtl();
    };
    if (armedStart) { armed = null; mode = "move"; syncMode(); if (lastHover) viewer.personFollow(lastHover); }
    await runFlow();
  };
  // 와이파이를 켰는데 공유기가 아직 없으면 바로 놓을 수 있게 마우스에 붙인다
  const SIMS = { daylight: daylightCtl, wifi: () => { if (!project.scene_state.router && !armedStart) armedRouter = true; return wifiCtl(); }, flow: flowCtl };
  const showSim = guard(async () => {
    document.querySelectorAll("[data-sim]").forEach((x) => { const on = simOn(x.dataset.sim); x.classList.toggle("on", on); x.setAttribute("aria-checked", on); });
    if (!simOn("daylight")) viewer.setSun(null); // 채광이 아니면 보기 좋은 기본 해
    if (!simOn("wifi")) { viewer.setRouter(null); viewer.setWifiHeat(null); hideProbe(); wifiSpots = []; if (wallMatPick) setWallMatPick(false); setOverlay("wifi", ""); if (armedRouter) { armedRouter = false; viewer.routerFollow(null); } if (routerHint) { routerHint = false; setHint(); } }
    if (!simOn("flow")) { viewer.setWalkers([]); viewer.personFollow(null); armedStart = false; clearFlowX(); setOverlay("flow", ""); }
    // 켠 것마다 한 칸씩, 늘 같은 순서로 쌓는다. 이미 있는 칸은 그대로 둔다 (적던 주소가 지워지지 않게)
    const box = document.getElementById("simctl");
    const active = SIM_ORDER.filter(simOn);
    [...box.children].forEach((el) => { if (!simOn(el.dataset.sec)) el.remove(); });
    const fresh = [];
    active.forEach((k, i) => {
      let el = secOf(k);
      if (!el) {
        el = document.createElement("section");
        el.className = "sim-sec"; el.dataset.sec = k;
        el.innerHTML = `<h4>${SIM_KO[k]}</h4><div class="sim-ctl"></div><div class="sim-res"></div>`;
        fresh.push(k);
      }
      if (box.children[i] !== el) box.insertBefore(el, box.children[i] || null);
    });
    box.classList.toggle("many", active.length > 1);
    draw();
    for (const k of fresh) await SIMS[k]();
    if (simOn("wifi") && !fresh.includes("wifi")) await runWifi(); // 채광을 켜고 끄면 색 농도가 달라진다
  });
  document.querySelectorAll("[data-sim]").forEach((b) => (b.onclick = () => { const k = b.dataset.sim; if (simOn(k)) sims.delete(k); else sims.add(k); saveSims(); showSim(); }));
  let lastSceneKey = null;
  const refresh = (force = false) => { // 차례(chain)는 위 onMade 앞에서 선언. 한 번에 하나씩 다시 읽는다
    if (force) document.dispatchEvent(new Event("lgb:changed")); // 저장 표시: 다음 자동 저장 전까지 '저장 안 된 변경'
    return (chain = chain.catch((e) => console.error("다시 읽기 실패", e)).then(() => load(force)));
  };
  const load = async (force) => {
    if (drag || drag3d || runEd || lightRealState || laundryRealState || curtains?.busy() || spaceHold) return; // 미리보기 중에는 저장된 장면으로 덮지 않는다
    const seen = editSeq;
    const v = (await api(`/api/projects/${pid}/version`)).version;
    if (!force && v === version) return;
    const got = await Promise.all([api(`/api/projects/${pid}`), api(`/api/projects/${pid}/room`), api(`/api/projects/${pid}/zones`),
      api(`/api/projects/${pid}/rooms`).catch(() => ({ rooms: [], sides: {} })), api(`/api/projects/${pid}/home`).catch(() => null),
      api(`/api/projects/${pid}/floorplan/compare`).catch(() => null), api(`/api/projects/${pid}/closets`).catch(() => null)]);
    if (seen !== editSeq || closetSaving || drag || drag3d || runEd || lightRealState || laundryRealState || curtains?.busy() || inlineAppliances?.state().saving || (spaceHold && !force)) return; // await 동안 시작한 편집·미리보기는 덮지 않는다
    if (!studio.isConnected) return; // 화면을 떠난 뒤 늦게 온 응답은 그리지 않는다
    if (mainPreview && v !== project?.version) clearMainPreview();
    version = v;
    [project, room, zones, ROOMS, homeInfo, dims] = got;
    const restored = project.placed_catalog || [];
    for (const item of restored) placedCatalog.set(item.product.sku, item);
    if (restored.length) setProductSurfaces(restored.map(item => item.product));
    // 하우니 가구 제안을 적용한 뒤 새로 고쳤고 그 사이 저장된 것이 없으면 되돌리기 한 번을 그대로 내준다 (서버 asm_undo_at = 그때 저장 번호)
    if (!undoStack.length && project.scene_state?.asm_history?.past?.length && project.scene_state.asm_undo_at === project.version) { undoStack.push({ kind: "asmUndo" }); syncUndo(); }
    closets = got[6]?.closets || closets;
    viewer.setClosets(closets);
    setOutline(room.outline); // 벽 옮기기는 집의 처음 바깥 테두리까지만
    refreshDesignRecommendations();
    inlineAppliances?.sync(applianceSelection(homeInfo?.profile,project.scene_state?.kitchen_assembly));
    lighting?.refreshContext();
    curtains?.refresh(); // 창 목록(커튼 있음·크기)과 고른 커튼 상태(열림·이슈)를 새 장면으로 다시 그린다
    if(!appliancePickPromise)renderDecorLib();
    viewer.setTurn(viewTurnDeg(project, room)); // 스캔 + 도면 집: 3D 첫 시점도 올린 도면 방향으로
    viewer.setHomeMarks(homeMarks(homeInfo));
    // 창은 한 번에 하나만 (지예 고객 점검, 2026-12-04): 도면 맞추기 → 첫 맞추기 안내 → 둘러보기 안내 차례로
    const fpAt = project.floorplan?.uploaded_at;
    const needFit = !!(project.floorplan?.place && fpAt && uiState(pid).planFitAsked !== fpAt);
    if (!needFit && !popupOpen()) renderGuide(); // 새로 만든 집: 벽 수정 → 영역·설비 안내 카드
    if (selPl && !project.scene_state.placements.some((q) => q.placement_id === selPl)) selPl = null;
    const n = project.scene_state.placements.length;
    document.getElementById("sub").textContent = n ? `놓은 제품 ${n}개` : "제품을 골라 우리 집에 놓아 보세요";
    draw();
    if (walking) { viewer.setWalk(walkWorld()); loadStops(); } // 옮긴 제품·치운 가구로 충돌과 들를 곳을 다시
    if (simOn("daylight") && resOf("daylight")) guard(runDaylight)();
    if (simOn("wifi") && resOf("wifi")) guard(runWifi)();
    if (simOn("flow") && resOf("flow")) guard(runFlow)();
    renderInspector();
    renderPlacements();
    renderFinishes();
    scheduleSuggest();
    checkMeasure();
    checkUtility();
    floorplanBox(document.getElementById("fpBox"), pid, project, () => refresh(true));
    document.getElementById("planFitBtn").hidden = !project.floorplan?.place;
    // 도면을 처음 붙인 집: 스캔 평면을 도면 위에 놓는 화면을 한 번 바로 연다 (찾은 자리 확인, 못 찾았으면 직접 놓기)
    if (needFit && !popupOpen()) { // 다른 창이 떠 있으면 그 창이 닫힌 뒤 다시 읽을 때 연다
      saveUiState(pid, { planFitAsked: fpAt });
      guard(() => openPlanFit(pid, () => refresh(true), { onClose: afterPopup }))();
    }
    renderMeasured();
    renderPlanDiff(document.getElementById("diffBar"), { pid, project, room, viewer, put, refresh: () => refresh(true), toast });
    // glb(벽·가구·색)는 바뀌었을 때만 다시 받는다. 놓은 제품은 화면에서 직접 그린다.
    const sceneKey = JSON.stringify([project.scene_state.materials, project.scene_state.finish, project.scene_state.finish_ids, project.scene_state.room_finishes, project.scene_state.room_floors, project.scene_state.wall_colors, ROOMS.sides, ROOMS.zone_sides, (zones || []).map((z) => [z.zone_id, z.polygon_m]), FIN.length, project.scene_state.hidden_objects, project.scene_state.hidden_walls, project.scene_state.hidden_openings, project.scene_state.object_colors, project.scene_state.object_part_colors, project.scene_state.object_poses, ROOMS.bath_sinks, room.walls.map((w) => [w.measured, w.start, w.end, w.scanned?.height_m, w.thickness_m]), room.openings]); // 도면으로 벽선·높이·문·창만 바뀌어도 3D를 다시 그린다
    if (sceneKey !== lastSceneKey) { lastSceneKey = sceneKey; viewer.setObjects(room.objects, project.scene_state.object_colors, project.scene_state.object_part_colors, objectLooks(room.objects, ROOMS.bath_sinks)); viewer.setFinishes(finishSet()); viewer.load(apiUrl(`/api/projects/${pid}/files/scene.glb`)); }
    document.getElementById("hud").textContent = `빈 곳 끌기 회전 · 휠 확대 · 휠 누르고 끌기 이동 · 누르면 고르기 · WASD 카메라 · ${project.scene.engine === "blender" ? "Blender 장면" : "스캔 치수 장면"}`;
  };
  setHint();
  setLibTab(libTab);
  openingDoors = mountDoors({pid,viewer,project:()=>project,room:()=>room,refresh,draw,renderInspector,
    labelOf:x=>x.placement_id ? nameOf(x.sku) : `스캔 가구 (${x.category || x.object_id})`,
    closed:()=>renderAct()});
  try { await refresh(true);finishDesignReady(!!project&&!!room&&studio.isConnected); }
  catch (e) {
    finishDesignReady(false);
    // 지워졌거나 잘못된 주소: 기억해 둔 집도 지우고 새로 올리게 한다
    if (e.status === 404) {
      forgetHome(pid);
      $app.innerHTML = `<div class="panel"><h1>집을 찾을 수 없어요</h1><p class="sub">${esc(pid)} 프로젝트가 서버에 없습니다. 서버의 저장 폴더(STORAGE_DIR)가 바뀌었거나 지워졌을 수 있어요.</p><a class="btn" href="#/new">새로 스캔 올리기</a></div>`;
      return;
    }
    if (project) toast(e.message, true); // 집 자료는 받았고 그리다 막힘: 보이는 화면은 그대로 둔다
    else { // 집 자료를 못 받음: '불러오는 중…' 빈 화면 대신 까닭과 할 일. 다시 시도는 새로 고침 없이 이 화면을 다시 연다
      const f = loadFailInfo(e);
      $app.innerHTML = `<div class="panel"><h1>${esc(f.title)}</h1><p class="sub">${esc(f.reason)}</p>${f.retry ? '<button class="btn" id="retryLoad">다시 시도</button> ' : ""}<a class="btn ghost" href="#/new">시작 페이지로</a></div>`;
      const retry = document.getElementById("retryLoad");
      if (retry) retry.onclick = () => window.dispatchEvent(new HashChangeEvent("hashchange"));
      return;
    }
  }
  if (!studio.isConnected) return; // 집을 불러오는 동안 다른 화면으로 갔다: 사라진 편집기에 단추·2초 새로 읽기를 달지 않는다
  if (project) {
    lighting=mountLighting(document.getElementById('lightingLib'),{
      pid,api,toast,getScene:()=>project.scene_state,editCeiling:()=>openCeilEdit(),
      onModels:rows=>{lightModels=rows;draw();},onPlace:k=>{decorPick=k;saveUiState(pid,{decorPick:k});renderDecorLib();},restore:()=>{restoreLightPreview();viewer.setCeilingLights(project.scene_state.ceiling_lights||[],lightModels);}, // 끌다 놓은 자리가 안 되면 제자리로
      onSelect:id=>{selectedLightId=id;selPl=null;selObj=null;multi=new Set();draw();renderInspector();},
      // 조명도 다른 제품처럼 마우스를 따라오다 누른 자리에 놓인다 (12-21 지예). Esc·오른쪽 클릭 취소
      arm:(fn,o={})=>{if(!cancelCatalog())return;openingDoors?.close();curtains?.select(null);arm(null);viewer.cancelHold();lightArm=fn;lightHover=o.hover||null;lightPlane=o.plane_m??null;lightHint=o.hint||'조명을 놓을 곳을 누르세요 · Esc 취소';setHint(lightHint);},
      disarm:()=>{lightArm=null;lightHover=null;lightPlane=null;lightHint='';setHint();},
      hint:t=>{if(lightArm){lightHint=t;setHint(t);}},
      ghost:l=>{const real=project.scene_state.ceiling_lights||[];viewer.setCeilingLights(l?[...real.filter(x=>x.light_id!==l.light_id),l]:real,lightModels);},
      ghostMove:(id,xz)=>viewer.moveCeilingLight?.(id,xz),
      onScene:async response=>{
        if(response.applied){lightRealState=null;selectedLightId=response.light?.light_id||null;project.scene_state=response.scene_state;previewStyle();draw();await refresh(true);}
        else if(response.scene_state){lightRealState ||= project.scene_state;project.scene_state=response.scene_state;previewStyle();draw();}
      },
    });
    syncLightView();
    cleanup.push(()=>{laundryPanel?.dispose();lighting?.dispose();});
    curtains=mountCurtains(document.getElementById('curtainLib'),{
      pid,api,toast,viewer,getScene:()=>project.scene_state,editCeiling:()=>openCeilEdit(),
      onModels:rows=>{curtainModels=rows;draw();},
      arm:fn=>{if(!cancelCatalog())return;openingDoors?.close();arm(null);viewer.cancelHold();lighting?.select(null);curtainArm=fn;viewer.setWindowPick(true);setHint('커튼을 달 창을 눌러 주세요');},
      disarm:()=>{curtainArm=null;viewer.setWindowPick(false);setHint();},
      onScene:async response=>{if(response?.scene_state){project.scene_state=response.scene_state;draw();}await refresh(true);},
    });
    cleanup.push(()=>{curtains?.dispose();curtains=null;});
    rememberHome(pid, token || project.share_token);
    // 저장 · 불러오기: 로그인을 안 했으면 누를 때 로그인을 안내한다
    const file = mountSaveBar(document.getElementById("savebar"), pid, () => token || project.share_token);
    document.getElementById("saveBtn").onclick = file.save;
    document.getElementById("handoverBtn").onclick = guard(() => openHandover(pid, () => refresh(true)));
    document.getElementById("saveAsBtn").onclick = file.saveAs;
    document.getElementById("loadBtn").onclick = file.open;
    // 파일 메뉴: 저장만 늘 보이고 나머지는 ⋯를 눌러 펼친다. 고르거나 밖을 누르거나 Esc면 닫힌다
    const fileMore = document.getElementById("fileMore"), fileMenu = document.getElementById("fileMenu");
    const fileMenuOpen = (on) => { fileMenu.hidden = !on; fileMore.setAttribute("aria-expanded", String(on)); };
    fileMore.onclick = (e) => { e.stopPropagation(); fileMenuOpen(fileMenu.hidden); };
    fileMenu.addEventListener("click", () => fileMenuOpen(false));
    // 키보드로 메뉴 밖으로 나가면(Tab) 닫는다
    fileMore.parentElement.addEventListener("focusout", (e) => { if (!fileMore.parentElement.contains(e.relatedTarget)) fileMenuOpen(false); });
    const fileMenuAway = (e) => { if (!fileMenu.hidden && !e.target.closest?.(".file-more")) fileMenuOpen(false); };
    const fileMenuEsc = (e) => { if (e.key === "Escape" && !fileMenu.hidden) { fileMenuOpen(false); fileMore.focus(); } };
    document.addEventListener("pointerdown", fileMenuAway); document.addEventListener("keydown", fileMenuEsc);
    cleanup.push(() => { document.removeEventListener("pointerdown", fileMenuAway); document.removeEventListener("keydown", fileMenuEsc); });
  }
  (Array.isArray(saved.sims) ? saved.sims : [saved.sim]).filter((k) => SIM_ORDER.includes(k)).forEach((k) => sims.add(k));
  if (sims.size) { setLive(true); showSim(); }
  // ---- 첫 안내: 하우니가 스캔 결과를 알려 주고, 메뉴를 하나씩 짚은 뒤, 직접 놓아 보게 한다 ----
  const tryIt = guard(async () => {
    const pool = suggItems.length ? suggItems.map((x) => x.sku) : suggPool;
    const sku = pool[0];
    if (!sku) { toast("왼쪽 목록에서 제품을 하나 골라 3D 바닥을 눌러 보세요"); return; }
    startPlace(sku);
  });
  let tourWait = 0;
  cleanup.push(() => clearTimeout(tourWait));
  const runTour = () => {
    if (popupOpen() || fitPending()) { tourLater = runTour; return; } // 다른 창이 떠 있거나 뜰 차례면 닫힌 뒤에
    // 제품을 들고 놓는 중이면 다 놓은 뒤에 (맞추기 안내를 닫자마자 놓는 중인 화면 위로 1/7이 떴다)
    if (armed || drag || catalogDraft?.state()) { clearTimeout(tourWait); tourWait = setTimeout(runTour, 1500); return; }
    if (!project || !room) return;
    // 바닥 넓이(m²): 벽으로 닫힌 방들의 넓이 합 (도면 벽은 끝점을 이어도 다각형이 아니다)
    const area = ROOMS.rooms.reduce((s, r) => s + (r.area_m2 || 0), 0);
    const objs = room.objects.length;
    const intro = { title: room.source === "floorplan_image" ? "도면을 3D로 바꿨어요!" : "집 스캔이 끝났어요!", text: `벽 ${room.walls.length}개${area > 1 ? `, 바닥 약 ${area.toFixed(1)}㎡` : ""}${objs ? `, 가구 ${objs}개` : ""}를 3D로 옮겨 왔어요. 이제 LG 가전을 직접 놓아 보면서 우리 집에 들어가는지 확인해 볼 수 있어요. 어떤 기능이 있는지 하나씩 알려 드릴게요.` };
    const outro = { title: "직접 체험해 볼까요?", text: "이 집에 들어가는 제품 하나를 알맞은 자리에 놓아 드릴게요. 놓은 뒤 제품 위 메뉴로 옮기거나 돌려 보세요.", cta: { label: "체험해 보기", run: tryIt } };
    openLib(false);
    // 앱(폰·작은 창)은 화면에 보이는 메뉴만 짧게
    const steps = studio.classList.contains("app") ? [
      intro,
      { sel: "#sugg", title: "이 집에 들어가는 제품", text: "우리 집 벽을 따라 실제로 놓아 보고, 들어가는 제품만 골라 드려요. 누르면 상세가 열리고 '넣어 보기'로 3D에 놓아요." },
      { sel: "#libMore", title: "전체 보기", text: "다른 제품을 찾거나 용량·색상·가격으로 좁히고 싶으면 여기를 눌러요." },
      { sel: ".canvas", title: "우리 집 3D", text: "놓은 제품을 누르면 아래에 이동·회전·벽에 붙이기·삭제 버튼이 나와요. 두 손가락으로 확대하고, 끌면 시점이 돌아가요." },
      { sel: "#liveBtn", title: "살아 보기", text: "눈높이로 걸어 보고, 볕·와이파이·동선을 봐요." },
      { sel: "#orderMini", title: "구매 및 설치 신청", text: "마음에 들면 LGE.COM에서 구매하고, 설치 기사 방문을 바로 신청할 수 있어요." },
      { sel: "#botBtn", title: "하우니에게 물어보기", text: "\"600리터 넘는 냉장고\"처럼 말로 물어보면 제가 골라 드려요." },
      outro,
    ] : [
      intro,
      { sel: ".lib-side", title: "제품 찾기", text: "LG 가전, 가구, 벽지·바닥을 탭으로 골라요. '필터'를 열면 품목·가격·색상으로 좁힐 수 있어요." },
      { sel: "#lib", title: "제품 목록", text: "제품을 누르면 상세가 열리고, '넣어 보기'를 누르면 3D에 놓을 수 있어요." },
      { sel: ".canvas", title: "우리 집 3D", text: "바닥을 누르면 제품이 놓여요. 놓은 제품을 누르면 아래에 이동·회전·벽에 붙이기·삭제 버튼이 나와요. 빈 곳을 끌면 시점이 돌아가요." },
      { sel: "#liveBtn", title: "살아 보기", text: "눈높이로 집 안을 걸어 보고, 하루 동안 볕이 어떻게 드는지, 와이파이가 어디까지 닿는지, 동선이 어떤지 봐요." },
      { sel: "#orderFold", title: "구매 및 설치 신청", text: "마음에 들면 LGE.COM에서 구매하고, 설치 기사 방문을 바로 신청할 수 있어요." },
      { sel: "#botBtn", title: "하우니에게 물어보기", text: "\"화이트 우드 주방이랑 거실\", \"600리터 넘는 냉장고\"처럼 말로 물어보면 제가 골라 드려요." },
      outro,
    ];
    startTour(steps, { face: BOT_SVG });
  };
  // 직접 누르면 들고 있던 제품을 내려놓고 바로 연다 (미루지 않는다)
  document.getElementById("tourBtn").onclick = () => { if (catalogDraft?.state()) cancelCatalog(); if (armed) { armed = null; ghost(null); setHint(); renderLib(); } runTour(); };
  if (project && !tourSeen()) {
    if (guideState(uiState(pid), homeInfo).show) tourLater = runTour; // 맞추기 카드를 닫으면 그때 연다
    else { const onboardTimer = setTimeout(runTour, 600); cleanup.push(() => clearTimeout(onboardTimer)); }
  }
  // 채팅(Claude·Codex) 쪽 변경을 2초마다 확인
  const timer = setInterval(() => refresh().catch(() => {}), 2000);
  cleanup.push(() => clearInterval(timer));
}

// LG 봇 ‘하우니’: HouseTwin 집 모양 오리지널 캐릭터 (웜그레이 몸, LG 레드 지붕)
const BOT_SVG = `<svg viewBox="0 0 64 64" aria-hidden="true" class="bot-art">
  <ellipse cx="32" cy="58" rx="16" ry="3" class="bot-shadow"/>
  <g class="bot-body">
    <path d="M12 30 L32 12 L52 30 V48 a7 7 0 0 1-7 7 H19 a7 7 0 0 1-7-7 Z" fill="#F4F0EA" stroke="#D9D2C7" stroke-width="1.5"/>
    <path d="M8 31 L32 9 L56 31" fill="none" stroke="#A50034" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="42" y="12" width="5" height="9" rx="1.5" fill="#A50034"/>
    <rect x="18" y="31" width="28" height="17" rx="8.5" fill="#3B3633"/>
    <g class="bot-eyes" fill="#FFFFFF"><rect x="24" y="36" width="4" height="6" rx="2"/><rect x="36" y="36" width="4" height="6" rx="2"/></g>
    <path d="M29.5 44.5 q2.5 2 5 0" fill="none" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round"/>
    <circle cx="19" cy="50" r="2.4" fill="#F2B8C6"/><circle cx="45" cy="50" r="2.4" fill="#F2B8C6"/>
  </g></svg>`;
function botHtml() {
  return `<div class="bot" id="bot">
    <section class="bot-panel" id="botPanel" role="dialog" aria-label="LG 봇 하우니" hidden>
      <header class="bot-head">${BOT_SVG}<div><b>하우니</b><span>말로 꾸미기</span></div>
        <button class="bot-x" id="botClose" aria-label="닫기">×</button></header>
      <div class="bot-log" id="botLog" aria-live="polite">
        <div class="msg hb" id="botDesignWelcome" hidden><p>어느 공간부터 꾸며 볼까요?</p></div>
        <div class="msg hb" id="botWelcome"><p>놓인 물건을 옮기거나 치우고, LG 제품을 찾을 수 있어요.</p></div>
        <section id="hdRegionPrompt" class="hd-region-prompt" hidden></section>
      </div>
      <div class="chips bot-ex" id="botEx"><button type="button" class="chip" data-act="design">하우니와 설계하기</button></div>
      <div class="bot-photo-prev" id="botAimSelection" hidden><span aria-live="polite"></span><button type="button" class="bot-x" aria-label="대상 선택 해제">×</button></div>
      <div class="bot-photo-prev" id="botPhotoPrev" hidden></div>
      <form class="bot-form" id="botForm"><label class="bot-photo bot-photo-attach" title="사진 붙이기"><input type="file" id="botPhoto" accept="image/jpeg,image/png,image/webp" hidden>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-2.5h6L17 8h3v11H4z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><circle cx="12" cy="13" r="3.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>
          <span class="sr">사진 붙이기</span></label><button type="button" class="bot-photo bot-aim" id="botAim" aria-pressed="false" title="화면에서 대상 고르기">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4l12 6.5-5.2 1.6L10.5 18z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>
          <span class="sr">화면에서 대상 고르기</span></button><input id="botIn" maxlength="500" autocomplete="off" placeholder="예) 거실 의자를 오른쪽으로 30cm 옮겨 줘" aria-label="하우니에게 말하기">
        <button class="primary" aria-label="보내기">보내기</button></form>
    </section>
    <div class="bot-hint" id="botHint" hidden><button class="bot-hint-main" data-open title="하우니 제안 보기"><span></span><b>보기</b></button><button class="bot-x" data-pass aria-label="제안 닫기">×</button></div>
    <button class="bot-btn" id="botBtn" aria-expanded="false" aria-controls="botPanel" title="하우니에게 맡기기">${BOT_SVG}<span class="bot-tip">하우니에게 맡기기</span></button>
  </div>`;
}
