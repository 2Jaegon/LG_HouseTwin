"""산출물 그림을 .drawio.svg 하나로 만든다.

- 같은 그림을 SVG로 그리고, draw.io 원본(mxGraphModel)을 SVG의 content 속성에 넣는다.
- GitHub·VS Code에서는 그림으로 보이고, app.diagrams.net·draw.io에서 열면 고칠 수 있다.
- 좌표는 px, 원점은 왼쪽 위.
"""
from __future__ import annotations

import html
import math
from pathlib import Path
from xml.sax.saxutils import escape as _xesc

FONT = "'Malgun Gothic','Apple SD Gothic Neo','Noto Sans KR',sans-serif"
INK = "#222222"
LINE = "#333333"

# 모양별 draw.io 스타일과 기본 채움
SHAPES = {
    "rect": ("rounded=0;", "#ffffff"),
    "rrect": ("rounded=1;arcSize=12;", "#ffffff"),
    "terminal": ("rounded=1;arcSize=50;", "#ffffff"),
    "ellipse": ("ellipse;", "#ffffff"),
    "usecase": ("ellipse;", "#ffffff"),
    "rhombus": ("rhombus;", "#ffffff"),
    "para": ("shape=parallelogram;perimeter=parallelogramPerimeter;fixedSize=1;size=14;", "#ffffff"),
    "display": ("shape=display;size=0.12;", "#ffffff"),
    "doc": ("shape=document;boundedLbl=1;size=0.18;", "#ffffff"),
    "cylinder": ("shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=8;", "#ffffff"),
    "actor": ("shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;outlineConnect=0;", "#ffffff"),
    "frame": ("rounded=0;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;", "none"),
    "group": ("rounded=1;arcSize=4;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;dashed=1;", "#f6f6f6"),
    "text": ("text;", "none"),
    "badge": ("ellipse;fontStyle=1;", "#222222"),
    "img": ("shape=mxgraph.mockup.graphics.simpleIcon;", "#f2f2f2"),
    "btn": ("rounded=1;arcSize=20;", "#d9d9d9"),
    "fill": ("rounded=0;", "#e9e9e9"),
    "input": ("rounded=0;align=left;spacingLeft=6;", "#ffffff"),
}

EDGES = {
    "line": "endArrow=none;",
    "arrow": "endArrow=block;endFill=1;",
    "open": "endArrow=open;endFill=0;",
    "dashopen": "endArrow=open;endFill=0;dashed=1;",
    "gen": "endArrow=block;endFill=0;",
    "dashline": "endArrow=none;dashed=1;",
    "both": "endArrow=block;endFill=1;startArrow=block;startFill=1;",
    "double": "endArrow=none;shape=link;width=4;",  # ERD 필수 참여(이중선)
}


def _xattr(s: str) -> str:
    return _xesc(s, {'"': "&quot;", "\n": "&#10;"})


def _tw(t: str, fs: float) -> float:
    """글자 폭 어림 (한글 1em, 나머지 0.58em)"""
    return sum(fs * (1.0 if ord(c) > 0x2E80 else 0.58) for c in t)


