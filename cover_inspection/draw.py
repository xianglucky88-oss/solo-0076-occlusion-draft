"""SVG 线稿输出：斜视透视线稿 + 俯视通视示意图。

线型规则（对应原线图规则）：
- 可见实体边/孔缘：黑色实线
- 被遮挡的原边区段：按最先截住观察线的表面归因着色虚线
    板面挡   —— 棕灰虚线
    孔壁挡   —— 蓝色虚线
    板外零件挡 —— 红色虚线
- 内壁折线（孔棱）：可见段实线、被挡段虚线，按原线图规则输出
- 背件边可见段：绿色实线（本样本没有正长度可见段）
- 擦角点：空心菱形 + 引线注记，零长度接触不画成可见段
"""
from __future__ import annotations

import html

from geom_tools import add, mul, sub, normalize, dot, cross

# 颜色
C_VISIBLE = "#111111"
C_FACE = "#8a6d3b"     # 板面遮挡
C_WALL = "#1f5fbf"     # 孔壁遮挡
C_BRACKET = "#c0392b"  # 板外零件遮挡
C_BACK_VISIBLE = "#1e8449"   # 背件边可见
C_GRAZE = "#7d3c98"
C_AUX = "#666666"

STYLE = {
    "visible": (C_VISIBLE, "none", 2.0),
    "face": (C_FACE, "10 6", 1.6),
    "wall": (C_WALL, "9 5", 1.6),
    "bracket": (C_BRACKET, "12 5 3 5", 1.8),
    "back_visible": (C_BACK_VISIBLE, "none", 2.2),
    "graze": (C_GRAZE, "5 4", 1.8),
    "aux": (C_AUX, "2 4", 1.2),
}


class Camera:
    """斜平行投影：观察方向 v，取屏幕基 e_x、e_y（e_y 朝上）。"""

    def __init__(self, view_direction, up_hint=(0.0, 0.0, 1.0)):
        v = normalize(view_direction)
        self.view = v
        up = list(up_hint)
        ex = normalize(cross(up, v))
        ey = normalize(cross(v, ex))
        self.ex, self.ey = ex, ey

    def project(self, p):
        return dot(p, self.ex), dot(p, self.ey)


class SvgCanvas:
    def __init__(self, title, margin=40):
        self.items = []
        self.title = title
        self.margin = margin
        self.minx = self.miny = float("inf")
        self.maxx = self.maxy = float("-inf")

    def line(self, p2d_a, p2d_b, color, dash="none", width=1.8, z=0):
        self._track(p2d_a)
        self._track(p2d_b)
        self.items.append(("line", p2d_a, p2d_b, color, dash, width, z))

    def point_marker(self, p2d, color, kind="diamond", size=6, z=5):
        self._track(p2d)
        self.items.append(("marker", p2d, color, kind, size, z))

    def text(self, p2d, text_, color="#222", size=13, anchor="start", z=6):
        self._track(p2d)
        self.items.append(("text", p2d, text_, color, size, anchor, z))

    def _track(self, p):
        self.minx = min(self.minx, p[0])
        self.maxx = max(self.maxx, p[0])
        self.miny = min(self.miny, p[1])
        self.maxy = max(self.maxy, p[1])

    def render(self):
        m = self.margin
        title_h = 34
        # 内容区包围盒（世界坐标，y 向上）
        span_x = self.maxx - self.minx
        span_y = self.maxy - self.miny
        w = span_x + 2 * m
        h = span_y + 2 * m + title_h
        ox = m - self.minx
        # 翻转 y，并为顶部标题预留 title_h
        oy = title_h + m - self.miny

        def xy(p):
            return p[0] + ox, -p[1] + oy

        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{w:.1f}" height="{h:.1f}" viewBox="0 0 {w:.1f} {h:.1f}" '
            f'font-family="Noto Sans CJK SC, WenQuanYi Zen Hei, sans-serif">',
            f'<rect width="100%" height="100%" fill="white"/>',
            f'<text x="{m}" y="22" font-size="16" font-weight="bold" '
            f'fill="#222">{html.escape(self.title)}</text>',
        ]
        for it in sorted(self.items, key=lambda x: x[-1]):
            if it[0] == "line":
                _, a, b, color, dash, width, _ = it
                xa, ya = xy(a)
                xb, yb = xy(b)
                da = f' stroke-dasharray="{dash}"' if dash != "none" else ""
                parts.append(
                    f'<line x1="{xa:.2f}" y1="{ya:.2f}" '
                    f'x2="{xb:.2f}" y2="{yb:.2f}" stroke="{color}" '
                    f'stroke-width="{width}"{da} stroke-linecap="round"/>')
            elif it[0] == "marker":
                _, p, color, kind, size, _ = it
                cx, cy = xy(p)
                if kind == "diamond":
                    d = (f"M {cx:.2f} {cy - size:.2f} "
                         f"L {cx + size:.2f} {cy:.2f} "
                         f"L {cx:.2f} {cy + size:.2f} "
                         f"L {cx - size:.2f} {cy:.2f} Z")
                    parts.append(f'<path d="{d}" fill="white" '
                                 f'stroke="{color}" stroke-width="1.8"/>')
                else:
                    parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" '
                                 f'r="{size}" fill="{color}"/>')
            else:
                _, p, text_, color, size, anchor, _ = it
                cx, cy = xy(p)
                parts.append(
                    f'<text x="{cx:.2f}" y="{cy:.2f}" font-size="{size}" '
                    f'fill="{color}" text-anchor="{anchor}">'
                    f'{html.escape(text_)}</text>')
        parts.append("</svg>")
        return "\n".join(parts)


