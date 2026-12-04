package draft

// clipEdge 把三维原边 A->B 裁到最近绘图距离之外，返回裁后端点及其在原边上的
// 参数比例 [t0,t1]。整段落在近面内时返回 ok=false。
//
// 透视下 depth 沿原边线性，故近面交点的参数比例可精确求得；输出端点即原边
// 位置 A+t(B-A) 的真实投影，比例始终锚定在未裁剪的三维原边上。
func clipEdge(cam camera, A, B Vec) (p0, p1 Vec, t0, t1 float64, ok bool) {
	d0, d1 := cam.depth(A), cam.depth(B)
	t0, t1 = 0.0, 1.0
	p0, p1 = A, B
	if d0 < cam.near {
		if d1 < cam.near {
			return A, B, 0, 1, false
		}
		t := (cam.near - d0) / (d1 - d0)
		p0, t0 = mix3(A, B, t), t
	}
	if d1 < cam.near {
		t := (cam.near - d0) / (d1 - d0)
		p1, t1 = mix3(p0, B, t), t
	}
	return p0, p1, t0, t1, true
}

func mix3(a, b Vec, t float64) Vec {
	return Vec{a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t, a[2] + (b[2]-a[2])*t}
}

// clipPolygon 用 Sutherland-Hodgman 把世界多边形（三角面顶点）裁到近面之外，
// 保留 depth>=near 的界外剩余实体区域。裁出新顶点只用于遮挡，不成为工程边。
func clipPolygon(cam camera, poly []Vec) []Vec {
	out := make([]Vec, 0, len(poly)+1)
	for i := range poly {
		a, b := poly[i], poly[(i+1)%len(poly)]
		da, db := cam.depth(a), cam.depth(b)
		ain, bin := da >= cam.near-distanceEpsilon, db >= cam.near-distanceEpsilon
		switch {
		case ain && bin:
			out = append(out, b)
		case ain && !bin:
			out = append(out, mix3(a, b, (cam.near-da)/(db-da)))
		case !ain && bin:
			out = append(out, mix3(a, b, (cam.near-da)/(db-da)), b)
		}
	}
	return out
}
