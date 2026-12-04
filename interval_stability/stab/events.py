"""视角区间内的边段稳定性：精确事件布置 + 逐格评估。

对每条源边，在 (u, theta) 矩形（u∈[0,1] 为边参数，theta∈工单区间）上布置两类事件曲线：
  1) 面事件 n(面)·v(theta)=0：折边 <-> 轮廓 <-> 不入线 的分界，与 u 无关（水平直线）；
  2) 遮挡事件 det(v(theta), Q(u)-P(u), Q0-P(u))=0：视线与遮挡体某条棱相切，
     是被前景遮住/露出的分界（沿 u 一般为斜线）。
做法：先收集全部事件角 theta（含面事件与棱相切角），再在每个事件角上求每条
相切曲线的 u 交点，用这些点切分 u。逐格取中点重算真实状态，不依赖事件符号推断，
因此数值稳健，并能自然处理：
  - 恰好相切（事件 theta 落在区间边界或与面事件重合）；
  - 零宽角区间（某 u 处遮挡只在单个角度发生，即擦角点）；
  - 名义角与两端均可见、仅中间很窄角域被遮的段（判为不稳定，不许交印实线）。
"""

import math
from .geometry import (
    EPS,
    ANG_EPS,
    edge_state,
    sub,
)


# ----------------------------------------------------------- 三角函数求根
def roots_from_cs(c, s, lo, hi):
    """求 c·cosθ + s·sinθ = 0 在 [lo, hi] 内的全部根。"""
    r = math.hypot(c, s)
    if r <= ANG_EPS:
        return []
    c, s = c / r, s / r
    base = math.atan2(-c, s)
    out = []
    k0 = math.floor((lo - base) / math.pi) - 1
    k1 = math.ceil((hi - base) / math.pi) + 1
    for k in range(k0, k1 + 1):
        theta = base + k * math.pi
        if lo - ANG_EPS <= theta <= hi + ANG_EPS:
            out.append(min(hi, max(lo, theta)))
    return sorted(set(round(t, 12) for t in out))


def face_roots(normal, lo, hi):
    return roots_from_cs(normal[0], normal[1], lo, hi)


# ----------------------------------------------------------- 遮挡相切曲线
def grazing_poly(edge, q0, q1):
    """视线与遮挡棱相切条件 (v(theta) × (Q(u)-P(u))) 的水平分量系数。

    P(u)=P0+u·dP 为源边点，Q(u)=Q0+u·dQ 为遮挡棱上同参数点。
    共线充要条件 v×(Q-P)=0；因 v 无 z 分量，其 x、y 分量恒为零，
    有效条件只有 z 分量：
        [v × (Q-P)]_z = c(u)·cosθ + s(u)·sinθ = 0
    其中 c(u), s(u) 对 u 为线性。返回 g(u)=(c,s) 的一次系数 g0, g1（g2=0）。
    """
    p0 = edge.point(0.0)
    dp = sub(edge.point(1.0), p0)
    w = sub(q0, p0)
    dq = sub(q1, q0)
    a = sub(dq, dp)                       # Q(u)-P(u) = w + u a

    # v(theta) = (cosθ, sinθ, 0)
    # [v × r]_z = cosθ·r_y - sinθ·r_x  => c = r_y, s = -r_x
    g0 = (w[1], -w[0])
    g1 = (a[1], -a[0])
    g2 = (0.0, 0.0)
    return g0, g1, g2


def solve_u_at_theta(g0, g1, g2, theta):
    """给定 theta，解 g(u)·v_perp? 不——直接解 c(u)cosθ+s(u)sinθ=0 的 u∈[0,1]。"""
    kc, ks = math.cos(theta), math.sin(theta)
    A = g2[0] * kc + g2[1] * ks
    B = g1[0] * kc + g1[1] * ks
    C = g0[0] * kc + g0[1] * ks
    out = []
    if abs(A) <= ANG_EPS * ANG_EPS:
        if abs(B) > ANG_EPS * ANG_EPS:
            u = -C / B
            if -EPS <= u <= 1 + EPS:
                out.append(min(1.0, max(0.0, u)))
        return out
    disc = B * B - 4 * A * C
    if disc < -EPS:
        return out
    disc = max(0.0, disc)
    sq = math.sqrt(disc)
    for u in ((-B - sq) / (2 * A), (-B + sq) / (2 * A)):
        if -EPS <= u <= 1 + EPS:
            out.append(min(1.0, max(0.0, u)))
    return sorted(set(round(u, 12) for u in out))


