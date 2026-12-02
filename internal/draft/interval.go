package draft

import "slices"

type interval struct{ lo, hi float64 }

func positive(rangeIn interval, a, b float64) (interval, bool) {
	if a < 0 && b < 0 {
		return interval{}, false
	}
	if a < 0 {
		rangeIn.lo = max(rangeIn.lo, -a/(b-a))
	}
	if b < 0 {
		rangeIn.hi = min(rangeIn.hi, -a/(b-a))
	}
	return rangeIn, rangeIn.hi-rangeIn.lo > parameterEpsilon
}
func cuts(in []float64) []float64 {
	slices.Sort(in)
	out := in[:1]
	for _, x := range in[1:] {
		if x-out[len(out)-1] > parameterEpsilon {
			out = append(out, x)
		}
	}
	out[len(out)-1] = 1
	return out
}
