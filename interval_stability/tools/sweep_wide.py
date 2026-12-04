import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.geometry import box, Scene, edge_state
from stab.scenes import build_scene1, DEG

scene = build_scene1()
main, small, _wide = scene.bodies
edge = next(e for e in main.edges if e.key == (2, 6))

for yc100 in range(-70, 75, 5):
    yc = yc100 / 100.0
    plate = box("宽挡板", (1.55, yc, -1.05), (0.10, 1.30, 0.55))
    s2 = Scene("s", [main, small, plate])
    hidden_degs = []
    for j in range(81):
        deg = 2.0 + 20.0 * j / 80
        st, _ = edge_state(s2, edge, 0.5, deg * DEG)
        if st == "hidden":
            hidden_degs.append(deg)
    if hidden_degs:
        print("yc=%+.2f hidden=[%.1f, %.1f]" % (yc, hidden_degs[0], hidden_degs[-1]))
