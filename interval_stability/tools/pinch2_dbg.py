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

for occ in scene.occluders_for(body):
    for oe in occ.edges:
        q0, q1 = occ.verts[oe.a], occ.verts[oe.b]
        g0, g1, g2 = grazing_poly(edge, q0, q1)
        pps = pinch_points(g0, g1, g2)
        if not pps:
            continue
        u_star, rmin = pps[0]
        ge = gv(u_star, g0, g1, g2)
        roots = roots_from_cs(ge[0], ge[1], lo, hi)
        print("occ-edge", oe.key, "u*", u_star, "rmin", rmin,
              "roots(deg)", [round(t / DEG, 3) for t in roots])
        for t in roots:
            s_lo, _ = edge_state(scene, edge, u_star - 1e-3, t)
            s_hi, _ = edge_state(scene, edge, u_star + 1e-3, t)
            print("   theta=%.3f s_lo=%s s_hi=%s" % (t / DEG, s_lo, s_hi))
