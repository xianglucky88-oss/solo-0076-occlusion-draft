"""数值原型 v3：凸多边形直接遮挡判定（不二次三角化）。

关键设计：
  * 每个候选遮挡三角先近裁成凸多边形（界外剩余实体区域）；
  * inside：屏幕线段对整个凸多边形做有向半平面测试，边函数沿屏幕线段线性，
    仍可用 positive() 求参数区间——无需把裁后多边形再三角化，杜绝扇形退化；
  * 深度：裁后多边形与原三角共面，用原三角平面做射线 u 判定；
  * 近裁产生的新边只存在于遮挡体，绝不成为出图工程边。
"""
import json
import math

EPS = 1e-9
DIST_EPS = 1e-8

def sub(a, b): return [a[i]-b[i] for i in range(3)]
def add(a, b): return [a[i]+b[i] for i in range(3)]
def dot(a, b): return sum(a[i]*b[i] for i in range(3))
def cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def norm(a): return math.sqrt(dot(a, a))
def unit(a):
    n = norm(a); return [a[i]/n for i in range(3)]
def mix(a, b, t): return [a[i]+(b[i]-a[i])*t for i in range(3)]

class Cam:
    def __init__(self, eye, toward, up, focal, near):
        self.eye = eye
        self.toward = unit(toward)
        self.right = unit(cross(up, self.toward))
        self.upv = cross(self.toward, self.right)
        self.focal = focal
        self.near = near
    def depth(self, p): return dot(sub(p, self.eye), self.toward)
    def project(self, p):
        d = sub(p, self.eye)
        z = dot(d, self.toward)
        return (self.focal*dot(d, self.right)/z, self.focal*dot(d, self.upv)/z), z
    def ndc(self, p):
        """未归一化齐次裁剪坐标 (f*x, f*y, z)。"""
        d = sub(p, self.eye)
        return [self.focal*dot(d, self.right), self.focal*dot(d, self.upv),
                dot(d, self.toward)]

def clip_segment(p0, p1, cam):
    d0, d1 = cam.depth(p0), cam.depth(p1)
    i0, i1 = 0.0, 1.0
    if d0 < cam.near:
        if d1 < cam.near: return None
        t = (cam.near-d0)/(d1-d0); p0, i0, d0 = mix(p0, p1, t), t, cam.near
    if d1 < cam.near:
        t = (cam.near-d0)/(d1-d0); p1, i1 = mix(p0, p1, t), t
    return p0, p1, i0, i1

def clip_polygon(poly, cam):
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i+1) % len(poly)]
        da, db = cam.depth(a), cam.depth(b)
        ain, bin_ = da >= cam.near-EPS, db >= cam.near-EPS
        if ain and bin_: out.append(b)
        elif ain and not bin_: out.append(mix(a, b, (cam.near-da)/(db-da)))
        elif not ain and bin_:
            out.append(mix(a, b, (cam.near-da)/(db-da))); out.append(b)
    return out

def oriented(p, a, b):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])

def cross3(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]

def positive(lo, hi, a, b):
    if a < -EPS and b < -EPS: return None
    if a < -EPS: lo = max(lo, -a/(b-a))
    if b < -EPS: hi = min(hi, -a/(b-a))
    return None if hi-lo <= 1e-12 else (lo, hi)

