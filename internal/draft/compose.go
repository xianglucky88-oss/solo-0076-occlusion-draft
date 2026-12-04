package draft

import "slices"

// compose 按遮挡覆盖把一条工程边切成显隐恒定的子段。
//
// project 给定原边参数 t 返回该三维原边位置的真实投影；透视下不能用屏幕
// 线性插值，否则端点会偏离实际投影。所有 From/To 都是未裁三维原边上的位置
// 比例，A/B 是这两个原边位置投影到纸面的实际坐标。
func compose(e meshEdge, kind Feature, t0, t1 float64, project func(float64) Point, covers []cover) []Segment {
	all := make([]float64, 0, 2+2*len(covers))
	all = append(all, t0, t1)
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
			last.B = project(u)
		} else {
			segments = append(segments, Segment{
				Edge: e.key, Feature: kind, From: t, To: u,
				A: project(t), B: project(u), BlockedBy: blocked,
			})
		}
	}
	return segments
}
