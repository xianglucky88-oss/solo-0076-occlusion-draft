package draft

import "slices"

type interval struct{ lo, hi float64 }

// positive 求线性函数 f 在区间 rangeIn 上满足 f(t)>=0 的子区间。
// a=f(rangeIn.lo)、b=f(rangeIn.hi)。求根按真实区间宽度进行，因此对任意
// （包括非归一化、非从 0 起的）参数区间都正确。
func positive(rangeIn interval, a, b float64) (interval, bool) {
	if a < 0 && b < 0 {
		return interval{}, false
	}
	lo, hi := rangeIn.lo, rangeIn.hi
	root := func() float64 {
		return lo + (hi-lo)*(-a)/(b-a)
	}
	if a < 0 {
		lo = max(lo, root())
	}
	if b < 0 {
		hi = min(hi, root())
	}
	return interval{lo, hi}, hi-lo > parameterEpsilon
}
func cuts(in []float64) []float64 {
	slices.Sort(in)
	out := in[:1]
	for _, x := range in[1:] {
		if x-out[len(out)-1] > parameterEpsilon {
			out = append(out, x)
		}
	}
	// 保留实际参数域的末端（正交为 1，透视为近裁后的 t1），不再强制写 1。
	out[len(out)-1] = in[len(in)-1]
	return out
}
