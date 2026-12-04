# 正确遮挡判据：从眼位 E 到边点 P(t) 的射线 R(s)=E+s(P-E), s∈[0,1]
# s=0 在眼位，s=1 在边点。面挡在边前 <=> 交点 s*∈(0,1)。
# 平面 n·(X-p0)=0 -> s* = n·(p0-E)/n·(P-E)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def sub(a,b):return [x-y for x,y in zip(a,b)]
E=[0,0,0]
n=[0,0,1]; p0=[0,0,2]  # 前置面 z=2
def s_star(P):
    d=sub(P,E)
    return dot(n,sub(p0,E))/dot(n,d)
# 边点 z=4..7 -> s*=2/z ∈(0,1) 应遮挡
for z in [4,7]: print("前置面, 边点 z=%d -> s*=%.4f 挡?%s"%(z,s_star([0,.3,z]),0<s_star([0,.3,z])<1))
# 板在边后（面 z 比边点远）：边点 z=3，面 z=4
n2=[0,0,1]; p0b=[0,0,4]
def s2(P): return dot(n2,sub(p0b,E))/dot(n2,sub(P,E))
for z in [3]: print("后方板, 边点 z=%d 面z=4 -> s*=%.4f 挡?%s (应False)"%(z,s2([0,1.5,z]),0<s2([0,1.5,z])<1))
