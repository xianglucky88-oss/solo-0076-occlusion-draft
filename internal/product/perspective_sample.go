package product

import (
	"math"

	"local/occlusion-draft/internal/draft"
)

// perspectiveSample 构造近距离检修的透视工单：
// 楔体锐脊折边 AB 两端离眼距离差异很大且被近面切过；一片同样跨近面的斜
// 挡板只盖住 AB 中段，并在投影重合带内出现“板实际在边后”的翻转。
func perspectiveSample() draft.Input {
	Y := 1.5
	A := draft.Vec{0, Y, 1}
	B := draft.Vec{0, Y, 8}
	LA := draft.Vec{0, -0.5, 1}
	LB := draft.Vec{0, -0.5, 8}
	RA := draft.Vec{0.45, -0.35, 1}
	RB := draft.Vec{0.45, -0.35, 8}
	verts := []draft.Vec{A, B, LA, LB, RA, RB}
	tris := []draft.Triangle{
		{0, 2, 3}, {0, 3, 1},
		{0, 1, 5}, {0, 5, 4},
		{2, 4, 5}, {2, 5, 3},
		{0, 4, 2}, {1, 3, 5},
	}

	m, c, w, y0, y1, h := 1.5, 3.6, 1.2, 1.30, 1.55, 0.02
	plane := func(x, y float64) draft.Vec { return draft.Vec{x, y, m*x + c} }
	center := []draft.Vec{plane(-w, y0), plane(-w, y1), plane(w, y1), plane(w, y0)}
	n := norm3(cross3v(sub3v(center[1], center[0]), sub3v(center[2], center[0])))
	off := func(sgn float64) []draft.Vec {
		layer := make([]draft.Vec, 4)
		for i, p := range center {
			layer[i] = draft.Vec{p[0] + sgn*h*n[0], p[1] + sgn*h*n[1], p[2] + sgn*h*n[2]}
		}
		return layer
	}
	front, back := off(1), off(-1)
	base := len(verts)
	verts = append(verts, front...)
	verts = append(verts, back...)
	f := [4]int{base, base + 1, base + 2, base + 3}
	bk := [4]int{base + 4, base + 5, base + 6, base + 7}
	plate := []draft.Triangle{
		{f[0], f[1], f[2]}, {f[0], f[2], f[3]},
		{bk[0], bk[2], bk[1]}, {bk[0], bk[3], bk[2]},
	}
	for i := 0; i < 4; i++ {
		j := (i + 1) % 4
		plate = append(plate,
			draft.Triangle{f[i], bk[i], bk[j]}, draft.Triangle{f[i], bk[j], f[j]})
	}
	tris = append(tris, plate...)

	eye := draft.Vec{0, 0, 0}
	return draft.Input{
		Vertices: verts, Triangles: tris,
		View: draft.Vec{0, 0, 1}, Up: draft.Vec{0, 1, 0}, Crease: 35,
		Eye: &eye, Focal: 1.0, Near: 2.0,
	}
}

func sub3v(a, b draft.Vec) draft.Vec {
	return draft.Vec{a[0] - b[0], a[1] - b[1], a[2] - b[2]}
}
func cross3v(a, b draft.Vec) draft.Vec {
	return draft.Vec{
		a[1]*b[2] - a[2]*b[1],
		a[2]*b[0] - a[0]*b[2],
		a[0]*b[1] - a[1]*b[0],
	}
}
func norm3(a draft.Vec) draft.Vec {
	l := math.Sqrt(a[0]*a[0] + a[1]*a[1] + a[2]*a[2])
	return draft.Vec{a[0] / l, a[1] / l, a[2] / l}
}
