"""机罩贯通孔检修视线检查 — 几何工具模块。

运行方式（隔离模式，避免从数据目录加载任何被植入的同名模块）：
    python3 -I inspect_cover.py <workorder.json> <out_dir>
"""
from __future__ import annotations

import math
from dataclasses import dataclass

EPS = 1e-9
TOL = 1e-7       # 一般点在线/在面上的容差
GRAZE_TOL = 1e-6  # 擦角（零长度接触）判定容差


# ---------------------------------------------------------------- 向量运算
def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def mul(s, a):
    return [s * a[0], s * a[1], s * a[2]]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def norm(a):
    return math.sqrt(dot(a, a))


def normalize(a):
    n = norm(a)
    if n < EPS:
        raise ValueError("零向量不能归一化")
    return [a[0] / n, a[1] / n, a[2] / n]


def lerp(a, b, t):
    return [a[i] + (b[i] - a[i]) * t for i in range(3)]


# ---------------------------------------------------------------- 数据结构
@dataclass
class Plane:
    """由点与法向给出的平面 n·x = d。"""
    point: list
    normal: list

    @property
    def d(self):
        return dot(self.normal, self.point)

    def side(self, p):
        return dot(self.normal, p) - self.d

    def ray_lambda(self, origin, direction):
        """观察线 origin + λ·direction 与平面的交点参数 λ；平行返回 None。"""
        denom = dot(self.normal, direction)
        if abs(denom) < EPS:
            return None
        return (self.d - dot(self.normal, origin)) / denom


@dataclass
class WallQuad:
    """一个孔壁：由前开口边与对应后开口边连接成的四边形（设计上应为平面）。"""
    hole_id: str
    wall_index: int
    p0: list          # 前边起点（z=z_f）
    p1: list          # 前边终点
    p2: list          # 后边终点（z=z_b）
    p3: list          # 后边起点

    @property
    def corners(self):
        return [self.p0, self.p1, self.p2, self.p3]


@dataclass
class HoleModel:
    hole_id: str
    z_front: float
    z_back: float
    front_corners: list   # 3D 点，z=z_front，逆时针
    back_corners: list    # 3D 点，z=z_back，逆时针
    walls: list           # list[WallQuad]
    front_plane: Plane
    back_plane: Plane


@dataclass
class HalfSpace:
    """半空间 n·x <= d。"""
    normal: list
    d: float
    tag: str

    def g(self, p):
        return self.d - dot(self.normal, p)  # >=0 表示在内部

    def ray_root(self, origin, direction):
        """g(origin + λ direction)=0 的 λ；平行返回 None。"""
        denom = dot(self.normal, direction)
        if abs(denom) < EPS:
            return None
        return (self.d - dot(self.normal, origin)) / denom


@dataclass
class ConvexSolid:
    """由半空间交定义的凸实体（板外支架），另存顶点用于画线稿。"""
    solid_id: str
    part_of_plate: bool
    halfspaces: list   # list[HalfSpace]
    vertices: list     # list[3D point]

    def contains(self, p, tol=TOL):
        return all(h.g(p) >= -tol for h in self.halfspaces)

    def enumerate_vertices(self, tol=TOL):
        """枚举每三个半空间平面的交点，保留在所有半空间内者作为顶点。"""
        from itertools import combinations
        verts = []
        hs = self.halfspaces
        for tri in combinations(range(len(hs)), 3):
            rows = [hs[i] for i in tri]
            a = [rows[0].normal, rows[1].normal, rows[2].normal]
            det = _det3(a)
            if abs(det) < EPS:
                continue
            rhs = [r.d for r in rows]
            p = _solve3(a, rhs, det)
            if self.contains(p, tol):
                if not any(norm(sub(p, q)) < GRAZE_TOL for q in verts):
                    verts.append(p)
        self.vertices = verts
        return verts


def _det3(a):
    return (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1])
            - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
            + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))


def _solve3(a, rhs, det):
    def col(repl):
        m = [row[:] for row in a]
        for i in range(3):
            m[i][repl] = rhs[i]
        return _det3(m) / det
    return [col(0), col(1), col(2)]


# ---------------------------------------------------------------- 二维多边形工具
def point_in_convex_2d(p, poly):
    """p=(x,y) 是否在逆时针凸多边形 poly 内（含边界）。返回 (inside, 各边外侧距离最小值)。"""
    inside = True
    worst = math.inf
    m = len(poly)
    for i in range(m):
        a = poly[i]
        b = poly[(i + 1) % m]
        ex = b[0] - a[0]
        ey = b[1] - a[1]
        s = ex * (p[1] - a[1]) - ey * (p[0] - a[0])
        worst = min(worst, s)
        if s < -TOL:
            inside = False
    return inside, worst


def segments_intersect_2d(p1, p2, q1, q2):
    """两二维线段是否在内部（正长度）相交；仅端点接触不算。"""
    def cross2(a, b):
        return a[0] * b[1] - a[1] * b[0]

    r = sub2(p2, p1)
    s = sub2(q2, q1)
    rxs = cross2(r, s)
    if abs(rxs) < EPS:
        return False
    qp = sub2(q1, p1)
    t = cross2(qp, s) / rxs
    u = cross2(qp, r) / rxs
    return TOL < t < 1.0 - TOL and TOL < u < 1.0 - TOL


def sub2(a, b):
    return [a[0] - b[0], a[1] - b[1]]


def dot2(a, b):
    return a[0] * b[0] + a[1] * b[1]


def norm2(a):
    return math.sqrt(dot2(a, a))


def normalize2(a):
    n = norm2(a)
    if n < EPS:
        raise ValueError("零向量不能归一化")
    return [a[0] / n, a[1] / n]


