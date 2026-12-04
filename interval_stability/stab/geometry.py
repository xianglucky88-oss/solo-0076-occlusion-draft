"""几何核心：向量运算、凸多面体、绕固定参考轴的正交相机与遮挡判定。

坐标系约定
--------
参考轴（转动轴）为世界 z 轴，纸面竖直向上也是 z，因此转动时纸面方向不变。
名义视向（theta=0，视线指向观察者）为 +x 方向：
    toward(theta) = (cos theta, sin theta, 0)
    right(theta)  = (-sin theta, cos theta, 0)   # 纸面水平方向
纸面坐标 paper(p) = (p·right, p_z)，比例恒为 1。
"""

import math
from functools import reduce

EPS = 1e-9
ANG_EPS = 1e-10
OCC_EPS = 1e-8


# ---------------------------------------------------------------- 向量
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def scale(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = norm(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def lerp(a, b, u):
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
    )


def det3(a, b, c):
    return dot(a, cross(b, c))


# ---------------------------------------------------------------- 相机
AXIS = (0.0, 0.0, 1.0)
E1 = (1.0, 0.0, 0.0)
E2 = (0.0, 1.0, 0.0)


def toward(theta):
    return (math.cos(theta), math.sin(theta), 0.0)


def right(theta):
    return (-math.sin(theta), math.cos(theta), 0.0)


def paper(p, theta):
    r = right(theta)
    return (dot(p, r), p[2])


# ---------------------------------------------------------------- 网格
class Face:
    def __init__(self, fid, body, verts):
        self.id = fid
        self.body = body
        self.verts = tuple(verts)
        a, b, c = body.verts[verts[0]], body.verts[verts[1]], body.verts[verts[2]]
        n = cross(sub(b, a), sub(c, a))
        if norm(n) < EPS:
            raise ValueError("退化面")
        self.normal = unit(n)
        # 平面方程 n·x + d = 0，强制 n 朝外（与“面心 - 实体中心”同向）
        centroid = scale(
            reduce(add, (body.verts[v] for v in verts)), 1.0 / len(verts)
        )
        if dot(self.normal, sub(centroid, body.center)) < 0:
            self.normal = scale(self.normal, -1.0)
        self.d = -dot(self.normal, body.verts[verts[0]])


class Edge:
    def __init__(self, eid, body, a, b):
        self.id = eid
        self.body = body
        self.a = a
        self.b = b
        self.faces = []  # 邻接面 id，流形边为 2，开边为 1

    @property
    def key(self):
        return (min(self.a, self.b), max(self.a, self.b))

    def point(self, u):
        return lerp(self.body.verts[self.a], self.body.verts[self.b], u)


class Body:
    def __init__(self, name, verts, polygons):
        self.name = name
        self.verts = [tuple(v) for v in verts]
        self.center = scale(reduce(add, self.verts), 1.0 / len(self.verts))
        self.faces = []
        edge_map = {}
        for poly in polygons:
            fid = len(self.faces)
            face = Face(fid, self, poly)
            self.faces.append(face)
            for i in range(len(poly)):
                x, y = poly[i], poly[(i + 1) % len(poly)]
                key = (min(x, y), max(x, y))
                if key not in edge_map:
                    edge_map[key] = Edge(len(edge_map), self, key[0], key[1])
                edge_map[key].faces.append(fid)
        self.edges = sorted(edge_map.values(), key=lambda e: e.key)
        for e in self.edges:
            if len(e.faces) > 2:
                raise ValueError("非流形边: %s" % (e.key,))
        self.bbox = [
            (min(v[d] for v in self.verts), max(v[d] for v in self.verts))
            for d in range(3)
        ]

    def ray_hit(self, p, v, skip_t=OCC_EPS):
        """凸体板件法：射线 p + t v（t>=0）是否穿入体内部。

        用轴对齐包围盒做稳健 slab 求交（对近切向视线不敏感），
        返回 (是否命中, 入射参数 t, 板件厚度 exit-enter)。
        """
        lo, hi = 0.0, math.inf
        for axis in range(3):
            o = p[axis]
            bmin, bmax = self.bbox[axis]
            d = v[axis]
            if abs(d) < 1e-12:
                if o < bmin - EPS or o > bmax + EPS:
                    return False, math.inf, 0.0
                continue
            t1 = (bmin - o) / d
            t2 = (bmax - o) / d
            if t1 > t2:
                t1, t2 = t2, t1
            lo = max(lo, t1)
            hi = min(hi, t2)
        if hi < lo - EPS or hi <= skip_t:
            return False, math.inf, 0.0
        return True, lo, hi - lo


class Sheet:
    """零厚度矩形薄板（双面墙）。

    用于构造严格零宽角区间：当且仅当视线方向与墙面平行（在墙平面内）时，
    墙上的点才会在该单一角度挡住其后的源边；偏离任意小角度即不遮挡。
    几何上用矩形四角描述，ray_hit 退化为“视线与共面矩形相交且 t>0”。
    """

    def __init__(self, name, corners):
        # corners: 4 个共面顶点，按顺序给出矩形
        self.name = name
        self.verts = [tuple(v) for v in corners]
        a, b, c = self.verts[0], self.verts[1], self.verts[2]
        n = cross(sub(b, a), sub(c, a))
        if norm(n) < EPS:
            raise ValueError("零厚度墙退化")
        self.normal = unit(n)
        self.d = -dot(self.normal, a)
        self.center = scale(reduce(add, self.verts), 0.25)
        self.bbox = [
            (min(v[d] for v in self.verts), max(v[d] for v in self.verts))
            for d in range(3)
        ]
        self.edges = []
        self.faces = []

    def ray_hit(self, p, v, skip_t=OCC_EPS):
        nn = dot(self.normal, v)
        np = dot(self.normal, p) + self.d
        if abs(nn) >= 1e-12:
            # 非平行角：零厚度墙被视线直接穿过，不构成遮挡
            return False, math.inf, 0.0
        # 视线与墙平行（零宽角度）：射线在墙平面内，
        # 与矩形范围有 t>=0 交点才命中
        if abs(np) <= 1e-7 and self._ray_rect_parallel(p, v, self.verts[0]):
            return True, 0.0, 0.0
        return False, math.inf, 0.0

    def _ray_rect_parallel(self, p, v, a):
        e1 = sub(self.verts[1], a)
        e2 = sub(self.verts[3], a)
        # 把 p、v 投到矩形局部基 (e1, e2)，判断射线与 [0,1]² 是否有 t>=0 交点
        px = dot(sub(p, a), e1) / dot(e1, e1)
        py = dot(sub(p, a), e2) / dot(e2, e2)
        vx = dot(v, e1) / dot(e1, e1)
        vy = dot(v, e2) / dot(e2, e2)
        lo, hi = 0.0, math.inf
        for o, d, bound in ((px, vx, 1.0), (py, vy, 1.0)):
            if abs(d) < 1e-12:
                if o < -1e-9 or o > bound + 1e-9:
                    return False
                continue
            t1, t2 = -o / d, (bound - o) / d
            if t1 > t2:
                t1, t2 = t2, t1
            lo, hi = max(lo, t1), min(hi, t2)
        return hi >= lo and hi >= 0.0

    def _inside(self, q):
        # 用两条邻边的局部坐标判断 q 是否落在矩形内
        a, b, d = self.verts[0], self.verts[1], self.verts[3]
        e1, e2 = sub(b, a), sub(d, a)
        w = sub(q, a)
        u = dot(w, e1) / dot(e1, e1)
        ww = dot(w, e2) / dot(e2, e2)
        return -1e-9 <= u <= 1 + 1e-9 and -1e-9 <= ww <= 1 + 1e-9


class Scene:
    def __init__(self, name, bodies):
        self.name = name
        self.bodies = bodies

    def all_edges(self):
        for body in self.bodies:
            for edge in body.edges:
                yield body, edge

    def occluders_for(self, body):
        return [b for b in self.bodies if b is not body]


# ------------------------------------------------------------- 状态判定
# 状态种类：
#   fold     两张邻接面均朝前 —— 折边实线
#   contour  仅一张邻接面朝前 —— 轮廓实线
#   off      两张邻接面均背朝 —— 不入线（自遮挡）
#   hidden   本应可见，但被前景物体遮住 —— 隐藏虚线
#   grazing  恰好切在相切分界上（仅事件点使用）
def edge_state(scene, edge, u, theta, exact=False):
    v = toward(theta)
    if len(edge.faces) == 2:
        body = edge.body
        d0 = dot(body.faces[edge.faces[0]].normal, v)
        d1 = dot(body.faces[edge.faces[1]].normal, v)
        if exact and (abs(d0) <= ANG_EPS or abs(d1) <= ANG_EPS):
            base = "grazing"
        else:
            # 与参考轴平行的面（如水平面）n·v 恒为 0，按“不朝前”处理
            f0, f1 = d0 > ANG_EPS, d1 > ANG_EPS
            if f0 and f1:
                base = "fold"
            elif f0 or f1:
                base = "contour"
            else:
                base = "off"
    else:
        body = edge.body
        d = dot(body.faces[edge.faces[0]].normal, v)
        if exact and abs(d) <= ANG_EPS:
            base = "grazing"
        else:
            base = "fold" if d > ANG_EPS else "off"

    p = edge.point(u)
    covers = []
    if base != "off":
        for other in scene.occluders_for(body):
            hit, t, thick = other.ray_hit(p, v)
            if hit:
                covers.append((other.name, t, thick))
    if covers:
        return "hidden", covers
    return base, []


# ------------------------------------------------------------- 造体工具
def box(name, center, size):
    cx, cy, cz = center
    hx, hy, hz = (size[0] / 2, size[1] / 2, size[2] / 2)
    coords = [
        (cx - hx, cy - hy, cz - hz),
        (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz),
        (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz),
        (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz),
        (cx - hx, cy + hy, cz + hz),
    ]
    quads = [
        (0, 3, 2, 1),  # 底 -z
        (4, 5, 6, 7),  # 顶 +z
        (0, 1, 5, 4),  # -y
        (2, 3, 7, 6),  # +y
        (0, 4, 7, 3),  # -x
        (1, 2, 6, 5),  # +x
    ]
    return Body(name, coords, quads)


def prism(name, polygon_xy, z_lo, z_hi):
    """沿 z 挤出的棱柱，polygon_xy 为底面逆时针多边形。"""
    n = len(polygon_xy)
    verts = [(x, y, z_lo) for (x, y) in polygon_xy]
    verts += [(x, y, z_hi) for (x, y) in polygon_xy]
    polys = []
    for i in range(n):
        j = (i + 1) % n
        polys.append((i, j, n + j, n + i))      # 侧面
    polys.append(tuple(range(n - 1, -1, -1)))   # 底面
    polys.append(tuple(range(n, 2 * n)))        # 顶面
    return Body(name, verts, polys)
