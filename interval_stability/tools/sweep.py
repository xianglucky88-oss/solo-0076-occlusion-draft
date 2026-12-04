import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.geometry import box, Scene, edge_state
from stab.scenes import build_scene2, DEG

base = build_scene2().bodies[0]

for xc in (1.55, 1.7, 1.9, 2.2):
    print("--- xc =", xc)
    for yc100 in range(-20, 120, 2):
        yc = yc100 / 1000.0
        plate = box("切向立板", (xc, yc, 0.20), (0.12, 0.07, 1.20))
        scene = Scene("s", [base, plate])
        edge = next(e for e in base.edges if e.key == (2, 7))
        hidden_degs = []
        for j in range(641):
            deg = -8.0 + 16.0 * j / 640
            st, _ = edge_state(scene, edge, 0.5, deg * DEG)
            if st == "hidden":
                hidden_degs.append(deg)
        if hidden_degs:
            print("yc=%.3f window=[%.2f, %.2f]" %
                  (yc, hidden_degs[0], hidden_degs[-1]))
