package draft

import "slices"

func compose(edge meshEdge, kind Feature, a, b vertex, covers []cover) []Segment {
	all := make([]float64, 0, 2+2*len(covers))
	all = append(all, 0, 1)
	for _, c := range covers {
		all = append(all, c.span.lo, c.span.hi)
	}
	all = cuts(all)
	segments := make([]Segment, 0, len(all)-1)
	for i, t := range all[:len(all)-1] {
		u := all[i+1]
		blocked := hiddenAt(covers, (t+u)/2)
		if len(segments) > 0 && slices.Equal(segments[len(segments)-1].BlockedBy, blocked) {
			last := &segments[len(segments)-1]
			last.To = u
			last.B = mix(a.p, b.p, u)
		} else {
			segments = append(segments, Segment{Edge: edge.key, Feature: kind, From: t, To: u, A: mix(a.p, b.p, t), B: mix(a.p, b.p, u), BlockedBy: blocked})
		}
	}
	return segments
}
