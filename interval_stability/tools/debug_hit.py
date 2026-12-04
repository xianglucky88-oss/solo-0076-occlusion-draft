import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene1, DEG
from stab.geometry import toward

scene = build_scene1()
main, small, wide = scene.bodies
edge = next(e for e in main.edges if e.key == (2, 6))

for u in (0.05, 0.3, 0.5):
    p = edge.point(u)
    print("u", u, "p", p)
    for deg in (2.0, 12.0, 22.0):
        v = toward(deg * DEG)
        for body in (small, wide):
            hit, t, thick = body.ray_hit(p, v)
            print("  theta=%2d %s hit=%s t=%.4f thick=%.4f" %
                  (deg, body.name, hit, t, thick))
