import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene3, DEG
from stab.geometry import toward, dot

scene = build_scene3()
main, sheet = scene.bodies
edge = next(e for e in main.edges if e.key == (2, 6))
p = edge.point(0.5)
v = toward(5 * DEG)
print("p", p)
print("n", sheet.normal, "n.v", dot(sheet.normal, v))
print("n.p+d", dot(sheet.normal, p) + sheet.d)
a = sheet.verts[0]
e1 = (sheet.verts[1][0] - a[0], sheet.verts[1][1] - a[1], sheet.verts[1][2] - a[2])
e2 = (sheet.verts[3][0] - a[0], sheet.verts[3][1] - a[1], sheet.verts[3][2] - a[2])
px = dot((p[0]-a[0], p[1]-a[1], p[2]-a[2]), e1) / dot(e1, e1)
py = dot((p[0]-a[0], p[1]-a[1], p[2]-a[2]), e2) / dot(e2, e2)
vx = dot(v, e1) / dot(e1, e1)
vy = dot(v, e2) / dot(e2, e2)
print("local p", px, py, "local v", vx, vy)
print("ray_rect", sheet._ray_rect_parallel(p, v, a))
print("ray_hit", sheet.ray_hit(p, v))