def polygon_is_simple_convex(poly):
    """逆时针简单凸多边形检查。返回 (ok, message)。"""
    m = len(poly)
    if m < 3:
        return False, "顶点数少于 3"
    signs = []
    for i in range(m):
        a = poly[i]
        b = poly[(i + 1) % m]
        c = poly[(i + 2) % m]
        s = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        signs.append(s)
    if any(s < -TOL for s in signs):
        return False, "多边形非凸或顶点顺序不是逆时针"
    # 自交检查（凸且同向即简单，额外保险做线段相交）
    for i in range(m):
        for j in range(i + 1, m):
            if j == i or (j + 1) % m == i or (i + 1) % m == j:
                continue
            if segments_intersect_2d(poly[i], poly[(i + 1) % m],
                                     poly[j], poly[(j + 1) % m]):
                return False, "多边形自交"
    return True, ""


# ---------------------------------------------------------------- 四边形平面性与相交
def quad_planarity(quad):
    """四点共面性检查。返回 (ok, max_deviation)。"""
    n = cross(sub(quad[1], quad[0]), sub(quad[3], quad[0]))
    nn = norm(n)
    if nn < EPS:
        return False, math.inf
    n = mul(1.0 / nn, n)
    d = dot(n, quad[0])
    dev = max(abs(dot(n, q) - d) for q in quad)
    return dev <= TOL, dev


def _coplanar_line_seg_intersection(origin, line_dir, v0, v1):
    """共面直线 O+t·d 与线段 v0+u·(v1-v0) 的 (t,u)；平行返回 None。"""
    e = sub(v1, v0)
    cr = cross(line_dir, e)
    denom = dot(cr, cr)
    if denom < EPS:
        return None
    diff = sub(v0, origin)
    t = dot(cross(diff, e), cr) / denom
    u = dot(cross(diff, line_dir), cr) / denom
    return t, u


def _ray_triangle_params(origin, line_dir, tri):
    """直线与共面三角形的交段参数 (t0,t1)；无正长度交段返回 None。

    直线是两壁平面的交线，与三角形共面。求直线与三条边的交点：
    - 两个不同根 => 穿过三角形，区间为两根之间；
    - 单根（擦顶点/切边）=> 零长度，返回 (t,t) 供调用方按容差排除。
    """
    a, b, c = tri
    n = cross(sub(b, a), sub(c, a))
    if norm(n) < EPS:
        return None
    if abs(dot(normalize(n), sub(origin, a))) > GRAZE_TOL:
        return None
    roots = []
    for v0, v1 in ((a, b), (b, c), (c, a)):
        sol = _coplanar_line_seg_intersection(origin, line_dir, v0, v1)
        if sol is None:
            continue
        t, u = sol
        if -GRAZE_TOL <= u <= 1.0 + GRAZE_TOL:
            roots.append(t)
    if not roots:
        return None
    roots.sort()
    # 合并数值上相同的根
    uniq = [roots[0]]
    for t in roots[1:]:
        if t - uniq[-1] > GRAZE_TOL:
            uniq.append(t)
    if len(uniq) == 1:
        return uniq[0], uniq[0]
    return uniq[0], uniq[-1]


def planar_quads_intersect(q_a, q_b):
    """两个平面四边形是否存在正长度的交线（共享边/仅点接触不算自交）。

    求两平面交线，用射线-共面三角形求交得到交线落在每块壁内的参数
    区间，区间重叠长度 > 容差才判定正长度相交。
    """
    na = cross(sub(q_a[1], q_a[0]), sub(q_a[2], q_a[0]))
    nb = cross(sub(q_b[1], q_b[0]), sub(q_b[2], q_b[0]))
    if norm(na) < EPS or norm(nb) < EPS:
        return False
    na = normalize(na)
    nb = normalize(nb)
    pa = Plane(q_a[0], na)
    pb = Plane(q_b[0], nb)
    w = cross(na, nb)
    if norm(w) < EPS:
        return False  # 平行平面
    dir_line = normalize(w)
    da, db = pa.d, pb.d
    denom = dot(w, w)
    origin_line = mul(
        1.0 / denom,
        add(mul(da, cross(na, w)), mul(db, cross(w, na))))

    def quad_interval(quad):
        lo, hi = math.inf, -math.inf
        hit = False
        for tri in ((quad[0], quad[1], quad[2]),
                    (quad[0], quad[2], quad[3])):
            iv = _ray_triangle_params(origin_line, dir_line, tri)
            if iv is None:
                continue
            hit = True
            lo = min(lo, iv[0])
            hi = max(hi, iv[1])
        return (lo, hi) if hit else None

    ia = quad_interval(q_a)
    ib = quad_interval(q_b)
    if ia is None or ib is None:
        return False
    lo = max(ia[0], ib[0])
    hi = min(ia[1], ib[1])
    return hi - lo > TOL


def convex_polygons_overlap_2d(poly_a, poly_b):
    """两个同向凸多边形是否在投影面上有正面积重叠（SAT）。"""
    def axes(poly):
        out = []
        m = len(poly)
        for i in range(m):
            e = sub2(poly[(i + 1) % m], poly[i])
            out.append(normalize2([-e[1], e[0]]))
        return out

    for ax in axes(poly_a) + axes(poly_b):
        pa = [dot2(p, ax) for p in poly_a]
        pb = [dot2(p, ax) for p in poly_b]
        # 仅当投影区间存在“正长度”重叠才算重叠；恰好相接（重叠长度≈0）
        # 属于零面积接触，不算重叠开口
        overlap = min(max(pa), max(pb)) - max(min(pa), min(pb))
        if overlap <= TOL:
            return False
    return True
