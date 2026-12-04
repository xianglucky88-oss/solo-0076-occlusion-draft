"""名义图 SVG：保持纸面方向与 1:1 比例，叠加稳定性分层。

图层：
  底色几何   所有边在名义角的纸面投影（浅灰）
  稳定实线   stable 段（黑色实线，可交印）
  不稳定段   unstable 段（红色，改类=橙、遮挡=红，不印）
  不入线     never-line（不画）
  零宽擦角   紫色圆点（零宽度量，仅标记）
同一条源边的各段用同一投影位置首尾相接，便于与名义图逐点对照。
"""

import math

from .geometry import paper
from .events import VISIBLE

COLOR = {
    "stable": "#111111",
    "unstable-occluded": "#c0392b",
    "unstable-reclass": "#e67e22",
    "never-line": "#bbbbbb",
}
PINCH_COLOR = "#7d3c98"


def _project(edge, theta, u):
    return paper(edge.point(u), theta)


def scene_svg(scene, edge_results, theta0, width=820):
    # 先求全部名义投影的包围盒
    pts = []
    for body in scene.bodies:
        for v in body.verts:
            pts.append(paper(v, theta0))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    span = max(xmax - xmin, ymax - ymin) + 1.0
    scale = (width - 120) / span
    margin = 60.0

    def xy(p):
        return (margin + (p[0] - xmin) * scale,
                margin + (ymax - p[1]) * scale)  # y 翻转，纸面向上

    height = int(margin * 2 + (ymax - ymin) * scale)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" font-family="sans-serif">' %
        (width, height, width, height),
        '<rect width="100%%" height="100%%" fill="white"/>',
    ]

    def line(p, q, color, width_, dash=None, op=1.0):
        a, b = xy(p), xy(q)
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        parts.append(
            '<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" '
            'stroke-width="%.2f"%s opacity="%.2f"/>' %
            (a[0], a[1], b[0], b[1], color, width_, d, op))

    # 底图：所有边浅灰
    for body in scene.bodies:
        for edge in body.edges:
            line(_project(edge, theta0, 0), _project(edge, theta0, 1),
                 "#dddddd", 1.0)

    # 分层叠加
    for body, edge, result in edge_results:
        segments, pinches, _, _, _ = result
        for seg in segments:
            if seg.cls == "never-line":
                continue
            if seg.cls == "stable":
                color, w, dash = COLOR["stable"], 2.4, None
            else:
                key = "unstable-" + (seg.subtype or "occluded")
                color, w, dash = COLOR[key], 2.0, "7 4"
            line(_project(edge, theta0, seg.u_lo),
                 _project(edge, theta0, seg.u_hi), color, w, dash)
        for u, t, kind in pinches:
            cx, cy = xy(_project(edge, theta0, u))
            parts.append(
                '<circle cx="%.2f" cy="%.2f" r="3.2" fill="%s"/>' %
                (cx, cy, PINCH_COLOR))

    # 图例
    legend = [
        ("#111111", "稳定实线(可交印)", False),
        ("#c0392b", "不稳定-前景遮挡(不印)", True),
        ("#e67e22", "不稳定-线型改类(不印)", True),
        (PINCH_COLOR, "零宽擦角点(零角度量)", False),
    ]
    ly = 24
    for color, label, dash in legend:
        d = ' stroke-dasharray="7 4"' if dash else ""
        parts.append(
            '<line x1="16" y1="%d" x2="44" y2="%d" stroke="%s" '
            'stroke-width="2.4"%s/>' % (ly, ly, color, d))
        if "擦角" in label:
            parts.append('<circle cx="30" cy="%d" r="3.2" fill="%s"/>' %
                         (ly, color))
        parts.append('<text x="52" y="%d" font-size="13" fill="#333">%s</text>'
                     % (ly + 4, label))
        ly += 20
    parts.append('<text x="%d" y="%d" font-size="13" fill="#333">名义角 %.2f° '
                 '(纸面方向/比例固定)</text>' %
                 (width - 250, 28, theta0 * 180 / math.pi))
    parts.append("</svg>")
    return "\n".join(parts)
