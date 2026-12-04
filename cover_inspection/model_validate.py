"""工单建模与合规校验：配对平面性、开口重叠、壁自交。"""
from __future__ import annotations

from geom_tools import (
    EPS, TOL, Plane, WallQuad, HoleModel, HalfSpace, ConvexSolid,
    add, mul, normalize, cross, dot, sub,
    polygon_is_simple_convex, quad_planarity, planar_quads_intersect,
    convex_polygons_overlap_2d,
)


# ---------------------------------------------------------------- 板外支架
def build_obb(spec):
    """由锚点、三条轴和半长构造斜置长方体。

    center = anchor + h1*normalize(a1)，使 anchor 所在的 a1 负向侧面
    经过锚点（用于让该侧面与擦角观察线相切）。
    """
    anchor = spec["anchor_point"]
    a0 = normalize(spec["axis_a0"])
    a1 = normalize(spec["axis_a1"])
    if abs(dot(a0, a1)) > TOL:
        a1 = sub(a1, mul(dot(a1, a0), a0))
        a1 = normalize(a1)
    a2 = normalize(cross(a0, a1))
    h = spec["half_lengths"]
    h0, h1, h2 = h["h0"], h["h1"], h["h2"]
    center = add(anchor, mul(h1, a1))
    axes = [a0, a1, a2]
    halves = [h0, h1, h2]

    vertices = []
    for s0 in (-1, 1):
        for s1 in (-1, 1):
            for s2 in (-1, 1):
                p = list(center)
                for ax, s, hh in zip(axes, (s0, s1, s2), halves):
                    p = add(p, mul(s * hh, ax))
                vertices.append(p)

    halfspaces = []
    tags = ["a0", "a1", "a2"]
    for k, (ax, hh, tag) in enumerate(zip(axes, halves, tags)):
        d_plus = dot(ax, add(center, mul(hh, ax)))
        d_minus = dot(ax, sub(center, mul(hh, ax)))
        halfspaces.append(HalfSpace(list(ax), d_plus, f"{tag}+"))
        halfspaces.append(HalfSpace(mul(-1.0, ax), -d_minus, f"{tag}-"))
    return ConvexSolid(spec.get("id", "OBB"), False, halfspaces, vertices)


def build_halfspace_solid(spec):
    """由半空间列表直接构造凸实体（板外支架的一般形式）。"""
    halfspaces = [
        HalfSpace(list(h["normal"]), h["d"], h["tag"])
        for h in spec["halfspaces"]
    ]
    solid = ConvexSolid(spec["id"], spec.get("part_of_plate", False),
                        halfspaces, [])
    solid.enumerate_vertices()
    return solid


# ---------------------------------------------------------------- 孔与板建模
def build_holes(wo):
    plate = wo["plate"]
    z_front = plate["front_plane"]["point"][2]
    z_back = plate["back_plane"]["point"][2]
    front_plane = Plane(plate["front_plane"]["point"],
                        normalize(plate["front_plane"]["normal"]))
    back_plane = Plane(plate["back_plane"]["point"],
                       normalize(plate["back_plane"]["normal"]))
    models = []
    for h in wo["holes"]:
        f2 = h["front_opening"]["corners"]
        b2 = h["back_opening"]["corners"]
        if len(f2) != len(b2):
            raise ValueError(f"孔 {h['id']} 前后口角点数不一致")
        fc = [[p[0], p[1], h["front_opening"]["plane_z"]] for p in f2]
        bc = [[p[0], p[1], h["back_opening"]["plane_z"]] for p in b2]
        walls = []
        m = len(fc)
        for i in range(m):
            walls.append(WallQuad(
                hole_id=h["id"], wall_index=i,
                p0=list(fc[i]), p1=list(fc[(i + 1) % m]),
                p2=list(bc[(i + 1) % m]), p3=list(bc[i]),
            ))
        models.append(HoleModel(h["id"], z_front, z_back, fc, bc,
                                walls, front_plane, back_plane))
    return models, front_plane, back_plane


