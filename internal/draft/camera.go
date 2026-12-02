package draft

type camera struct{ right, up, toward Vec }
type vertex struct {
	p Point
	z float64
}

func createCamera(view, up Vec) camera {
	z := unit(view)
	x := unit(cross(up, z))
	return camera{x, cross(z, x), z}
}
func (c camera) project(v Vec) vertex {
	return vertex{Point{dot(v, c.right), dot(v, c.up)}, dot(v, c.toward)}
}
func projectAll(c camera, vs []Vec) []vertex {
	result := make([]vertex, len(vs))
	for i, v := range vs {
		result[i] = c.project(v)
	}
	return result
}
