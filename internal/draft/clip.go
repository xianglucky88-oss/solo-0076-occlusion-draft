package draft

func inside(face face, a, b vertex) (interval, bool) {
	span := interval{0, 1}
	if face.area > -distanceEpsilon && face.area < distanceEpsilon {
		return interval{}, false
	}
	for _, side := range [][2]Point{{face.a.p, face.b.p}, {face.b.p, face.c.p}, {face.c.p, face.a.p}} {
		first, last := edge(side[0], side[1], a.p)/face.area, edge(side[0], side[1], b.p)/face.area
		var valid bool
		span, valid = positive(span, first, last)
		if !valid {
			return interval{}, false
		}
	}
	return span, true
}
