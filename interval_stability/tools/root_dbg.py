import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene1, SCENE1_RANGE, DEG
from stab.events import grazing_poly, pinch_points, g as gv, roots_from_cs

scene = build_scene1()
main = scene.bodies[0]
edge = next(e for e in main.edges if e.key == (1, 5))
small = scene.bodies[1]
lo, hi = SCENE1_RANGE[0] * DEG, SCENE1_RANGE[1] * DEG

oe = small.edges[0]
q0, q1 = small.verts[oe.a], small.verts[oe.b]
g0, g1, g2 = grazing_poly(edge, q0, q1)
u_star = pinch_points(g0, g1, g2)[0]
for du in (-0.05, -0.01, -0.001, 0.001, 0.01, 0.05):
    u = u_star + du
    ge = gv(u, g0, g1, g2)
    roots = roots_from_cs(ge[0], ge[1], lo, hi)
    print("du=%+.3f |g|=%.3e roots(deg)=%s" %
          (du, math.hypot(*ge), [round(t / DEG, 3) for t in roots]))
