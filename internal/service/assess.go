package service

import "slices"

// hit 是必看区间内的一条原始遮挡记录，附带部件下标与可拆性。
type hit struct {
	occlusion Occlusion
	part      int
	removable bool
	reason    string
}

// collectHits 收集某检修线在某视角下、与必看区间相交的全部遮挡记录。
// 同一原边上多个部件的记录分别保留，不做合并。
func (m *model) collectHits(ln Line, view string) []hit {
	hits := make([]hit, 0)
	target := Span{ln.Lo, ln.Hi}
	for _, o := range m.in.Occlusions {
		if o.Edge != ln.Edge || o.View != view {
			continue
		}
		if _, ok := overlap(o.Span, target); !ok {
			continue
		}
		idx := m.partIndex[o.Part]
		hits = append(hits, hit{
			occlusion: o,
			part:      idx,
			removable: m.removable[idx],
			reason:    m.unremReason[idx],
		})
	}
	return hits
}

// assessView 评估一条检修线在单个候选视角下的可行性。
// 连续露出要求：所有与必看区间相交的遮挡，都能靠拆下可拆件消除；
// 只要存在不可拆挡片与必看区间相交，该视角即受阻。
func (m *model) assessView(ln Line, view string) ViewAssessment {
	hits := m.collectHits(ln, view)
	target := Span{ln.Lo, ln.Hi}

	a := ViewAssessment{View: view, Feasible: true}
	// 该视角没有任何与必看区间相关的遮挡记录，意味着这条线在此视角不可见，
	// 不能当作"零拆卸即可行"。
	if len(hits) == 0 {
		a.Feasible = false
		a.DirectBlockers = []string{}
		a.RequiredParts = []string{}
		a.Blocks = []Block{{
			Span:     target,
			Blockers: []Blocker{},
			Note:     "该视角没有此检修线的可见/遮挡记录，无法从此视角查看",
		}}
		return a
	}
	directSet := map[string]bool{}
	removableSpans := make([]Span, 0)
	unremovableSpans := make([]Span, 0)

	for _, h := range hits {
		pid := m.in.Parts[h.part].ID
		directSet[pid] = true
		clipped, ok := overlap(h.occlusion.Span, target)
		if !ok {
			continue
		}
		if h.removable {
			removableSpans = append(removableSpans, clipped)
		} else {
			a.Feasible = false
			unremovableSpans = append(unremovableSpans, clipped)
		}
	}

	a.DirectBlockers = sortedUnique(mapKeys(directSet))
	a.CoveredByRemovals = clipSpans(removableSpans, target)

	if !a.Feasible {
		unremovableMerged := mergeSpans(unremovableSpans)
		for _, seg := range unremovableMerged {
			blk := Block{Span: seg}
			for _, h := range hits {
				if h.removable {
					continue
				}
				clipped, ok := overlap(h.occlusion.Span, seg)
				if !ok {
					continue
				}
				blk.Blockers = append(blk.Blockers, Blocker{
					Part:      m.in.Parts[h.part].ID,
					View:      view,
					Edge:      ln.Edge,
					Span:      clipped,
					Removable: false,
					Reason:    h.reason,
				})
			}
			slices.SortFunc(blk.Blockers, func(x, y Blocker) int {
				if x.Part != y.Part {
					if x.Part < y.Part {
						return -1
					}
					return 1
				}
				return 0
			})
			a.Blocks = append(a.Blocks, blk)
		}
		a.RequiredParts = []string{}
		return a
	}

	// 可拆直接挡片 + 前置闭包 = 该视角下露出该线所需的最小拆卸集合。
	var need uint64
	for _, h := range hits {
		need |= m.closure[h.part]
	}
	a.RequiredParts = m.partIDs(need)
	return a
}

// assessLine 评估一条检修线的全部允许视角，按工单视角顺序返回。
func (m *model) assessLine(ln Line) []ViewAssessment {
	out := make([]ViewAssessment, 0, len(ln.Views))
	for _, v := range ln.Views {
		out = append(out, m.assessView(ln, v))
	}
	return out
}

func mapKeys(set map[string]bool) []string {
	out := make([]string, 0, len(set))
	for k := range set {
		out = append(out, k)
	}
	return out
}