def polygon_inside_q(poly_screen, proj_at, qa, qb, q_to_t):
    """凸多边形与原边投影的重叠区间，透视正确参数化 q=1/z。

    屏幕有向边函数关于 q 线性。q 沿原边可能递减，故在递增的内部参数
    r∈[0,1] 上求根（q(r)=qa+(qb-qa)r），再把 r 端点映回原边 t。
    """
    k = len(poly_screen)
    area2 = sum(oriented(poly_screen[0], poly_screen[i], poly_screen[(i+1) % k])
                for i in range(1, k-1))
    if abs(area2) < DIST_EPS: return None
    sgn = 1.0 if area2 > 0 else -1.0
    pa, pb = proj_at(qa), proj_at(qb)
    rlo, rhi = 0.0, 1.0
    for i in range(k):
        a, b = poly_screen[i], poly_screen[(i+1) % k]
        f0 = sgn*oriented(pa, a, b)
        f1 = sgn*oriented(pb, a, b)
        r = positive(rlo, rhi, f0, f1)
        if r is None: return None
        rlo, rhi = r
    q_lo = qa + (qb-qa)*rlo
    q_hi = qa + (qb-qa)*rhi
    t_lo, t_hi = q_to_t(q_lo), q_to_t(q_hi)
    return min(t_lo, t_hi), max(t_lo, t_hi)

def ray_u(p_edge, dir_edge, plane_pt, n):
    den = dot(n, dir_edge)
    if abs(den) < DIST_EPS: return None
    return dot(n, sub(plane_pt, p_edge))/den

def wedge():
    Y = 1.5
    A = [0.0, Y, 1.0]; B = [0.0, Y, 8.0]
    LA = [0.0, -0.5, 1.0]; LB = [0.0, -0.5, 8.0]
    RA = [0.45, -0.35, 1.0]; RB = [0.45, -0.35, 8.0]
    verts = [A, B, LA, LB, RA, RB]
    tris = [[0,2,3],[0,3,1], [0,1,5],[0,5,4], [2,4,5],[2,5,3], [0,4,2], [1,3,5]]
    return verts, tris, (0, 1)

def plate(m=1.5, c=3.6, w=1.2, y0=1.30, y1=1.55, h=0.02):
    """斜薄板六面体，中心面 z=m*x+c，跨近面（中心近端 1.8<2，薄两层分置近面两侧）。

    AB 脊在世界 y=1.5、x=0；板在 x=0（深度 c=3.6）屏幕 y 带含翻转屏
    y=1.5/c，投影只盖 AB 中段，两端可见，带内出现前后翻转。
    """
    plane = lambda x, y: [x, y, m*x+c]
    center = [plane(-w, y0), plane(-w, y1), plane(w, y1), plane(w, y0)]
    n = unit(cross(sub(center[1], center[0]), sub(center[2], center[0])))
    front = [add(p, [h*k for k in n]) for p in center]
    back = [sub(p, [h*k for k in n]) for p in center]
    verts = front + back
    f, b = [0,1,2,3], [4,5,6,7]
    tris = [[f[0],f[1],f[2]],[f[0],f[2],f[3]],
            [b[0],b[2],b[1]],[b[0],b[3],b[2]]]
    for i in range(4):
        j = (i+1) % 4
        tris += [[f[i],b[i],b[j]],[f[i],b[j],f[j]]]
    return verts, tris

def tnormal(verts, t):
    return unit(cross(sub(verts[t[1]], verts[t[0]]), sub(verts[t[2]], verts[t[0]])))

