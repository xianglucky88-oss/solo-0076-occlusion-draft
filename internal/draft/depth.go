package draft

func interpolate(f face, p Point) float64 {
	b := edge(f.a.p, p, f.c.p) / f.area
	c := edge(f.a.p, f.b.p, p) / f.area
	return f.a.z + (f.b.z-f.a.z)*b + (f.c.z-f.a.z)*c
}

// inFront 正交模式：面在屏幕参数区间内是否位于边的前方。
func inFront(f face, a, b vertex, span interval) (interval, bool) {
	da := interpolate(f, a.p) - a.z - distanceEpsilon
	db := interpolate(f, b.p) - b.z - distanceEpsilon
	if da <= 0 && db <= 0 {
		return interval{}, false
	}
	return positive(span, da, db)
}

// rayInFront 透视模式：在原边参数区间 span（t 空间）内，三角面是否挡在边前。
//
// 从眼位 E 到边点 P(t) 的射线 R(s)=E+s(P-E)，交点 s=N/D，其中
// N=n·(p0-E) 对 t 为常量、D=n·(P(t)-E) 对 t 线性且沿视线深度恒正。
// 面严格挡在眼位与边点之间当且仅当 s∈[eps,1-eps]，交叉相乘后是两个对 t
// 线性的不等式，可用 positive 精确求根：
//
//	s>=eps      <=> N-eps*D >= 0
//	1-s>=eps    <=> (1-eps)*D-N >= 0
//
// s>=1（面在边点之后）或同深接触均不挡。
func rayInFront(cam camera, f face, A, B Vec, span interval) (interval, bool) {
	n := f.normal
	N := dot(n, sub(f.wa, cam.eye))
	d := func(t float64) float64 { return dot(n, sub(mix3(A, B, t), cam.eye)) }
	if absf(d(span.lo)) < distanceEpsilon && absf(d(span.hi)) < distanceEpsilon {
		// 射线与面平行：只能同深接触，不构成遮挡。
		return interval{}, false
	}
	eps := distanceEpsilon
	r, ok := positive(span, N-eps*d(span.lo), N-eps*d(span.hi))
	if !ok {
		return interval{}, false
	}
	k := 1.0 - eps
	return positive(r, k*d(r.lo)-N, k*d(r.hi)-N)
}
