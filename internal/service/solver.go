package service

import (
	"math"
)

// option 是某条检修线在某个视角下的一个可行选择。
type option struct {
	view       string
	mask       uint64 // 含前置闭包所需拆卸的部件
	direct     []string
	assessment ViewAssessment
}

type solver struct {
	m          *model
	lineOpts   [][]option // 每条检修线的可行视角选项（按工单视角顺序）
	bestMask   uint64
	bestCost   float64
	bestChoice []int // 每条线选中的 option 下标
	tieMode    string
}

// Solve 求总拆卸代价最小的方案；不可行时返回受阻线与候选视角证据。
func Solve(in Input) (Plan, error) {
	m, err := buildModel(in)
	if err != nil {
		return Plan{}, err
	}
	tieMode := in.TieBreak
	if tieMode == "" {
		tieMode = "spare-high-priority"
	}
	if tieMode != "spare-high-priority" && tieMode != "remove-high-priority" {
		return Plan{}, errBadTie(tieMode)
	}

	s := &solver{m: m, tieMode: tieMode, bestCost: math.Inf(1)}
	blocked := make([]BlockedLine, 0)

	for li, ln := range m.in.Lines {
		assessments := m.assessLine(ln)
		opts := make([]option, 0, len(assessments))
		anyFeasible := false
		for _, a := range assessments {
			if !a.Feasible {
				continue
			}
			anyFeasible = true
			var mask uint64
			for _, pid := range a.RequiredParts {
				mask |= uint64(1) << m.partIndex[pid]
			}
			opts = append(opts, option{
				view:       a.View,
				mask:       mask,
				direct:     a.DirectBlockers,
				assessment: a,
			})
		}
		if !anyFeasible {
			blocked = append(blocked, BlockedLine{
				LineID: ln.ID,
				Edge:   ln.Edge,
				Span:   Span{ln.Lo, ln.Hi},
				Reason: "全部允许视角都被不可拆挡片阻断，无法在同一视角连续露出整段",
				Views:  assessments,
			})
			continue
		}
		// 保持与工单检修线顺序对齐。
		for len(s.lineOpts) <= li {
			s.lineOpts = append(s.lineOpts, nil)
		}
		s.lineOpts[li] = opts
	}

	if len(blocked) > 0 {
		return m.infeasiblePlan(blocked, tieMode), nil
	}

	s.search(0, 0, 0, make([]int, len(m.in.Lines)))
	if math.IsInf(s.bestCost, 1) {
		// 理论上不可达：每条线都有可行项，联合方案至少存在。
		return Plan{}, errNoPlan()
	}
	return m.feasiblePlan(s, tieMode), nil
}

// search 逐条检修线做分支定界。
// idx 为当前处理的检修线，fixed 为已确定要拆的部件掩码，cost 为这些部件的代价和。
func (s *solver) search(idx int, fixed uint64, cost float64, choice []int) {
	if cost > s.bestCost+coordEpsilon {
		return // 下界剪枝：代价已超过当前最优
	}
	if idx == len(s.lineOpts) {
		s.record(fixed, cost, choice)
		return
	}
	opts := s.lineOpts[idx]
	for oi, opt := range opts {
		choice[idx] = oi
		merged := fixed | opt.mask
		s.search(idx+1, merged, s.costOf(merged), choice)
	}
}

// record 按"代价最小、其次工单优先级取舍"更新最优解。
func (s *solver) record(mask uint64, cost float64, choice []int) {
	if cost < s.bestCost-coordEpsilon {
		s.take(mask, cost, choice)
		return
	}
	if math.Abs(cost-s.bestCost) <= coordEpsilon && s.betterByPriority(mask) {
		s.take(mask, cost, choice)
	}
}

func (s *solver) take(mask uint64, cost float64, choice []int) {
	s.bestMask = mask
	s.bestCost = cost
	s.bestChoice = append([]int(nil), choice...)
}

// betterByPriority 在同代价下比较两个部件集合。
// 默认 spare-high-priority：优先保住高优先级件（priority 数值小者尽量不拆）；
// remove-high-priority：优先拆高优先级件。同优先级按 id 字典序，保证确定性。
func (s *solver) betterByPriority(candidate uint64) bool {
	order := s.priorityOrder()
	for _, i := range order {
		bit := uint64(1) << i
		candHas := candidate&bit != 0
		bestHas := s.bestMask&bit != 0
		if candHas == bestHas {
			continue
		}
		if s.tieMode == "remove-high-priority" {
			return candHas // 候选拆了该件而最优没拆 => 候选更优
		}
		return !candHas // 默认：候选没拆该件而最优拆了 => 候选更优
	}
	return false
}

// priorityOrder 返回按优先级（数值小在前）、同优先级按 id 字典序的部件下标顺序。
func (s *solver) priorityOrder() []int {
	idx := make([]int, s.m.n)
	for i := range idx {
		idx[i] = i
	}
	sortByPriority(idx, s.m.priority, s.m.in.Parts)
	return idx
}

func (s *solver) costOf(mask uint64) float64 {
	total := 0.0
	for i := 0; i < s.m.n; i++ {
		if mask&(uint64(1)<<i) != 0 {
			total += s.m.cost[i]
		}
	}
	return total
}