def find_zero_width_pinch(scene, edge, theta, lo, hi):
    """在给定事件角 theta 上，沿 u 扫描遮挡状态，返回零宽擦角点列表。

    遮挡区在 (u, theta) 平面内沿 u 收尖：恰好相切的板棱使某 u 处只有该单点
    角度被遮。这里通过相邻采样的 hidden/非 hidden 切换定位进出点，再二分细化。
    区间端点 (lo/hi) 上的进出属于工单边界而非零宽事件，需排除。
    """
    if abs(theta - lo) <= ANG_EPS or abs(theta - hi) <= ANG_EPS:
        return []
    n = 600
    states = []
    for i in range(n + 1):
        u = i / n
        st, _ = edge_state(scene, edge, u, theta)
        states.append(st == "hidden")
    out = []
    for i in range(n):
        if states[i] != states[i + 1]:
            # 二分细化切换位置
            a, b = i / n, (i + 1) / n
            target = states[i + 1]
            for _ in range(40):
                m = (a + b) / 2
                sm, _ = edge_state(scene, edge, m, theta)
                if (sm == "hidden") == target:
                    b = m
                else:
                    a = m
            u_star = (a + b) / 2
            if 1e-6 < u_star < 1 - 1e-6:
                out.append(round(u_star, 9))
    return sorted(set(out))


# ----------------------------------------------------------- 主分段
class Segment:
    def __init__(self, u_lo, u_hi, states):
        self.u_lo = u_lo
        self.u_hi = u_hi
        self.states = states          # [(theta_lo, theta_hi, state, covers)]
        self.cls = None
        self.subtype = None
        self.witness = None
        self.pinches = []

    def nominal_state(self, theta0):
        for a, b, st, cov in self.states:
            if a <= theta0 <= b:
                return st, cov
        return self.states[0][2], self.states[0][3]


VISIBLE = {"fold", "contour"}


def collect_curves(scene, edge, lo, hi):
    """返回 (曲线列表, 全部事件角)。曲线 = (g0,g1,g2, occluder)。

    有厚度体走棱相切曲线；零厚度墙(Sheet)没有棱，其遮挡只在墙面与视线
    平行的单一角度成立，直接把该平行角作为事件角加入。
    """
    curves = []
    theta_set = set()
    body = edge.body
    for occ in scene.occluders_for(body):
        if not getattr(occ, "edges", None):
            # 零厚度墙：n·v(theta)=0 的根即其唯一遮挡角
            for t in roots_from_cs(occ.normal[0], occ.normal[1], lo, hi):
                theta_set.add(t)
            continue
        for oe in occ.edges:
            q0 = occ.verts[oe.a]
            q1 = occ.verts[oe.b]
            g0, g1, g2 = grazing_poly(edge, q0, q1)
            curves.append((g0, g1, g2, occ))
            # 该曲线在 u=0、u=1 处的相切角必为事件角
            for u_end in (0.0, 1.0):
                ge = g(u_end, g0, g1, g2)
                for t in roots_from_cs(ge[0], ge[1], lo, hi):
                    theta_set.add(t)
    return curves, sorted(theta_set)


def g(u, g0, g1, g2):
    return (
        g0[0] + g1[0] * u + g2[0] * u * u,
        g0[1] + g1[1] * u + g2[1] * u * u,
    )


