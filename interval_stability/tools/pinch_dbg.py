import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene1, build_scene2, SCENE1_RANGE, DEG
from stab.events import grazing_poly, pinch_points

scene = build_scene1()
main = scene.bodies[0]
edge = next(e for e in main.edges if e.key == (1, 5))
lo, hi = SCENE1_RANGE[0] * DEG, SCENE1_RANGE[1] * DEG

for occ in scene.occluders_for(main):
    for oe in occ.edges:
        q0, q1 = occ.verts[oe.a], occ.verts[oe.b]
        g0, g1, g2 = grazing_poly(edge, q0, q1)
        mins = []
        for i in range(1001):
            u = i / 1000
            gu = (g0[0] + g1[0] * u + g2[0] * u * u,
                  g0[1] + g1[1] * u + g2[1] * u * u)
            mins.append((math.hypot(*gu), u))
        m = min(mins)
        pp = pinch_points(g0, g1, g2)
        print("%s edge %s min|g|=%.3e at u=%.3f pinch=%s" %
              (occ.name, oe.key, m[0], m[1], pp))