def main():
    cam = Cam([0,0,0],[0,0,1],[0,1,0], 1.0, 2.0)
    wv, wt, ab = wedge()
    pv, pt = plate()
    base = len(wv)
    verts = wv + pv
    tris = wt + [[k+base for k in t] for t in pt]

    A, B = wv[ab[0]], wv[ab[1]]
    assert abs(cam.depth(A)-1.0) < EPS and abs(cam.depth(B)-8.0) < EPS
    pa, pb, i0, i1 = clip_segment(A, B, cam)
    print("AB 深度 1..8，近裁保留原边参数 [%.4f, %.4f]" % (i0, i1))
    sPA, sPB = cam.project(pa)[0], cam.project(pb)[0]
    print("裁后端点屏幕", [round(v,4) for v in sPA], [round(v,4) for v in sPB])
    # 透视正确参数化：q=1/z。边点屏幕坐标关于 q 线性，inside 在 q 空间求根。
    zA, zB = cam.depth(pa), cam.depth(pb)
    qa, qb = 1.0/zA, 1.0/zB
    def q_to_t(q):
        z = 1.0/q
        return (z-cam.depth(A))/(cam.depth(B)-cam.depth(A))
    def proj_at_q(q):
        t = q_to_t(q)
        return cam.project(mix(A, B, t))[0]
    nL, nR = tnormal(verts, wt[0]), tnormal(verts, wt[2])
    print("AB 邻面法线点积 %.4f（cos35=%.4f，应为折边）" % (dot(nL,nR), math.cos(math.radians(35))))

    # 板跨近面核对：原始（未裁）板顶点须有近面内、外两侧
    raw_depths = [cam.depth(p) for p in pv]
    print("板原始深度范围 %.3f..%.3f（须含 <near=2 与 >2，即跨近面）"
          % (min(raw_depths), max(raw_depths)))
    assert min(raw_depths) < cam.near and max(raw_depths) > cam.near

    hidden, behind = [], []
    for t in tris[len(wt):]:
        cp = clip_polygon([verts[k] for k in t], cam)
        if len(cp) < 3: continue
        poly_scr = [cam.project(p)[0] for p in cp]
        r = polygon_inside_q(poly_scr, proj_at_q, qa, qb, q_to_t)
        if not r: continue
        lo, hi = r
        n = tnormal(verts, t)
        u0 = ray_u(A, sub(B,A), verts[t[0]], n); u1 = ray_u(B, sub(B,A), verts[t[0]], n)
        if u0 is None:
            print("投影重合 t=[%.3f,%.3f] 与面平行，跳过（同深接触不挡）" % (lo, hi)); continue
        u = lambda tt: u0+(u1-u0)*tt
        occ = positive(lo, hi, u(lo)-DIST_EPS, u(hi)-DIST_EPS)
        if occ: occ = positive(occ[0], occ[1], (1-u(occ[0]))-DIST_EPS, (1-u(occ[1]))-DIST_EPS)
        print("投影重合 t=[%.3f,%.3f] u0=%.3f u1=%.3f 遮挡=%s"
              % (lo, hi, u0, u1, None if not occ else (round(occ[0],4), round(occ[1],4))))
        if occ: hidden.append(occ)
        if u0 < -EPS or u1 < -EPS: behind.append((lo, hi))

    print("=> 隐线区间:", [(round(a,4),round(b,4)) for a,b in hidden])
    print("=> 投影重合但板在后:", [(round(a,4),round(b,4)) for a,b in behind])

    assert i0 > 0 and i1 == 1.0
    assert hidden, "应存在被挡板盖住的中段"
    hlo, hhi = min(a for a,_ in hidden), max(b for _,b in hidden)
    assert i0 < hlo and hhi < 1.0, "挡板只盖中段，两端可见"
    assert behind, "须有投影重合但板实际在边后的部分"
    # 同一投影带内须出现前后翻转：板在边后的重合区延伸到遮挡段之后
    behind_far = max(b for _,b in behind)
    behind_near = min(a for a,_ in behind)
    assert behind_far > hhi, "板在边后的投影重合须越过遮挡段（带内前后翻转）"
    assert behind_near <= hhi, "翻转点应落在投影重合带内"
    print("翻转点 t=%.4f 位于投影带内；遮挡止于 %.4f，板在后方的重合延至 %.4f"
          % (2.6/7.0, hhi, behind_far))
    print("\n全部几何条件满足。")
    with open("/workspace/proto/scene.json","w") as f:
        json.dump({"camera":{"eye":cam.eye,"toward":cam.toward,"up":cam.upv,
                             "focal":cam.focal,"near":cam.near},
                   "vertices":verts,"triangles":tris,"edge_ab":list(ab)}, f, indent=2)
    print("写出 /workspace/proto/scene.json；顶点", len(verts), "面", len(tris))

if __name__ == "__main__":
    main()