def label_to_style(label):
    return STYLE.get(label, STYLE["visible"])


def draw_perspective(wo, holes, solids, back_edges, caster, cam,
                     classification, out_path):
    """斜视线稿：板外轮廓、孔缘、内壁折线、支架、背件边分段。"""
    cv = SvgCanvas("机罩检查线稿（斜平行投影；按最先截住观察线的表面归因）")

    def proj(p):
        return cam.project(p)

    def draw_edge_3d(a, b, owner_kind, style_override=None):
        vis = caster.edge_visibility(a, b, owner_kind)
        for t0, t1, label in vis:
            pa = add(a, mul(t0, sub(b, a)))
            pb = add(a, mul(t1, sub(b, a)))
            if style_override:
                color, dash, width = style_override
            else:
                color, dash, width = label_to_style(label)
            cv.line(proj(pa), proj(pb), color, dash, width)

    # 1) 板外轮廓（前平面 z=0）
    outline = wo["plate"]["outer_outline"]
    zf = wo["plate"]["front_plane"]["point"][2]
    pts = [[x, y, zf] for x, y in outline]
    for i in range(len(pts)):
        draw_edge_3d(pts[i], pts[(i + 1) % len(pts)], "plate")

    # 2) 孔缘（前后开口边）与内壁折线（角点直壁连接）
    for hm in holes:
        m = len(hm.front_corners)
        for i in range(m):
            draw_edge_3d(hm.front_corners[i],
                         hm.front_corners[(i + 1) % m], "plate")
            draw_edge_3d(hm.back_corners[i],
                         hm.back_corners[(i + 1) % m], "plate")
        for i in range(m):
            draw_edge_3d(hm.front_corners[i], hm.back_corners[i], "wall")

    # 3) 支架（板外零件）各棱
    for solid in solids:
        vs = solid.vertices
        edges = _convex_edge_index(vs, solid.halfspaces)
        for i, j in edges:
            draw_edge_3d(vs[i], vs[j], "bracket")

    # 4) 背件边：按分类结果精确分段
    for be, cls in zip(back_edges, classification):
        e0, e1 = be["endpoints"]
        for seg in cls["segments"]:
            pa = add(e0, mul(seg["u0"], sub(e1, e0)))
            pb = add(e0, mul(seg["u1"], sub(e1, e0)))
            if seg["label"] == "visible":
                color, dash, width = STYLE["back_visible"]
            else:
                color, dash, width = label_to_style(seg["label"])
            cv.line(proj(pa), proj(pb), color, dash, width, z=4)
        for gz in cls["grazes"]:
            p2 = proj(gz["point"])
            cv.point_marker(p2, C_GRAZE, "diamond", 7)
            cv.text((p2[0] + 10, p2[1] - 8),
                    f"擦角 {gz['hole']}-{gz['face'][0].upper()}"
                    f"C{gz['corner']}（零长度）", C_GRAZE, 12)

    # 5) 观察方向箭头（画在板外）
    origin_arrow = [-34, 26, 6]
    end_arrow = add(origin_arrow, mul(2.2, cam.view))
    cv.line(proj(origin_arrow), proj(end_arrow), C_AUX, "none", 1.5, z=3)
    _arrow_head(cv, proj(origin_arrow), proj(end_arrow), C_AUX)
    cv.text(proj(add(end_arrow, (2, 2, 0))), "观察方向 v", C_AUX, 12)

    # 6) 图注
    _legend(cv)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(cv.render())


def _convex_edge_index(vertices, halfspaces, tol=1e-6):
    """两个顶点若同时落在 (n_半空间-1) 个约束平面上，则共一条棱。

    对三维凸多面体，棱是两个面的交线，其端点是三个面的交点；因此一条
    棱的两个端点共享两个起作用的约束平面。这里用“共享起作用平面数≥2”
    判定相连，适用于 OBB 与一般半空间凸体。
    """
    def active(idx):
        p = vertices[idx]
        return {k for k, h in enumerate(halfspaces)
                if abs(h.g(p)) <= tol}

    acts = [active(i) for i in range(len(vertices))]
    edges = set()
    for i in range(len(vertices)):
        for j in range(i + 1, len(vertices)):
            if len(acts[i] & acts[j]) >= 2:
                edges.add((i, j))
    return sorted(edges)


