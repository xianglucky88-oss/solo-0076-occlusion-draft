import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene1, DEG
from stab.geometry import toward, dot

scene = build_scene1()
main, small, wide = scene.bodies
p = (1.0, 0.6, -1.35)
v = toward(2 * DEG)
print("p", p, "v", v)
lo, hi = 0.0, math.inf
for f in wide.faces:
    nn = dot(f.normal, v)
    np = dot(f.normal, p) + f.d
    if abs(nn) < 1e-9:
        print("parallel face", f.id, "np", np)
        continue
    t = -np / nn
    kind = "EXIT" if nn > 0 else "enter"
    print("face", f.id, "n", f.normal, "nn=%.4f np=%.4f t=%.4f %s" %
          (nn, np, t, kind))
    if nn > 0:
        hi = min(hi, t)
    else:
        lo = max(lo, t)
print("lo", lo, "hi", hi)
