package draft

func interpolate(f face, p Point) float64 {
	b := edge(f.a.p, p, f.c.p) / f.area
	c := edge(f.a.p, f.b.p, p) / f.area
	return f.a.z + (f.b.z-f.a.z)*b + (f.c.z-f.a.z)*c
}
func inFront(f face, a, b vertex, span interval) (interval, bool) {
	da := interpolate(f, a.p) - a.z - distanceEpsilon
	db := interpolate(f, b.p) - b.z - distanceEpsilon
	if da <= 0 && db <= 0 {
		return interval{}, false
	}
	return positive(span, da, db)
}
