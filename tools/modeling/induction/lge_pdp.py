"""LGE.COM 상세 페이지에서 필요한 칸만 뽑는다. 사용: python lge_pdp.py <out.json> slug1 slug2 ..."""
import re, json, sys, time, urllib.request, os
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
HTML_DIR = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "html")
os.makedirs(HTML_DIR, exist_ok=True)
def fetch(slug):
    req = urllib.request.Request(f"https://www.lge.co.kr/electric-ranges/{slug}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.geturl(), r.read().decode("utf-8", "ignore")
def parse(slug, url, h):
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', h, re.S)
    txt = "".join(json.loads('"' + c + '"') for c in chunks)
    spec = {}
    for t, items in re.findall(r'\{"title":"([^"]*)","items":\[(.*?)\]\}', txt):
        for n, v in re.findall(r'"name":"([^"]*)","value":"([^"]*)"', items):
            spec.setdefault(n, v)
    colors = []
    for m in re.finditer(r'"modelId":"(MD\d+)","modelName":"([A-Z0-9.\-]+)","modelUrl":"([^"]+)".{0,200}?"modelStatusCode":"(\w+)"', txt):
        c = dict(zip(["modelId", "modelName", "modelUrl", "status"], m.groups()))
        if c not in colors: colors.append(c)
    title = (re.search(r"<title>(.*?)</title>", h) or [None, None])[1]
    full = sorted(set(re.findall(r"\b([A-Z0-9]{4,}[A-Z0-9\-]*\.A?[A-Z]KOR\d*)\b", txt)))
    keep = ["화구 사양", "글라스컬러", "제품 크기 (WXHXD,mm)", "싱크대 타공치수 (W X H X D)(mm)", "디자인 글라스", "조작방법",
            "동일모델의 출시년월", "설치 방식", "설치방식", "설치 형태", "제품 타입", "구성품", "소비전력 (W)", "정격전압", "무게 (kg)", "모델명"]
    return {"slug": slug, "final_url": url, "title": title, "full_codes": full[:12], "colors": colors,
            "spec": {k: spec[k] for k in keep if k in spec}, "spec_all_names": list(spec)[:80]}
out, res = sys.argv[1], {}
if os.path.exists(out): res = json.load(open(out, encoding="utf-8"))
for slug in sys.argv[2:]:
    if slug in res: continue
    try:
        url, h = fetch(slug)
        open(os.path.join(HTML_DIR, slug + ".html"), "w", encoding="utf-8").write(h)
        res[slug] = parse(slug, url, h)
    except Exception as e:
        res[slug] = {"slug": slug, "error": repr(e)}
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    time.sleep(1.0)
print("done", len(res))