def classify_edge(scene, edge, lo, hi, theta0):
    body = edge.body

    face_thetas = []
    for fid in edge.faces:
        face_thetas.extend(face_roots(body.faces[fid].normal, lo, hi))

    curves, curve_thetas = collect_curves(scene, edge, lo, hi)
    all_theta = sorted(set([lo, hi] + face_thetas + curve_thetas))

    # 零宽擦角：在每个事件角上沿 u 直接扫描遮挡进出点
    pinch_records = []
    pinch_u = set()
    for theta in all_theta:
        for u_star in find_zero_width_pinch(scene, edge, theta, lo, hi):
            pinch_u.add(u_star)
            pinch_records.append((u_star, theta, "zero-width"))

    # u 切分点：每条曲线在每个事件角上的 u 交点 + 零宽擦角 u
    u_cuts = {0.0, 1.0} | pinch_u
    for g0, g1, g2, occ in curves:
        for theta in all_theta:
            for u in solve_u_at_theta(g0, g1, g2, theta):
                u_cuts.add(u)
    u_cuts = sorted(u_cuts)

    segments = []
    for i in range(len(u_cuts) - 1):
        ua, ub = u_cuts[i], u_cuts[i + 1]
        if ub - ua <= EPS:
            continue
        um = (ua + ub) / 2
        states = []
        for j in range(len(all_theta) - 1):
            ta, tb = all_theta[j], all_theta[j + 1]
            if tb - ta <= ANG_EPS:
                continue  # 零宽角区间：不成格，仅保留擦角记录
            tm = (ta + tb) / 2
            st, cov = edge_state(scene, edge, um, tm)
            states.append((ta, tb, st, cov))
        seg = Segment(ua, ub, states)
        seg.pinches = [p for p in pinch_records if ua - EPS <= p[0] <= ub + EPS]
        _classify_segment(seg, lo, hi, theta0)
        segments.append(seg)

    merged = []
    for seg in segments:
        if merged and _same_class(merged[-1], seg):
            merged[-1].u_hi = seg.u_hi
            merged[-1].pinches.extend(seg.pinches)
        else:
            merged.append(seg)

    return merged, sorted(set(pinch_records)), sorted(face_thetas), all_theta, u_cuts


def _classify_segment(seg, lo, hi, theta0):
    kinds = {st for (_a, _b, st, _c) in seg.states}
    visible_kinds = kinds & VISIBLE
    has_hidden = "hidden" in kinds
    has_off = "off" in kinds

    if kinds <= {"off"}:
        seg.cls = "never-line"
        return
    # 稳定：全程可见且只有同一种实线线型；纯隐藏/含 off/改类都不稳定
    if not has_hidden and not has_off and len(visible_kinds) == 1:
        seg.cls = "stable"
        return

    seg.cls = "unstable"
    # 不稳定子类：reclass=仅线型改类(折边<->轮廓/不入线)，occluded=含前景遮挡
    seg.subtype = "occluded" if has_hidden else "reclass"
    witness = {"visible": None, "hidden": None, "off": None,
               "reclass_from": None, "reclass_to": None}
    for a, b, st, cov in seg.states:
        tm = (a + b) / 2
        if st in VISIBLE and witness["visible"] is None:
            witness["visible"] = (tm, st, a, b)
        if st == "hidden" and witness["hidden"] is None:
            witness["hidden"] = (tm, [c[0] for c in cov], a, b)
        if st == "off" and witness["off"] is None:
            witness["off"] = (tm, a, b)
    # 改类见证：相邻状态带之间的线型转换（如折边->轮廓）
    bands = [st for (_a, _b, st, _c) in seg.states]
    for x, y in zip(bands, bands[1:]):
        if x != y and x in (VISIBLE | {"off"}) and y in (VISIBLE | {"off"}):
            witness["reclass_from"] = x
            witness["reclass_to"] = y
            break
    seg.witness = witness


def _same_class(s1, s2):
    if s1.cls != s2.cls:
        return False
    if s1.cls == "stable":
        k1 = {st for (_a, _b, st, _c) in s1.states if st in VISIBLE}
        k2 = {st for (_a, _b, st, _c) in s2.states if st in VISIBLE}
        return k1 == k2
    # never-line 一律合并；unstable 不合并（见证方向需逐段保留）
    return s1.cls == "never-line"


# ----------------------------------------------------------- 稠密交叉核对
def dense_cross_check(scene, edge, segments, lo, hi, u_cuts=None,
                      n_u=41, n_t=121):
    """独立稠密采样复核每段分类，返回不一致列表（应为空）。"""
    if u_cuts is None:
        u_cuts = []
    problems = []
    us = [i / (n_u - 1) for i in range(n_u)]
    thetas = [lo + (hi - lo) * j / (n_t - 1) for j in range(n_t)]
    for u in us:
        # 落在切分边界（零宽擦角点）上的采样点不属于任何开区间常状态格，跳过
        if any(abs(u - c) <= EPS for c in u_cuts[1:-1]):
            continue
        seg = next((s for s in segments
                    if s.u_lo + EPS < u < s.u_hi - EPS), None)
        if seg is None:
            continue
        for theta in thetas:
            st, _ = edge_state(scene, edge, u, theta)
            if seg.cls == "stable" and st not in VISIBLE:
                problems.append((round(u, 3), round(theta, 4), st, seg.cls))
            if seg.cls == "never-line" and st in VISIBLE:
                problems.append((round(u, 3), round(theta, 4), st, seg.cls))
    return problems
