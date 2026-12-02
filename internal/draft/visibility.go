package draft

import "slices"

type cover struct {
	span interval
	face int
}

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
func hiddenAt(covers []cover, t float64) []int {
	ids := make([]int, 0)
	for _, candidate := range covers {
		if t >= candidate.span.lo && t <= candidate.span.hi {
			ids = append(ids, candidate.face)
		}
	}
	return ids
}
