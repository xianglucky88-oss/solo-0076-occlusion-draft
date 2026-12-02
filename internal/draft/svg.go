package draft

import (
	"fmt"
	"strings"
)

func svg(segments []Segment, showHidden bool) string {
	const width, height, padding = 900.0, 600.0, 32.0
	var out strings.Builder
	out.WriteString(`<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="零件消隐工程线图" viewBox="0 0 900 600">`)
	out.WriteString(`<path fill="#faf8f0" d="M0 0h900v600H0z"/>`)
	box := box{}
	if len(segments) > 0 {
		box = extent(segments[0].A, segments[0].B)
	}
	for _, line := range segments {
		for _, p := range []Point{line.A, line.B} {
			for i := 0; i < 2; i++ {
				box.lo[i] = min(p[i], box.lo[i])
				box.hi[i] = max(p[i], box.hi[i])
			}
		}
	}
	scale := min((width-2*padding)/max(distanceEpsilon, box.hi[0]-box.lo[0]), (height-2*padding)/max(distanceEpsilon, box.hi[1]-box.lo[1]))
	convert := func(p Point) Point {
		return Point{width/2 + (p[0]-(box.lo[0]+box.hi[0])/2)*scale, height/2 - (p[1]-(box.lo[1]+box.hi[1])/2)*scale}
	}
	if showHidden {
		out.WriteString(`<g id="hidden" fill="none" stroke="#9a6c63" stroke-width="1" stroke-dasharray="6 5">`)
		paths(&out, segments, convert, true)
		out.WriteString(`</g>`)
	}
	out.WriteString(`<g id="visible" fill="none" stroke="#182b3e" stroke-width="1.8" stroke-linecap="round">`)
	paths(&out, segments, convert, false)
	out.WriteString(`</g></svg>`)
	return out.String()
}
func paths(out *strings.Builder, segments []Segment, convert func(Point) Point, hidden bool) {
	for _, segment := range segments {
		if (len(segment.BlockedBy) > 0) != hidden {
			continue
		}
		a, b := convert(segment.A), convert(segment.B)
		fmt.Fprintf(out, `<path d="M%.4f %.4f L%.4f %.4f"/>`, a[0], a[1], b[0], b[1])
	}
}
