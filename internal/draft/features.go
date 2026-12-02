package draft

import "math"

type Feature string

const (
	Boundary   Feature = "boundary"
	Silhouette Feature = "silhouette"
	Crease     Feature = "crease"
)

func classify(edge meshEdge, faces []face, cam camera, threshold float64) Feature {
	if len(edge.faces) == 1 {
		return Boundary
	}
	first, second := faces[edge.faces[0]], faces[edge.faces[1]]
	x, y := dot(first.normal, cam.toward), dot(second.normal, cam.toward)
	if (x > distanceEpsilon) != (y > distanceEpsilon) {
		return Silhouette
	}
	if dot(first.normal, second.normal) < math.Cos(threshold*math.Pi/180) {
		return Crease
	}
	return ""
}
