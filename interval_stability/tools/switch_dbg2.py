import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene1, SCENE1_RANGE, DEG
from stab.geometry import edge_state
from stab.events import grazing_poly, pinch_points, curve_roots_in_range

scene = build_scene1()
main = scene.bodies[0]
edge = next(e for e in main.edges if e.key == (1, 5))
small = scene.bodies[1]
lo, hi = SCENE1_RANGE[0] * DEG, SCENE1_RANGE[1] * DEG

for oe in small.edges:
    q0, q1 = small.verts[oe.a], small.verts[oe.b]
    g0, g1, g2 = grazing_poly(edge, q0, q1)
    pps = pinch_points(g0, g1, g2)
    if not pps:
        continue
    roots = curve_roots_in_range(g0, g1, g2, lo, hi)
    print("occ-edge", oe.key, "u*", pps, "roots(deg)",
          [round(t / DEG, 3) for t in roots])
    for u_star in pps:
        for t in roots:
            for sgn in (-1, 1):
                uu = min(1 - 1e-9, max(1e-9, u_star + sgn * 1e-3))
                sb, _ = edge_state(scene, edge, uu, t - 1e-5)
                sa, _ = edge_state(scene, edge, uu, t + 1e-5)
                print("   u=%.4f theta=%.3f before=%s after=%s" %
                      (uu, t / DEG, sb, sa))
