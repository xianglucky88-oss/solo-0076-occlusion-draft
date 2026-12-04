import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.geometry import edge_state, paper
from stab.scenes import build_scene1, SCENE1_RANGE, SCENE1_NOMINAL, DEG

scene = build_scene1()
lo, hi = SCENE1_RANGE[0] * DEG, SCENE1_RANGE[1] * DEG
th0 = SCENE1_NOMINAL * DEG

for body in scene.bodies:
    print("==", body.name)
    for e in body.edges:
        p0, p1 = e.point(0.0), e.point(1.0)
        print(" edge", e.id, e.key, "faces", e.faces,
              "p0", tuple(round(x, 2) for x in p0), "p1", tuple(round(x, 2) for x in p1))

print()
main = scene.bodies[0]
for e in main.edges:
    print("-- edge", e.id, e.key)
    for deg in (2, 7, 12, 17, 22):
        th = deg * DEG
        st, cov = edge_state(scene, e, 0.5, th)
        pp = paper(e.point(0.5), th)
        print("   theta=%2d state=%-7s covers=%s paper=%s" %
              (deg, st, [c[0] for c in cov], tuple(round(x, 3) for x in pp)))
