package service

import "slices"

// overlap 返回两区间的相交部分，不相交时 ok=false。
func overlap(a, b Span) (Span, bool) {
	lo := max(a.Lo, b.Lo)
	hi := min(a.Hi, b.Hi)
	if hi-lo <= coordEpsilon {
		return Span{}, false
	}
	return Span{lo, hi}, true
}

// mergeSpans 合并相交或相接的区间，按左端排序。相接（端点相等）视为连续。
func mergeSpans(in []Span) []Span {
	if len(in) == 0 {
		return nil
	}
	spans := slices.Clone(in)
	slices.SortFunc(spans, func(a, b Span) int {
		if a.Lo < b.Lo {
			return -1
		}
		if a.Lo > b.Lo {
			return 1
		}
		return 0
	})
	out := []Span{spans[0]}
	for _, s := range spans[1:] {
		last := &out[len(out)-1]
		if s.Lo <= last.Hi+coordEpsilon {
			if s.Hi > last.Hi {
				last.Hi = s.Hi
			}
		} else {
			out = append(out, s)
		}
	}
	return out
}

// clipSpans 把若干区间裁剪到 target 内并合并。
func clipSpans(spans []Span, target Span) []Span {
	clipped := make([]Span, 0, len(spans))
	for _, s := range spans {
		if c, ok := overlap(s, target); ok {
			clipped = append(clipped, c)
		}
	}
	return mergeSpans(clipped)
}