class Fig:
    def __init__(self, name: str, w: int, h: int):
        self.name, self.w, self.h = name, w, h
        self.shapes: dict[str, dict] = {}
        self.order: list[str] = []
        self.edges: list[dict] = []
        self._n = 0

    # ---- 만들기 ----
    def add(self, sid: str, kind: str, x: float, y: float, w: float, h: float, label: str = "", **kw) -> str:
        if sid in self.shapes:
            raise ValueError(f"같은 id: {sid}")
        if kind not in SHAPES:
            raise ValueError(f"모르는 모양: {kind}")
        self.shapes[sid] = dict(id=sid, kind=kind, x=x, y=y, w=w, h=h, label=label, **kw)
        self.order.append(sid)
        return sid

    def edge(self, a: str, b: str, kind: str = "line", label: str = "", pts=None, la: str = "", lb: str = "", **kw):
        for s in (a, b):
            if s not in self.shapes:
                raise ValueError(f"없는 모양: {s}")
        self.edges.append(dict(a=a, b=b, kind=kind, label=label, pts=list(pts or []), la=la, lb=lb, **kw))

    def badge(self, n, x: float, y: float, r: float = 10) -> str:
        self._n += 1
        return self.add(f"badge{self._n}", "badge", x, y, 2 * r, 2 * r, str(n), fs=11, color="#ffffff", bold=True)

    def text(self, x, y, w, h, label, **kw) -> str:
        self._n += 1
        return self.add(f"t{self._n}", "text", x, y, w, h, label, **kw)

    # ---- 기하 ----
    @staticmethod
    def _center(s):
        return s["x"] + s["w"] / 2, s["y"] + s["h"] / 2

    def _clip(self, s, px, py):
        cx, cy = self._center(s)
        dx, dy = px - cx, py - cy
        if abs(dx) < 1e-9 and abs(dy) < 1e-9:
            return cx, cy
        hw, hh = s["w"] / 2, s["h"] / 2
        k = s["kind"]
        if k in ("ellipse", "usecase", "badge"):
            t = 1 / math.sqrt((dx / hw) ** 2 + (dy / hh) ** 2)
        elif k == "rhombus":
            t = 1 / (abs(dx) / hw + abs(dy) / hh)
        else:
            t = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
        return cx + dx * t, cy + dy * t

    @staticmethod
    def _port(s, f):
        return s["x"] + f[0] * s["w"], s["y"] + f[1] * s["h"]

    def _path(self, e):
        """pa·pb: 모양 위 고정 연결점 (가로·세로 비율, 예: (0, 0.5)는 왼쪽 가운데)"""
        a, b = self.shapes[e["a"]], self.shapes[e["b"]]
        pts = e["pts"]
        pb = self._port(b, e["pb"]) if e.get("pb") else None
        pa = self._port(a, e["pa"]) if e.get("pa") else None
        first = pts[0] if pts else (pb or self._center(b))
        last = pts[-1] if pts else (pa or self._center(a))
        start = pa or self._clip(a, *first)
        end = pb or self._clip(b, *last)
        return [start, *pts, end]

    @staticmethod
    def _at(path, frac, off=0.0):
        segs = [(path[i], path[i + 1]) for i in range(len(path) - 1)]
        lens = [math.dist(p, q) for p, q in segs]
        total = sum(lens) or 1
        d = total * frac
        for idx, ((p, q), L) in enumerate(zip(segs, lens)):
            if d <= L or idx == len(segs) - 1:
                t = 0 if L == 0 else min(1, d / L)
                x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                if off and L:
                    nx, ny = -(q[1] - p[1]) / L, (q[0] - p[0]) / L
                    x, y = x + nx * off, y + ny * off
                return x, y
            d -= L
        return path[-1]

    # ---- SVG ----
    @staticmethod
    def _svg_text(x, cy, label, fs=12, bold=False, u=False, color=INK, anchor="middle", bg=False):
        """여러 줄 글자. cy는 글자 덩어리의 세로 가운데"""
        if not label:
            return ""
        lines = label.split("\n")
        lh = fs * 1.3
        y0 = cy - lh * (len(lines) - 1) / 2 + fs * 0.36
        out = []
        if bg:
            wmax = max(_tw(t, fs) for t in lines)
            out.append(f'<rect x="{x - wmax / 2 - 3:.1f}" y="{cy - lh * len(lines) / 2 - 1:.1f}" '
                       f'width="{wmax + 6:.1f}" height="{lh * len(lines) + 2:.1f}" fill="#ffffff"/>')
        weight = ' font-weight="bold"' if bold else ""
        deco = ' text-decoration="underline"' if u else ""
        for i, t in enumerate(lines):
            out.append(f'<text x="{x:.1f}" y="{y0 + i * lh:.1f}" font-size="{fs}" fill="{color}" '
                       f'text-anchor="{anchor}"{weight}{deco}>{html.escape(t)}</text>')
        return "".join(out)

    def _svg_shape(self, s):
        k, x, y, w, h = s["kind"], s["x"], s["y"], s["w"], s["h"]
        fill = s.get("fill", SHAPES[k][1])
        stroke = s.get("stroke", "none" if k == "text" else LINE)
        dash = ' stroke-dasharray="6 4"' if (s.get("dashed") or k == "group") else ""
        sw = s.get("sw", 1.2)
        common = f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}'
        fs = s.get("fs", 12)
        cx, cy = x + w / 2, y + h / 2
        o = []
        if k in ("rect", "fill", "input", "frame", "group", "btn", "rrect", "terminal", "img", "text"):
            rx = {"rrect": 8, "terminal": h / 2, "btn": 6, "group": 8}.get(k, 0)
            if k != "text" or s.get("stroke"):
                o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" {common}/>')
            if k == "img":
                o.append(f'<path d="M{x},{y} L{x + w},{y + h} M{x + w},{y} L{x},{y + h}" stroke="#bbbbbb" stroke-width="1"/>')
        elif k in ("ellipse", "usecase", "badge"):
            o.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="{h / 2}" {common}/>')
        elif k == "rhombus":
            o.append(f'<polygon points="{cx},{y} {x + w},{cy} {cx},{y + h} {x},{cy}" {common}/>')
        elif k == "para":
            d = 14
            o.append(f'<polygon points="{x + d},{y} {x + w},{y} {x + w - d},{y + h} {x},{y + h}" {common}/>')
        elif k == "display":
            d = w * 0.12
            o.append(f'<path d="M{x},{cy} L{x + d},{y} L{x + w - d},{y} Q{x + w + d / 2},{cy} {x + w - d},{y + h} '
                     f'L{x + d},{y + h} Z" {common}/>')
        elif k == "doc":
            a = h * 0.18
            o.append(f'<path d="M{x},{y} L{x + w},{y} L{x + w},{y + h - a} C{x + w * 0.75},{y + h - 2.2 * a} '
                     f'{x + w * 0.25},{y + h + 0.2 * a} {x},{y + h - a} Z" {common}/>')
        elif k == "cylinder":
            r = 8
            o.append(f'<path d="M{x},{y + r} L{x},{y + h - r} A{w / 2},{r} 0 0 0 {x + w},{y + h - r} L{x + w},{y + r}" {common}/>')
            o.append(f'<ellipse cx="{cx}" cy="{y + r}" rx="{w / 2}" ry="{r}" {common}/>')
        elif k == "actor":
            hr = min(w, h) * 0.2
            hy = y + hr + 1
            o.append(f'<circle cx="{cx}" cy="{hy}" r="{hr}" fill="#ffffff" stroke="{stroke}" stroke-width="{sw}"/>')
            body = (f"M{cx},{hy + hr} L{cx},{y + h * 0.62} M{x + 2},{y + h * 0.4} L{x + w - 2},{y + h * 0.4} "
                    f"M{cx},{y + h * 0.62} L{x + 3},{y + h} M{cx},{y + h * 0.62} L{x + w - 3},{y + h}")
            o.append(f'<path d="{body}" fill="none" stroke="{stroke}" stroke-width="{sw}"/>')
            n = s["label"].count("\n") + 1
            o.append(self._svg_text(cx, y + h + 6 + fs * 1.3 * n / 2, s["label"], fs, s.get("bold", False)))
            return "".join(o)
        # 글자
        color = s.get("color", "#888888" if k == "input" else INK)
        bold = s.get("bold", k in ("frame", "group"))
        n = s["label"].count("\n") + 1
        if k in ("frame", "group"):
            o.append(self._svg_text(x + 8, y + 6 + fs * 1.3 * n / 2, s["label"], fs, bold, color=color, anchor="start"))
        elif s.get("align") == "left" or k == "input":
            ty = y + 6 + fs * 1.3 * n / 2 if s.get("valign") == "top" else cy
            o.append(self._svg_text(x + 6, ty, s["label"], fs, bold, s.get("u", False), color, anchor="start"))
        elif s.get("valign") == "top":
            o.append(self._svg_text(cx, y + 6 + fs * 1.3 * n / 2, s["label"], fs, bold, s.get("u", False), color))
        else:
            o.append(self._svg_text(cx, cy, s["label"], fs, bold, s.get("u", False), color))
        return "".join(o)

    def _svg_edge(self, e):
        path = self._path(e)
        d = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in path)
        k = e["kind"]
        dash = ' stroke-dasharray="6 4"' if k in ("dashopen", "dashline") else ""
        end = {"arrow": "url(#arr)", "open": "url(#opn)", "dashopen": "url(#opn)", "gen": "url(#tri)",
               "both": "url(#arr)"}.get(k)
        marks = (f' marker-end="{end}"' if end else "") + (' marker-start="url(#arrs)"' if k == "both" else "")
        if k == "double":  # 굵은 선 위에 흰 선을 얹어 두 줄로 보이게
            o = [f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="5"/>',
                 f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="2.6"/>']
        else:
            o = [f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="1.2"{dash}{marks}/>']
        fs = e.get("fs", 11)
        if e["label"]:
            lx, ly = self._at(path, e.get("lpos", 0.5))
            o.append(self._svg_text(lx, ly, e["label"], fs, bg=True))
        off = e.get("loff", 10)
        if e["la"]:
            lx, ly = self._at(path, e.get("lapos", 0.15), off)
            o.append(self._svg_text(lx, ly, e["la"], fs, bold=True))
        if e["lb"]:
            lx, ly = self._at(path, e.get("lbpos", 0.85), off)
            o.append(self._svg_text(lx, ly, e["lb"], fs, bold=True))
        return "".join(o)

    def svg(self) -> str:
        defs = (
            '<defs>'
            '<marker id="arr" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="10" markerHeight="10" '
            'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#333"/></marker>'
            '<marker id="arrs" viewBox="0 0 10 10" refX="0" refY="5" markerWidth="10" markerHeight="10" '
            'markerUnits="userSpaceOnUse" orient="auto"><path d="M10,0 L0,5 L10,10 z" fill="#333"/></marker>'
            '<marker id="opn" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="11" markerHeight="11" '
            'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L10,5 L0,10" fill="none" stroke="#333" stroke-width="1.3"/></marker>'
            '<marker id="tri" viewBox="0 0 12 12" refX="12" refY="6" markerWidth="15" markerHeight="15" '
            'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L12,6 L0,12 z" fill="#fff" stroke="#333" stroke-width="1.2"/></marker>'
            '</defs>'
        )
        back = [i for i in self.order if self.shapes[i]["kind"] in ("frame", "group")]
        front = [i for i in self.order if self.shapes[i]["kind"] not in ("frame", "group")]
        body = [self._svg_shape(self.shapes[i]) for i in back]
        body += [self._svg_edge(e) for e in self.edges]
        body += [self._svg_shape(self.shapes[i]) for i in front]
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{_xattr(FONT)}" content="{_xattr(self.drawio())}">'
                f'{defs}<rect width="{self.w}" height="{self.h}" fill="#ffffff"/>{"".join(body)}</svg>')

    # ---- draw.io ----
    def _style(self, s) -> str:
        base, fill = SHAPES[s["kind"]]
        fill = s.get("fill", fill)
        k = s["kind"]
        st = base + "whiteSpace=wrap;html=1;"
        st += f"fontSize={s.get('fs', 12)};fillColor={fill};"
        st += f"strokeColor={s.get('stroke', 'none' if k == 'text' else LINE)};"
        st += f"fontColor={s.get('color', '#888888' if k == 'input' else INK)};"
        fstyle = (1 if s.get("bold", k in ("frame", "group")) else 0) + (4 if s.get("u") else 0)
        if fstyle:
            st += f"fontStyle={fstyle};"
        if s.get("dashed"):
            st += "dashed=1;"
        if s.get("align") == "left":
            st += "align=left;spacingLeft=6;"
        if s.get("valign") == "top":
            st += "verticalAlign=top;"
        return st

    @staticmethod
    def _value(label: str) -> str:
        return "<br>".join(html.escape(t) for t in label.split("\n"))

    def drawio(self) -> str:
        cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
        back = [i for i in self.order if self.shapes[i]["kind"] in ("frame", "group")]
        front = [i for i in self.order if self.shapes[i]["kind"] not in ("frame", "group")]
        for i in back + front:
            s = self.shapes[i]
            cells.append(
                f'<mxCell id="{_xattr(i)}" value="{_xattr(self._value(s["label"]))}" style="{_xattr(self._style(s))}" '
                f'vertex="1" parent="1"><mxGeometry x="{s["x"]}" y="{s["y"]}" width="{s["w"]}" height="{s["h"]}" '
                f'as="geometry"/></mxCell>')
        for n, e in enumerate(self.edges):
            eid = f"e{n}"
            st = (EDGES[e["kind"]] + "html=1;rounded=0;fontSize=11;labelBackgroundColor=#ffffff;"
                  f"strokeColor={LINE};endSize={14 if e['kind'] == 'gen' else 8};")
            if e.get("pa"):
                st += f"exitX={e['pa'][0]};exitY={e['pa'][1]};exitDx=0;exitDy=0;"
            if e.get("pb"):
                st += f"entryX={e['pb'][0]};entryY={e['pb'][1]};entryDx=0;entryDy=0;"
            pts = "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in e["pts"])
            arr = f'<Array as="points">{pts}</Array>' if pts else ""
            cells.append(
                f'<mxCell id="{eid}" value="{_xattr(self._value(e["label"]))}" style="{_xattr(st)}" edge="1" '
                f'parent="1" source="{_xattr(e["a"])}" target="{_xattr(e["b"])}">'
                f'<mxGeometry relative="1" as="geometry">{arr}</mxGeometry></mxCell>')
            for tag, x in (("la", -0.7), ("lb", 0.7)):
                if e[tag]:
                    cells.append(
                        f'<mxCell id="{eid}{tag}" value="{_xattr(self._value(e[tag]))}" '
                        'style="edgeLabel;html=1;align=center;verticalAlign=middle;resizable=0;points=[];'
                        'fontStyle=1;fontSize=11;" '
                        f'vertex="1" connectable="0" parent="{eid}"><mxGeometry x="{x}" relative="1" as="geometry">'
                        '<mxPoint x="0" y="-10" as="offset"/></mxGeometry></mxCell>')
        model = (f'<mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" guides="1" tooltips="1" '
                 f'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" pageHeight="{self.h}" '
                 f'math="0" shadow="0"><root>{"".join(cells)}</root></mxGraphModel>')
        return (f'<mxfile host="housetwin-figlib" type="device"><diagram id="{_xattr(self.name)}" '
                f'name="{_xattr(self.name)}">{model}</diagram></mxfile>')

    def save(self, outdir: str | Path) -> Path:
        out = Path(outdir) / f"{self.name}.drawio.svg"
        out.write_text(self.svg(), encoding="utf-8")
        return out
