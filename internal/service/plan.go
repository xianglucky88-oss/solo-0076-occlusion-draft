package service

func (m *model) feasiblePlan(s *solver, tieMode string) Plan {
	removed := m.partIDs(s.bestMask)
	seq := m.sequence(s.bestMask)
	linePlans := make([]LinePlan, 0, len(m.in.Lines))

	for li, ln := range m.in.Lines {
		opt := s.lineOpts[li][s.bestChoice[li]]
		assessments := m.assessLine(ln)
		evidence := make([]Occlusion, 0)
		for _, o := range m.in.Occlusions {
			if o.Edge != ln.Edge || o.View != opt.view {
				continue
			}
			if s.bestMask&(uint64(1)<<m.partIndex[o.Part]) == 0 {
				continue
			}
			if _, ok := overlap(o.Span, Span{ln.Lo, ln.Hi}); ok {
				evidence = append(evidence, o)
			}
		}
		linePlans = append(linePlans, LinePlan{
			LineID:         ln.ID,
			Edge:           ln.Edge,
			Required:       Span{ln.Lo, ln.Hi},
			View:           opt.view,
			ExposedSpan:    Span{ln.Lo, ln.Hi},
			RequiredParts:  append([]string(nil), opt.assessment.RequiredParts...),
			DirectBlockers: append([]string(nil), opt.direct...),
			Evidence:       evidence,
			Assessments:    assessments,
		})
	}

	return Plan{
		WorkOrderID: m.in.WorkOrderID,
		Feasible:    true,
		TotalCost:   s.bestCost,
		Removed:     removed,
		Sequence:    seq,
		LinePlans:   linePlans,
		Drafts:      m.draftsAfterRemoval(s.bestMask, linePlans),
		TieBreak:    tieMode,
	}
}

func (m *model) infeasiblePlan(blocked []BlockedLine, tieMode string) Plan {
	return Plan{
		WorkOrderID: m.in.WorkOrderID,
		Feasible:    false,
		Reason:      "存在无法在任一允许视角连续露出的检修线",
		TotalCost:   0,
		Removed:     []string{},
		Sequence:    []string{},
		Blocked:     blocked,
		// 办不到时保留未拆时的图纸：所有挡片都在，区间标为 blocked。
		Drafts:   m.draftsBeforeRemoval(blocked),
		TieBreak: tieMode,
	}
}

// draftsAfterRemoval 为每个视角出一张拆掉选中件后的图纸。
func (m *model) draftsAfterRemoval(mask uint64, plans []LinePlan) []Draft {
	drafts := make([]Draft, 0, len(m.in.Views))
	for _, view := range m.in.Views {
		bands := make([]EdgeBand, 0)
		for _, lp := range plans {
			if lp.View != view {
				continue
			}
			bands = append(bands, EdgeBand{LineID: lp.LineID, Edge: lp.Edge, Span: lp.Required, State: "exposed"})
		}
		covers := m.remainingCovers(view, mask)
		drafts = append(drafts, Draft{
			View:            view,
			AfterRemoval:    true,
			EdgeBands:       bands,
			RemainingCovers: covers,
			SVG:             renderSVG(view, true, m.edgeLayout(), m.edgeRange, bands, covers),
		})
	}
	return drafts
}

// draftsBeforeRemoval 在无解时为每个视角出一张未拆图纸，受阻区间标 blocked。
func (m *model) draftsBeforeRemoval(blocked []BlockedLine) []Draft {
	drafts := make([]Draft, 0, len(m.in.Views))
	for _, view := range m.in.Views {
		bands := make([]EdgeBand, 0)
		for _, bl := range blocked {
			for _, a := range bl.Views {
				if a.View != view {
					continue
				}
				bands = append(bands, EdgeBand{LineID: bl.LineID, Edge: bl.Edge, Span: bl.Span, State: "blocked"})
			}
		}
		// mask=0：一条都不拆，保留全部遮挡记录。
		covers := m.remainingCovers(view, 0)
		drafts = append(drafts, Draft{
			View:            view,
			AfterRemoval:    false,
			EdgeBands:       bands,
			RemainingCovers: covers,
			SVG:             renderSVG(view, false, m.edgeLayout(), m.edgeRange, bands, covers),
		})
	}
	return drafts
}

// remainingCovers 返回某视角下未拆部件（不在 mask 中）的全部遮挡记录，逐件保留不合并。
func (m *model) remainingCovers(view string, mask uint64) []CoverTrace {
	out := make([]CoverTrace, 0)
	for _, o := range m.in.Occlusions {
		if o.View != view {
			continue
		}
		if mask&(uint64(1)<<m.partIndex[o.Part]) != 0 {
			continue // 已拆
		}
		out = append(out, CoverTrace{Part: o.Part, View: o.View, Edge: o.Edge, Span: o.Span})
	}
	return out
}

// edgeLayout 给每条原边一个稳定的纵向排布序号。
func (m *model) edgeLayout() map[string]int {
	layout := map[string]int{}
	for i, e := range m.in.Edges {
		layout[e.ID] = i
	}
	return layout
}