def _obb_edge_index(nverts):
    # 3 位 s0,s1,s2 -> index
    def idx(s0, s1, s2):
        return ((s0 + 1) // 2) * 4 + ((s1 + 1) // 2) * 2 + (s2 + 1) // 2

    edges = set()
    for s0 in (-1, 1):
        for s1 in (-1, 1):
            for s2 in (-1, 1):
                for ax in range(3):
                    t = [s0, s1, s2]
                    t[ax] = -t[ax]
                    a, b = idx(s0, s1, s2), idx(*t)
                    edges.add((min(a, b), max(a, b)))
    return sorted(edges)


def _arrow_head(cv, a, b, color):
    import math
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for da in (math.radians(150), math.radians(-150)):
        p = (b[0] + 9 * math.cos(ang + da),
             b[1] + 9 * math.sin(ang + da))
        cv.line(b, p, color, "none", 1.5, z=3)


def _legend(cv):
    rows = [
        ("可见孔缘/实体边（实线）", "visible"),
        ("被板面挡的原边区段", "face"),
        ("被孔壁挡的原边区段/内壁折线", "wall"),
        ("被板外零件（支架）挡", "bracket"),
        ("背件边可见段（本样本无正长度可见段）", "back_visible"),
        ("擦角点（仅零长度接触，不通视）", "graze"),
    ]
    x0, y0 = -46, -30
    for i, (txt, key) in enumerate(rows):
        color, dash, width = STYLE[key]
        y = y0 + i * 7
        cv.line((x0, y), (x0 + 14, y), color, dash, width, z=6)
        cv.text((x0 + 18, y + 4), txt, "#333", 12, z=6)


def draw_top_schematic(wo, holes, back_edges, classification, caster,
                       out_path):
    """俯视（X-Y，沿 -Z）通视示意：开口、通视走廊、背件边分段与擦点。

    观察线族 P+λv 在 X-Y 上方向为 (v_x, v_y)；穿两个开口的通视区
    为前、后开口多边形沿观察方向反投影后的交集。
    """
    cv = SvgCanvas("俯视通视示意：观察线须依次穿两个开口，擦角无正长度通视")
    v = caster.v
    vxy = normalize((v[0], v[1], 0.0))[:2]

    def pj(p):
        return p[0], p[1]

    # 板外轮廓
    outline = wo["plate"]["outer_outline"]
    for i in range(len(outline)):
        a = outline[i]
        b = outline[(i + 1) % len(outline)]
        cv.line(a, b, "#999", "none", 1.4)

    for hm in holes:
        f2 = [[q[0], q[1]] for q in hm.front_corners]
        b2 = [[q[0], q[1]] for q in hm.back_corners]
        _poly(cv, f2, C_VISIBLE, 2.0)
        _poly(cv, b2, C_WALL, 1.8, dash="8 5")
        # 内壁折线投影（口角连线）
        m = len(f2)
        for i in range(m):
            cv.line(f2[i], b2[i], C_AUX, "4 4", 1.2)
        for i, (x, y) in enumerate(f2):
            cv.text((x + 1, y + 1.6), f"F C{i}", "#333", 10)
        for i, (x, y) in enumerate(b2):
            cv.text((x + 1, y - 2.2), f"B C{i}", C_WALL, 10)

    # 背件边及分段（用其 x,y 投影，z=-15）
    for be, cls in zip(back_edges, classification):
        e0, e1 = be["endpoints"]
        for seg in cls["segments"]:
            pa = add(e0, mul(seg["u0"], sub(e1, e0)))
            pb = add(e0, mul(seg["u1"], sub(e1, e0)))
            color, dash, width = label_to_style(
                "back_visible" if seg["label"] == "visible"
                else seg["label"])
            cv.line(pj(pa), pj(pb), color, dash, width + 0.4, z=4)
        for gz in cls["grazes"]:
            gp = (gz["point"][0], gz["point"][1])
            cv.point_marker(gp, C_GRAZE, "diamond", 6)
            # 擦角观察线：从擦点沿观察方向画到后开口角
            corner_xy = (gz["hit"]["point"][0], gz["hit"]["point"][1])
            cv.line(gp, corner_xy, C_GRAZE, "5 4", 1.4, z=3)
            cv.text((gp[0] - 2, gp[1] + 4),
                    f"擦角线→{gz['hole']} 后开口 C{gz['corner']}",
                    C_GRAZE, 11)
        # 端点注记
        cv.text(pj(e0), "BE1 起", "#333", 11)
        cv.text(pj(e1), "BE1 止", "#333", 11)

    # 观察方向
    a = (-34, 26)
    b = (a[0] + 10 * vxy[0], a[1] + 10 * vxy[1])
    cv.line(a, b, C_AUX, "none", 1.5)
    _arrow_head(cv, a, b, C_AUX)
    cv.text((b[0] + 2, b[1]), "观察方向（俯视分量）", C_AUX, 11)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(cv.render())


def _poly(cv, poly, color, width, dash="none"):
    for i in range(len(poly)):
        cv.line(poly[i], poly[(i + 1) % len(poly)], color, dash, width)
