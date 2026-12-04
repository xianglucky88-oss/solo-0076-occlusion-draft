package draft

// qpoint 沿原边在透视深度倒数 q 处求真实投影点。
// 边点世界坐标对原边参数 t 线性；q=1/z 与 t 一一对应（z 对 t 线性）。
func edgePointAtQ(cam camera, A, B Vec, zA, zB, q float64) Point {
	var t float64
	if cam.perspective {
		z := 1.0 / q
		t = (z - zA) / (zB - zA)
	} else {
		// 正交：屏幕坐标对 t 线性，q 退化为常量，直接用 q 占位不合适，
		// 故正交路径不经过本函数（在 ortho 分支沿用旧逻辑）。
		t = q
	}
	world := mix3(A, B, t)
	return cam.project(world).p
}

// convexInside 求屏幕凸多边形 poly 与原边投影（端点屏幕 pa,pb，深度 zA,zB，
// 原边参数 [t0,t1]）的重叠原边参数区间。
//
// 透视：屏幕有向边函数关于 q=1/z 线性，在递增内部参数 r∈[0,1] 上求根，
// 再映回原边 t，避免屏幕线性插值带来的非线性误差。
// 正交：边函数对原边 t 本就线性，直接在 [t0,t1] 上求。
func convexInside(cam camera, poly []Point, pa, pb Point, A, B Vec, zA, zB, t0, t1 float64) (interval, bool) {
	k := len(poly)
	if k < 3 {
		return interval{}, false
	}
	area2 := polygonArea(poly)
	if absf(area2) < distanceEpsilon {
		return interval{}, false
	}
	sign := 1.0
	if area2 < 0 {
		sign = -1.0
	}

	if !cam.perspective {
		span := interval{t0, t1}
		for i := 0; i < k; i++ {
			a, b := poly[i], poly[(i+1)%k]
			f0 := sign * edge(pa, a, b)
			f1 := sign * edge(pb, a, b)
			r, ok := positive(span, f0, f1)
			if !ok {
				return interval{}, false
			}
			span = r
		}
		return span, true
	}

	// 透视：q 沿原边递减，统一到递增 r∈[0,1]。
	qa, qb := cam.q(zA), cam.q(zB)
	qAt := func(r float64) float64 { return qa + (qb-qa)*r }
	tAt := func(r float64) float64 {
		q := qAt(r)
		z := 1.0 / q
		return t0 + (t1-t0)*((z-zA)/(zB-zA))
	}
	pAt := func(r float64) Point {
		return edgePointAtQ(cam, A, B, zA, zB, qAt(r))
	}
	p0, p1 := pAt(0), pAt(1)
	rlo, rhi := 0.0, 1.0
	for i := 0; i < k; i++ {
		a, b := poly[i], poly[(i+1)%k]
		f0 := sign * edge(p0, a, b)
		f1 := sign * edge(p1, a, b)
		r, ok := positive(interval{rlo, rhi}, f0, f1)
		if !ok {
			return interval{}, false
		}
		rlo, rhi = r.lo, r.hi
	}
	lo, hi := tAt(rlo), tAt(rhi)
	if lo > hi {
		lo, hi = hi, lo
	}
	return interval{lo, hi}, hi-lo > parameterEpsilon
}

func polygonArea(poly []Point) float64 {
	var s float64
	for i := range poly {
		a, b := poly[i], poly[(i+1)%len(poly)]
		s += a[0]*b[1] - b[0]*a[1]
	}
	return s
}

func absf(x float64) float64 {
	if x < 0 {
		return -x
	}
	return x
}
