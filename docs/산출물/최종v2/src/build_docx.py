"""최종 산출문서 md → 학교 양식 docx.

python build_docx.py <양식.docx> <원고.md> <출력.docx>

양식에서 표지(첫 문단)와 머리글·바닥글을 가져오고 장 제목 모양을 따라 하며, 본문은 원고로 새로 채운다.
필요한 것: python-docx, markdown-it-py
"""
import copy
import re
import sys
from pathlib import Path
from urllib.parse import unquote

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.image.image import Image as DocxImage
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Emu, Mm, Pt, RGBColor, Twips
from markdown_it import MarkdownIt

FONT = "맑은 고딕"
MONO = "Consolas"
CONTENT_W = 11906 - 720 * 2  # A4 세로, 좌우 여백 12.7mm (twips)
MAX_IMG_H_MM = 205
GREY = "D8D8D8"  # 양식 표 머리 칸 색
LG_RED = "A50034"
BODY_PT = 11
TABLE_PT = 9.5

COVER = {
    "2024년 K-Digital Training": "2026년 K-Digital Training",
    "10": "12",
    "01": "16",
    "팀  명 : ": "팀  명 : 오디사우스",
    "과제명 : ": "과제명 : LG HouseTwin",
}


# ---------- 공통 XML 도우미 ----------

def el(tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn(k), str(v))
    return e


def set_rfonts(rpr, ascii_=FONT, east=FONT):
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = el("w:rFonts")
        rpr.insert(0, rf)
    for a in list(rf.attrib):
        del rf.attrib[a]
    rf.set(qn("w:ascii"), ascii_)
    rf.set(qn("w:hAnsi"), ascii_)
    rf.set(qn("w:eastAsia"), east)
    rf.set(qn("w:cs"), ascii_)


