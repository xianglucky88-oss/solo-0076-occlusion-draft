"""观察线通视与遮挡归因。

核心原则（对应工单要求）：
1. 不能用投影后的单个孔轮廓判断透空；观察线必须依次穿过前、后两个开口，
   且中间不被任何孔壁截住。
2. 擦到孔角/孔壁只有零长度接触（graze），不产生正长度通视。
3. 重叠处按最先截住观察线的实体表面归因（板面前侧 / 孔壁 / 板外零件）。
"""
from __future__ import annotations

from geom_tools import (
    EPS, TOL, GRAZE_TOL, Plane,
    add, sub, mul, dot, cross, normalize, norm,
    point_in_convex_2d,
)

# 标签
VISIBLE = "visible"
FACE_BLOCK = "face"        # 被板面前侧挡住（含前、后面实体）
WALL_BLOCK = "wall"        # 被孔壁挡住（含擦角）
BRACKET_BLOCK = "bracket"  # 被板外零件挡住
GRAZE_MARK = "graze"       # 仅标记零长度擦点，不单独成段


class RayCaster:
    def __init__(self, holes, front_plane: Plane, back_plane: Plane,
                 plate_outline, solids, view_direction):
        self.holes = holes
        self.front_plane = front_plane
        self.back_plane = back_plane
        self.plate_outline = plate_outline  # 2D 逆时针
        self.solids = solids
        self.v = normalize(view_direction)
        self._wall_planes = self._build_wall_planes()

    def _build_wall_planes(self):
        out = []
        for hm in self.holes:
            for w in hm.walls:
                n = cross(sub(w.p1, w.p0), sub(w.p3, w.p0))
                if norm(n) < EPS:
                    continue
                n = normalize(n)
                d = dot(n, w.p0)
                out.append({
                    "hole": hm.hole_id, "wall": w.wall_index,
                    "plane": Plane(w.p0, n), "d": d, "quad": w,
                })
        return out

    # ---------------------------------------------------- 实体命中
    def _plate_face_hit(self, origin):
        """观察线与板前、后面的命中（仅落在板实体范围、不在任何开口内才算）。"""
        hits = []
        for plane, face_name in ((self.front_plane, "front"),
                                 (self.back_plane, "back")):
            lam = plane.ray_lambda(origin, self.v)
            if lam is None or lam <= TOL:
                continue
            p = add(origin, mul(lam, self.v))
            inside, _ = point_in_convex_2d([p[0], p[1]], self.plate_outline)
            if not inside:
                continue
            in_opening = False
            for hm in self.holes:
                poly = [[q[0], q[1]] for q in
                        (hm.front_corners if face_name == "front"
                         else hm.back_corners)]
                ok, _ = point_in_convex_2d([p[0], p[1]], poly)
                if ok:
                    in_opening = True
                    break
            if not in_opening:
                hits.append({"lambda": lam, "kind": FACE_BLOCK,
                             "detail": face_name, "point": p})
        return hits

    def _wall_hit(self, origin):
        """观察线与孔壁平面的命中，命中点必须落在对应壁四边形内。"""
        hits = []
        for wp in self._wall_planes:
            plane = wp["plane"]
            lam = plane.ray_lambda(origin, self.v)
            if lam is None or lam <= TOL:
                continue
            p = add(origin, mul(lam, self.v))
            if not self._point_in_quad(p, wp["quad"]):
                continue
            # 命中位置须在板厚范围
            if not (min(plane.point[2], self.back_plane.point[2]) - TOL
                    <= p[2] <= self.front_plane.point[2] + TOL):
                continue
            hits.append({"lambda": lam, "kind": WALL_BLOCK,
                         "detail": f"{wp['hole']}:W{wp['wall']}",
                         "point": p, "hole": wp["hole"],
                         "wall": wp["wall"]})
        return hits

    @staticmethod
    def _point_in_quad(p, quad):
        q = quad.corners
        n = normalize(cross(sub(q[1], q[0]), sub(q[3], q[0])))
        m = 4
        for i in range(m):
            a, b = q[i], q[(i + 1) % m]
            en = cross(n, sub(b, a))
            if dot(en, sub(p, a)) < -GRAZE_TOL:
                return False
        return True

    def _solid_hit(self, origin):
        """观察线与凸实体（支架）的命中：求各半空间根的交集。"""
        hits = []
        for solid in self.solids:
            lo, hi = 0.0 + TOL, math_inf()
            entry_tag = None
            for hs in solid.halfspaces:
                root = hs.ray_root(origin, self.v)
                g0 = hs.g(origin)
                nd = dot(hs.normal, self.v)
                if abs(nd) < EPS:
                    if g0 < -GRAZE_TOL:
                        lo, hi = 1.0, 0.0
                        break
                    continue
                if nd < 0:  # 向内走，根是入口
                    lo = max(lo, root)
                    if lo == root:
                        entry_tag = hs.tag
                else:       # 向外走，根是出口
                    hi = min(hi, root)
            if hi - lo > GRAZE_TOL and lo > TOL:
                p = add(origin, mul(lo, self.v))
                hits.append({"lambda": lo, "kind": BRACKET_BLOCK,
                             "detail": solid.solid_id, "point": p,
                             "solid": solid.solid_id, "entry": entry_tag})
        return hits

    def cast(self, origin, ignore=None):
        """返回最先截住观察线的实体（λ 最小者，即离观察者最近）。

        ignore: 可调用对象，对命中返回 True 表示忽略（用于从某实体自身
        发出的观察线跳过自遮挡）。
        返回 dict 或 None（None 表示在考察范围内无遮挡）。
        """
        hits = (self._plate_face_hit(origin)
                + self._wall_hit(origin)
                + self._solid_hit(origin))
        if ignore is not None:
            hits = [h for h in hits if not ignore(h)]
        if not hits:
            return None
        hits.sort(key=lambda h: h["lambda"])
        return hits[0]

    # ---------------------------------------------------- 开口约束（仿射于 u）
    def opening_constraints(self, e0, e1):
        """背件边 P(u)=e0+u(e1-e0) 的观察线穿两个开口所需的全部线性约束。

        每个约束返回 (c0, c1)，表示 c0 + c1*u >= 0 时观察线在该开口边内侧。
        """
        w = sub(e1, e0)
        constraints = []
        for hm in self.holes:
            for face_corners, face_name in (
                    (hm.front_corners, "front"),
                    (hm.back_corners, "back")):
                poly = [[q[0], q[1]] for q in face_corners]
                z = face_corners[0][2]
                m = len(poly)
                for i in range(m):
                    ax, ay = poly[i]
                    bx, by = poly[(i + 1) % m]
                    ex, ey = bx - ax, by - ay
                    # 边内法向（逆时针多边形指向内部）
                    nx, ny = -ey, ex
                    # 观察线到 z 平面的 lambda：z_origin + λ v_z = z
                    lam = (z - e0[2]) / self.v[2]
                    # 交点 Q(u) = P(u) + λv 的 x,y
                    qx0 = e0[0] + lam * self.v[0]
                    qy0 = e0[1] + lam * self.v[1]
                    qx1 = w[0]
                    qy1 = w[1]
                    c0 = nx * (qx0 - ax) + ny * (qy0 - ay)
                    c1 = nx * qx1 + ny * qy1
                    constraints.append({
                        "c0": c0, "c1": c1, "hole": hm.hole_id,
                        "face": face_name, "edge": i,
                    })
        return constraints

    # ---------------------------------------------------- 背件边通视分段
    def classify_back_edge(self, e0, e1):
        """对背件边做精确事件点分析，返回分段与擦点信息。"""
        n = len(e0)
        constraints = self.opening_constraints(e0, e1)

        # 事件 u：开口约束根、支架各面根、0、1
        events = {0.0, 1.0}
        for c in constraints:
            if abs(c["c1"]) > EPS:
                root = -c["c0"] / c["c1"]
                if -TOL < root < 1.0 + TOL:
                    events.add(min(1.0, max(0.0, root)))
        w = sub(e1, e0)
        for solid in self.solids:
            for hs in solid.halfspaces:
                # g(P(u)+λv)=0 对 u 的根（λ 随支架面而变，需逐 u 求交，
                # 这里取观察线与面的交点，再反解交点在边上的 u）
                # 等价地：观察线族与该平面交点 X(u)=P(u)+λ(u)v，
                # 令 g(X)=0 解出 λ(u)，再由 X 位于支架入口条件收集根。
                nd = dot(hs.normal, self.v)
                if abs(nd) < EPS:
                    val0 = hs.d - dot(hs.normal, e0)
                    val1 = -dot(hs.normal, w)
                    if abs(val1) > EPS:
                        r = val0 / val1
                        if -TOL < r < 1.0 + TOL:
                            events.add(min(1.0, max(0.0, r)))
                    continue
                # λ(u) = (d - n·(e0+u w)) / (n·v)
                # 支架命中入口 u 即该面 g=0 的 u（在边的观察线族上）
                num0 = hs.d - dot(hs.normal, e0)
                num1 = -dot(hs.normal, w)
                # g(P(u)) = num0 + num1*u ；根：
                if abs(num1) > EPS:
                    r = -num0 / num1
                    if -TOL < r < 1.0 + TOL:
                        events.add(min(1.0, max(0.0, r)))

        us = sorted(events)
        # 中点分类
        segments = []
        grazes = []
        for k in range(len(us) - 1):
            ua, ub = us[k], us[k + 1]
            if ub - ua <= TOL:
                continue
            um = (ua + ub) / 2.0
            p = add(e0, mul(um, w))
            hit = self.cast(p)
            label = VISIBLE if hit is None else hit["kind"]
            segments.append({"u0": ua, "u1": ub, "label": label,
                             "hit": hit})
        # 事件点本身：判定擦角（含边的两个端点 u=0、u=1）
        for u in us:
            p = add(e0, mul(u, w))
            # 是否同时落在某开口角上（同孔同面两条相邻边约束同时为 0）
            corner = self._which_opening_corner(p, constraints, u)
            if corner is None:
                continue
            # 擦角：观察线在该开口角零长度相切。优先取壁面命中；
            # 若壁面与板外零件在同点竞争，仍按“擦孔角”记录零长度接触
            hit = self.cast(p)
            wall_hit = self._wall_hit(p)
            chosen = wall_hit[0] if wall_hit else hit
            if chosen is not None:
                grazes.append({
                    "u": u, "point": p, "hit": chosen,
                    "hole": corner["hole"], "face": corner["face"],
                    "corner": corner["corner"],
                    "also_blocked": None if (hit is None or hit is chosen)
                    else f"{hit['kind']}:{hit['detail']}",
                })
        # 合并同标签相邻段
        merged = []
        for s in segments:
            if merged and merged[-1]["label"] == s["label"] and \
                    abs(merged[-1]["u1"] - s["u0"]) <= TOL:
                merged[-1]["u1"] = s["u1"]
            else:
                merged.append(dict(s))
        return {"segments": merged, "grazes": grazes, "events": us}

    def _which_opening_corner(self, p, constraints, u):
        """若观察线在该 u 正好擦过某开口角，返回角信息。"""
        zeros = []
        for c in constraints:
            val = c["c0"] + c["c1"] * u
            if abs(val) <= GRAZE_TOL:
                zeros.append(c)
        # 同一孔、同一面上两条相邻边约束同时为 0 => 擦角
        from collections import defaultdict
        grp = defaultdict(list)
        for c in zeros:
            grp[(c["hole"], c["face"])].append(c["edge"])
        for (hole, face), edges in grp.items():
            if len(edges) >= 2:
                hm = next(h for h in self.holes if h.hole_id == hole)
                poly = hm.front_corners if face == "front" else hm.back_corners
                # 角点编号 = 两条相邻边的公共端点
                es = set(edges)
                for eidx in es:
                    if (eidx + 1) % len(poly) in es or \
                            (eidx - 1) % len(poly) in es:
                        corner_idx = (eidx + 1) % len(poly) \
                            if (eidx + 1) % len(poly) in es else eidx
                        return {"hole": hole, "face": face,
                                "corner": corner_idx,
                                "point": poly[corner_idx]}
        return None

    # ---------------------------------------------------- 静态边可见性（画线稿用）
    def edge_visibility(self, a, b, owner_kind, samples=48):
        """对一条三维边按观察线采样分类，返回 [(t0,t1,label), ...]。

        owner_kind: 'plate' | 'wall' | 'bracket'
        从边上点发出的观察线忽略该边所属实体自身的自遮挡。
        """
        def make_ignore(kind):
            if kind == "bracket":
                return lambda h: h["kind"] == BRACKET_BLOCK
            if kind == "wall":
                return lambda h: h["kind"] == WALL_BLOCK
            if kind == "plate":
                return lambda h: h["kind"] == FACE_BLOCK
            return None

        ignore = make_ignore(owner_kind)
        labels = []
        for i in range(samples + 1):
            t = i / samples
            p = add(a, mul(t, sub(b, a)))
            hit = self.cast(p, ignore=ignore)
            labels.append(VISIBLE if hit is None else hit["kind"])

        segs = []
        start = 0
        for i in range(1, len(labels)):
            if labels[i] != labels[start]:
                segs.append((start / samples, i / samples, labels[start]))
                start = i
        segs.append((start / samples, 1.0, labels[start]))
        # 合并
        merged = []
        for s in segs:
            if merged and merged[-1][2] == s[2] and \
                    abs(merged[-1][1] - s[0]) < EPS:
                merged[-1] = (merged[-1][0], s[1], s[2])
            else:
                merged.append(s)
        return merged


def math_inf():
    return float("inf")
