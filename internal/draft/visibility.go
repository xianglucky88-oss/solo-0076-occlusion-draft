package draft

import "slices"

type cover struct {
	span interval
	face int
}

// occluders 正交模式：沿用原屏幕包围盒与平面插值判定。
func occluders(key meshEdge, a, b vertex, faces []face) []cover {
	bounds := extent(a.p, b.p)
	out := make([]cover, 0)
	for _, face := range faces {
		if slices.Contains(key.faces, face.id) || !intersects(bounds, face.box) {
			continue
		}
		span, ok := inside(face, a, b)
		if !ok {
			continue
		}
		if span, ok = inFront(face, a, b, span); ok {
			out = append(out, cover{span, face.id})
		}
	}
	return out
}

// perspectiveOccluders 透视模式：
//   - 每张非邻接三角面先按最近距离近裁，只用界外剩余的凸多边形实体区域；
//   - inside 在 q=1/z 空间对整个凸多边形求原边参数区间（不二次三角化，
//     故近裁产生的对角线/新边只作遮挡，绝不成为工程边）；
//   - 深度按从眼位到原边位置的射线是否先碰到该面决定，同深接触不挡。
func perspectiveOccluders(cam camera, key meshEdge, A, B Vec, zA, zB float64,
	pa, pb Point, t0, t1 float64, faces []face) []cover {
	out := make([]cover, 0)
	for _, f := range faces {
		if slices.Contains(key.faces, f.id) {
			continue
		}
		clipped := clipPolygon(cam, []Vec{f.wa, f.wb, f.wc})
		if len(clipped) < 3 {
			continue
		}
		poly := make([]Point, len(clipped))
		for i, w := range clipped {
			poly[i] = cam.project(w).p
		}
		span, ok := convexInside(cam, poly, pa, pb, A, B, zA, zB, t0, t1)
		if !ok {
			continue
		}
		if span, ok = rayInFront(cam, f, A, B, span); ok {
			out = append(out, cover{span, f.id})
		}
	}
	return out
}

func hiddenAt(covers []cover, t float64) []int {
	ids := make([]int, 0)
	for _, candidate := range covers {
		if t >= candidate.span.lo && t <= candidate.span.hi {
			ids = append(ids, candidate.face)
		}
	}
	return ids
}
