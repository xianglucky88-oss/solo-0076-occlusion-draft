import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene2, SCENE2_RANGE, DEG
from stab.geometry import edge_state
from stab.events import grazing_poly, pinch_points, g as gv, roots_from_cs

scene = build_scene2()
body = scene.bodies[0]
edge = next(e for e in body.edges if e.key == (2, 7))
lo, hi = SCENE2_RANGE[0] * DEG, SCENE2_RANGE[1] * DEG
plate = scene.bodies[1]

for oe in plate.edges:
    p0, p1 = plate.verts[oe.a], plate.verts[oe.b]
    if abs(p0[2] - p1[2]) > 1e-9:  # 竖棱
        q0, q1 = p0, p1
        g0, g1, g2 = grazing_poly(edge, q0, q1)
        pps = pinch_points(g0, g1, g2)
        print("竖棱", oe.key, "g0", g0, "g1", g1, "pinch", pps)
        for u in (0.29, 0.3, 0.31, 0.89, 0.9, 0.91):
            ge = gv(u, g0, g1, g2)
            roots = roots_from_cs(ge[0], ge[1], lo, hi)
            print("   u", u, "roots(deg)", [round(t / DEG, 3) for t in roots])
