package draft

type box struct{ lo, hi Point }

func extent(points ...Point) box {
	b := box{points[0], points[0]}
	for _, p := range points[1:] {
		for d := 0; d < 2; d++ {
			b.lo[d] = min(b.lo[d], p[d])
			b.hi[d] = max(b.hi[d], p[d])
		}
	}
	return b
}
func intersects(a, b box) bool {
	return a.lo[0] <= b.hi[0] && a.hi[0] >= b.lo[0] && a.lo[1] <= b.hi[1] && a.hi[1] >= b.lo[1]
}
