import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene1, DEG
from stab.geometry import toward

scene = build_scene1()
main, small, wide = scene.bodies
edge = next(e for e in main.edges if e.key == (2, 6))
print("wide bbox", wide.bbox)
p = edge.point(0.05)
v = toward(2 * DEG)
print("p", p, "v", v)
lo, hi = 0.0, math.inf
for axis in range(3):
    o = p[axis]
    bmin, bmax = wide.bbox[axis]
    d = v[axis]
    if abs(d) < 1e-12:
        print("axis", axis, "parallel, o=%.3f in [%.3f,%.3f]?" %
              (o, bmin, bmax), bmin - 1e-9 <= o <= bmax + 1e-9)
        continue
    t1 = (bmin - o) / d
    t2 = (bmax - o) / d
    if t1 > t2:
        t1, t2 = t2, t1
    lo = max(lo, t1)
    hi = min(hi, t2)
    print("axis", axis, "t1=%.4f t2=%.4f lo=%.4f hi=%.4f" % (t1, t2, lo, hi))
print("manual result:", lo, hi, wide.ray_hit(p, v))