def mkrun(text, b=False, i=False, s=False, code=False, color=None, size=None, u=False, shade=None):
    r = el("w:r")
    rpr = el("w:rPr")
    if code:
        rf = el("w:rFonts")
        rf.set(qn("w:ascii"), MONO)
        rf.set(qn("w:hAnsi"), MONO)
        rf.set(qn("w:eastAsia"), FONT)
        rpr.append(rf)
    if b:
        rpr.append(el("w:b"))
        rpr.append(el("w:bCs"))
    if i:
        rpr.append(el("w:i"))
    if s:
        rpr.append(el("w:strike"))
    if color:
        rpr.append(el("w:color", **{"w:val": color}))
    if size:
        rpr.append(el("w:sz", **{"w:val": int(round(size * 2))}))
        rpr.append(el("w:szCs", **{"w:val": int(round(size * 2))}))
    if u:
        rpr.append(el("w:u", **{"w:val": "single"}))
    if code or shade:
        rpr.append(el("w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": shade or "F2F2F2"}))
    r.append(rpr)
    t = el("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    return r


def mkbreak():
    r = el("w:r")
    r.append(el("w:br"))
    return r


def ppr(p):
    return p._p.get_or_add_pPr()


PPR_ORDER = ("pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd "
             "tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi "
             "adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection "
             "textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange").split()
TBLPR_ORDER = ("tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc "
               "tblCellSpacing tblInd tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription").split()


def put(parent, child, order):
    """스키마 순서를 지켜 자식을 넣는다. 같은 이름이 있으면 바꾼다."""
    name = child.tag.split("}")[1]
    for old in parent.findall(child.tag):
        parent.remove(old)
    idx = order.index(name)
    pos = 0
    for k, c in enumerate(parent):
        cname = c.tag.split("}")[1]
        if cname in order and order.index(cname) < idx:
            pos = k + 1
    parent.insert(pos, child)


# ---------- 문서 준비 ----------

def prepare(doc):
    body = doc.element.body
    kids = list(body)
    cover = kids[0]
    sect0 = next(copy.deepcopy(sp) for k in kids for sp in k.iter(qn("w:sectPr")))
    for k in kids[1:]:
        body.remove(k)
    body.append(sect0)
    for t in cover.iter(qn("w:t")):
        if t.text in COVER:
            t.text = COVER[t.text]
            t.set(qn("xml:space"), "preserve")
    has_break = any(b.get(qn("w:type")) == "page" for b in cover.iter(qn("w:br")))
    return has_break


def setup_styles(doc):
    # 기본 글꼴: 테마 글꼴 대신 맑은 고딕을 직접 지정
    styles_el = doc.styles.element
    rpr_def = styles_el.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
    set_rfonts(rpr_def)

    normal = doc.styles["Normal"]
    normal.font.size = Pt(BODY_PT)
    pf = normal.paragraph_format
    pf.space_after = Pt(4)
    pf.line_spacing = 1.2
    npr = normal.element.get_or_add_pPr()
    for ww in npr.findall(qn("w:wordWrap")):
        npr.remove(ww)
    for wc in npr.findall(qn("w:widowControl")):
        npr.remove(wc)

    sizes = {1: 10.5, 2: 16, 3: 13, 4: 11.5, 5: 11, 6: 10.5}
    before = {1: 0, 2: 0, 3: 14, 4: 10, 5: 8, 6: 6}
    after = {1: 2, 2: 0, 3: 6, 4: 4, 5: 3, 6: 2}
    for lvl, size in sizes.items():
        st = doc.styles[f"Heading {lvl}"]
        rpr = st.element.get_or_add_rPr()
        set_rfonts(rpr)
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.paragraph_format.space_before = Pt(before[lvl])
        st.paragraph_format.space_after = Pt(after[lvl])
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.15
        st.paragraph_format.left_indent = Pt(0)

    def pstyle(name, size, **kw):
        st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = normal
        st.font.size = Pt(size)
        f = st.paragraph_format
        f.space_before = Pt(kw.get("before", 0))
        f.space_after = Pt(kw.get("after", 0))
        f.line_spacing = kw.get("line", 1.1)
        if kw.get("center"):
            f.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if kw.get("color"):
            st.font.color.rgb = RGBColor.from_string(kw["color"])
        return st

    pstyle("표 본문", TABLE_PT)
    pstyle("그림 캡션", 9.5, before=2, after=10, center=True, color="404040")
    pstyle("그림", BODY_PT, before=6, after=0, center=True, line=1.0)
    code = pstyle("코드", 8.5, before=2, after=6, line=1.05)
    rpr = code.element.get_or_add_rPr()
    set_rfonts(rpr, MONO, FONT)
    rpr.find(qn("w:rFonts")).set(qn("w:hint"), "eastAsia")
    cpr = code.element.get_or_add_pPr()
    put(cpr, parse_xml(
        f'<w:pBdr {nsdecls("w")}>' + "".join(
            f'<w:{s} w:val="single" w:sz="4" w:space="4" w:color="BFBFBF"/>' for s in ("top", "left", "bottom", "right")
        ) + "</w:pBdr>"), PPR_ORDER)
    put(cpr, parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="F7F7F7"/>'), PPR_ORDER)
    put(cpr, parse_xml(f'<w:ind {nsdecls("w")} w:left="120" w:right="120"/>'), PPR_ORDER)

    q = pstyle("강조", 11.5, before=4, after=8, line=1.25)
    q.font.bold = True
    qpr = q.element.get_or_add_pPr()
    put(qpr, parse_xml(f'<w:pBdr {nsdecls("w")}><w:left w:val="single" w:sz="24" w:space="8" w:color="{LG_RED}"/></w:pBdr>'), PPR_ORDER)
    put(qpr, parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="F7F7F7"/>'), PPR_ORDER)
    put(qpr, parse_xml(f'<w:ind {nsdecls("w")} w:left="240" w:right="120"/>'), PPR_ORDER)


# ---------- 목록 번호 ----------

class Numbering:
    def __init__(self, doc):
        self.root = doc.part.numbering_part.element
        first_num = self.root.find(qn("w:num"))
        bullets = ["•", "–", "·"]
        lv = "".join(
            f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="{c}"/>'
            f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{360 + 360 * i}" w:hanging="220"/></w:pPr>'
            f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}"/></w:rPr></w:lvl>'
            for i, c in enumerate(bullets))
        dec = "".join(
            f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{txt}"/>'
            f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{400 + 360 * i}" w:hanging="320"/></w:pPr></w:lvl>'
            for i, (fmt, txt) in enumerate([("decimal", "%1."), ("decimal", "%2)"), ("lowerLetter", "%3.")]))
        for aid, levels in ((90, lv), (91, dec)):
            a = parse_xml(f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{aid}">'
                          f'<w:multiLevelType w:val="hybridMultilevel"/>{levels}</w:abstractNum>')
            first_num.addprevious(a)
        self.root.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="90"><w:abstractNumId w:val="90"/></w:num>'))
        self.next_id = 100

    def ordered(self, start):
        nid = self.next_id
        self.next_id += 1
        self.root.append(parse_xml(
            f'<w:num {nsdecls("w")} w:numId="{nid}"><w:abstractNumId w:val="91"/>'
            f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="{start}"/></w:lvlOverride></w:num>'))
        return nid


def set_num(p, num_id, ilvl):
    put(ppr(p), parse_xml(f'<w:numPr {nsdecls("w")}><w:ilvl w:val="{ilvl}"/><w:numId w:val="{num_id}"/></w:numPr>'), PPR_ORDER)


# ---------- 글자 ----------

URL_RE = re.compile(r"https?://[^\s)\]]+")
B_ON, B_OFF = "\ue000", "\ue001"
BOLD_RE = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")


def mark_bold(md_text):
    """코드 밖의 **굵게**를 표시 문자로 바꾼다. 코드 블록과 `코드`는 그대로 둔다."""
    out, fence = [], False
    for line in md_text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence:
            parts = re.split(r"(`[^`]*`)", line)
            line = "".join(x if x.startswith("`") else BOLD_RE.sub(B_ON + r"\1" + B_OFF, x) for x in parts)
        out.append(line)
    return "\n".join(out)


class Inline:
    def __init__(self, doc, md_dir):
        self.doc = doc
        self.md_dir = md_dir

    def link(self, parent_p, url):
        rid = parent_p.part.relate_to(url, RT.HYPERLINK, is_external=True)
        h = el("w:hyperlink")
        h.set(qn("r:id"), rid)
        parent_p._p.append(h)
        return h

    def text(self, p, target, s, st, size):
        """굵게 표시를 풀고, URL은 링크로 바꿔 넣는다."""
        if B_ON in s or B_OFF in s:
            for piece in re.split(f"([{B_ON}{B_OFF}])", s):
                if piece == B_ON:
                    st["b"] = True
                elif piece == B_OFF:
                    st["b"] = st.get("base_b", False)
                elif piece:
                    self.text(p, target, piece, st, size)
            return
        if st["href"] is not None:
            target.append(mkrun(s, st["b"], st["i"], st["s"], color="0563C1", u=True, size=size))
            return
        pos = 0
        for m in URL_RE.finditer(s):
            url = m.group(0).rstrip(".,")
            if m.start() > pos:
                target.append(mkrun(s[pos:m.start()], st["b"], st["i"], st["s"], size=size, color=st["color"]))
            h = self.link(p, url)
            h.append(mkrun(unquote(url), st["b"], st["i"], color="0563C1", u=True, size=size))
            pos = m.start() + len(url)
        if pos < len(s):
            target.append(mkrun(s[pos:], st["b"], st["i"], st["s"], size=size, color=st["color"]))

    def add(self, p, children, size=None, bold=False, color=None):
        st = {"b": bold, "base_b": bold, "i": False, "s": False, "href": None, "color": color}
        target = p._p
        for tok in children or []:
            t = tok.type
            if t == "text":
                self.text(p, target, tok.content, st, size)
            elif t == "strong_open":
                st["b"] = True
            elif t == "strong_close":
                st["b"] = bold
            elif t == "em_open":
                st["i"] = True
            elif t == "em_close":
                st["i"] = False
            elif t == "s_open":
                st["s"] = True
            elif t == "s_close":
                st["s"] = False
            elif t == "softbreak":
                target.append(mkrun(" ", size=size))
            elif t == "hardbreak":
                target.append(mkbreak())
            elif t == "html_inline":
                if re.match(r"<br\s*/?>", tok.content, re.I):
                    target.append(mkbreak())
            elif t == "code_inline":
                target.append(mkrun(tok.content, st["b"], code=True, size=size))
            elif t == "link_open":
                st["href"] = tok.attrs.get("href")
                target = self.link(p, st["href"])
            elif t == "link_close":
                st["href"] = None
                target = p._p
            elif t == "image":
                pass
            else:
                raise SystemExit(f"모르는 글자 토큰: {t}")


def plain(children):
    out = []
    for tok in children or []:
        if tok.type in ("text", "code_inline"):
            out.append(tok.content)
        elif tok.type == "html_inline" and re.match(r"<br", tok.content, re.I):
            out.append("\n")
        elif tok.type in ("softbreak",):
            out.append(" ")
    return "".join(out).replace(B_ON, "").replace(B_OFF, "")


def disp_len(s):
    return sum(1.0 if ord(c) > 0x2E80 else 0.55 for c in s)


# ---------- 표 ----------

def col_widths(rows):
    n = len(rows[0])
    char_tw = TABLE_PT * 20  # 한글 한 글자 폭 ≈ 글자 크기
    pad = 230
    natural, minw = [], []
    for c in range(n):
        lines = [ln for r in rows for ln in (r[c] if c < len(r) else "").split("\n")]
        natural.append(max([disp_len(x) for x in lines] + [1]) * char_tw + pad)
        words = [w for ln in lines for w in re.split(r"\s+", ln) if w]
        minw.append(min(max([disp_len(w) for w in words] + [1]) * char_tw + pad, CONTENT_W / n * 1.4))
    natural = [max(a, b) for a, b in zip(natural, minw)]
    if sum(natural) <= CONTENT_W:
        w = natural
    elif sum(minw) >= CONTENT_W:
        w = minw
    else:
        extra = CONTENT_W - sum(minw)
        span = sum(natural) - sum(minw)
        w = [m + (x - m) * extra / span for m, x in zip(minw, natural)]
    tot = sum(w)
    return [int(x * CONTENT_W / tot) for x in w]


def build_table(doc, inline, rows_tok):
    """rows_tok: [(is_header, [(align, children)])]"""
    texts = [[plain(ch) for _, ch in cells] for _, cells in rows_tok]
    ncol = max(len(r) for r in texts)
    for r in texts:
        r += [""] * (ncol - len(r))
    widths = col_widths(texts)
    tbl = doc.add_table(rows=len(rows_tok), cols=ncol)
    t = tbl._tbl
    tpr = t.tblPr
    put(tpr, el("w:tblStyle", **{"w:val": "aa"}), TBLPR_ORDER)
    put(tpr, el("w:tblW", **{"w:w": CONTENT_W, "w:type": "dxa"}), TBLPR_ORDER)
    put(tpr, parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'), TBLPR_ORDER)
    put(tpr, parse_xml(
        f'<w:tblCellMar {nsdecls("w")}><w:top w:w="40" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
        f'<w:bottom w:w="40" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'), TBLPR_ORDER)
    for gc, wv in zip(t.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(wv))
    for ri, (is_head, cells) in enumerate(rows_tok):
        row = tbl.rows[ri]
        if is_head:
            row._tr.get_or_add_trPr().append(el("w:tblHeader"))
        for ci in range(ncol):
            cell = row.cells[ci]
            cell.width = Twips(widths[ci])
            p = cell.paragraphs[0]
            p.style = doc.styles["표 본문"]
            if ci < len(cells):
                align, ch = cells[ci]
                if align == "right":
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                elif align == "center" or is_head:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                inline.add(p, ch, size=None, bold=is_head)
            if is_head:
                tcpr = cell._tc.get_or_add_tcPr()
                tcpr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{GREY}"/>'))
                tcpr.append(parse_xml(f'<w:vAlign {nsdecls("w")} w:val="center"/>'))
    # 표 뒤 간격
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(2)
    sp.paragraph_format.line_spacing = 0.8
    return tbl


# ---------- 본문 변환 ----------

class Builder:
    def __init__(self, doc, md_dir):
        self.doc = doc
        self.md_dir = md_dir
        self.inline = Inline(doc, md_dir)
        self.num = Numbering(doc)
        self.stage = None
        self.stage_pending = False
        self.list_stack = []  # [(kind, num_id)]
        self.item_first = []
        self.quote = 0
        self.last_was_image = False

    def body_insert(self, e):
        body = self.doc.element.body
        body.insert(len(body) - 1, e)

    def page_break(self):
        p = self.doc.add_paragraph()
        put(ppr(p), parse_xml(f'<w:spacing {nsdecls("w")} w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'), PPR_ORDER)
        r = el("w:r")
        r.append(el("w:br", **{"w:type": "page"}))
        p._p.append(r)

    def toc(self):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(12)
        p._p.append(mkrun("목차", b=True, size=18))
        p = self.doc.add_paragraph()
        p._p.append(parse_xml(
            f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'))
        p._p.append(parse_xml(
            f'<w:r {nsdecls("w")}><w:instrText xml:space="preserve"> TOC \\o "1-3" \\h \\z \\u </w:instrText></w:r>'))
        p._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="separate"/></w:r>'))
        p._p.append(mkrun("목차를 보려면 Word에서 이 자리를 누르고 F9를 누른다."))
        p._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="end"/></w:r>'))

    def chapter(self, title):
        """양식의 장 제목 모양(회색 단계 표시 + 제목 + 아래 굵은 선)을 문단으로 만든다."""
        # 앞 장 끝의 빈 간격 문단이 쪽 끝에 걸리면 빈 쪽이 생기므로 지운다
        body = self.doc.element.body
        while len(body) > 1 and body[-2].tag == qn("w:p") and not body[-2].findall(".//" + qn("w:r")):
            body.remove(body[-2])
        first = True
        if self.stage_pending:
            p = self.doc.add_paragraph(style="Heading 1")
            p.paragraph_format.page_break_before = True
            p._p.append(mkrun(f" {self.stage} ", b=True, shade="D9D9D9"))
            first = False
            self.stage_pending = False
        p = self.doc.add_paragraph(style="Heading 2")
        p.paragraph_format.page_break_before = first
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(14)
        put(ppr(p), parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="18" w:space="6" w:color="auto"/></w:pBdr>'), PPR_ORDER)
        p._p.append(mkrun(title))

    def image(self, src, alt):
        path = (self.md_dir / unquote(src)).resolve()
        if not path.exists():
            raise SystemExit(f"그림 없음: {path}")
        info = DocxImage.from_file(str(path))
        full_w = Twips(CONTENT_W)
        w = full_w if info.px_width >= 900 else min(full_w, Emu(int(info.px_width / 150 * 914400)))
        h_mm = w / 36000 * info.px_height / info.px_width
        if h_mm > MAX_IMG_H_MM:
            w = Emu(int(w * MAX_IMG_H_MM / h_mm))
        p = self.doc.add_paragraph(style="그림")
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=w)
        docpr = p._p.find(".//" + qn("wp:docPr"))
        if docpr is not None:
            docpr.set("descr", alt)
        self.last_was_image = True

    def paragraph(self, inline_tok):
        ch = inline_tok.children
        imgs = [c for c in ch if c.type == "image"]
        if imgs and all(c.type in ("image", "softbreak") or (c.type == "text" and not c.content.strip()) for c in ch):
            for c in imgs:
                self.image(c.attrs["src"], c.content)
            return
        text = plain(ch)
        if self.list_stack:
            p = self.doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            kind, nid = self.list_stack[-1]
            depth = len(self.list_stack) - 1
            if self.item_first[-1]:
                set_num(p, nid, min(depth, 2))
                self.item_first[-1] = False
            else:
                p.paragraph_format.left_indent = Twips(360 + 360 * depth + 40)
            if self.quote:
                p.style = self.doc.styles["강조"]
            self.inline.add(p, ch)
            self.last_was_image = False
            return
        if re.match(r"^그림 \d+\. ", text):
            p = self.doc.add_paragraph(style="그림 캡션")
            self.inline.add(p, ch)
            self.last_was_image = False
            return
        p = self.doc.add_paragraph(style="강조" if self.quote else None)
        self.inline.add(p, ch)
        self.last_was_image = False

    def code(self, content):
        p = self.doc.add_paragraph(style="코드")
        lines = content.rstrip("\n").split("\n")
        for k, ln in enumerate(lines):
            if k:
                p._p.append(mkbreak())
            p._p.append(mkrun(ln))

    def run(self, md_text):
        md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
        toks = md.parse(mark_bold(md_text))
        i = 0
        title_skipped = False
        while i < len(toks):
            tok = toks[i]
            t = tok.type
            if t == "heading_open":
                level = int(tok.tag[1])
                text = plain(toks[i + 1].children).strip()
                if level == 1:
                    if not title_skipped and not text.endswith("단계"):
                        title_skipped = True
                    else:
                        self.stage = text
                        self.stage_pending = True
                elif level == 2:
                    self.chapter(text)
                else:
                    p = self.doc.add_paragraph(style=f"Heading {min(level, 6)}")
                    self.inline.add(p, toks[i + 1].children)
                i += 3
                continue
            if t == "paragraph_open":
                self.paragraph(toks[i + 1])
                i += 3
                continue
            if t == "bullet_list_open":
                self.list_stack.append(("ul", 90))
            elif t == "ordered_list_open":
                start = int(tok.attrs.get("start", 1) or 1)
                self.list_stack.append(("ol", self.num.ordered(start)))
            elif t in ("bullet_list_close", "ordered_list_close"):
                self.list_stack.pop()
                if not self.list_stack:
                    sp = self.doc.add_paragraph()
                    sp.paragraph_format.space_after = Pt(0)
                    sp.paragraph_format.line_spacing = 0.6
            elif t == "list_item_open":
                self.item_first.append(True)
            elif t == "list_item_close":
                self.item_first.pop()
            elif t == "blockquote_open":
                self.quote += 1
            elif t == "blockquote_close":
                self.quote -= 1
            elif t in ("fence", "code_block"):
                self.code(tok.content)
            elif t == "table_open":
                rows, j = [], i + 1
                cur = None
                in_head = False
                while toks[j].type != "table_close":
                    tt = toks[j].type
                    if tt == "thead_open":
                        in_head = True
                    elif tt == "thead_close":
                        in_head = False
                    elif tt == "tr_open":
                        cur = []
                    elif tt == "tr_close":
                        rows.append((in_head, cur))
                    elif tt in ("th_open", "td_open"):
                        style = toks[j].attrs.get("style", "") or ""
                        align = "right" if "right" in style else "center" if "center" in style else None
                        cur.append((align, toks[j + 1].children))
                    j += 1
                build_table(self.doc, self.inline, rows)
                i = j
            elif t in ("hr", "html_block"):
                pass
            elif t in ("paragraph_close", "heading_close", "inline"):
                pass
            else:
                raise SystemExit(f"모르는 블록 토큰: {t}")
            i += 1


def main():
    tpl, md_path, out = map(Path, sys.argv[1:4])
    doc = Document(str(tpl))
    cover_has_break = prepare(doc)
    setup_styles(doc)
    b = Builder(doc, md_path.parent)
    if not cover_has_break:
        b.page_break()
    b.toc()
    b.run(md_path.read_text(encoding="utf-8"))
    doc.core_properties.title = "LG HouseTwin 최종 산출문서"
    doc.core_properties.author = "오디사우스"
    doc.save(str(out))
    print("저장", out)


if __name__ == "__main__":
    main()
