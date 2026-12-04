import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene1, SCENE1_RANGE, DEG
from stab.geometry import edge_state
from stab.events import grazing_poly, pinch_points, g, roots_from_cs

scene = build_scene1()
main = scene.bodies[0]
edge = next(e for e in main.edges if e.key == (1, 5))
small = scene.bodies[1]
lo, hi = SCENE1_RANGE[0] * DEG, SCENE1_RANGE[1] * DEG

for oe in small.edges[:2]:
    q0, q1 = small.verts[oe.a], small.verts[oe.b]
    g0, g1, g2 = grazing_poly(edge, q0, q1)
    for u_star in pinch_points(g0, g1, g2):
        gei = g(min(1.0, u_star + 1e-4), g0, g1, g2)
        roots = roots_from_cs(gei[0], gei[1], lo, hi)
        print("u*", u_star, "roots(deg)", [round(t / DEG, 3) for t in roots])
        for t in roots:
            for u_probe in (u_star - 1e-3, u_star + 1e-3):
                s1, _ = edge_state(scene, edge, u_probe, t - 1e-5)
                s2, _ = edge_state(scene, edge, u_probe, t + 1e-5)
                print("  u=%.4f before=%s after=%s" % (u_probe, s1, s2))
