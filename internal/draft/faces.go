package draft

type face struct {
	id     int
	normal Vec
	// 原始三角面的世界顶点与投影顶点
	wa, wb, wc Vec
	a, b, c    vertex
	box        box
	area       float64
}

func createFaces(input Input, vs []vertex) []face {
	faces := make([]face, len(input.Triangles))
	for i, t := range input.Triangles {
		a, b, c := vs[t[0]], vs[t[1]], vs[t[2]]
		wa, wb, wc := input.Vertices[t[0]], input.Vertices[t[1]], input.Vertices[t[2]]
		n := unit(cross(sub(wb, wa), sub(wc, wa)))
		faces[i] = face{
			id: i, normal: n,
			wa: wa, wb: wb, wc: wc,
			a: a, b: b, c: c,
			box: extent(a.p, b.p, c.p), area: edge(a.p, b.p, c.p),
		}
	}
	return faces
}
