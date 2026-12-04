import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.geometry import box, edge_state, toward, dot, Scene

b = box("b", (0, 0, 0), (2, 2, 2))
for f in b.faces:
    print("face", f.id, "n", tuple(round(x, 2) for x in f.normal), "verts", f.verts)

v0 = toward(0.0)  # +x
print("toward(0) =", v0)
# +x 面应朝前
plus_x = next(f for f in b.faces if abs(f.normal[0] - 1) < 1e-6)
print("+x face d =", dot(plus_x.normal, v0))

# 射线从 x=0 处沿 +x，应击中
hit, t, thick = b.ray_hit((0.0, 0.0, 0.0), v0)
print("ray from inside-ish (0,0,0):", hit, t, thick)
hit, t, thick = b.ray_hit((-3.0, 0.0, 0.0), v0)
print("ray from (-3,0,0):", hit, round(t, 3), round(thick, 3))

# 两个盒子：大盒在右，小盒在左作前景遮挡
main = box("main", (0, 0, 0), (2, 2, 2))
plate = box("plate", (3, 0, 0), (0.2, 2, 2))
scene = Scene("s", [main, plate])
e = next(x for x in main.edges if x.key == (5, 6))
print("edge (5,6):", e.point(0.5), "state@0 =", edge_state(scene, e, 0.5, 0.0))
print("plate ray_hit from main edge:",
      plate.ray_hit(e.point(0.5), v0))
