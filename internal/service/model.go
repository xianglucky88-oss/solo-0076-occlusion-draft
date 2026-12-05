package service

import (
	"fmt"
	"math"
	"slices"
)

const coordEpsilon = 1e-9

type model struct {
	in          Input
	partIndex   map[string]int
	edgeIndex   map[string]string // 原边 id -> 视角无关，这里仅校验存在
	edgeRange   map[string]Span
	viewIndex   map[string]bool
	pred        [][]int  // 直接前置（部件下标）
	closure     []uint64 // 前置闭包位掩码（含自身），部件数 <= 64
	removable   []bool
	unremReason []string
	cost        []float64
	priority    []int
	forbidden   []bool
	n           int
}

func buildModel(in Input) (*model, error) {
	if len(in.Parts) == 0 {
		return nil, fmt.Errorf("工单至少需要一个部件")
	}
	if len(in.Parts) > 64 {
		return nil, fmt.Errorf("当前求解器支持至多 64 个部件，收到 %d 个", len(in.Parts))
	}
	if len(in.Views) == 0 {
		return nil, fmt.Errorf("工单至少需要一个图纸视角")
	}
	if len(in.Lines) == 0 {
		return nil, fmt.Errorf("工单至少需要一条检修线")
	}
	m := &model{in: in, n: len(in.Parts)}
	m.partIndex = map[string]int{}
	for i, p := range in.Parts {
		if p.ID == "" {
			return nil, fmt.Errorf("部件 #%d 缺少 id", i)
		}
		if _, dup := m.partIndex[p.ID]; dup {
			return nil, fmt.Errorf("部件 id 重复：%s", p.ID)
		}
		if p.Cost < 0 || math.IsNaN(p.Cost) {
			return nil, fmt.Errorf("部件 %s 的拆卸代价必须非负", p.ID)
		}
		m.partIndex[p.ID] = i
	}
	m.viewIndex = map[string]bool{}
	for _, v := range in.Views {
		if v == "" {
			return nil, fmt.Errorf("视角 id 不能为空")
		}
		if m.viewIndex[v] {
			return nil, fmt.Errorf("视角 id 重复：%s", v)
		}
		m.viewIndex[v] = true
	}
	m.edgeIndex = map[string]string{}
	m.edgeRange = map[string]Span{}
	for _, e := range in.Edges {
		if e.ID == "" {
			return nil, fmt.Errorf("原边缺少 id")
		}
		if _, dup := m.edgeIndex[e.ID]; dup {
			return nil, fmt.Errorf("原边 id 重复：%s", e.ID)
		}
		if e.Max <= e.Min {
			return nil, fmt.Errorf("原边 %s 的坐标范围无效（max 须大于 min）", e.ID)
		}
		m.edgeIndex[e.ID] = e.ID
		m.edgeRange[e.ID] = Span{e.Min, e.Max}
	}
	m.pred = make([][]int, m.n)
	for i, p := range in.Parts {
		for _, req := range p.Requires {
			j, ok := m.partIndex[req]
			if !ok {
				return nil, fmt.Errorf("部件 %s 的前置 %s 不存在", p.ID, req)
			}
			if j == i {
				return nil, fmt.Errorf("部件 %s 不能把自身设为前置", p.ID)
			}
			m.pred[i] = append(m.pred[i], j)
		}
	}
	if err := m.checkCycles(); err != nil {
		return nil, err
	}
	m.cost = make([]float64, m.n)
	m.priority = make([]int, m.n)
	m.forbidden = make([]bool, m.n)
	for i, p := range in.Parts {
		m.cost[i] = p.Cost
		m.priority[i] = p.Priority
		m.forbidden[i] = p.Forbidden
	}
	m.computeClosure()
	m.computeRemovable()
	if err := m.validateReferences(); err != nil {
		return nil, err
	}
	return m, nil
}

// checkCycles 用 DFS 三色标记检测前置依赖环。
func (m *model) checkCycles() error {
	const white, gray, black = 0, 1, 2
	color := make([]int, m.n)
	var visit func(int) error
	visit = func(i int) error {
		color[i] = gray
		for _, j := range m.pred[i] {
			switch color[j] {
			case gray:
				return fmt.Errorf("拆卸前置成环，涉及部件 %s 与 %s", m.in.Parts[i].ID, m.in.Parts[j].ID)
			case white:
				if err := visit(j); err != nil {
					return err
				}
			}
		}
		color[i] = black
		return nil
	}
	for i := 0; i < m.n; i++ {
		if color[i] == white {
			if err := visit(i); err != nil {
				return err
			}
		}
	}
	return nil
}