# ---------------------------------------------------------------- 合规校验
def validate(holes, plate_outline):
    """返回问题清单 issues（字符串）。空清单表示板本身几何合规。"""
    issues = []

    ok, msg = polygon_is_simple_convex(plate_outline)
    if not ok:
        issues.append(f"板外轮廓不合规：{msg}")

    front_polys, back_polys = [], []
    for hm in holes:
        f2 = [[p[0], p[1]] for p in hm.front_corners]
        b2 = [[p[0], p[1]] for p in hm.back_corners]
        for tag, poly in (("前开口", f2), ("后开口", b2)):
            ok, msg = polygon_is_simple_convex(poly)
            if not ok:
                issues.append(f"孔 {hm.hole_id} {tag}不合规：{msg}")
        front_polys.append((hm.hole_id, f2))
        back_polys.append((hm.hole_id, b2))

        # 1) 配对壁面必须是平面
        for w in hm.walls:
            ok, dev = quad_planarity(w.corners)
            if not ok:
                issues.append(
                    f"孔 {hm.hole_id} 壁 W{w.wall_index} "
                    f"（口角 C{w.wall_index}/C{(w.wall_index + 1) % len(f2)} "
                    f"前后直边连接）四点不共面，偏差 {dev:.4f} mm，"
                    f"对应边不能组成合法平面壁面（无效配对）"
                )
            else:
                # 平面壁的进一步条件：对应边（前边与后边）须平行，
                # 否则四点虽可共面但对应口角的直壁连接会互相交叉
                e_front = sub(w.p1, w.p0)
                e_back = sub(w.p2, w.p3)
                cn = cross(e_front, e_back)
                if norm3(cn) > TOL * max(1.0, norm3(e_front), norm3(e_back)):
                    issues.append(
                        f"孔 {hm.hole_id} 壁 W{w.wall_index} 前后对应边不平行，"
                        f"直壁连接不能围成合法平面壁（无效配对）"
                    )

    # 2) 同面开口不得重叠（正面积）
    def check_overlap(polys, face):
        for i in range(len(polys)):
            for j in range(i + 1, len(polys)):
                id_a, pa = polys[i]
                id_b, pb = polys[j]
                if convex_polygons_overlap_2d(pa, pb):
                    issues.append(f"{face}开口 {id_a} 与 {id_b} 正面积重叠，"
                                  f"重叠开口不允许")
    check_overlap(front_polys, "前")
    check_overlap(back_polys, "后")

    # 3) 壁自交：同一孔内非相邻壁、或不同孔的任意壁之间出现正长度交线
    all_walls = []
    for hm in holes:
        nw = len(hm.walls)
        for i in range(nw):
            for j in range(i + 1, nw):
                # 相邻壁共享折线（孔棱），合法；首尾两壁也相邻
                if j == (i + 1) % nw or i == (j + 1) % nw:
                    continue
                if planar_quads_intersect(hm.walls[i].corners,
                                          hm.walls[j].corners):
                    issues.append(f"孔 {hm.hole_id} 壁 W{i} 与 W{j} "
                                  f"出现正长度相交，壁面自交")
        for w in hm.walls:
            all_walls.append((hm.hole_id, w))
    # 跨孔壁相交（不同孔的壁本不应接触）
    for a in range(len(all_walls)):
        for b in range(a + 1, len(all_walls)):
            id_a, wa = all_walls[a]
            id_b, wb = all_walls[b]
            if id_a == id_b:
                continue
            if planar_quads_intersect(wa.corners, wb.corners):
                issues.append(f"孔 {id_a} 壁 W{wa.wall_index} 与 "
                              f"孔 {id_b} 壁 W{wb.wall_index} "
                              f"出现正长度相交，壁面自交")
    return issues


def norm3(v):
    return (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** 0.5


# ---------------------------------------------------------------- 内置自检
def self_test():
    """构造三类不合规模型，确认 validate 能指出相关孔与不合规处。"""
    results = []

    def make_hm(hid, fc, bc, zf=0.0, zb=-10.0):
        fp = Plane([0, 0, zf], [0, 0, 1])
        bp = Plane([0, 0, zb], [0, 0, 1])
        walls = []
        m = len(fc)
        for i in range(m):
            walls.append(WallQuad(hid, i, fc[i], fc[(i + 1) % m],
                                  bc[(i + 1) % m], bc[i]))
        return HoleModel(hid, zf, zb, fc, bc, walls, fp, bp)

    outline = [[-50, -50], [50, -50], [50, 50], [-50, 50]]

    # T1 无效配对：后开口边与前开口边不平行（四边形仍共面但配对不合法）
    fc = [[-10, -10, 0], [10, -10, 0], [10, 10, 0], [-10, 10, 0]]
    bc = [[-8, -8, -10], [8, -9, -10], [8, 8, -10], [-8, 8, -10]]
    t1 = validate([make_hm("T1", fc, bc)], outline)
    results.append(("T1 无效配对（对应边不平行）",
                    any("无效配对" in s for s in t1), t1))

    # T2 重叠开口
    h_a = make_hm("T2a",
                  [[-10, -10, 0], [0, -10, 0], [0, 0, 0], [-10, 0, 0]],
                  [[-9, -9, -10], [-1, -9, -10], [-1, -1, -10], [-9, -1, -10]])
    h_b = make_hm("T2b",
                  [[-5, -5, 0], [5, -5, 0], [5, 5, 0], [-5, 5, 0]],
                  [[-4, -4, -10], [4, -4, -10], [4, 4, -10], [-4, 4, -10]])
    t2 = validate([h_a, h_b], outline)
    results.append(("T2 重叠开口",
                    any("重叠" in s for s in t2), t2))

    # T3 自交壁/非平面配对：后开口一个角点沿法向错位，
    # 使相邻两个壁的四点不共面（直壁连接不能组成合法平面壁）
    bc3 = [[-8.0, -8.0, -10.0],
           [8.0, -8.0, -10.0],
           [8.0, 8.0, -6.0],    # C2 沿 +z 错位 4mm
           [-8.0, 8.0, -10.0]]
    t3 = validate([make_hm("T3", fc, bc3)], outline)
    results.append(("T3 自交壁/非平面配对",
                    any(("自交" in s) or ("无效配对" in s) or ("不共面" in s)
                        for s in t3), t3))

    # T4 相交函数单元测试：两块平面四边形在空间中正交正长度相交
    # 一块在 y=0 的 x-z 平面，一块在 x=0 的 y-z 平面，交线为 z 轴线段
    qx = [[-5, 0, -5], [5, 0, -5], [5, 0, 5], [-5, 0, 5]]
    qy = [[0, -5, -3], [0, 5, -3], [0, 5, 3], [0, -5, 3]]
    from geom_tools import planar_quads_intersect as _pq
    cross_ok = _pq(qx, qy)
    # 反例：两块仅在端点相接（零长度）不应判相交
    q_touch = [[5, 0, 5], [8, 0, 5], [8, 0, 8], [5, 0, 8]]
    touch_ok = not _pq(qx, q_touch)
    results.append(("T4 壁面正长度相交函数（正交相交/仅点接触不判）",
                    cross_ok and touch_ok,
                    [f"正交相交检出={cross_ok}，零长度接触排除={touch_ok}"]))
    return results
