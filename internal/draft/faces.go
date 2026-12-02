package draft

type face struct {
	id      int
	normal  Vec
	a, b, c vertex
	box     box
	area    float64
}

func createFaces(input Input, vs []vertex) []face {
	faces := make([]face, len(input.Triangles))
	for i, t := range input.Triangles {
		a, b, c := vs[t[0]], vs[t[1]], vs[t[2]]
		n := unit(cross(sub(input.Vertices[t[1]], input.Vertices[t[0]]), sub(input.Vertices[t[2]], input.Vertices[t[0]])))
		faces[i] = face{i, n, a, b, c, extent(a.p, b.p, c.p), edge(a.p, b.p, c.p)}
	}
	return faces
}