// computeClosure 求每个部件的全部前置（含自身）位掩码。
func (m *model) computeClosure() {
	m.closure = make([]uint64, m.n)
	done := make([]bool, m.n)
	var build func(int) uint64
	build = func(i int) uint64 {
		if done[i] {
			return m.closure[i]
		}
		mask := uint64(1) << i
		for _, j := range m.pred[i] {
			mask |= build(j)
		}
		m.closure[i] = mask
		done[i] = true
		return mask
	}
	for i := 0; i < m.n; i++ {
		build(i)
	}
}

// computeRemovable 判断每个部件是否真能拆下：
// 自身禁拆、前置链含禁拆件都不可拆；成环已在前面拒绝，此处留原因位。
func (m *model) computeRemovable() {
	m.removable = make([]bool, m.n)
	m.unremReason = make([]string, m.n)
	for i := 0; i < m.n; i++ {
		if m.forbidden[i] {
			m.removable[i] = false
			m.unremReason[i] = "部件被工单禁止拆卸"
			continue
		}
		bad := -1
		for j := 0; j < m.n; j++ {
			if m.closure[i]&(uint64(1)<<j) != 0 && m.forbidden[j] {
				bad = j
				break
			}
		}
		if bad >= 0 {
			m.removable[i] = false
			m.unremReason[i] = fmt.Sprintf("前置链含禁拆件 %s", m.in.Parts[bad].ID)
		} else {
			m.removable[i] = true
		}
	}
}

func (m *model) validateReferences() error {
	for i, o := range m.in.Occlusions {
		if _, ok := m.partIndex[o.Part]; !ok {
			return fmt.Errorf("遮挡记录 #%d 引用未知部件 %s", i, o.Part)
		}
		if !m.viewIndex[o.View] {
			return fmt.Errorf("遮挡记录 #%d 引用未知视角 %s", i, o.View)
		}
		r, ok := m.edgeRange[o.Edge]
		if !ok {
			return fmt.Errorf("遮挡记录 #%d 引用未知原边 %s", i, o.Edge)
		}
		if err := validateSpan(o.Span, r, "遮挡记录"); err != nil {
			return err
		}
	}
	for i, ln := range m.in.Lines {
		if ln.ID == "" {
			return fmt.Errorf("检修线 #%d 缺少 id", i)
		}
		r, ok := m.edgeRange[ln.Edge]
		if !ok {
			return fmt.Errorf("检修线 %s 引用未知原边 %s", ln.ID, ln.Edge)
		}
		if err := validateSpan(Span{ln.Lo, ln.Hi}, r, "检修线 "+ln.ID); err != nil {
			return err
		}
		if len(ln.Views) == 0 {
			return fmt.Errorf("检修线 %s 未给出允许视角", ln.ID)
		}
		for _, v := range ln.Views {
			if !m.viewIndex[v] {
				return fmt.Errorf("检修线 %s 引用未知视角 %s", ln.ID, v)
			}
		}
	}
	ids := map[string]bool{}
	for _, ln := range m.in.Lines {
		if ids[ln.ID] {
			return fmt.Errorf("检修线 id 重复：%s", ln.ID)
		}
		ids[ln.ID] = true
	}
	return nil
}

func validateSpan(s Span, edge Span, where string) error {
	if s.Hi <= s.Lo {
		return fmt.Errorf("%s 区间无效：lo=%v hi=%v", where, s.Lo, s.Hi)
	}
	if s.Lo < edge.Lo-coordEpsilon || s.Hi > edge.Hi+coordEpsilon {
		return fmt.Errorf("%s 区间 %v 超出原边范围 %v", where, s, edge)
	}
	return nil
}

// partIDs 把部件下标集合（位掩码）转成按工单顺序排列的 id。
func (m *model) partIDs(mask uint64) []string {
	out := make([]string, 0)
	for i := 0; i < m.n; i++ {
		if mask&(uint64(1)<<i) != 0 {
			out = append(out, m.in.Parts[i].ID)
		}
	}
	return out
}

// sortedUnique 去重并按字典序稳定输出。
func sortedUnique(in []string) []string {
	if len(in) == 0 {
		return []string{}
	}
	out := slices.Clone(in)
	slices.Sort(out)
	return slices.Compact(out)
}
