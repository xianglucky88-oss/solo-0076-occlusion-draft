package service

import "slices"

// sequence 在选中部件（mask）上求一个合法拆卸顺序：
// 任一被拆部件的前置都排在它前面。使用 Kahn 算法，
// 同层按工单优先级再按 id 排序，使输出确定且贴合工单优先级。
func (m *model) sequence(mask uint64) []string {
	indeg := make([]int, m.n)
	adj := make([][]int, m.n)
	for i := 0; i < m.n; i++ {
		if mask&(uint64(1)<<i) == 0 {
			continue
		}
		for _, p := range m.pred[i] {
			if mask&(uint64(1)<<p) != 0 {
				adj[p] = append(adj[p], i)
				indeg[i]++
			}
		}
	}
	ready := make([]int, 0)
	for i := 0; i < m.n; i++ {
		if mask&(uint64(1)<<i) != 0 && indeg[i] == 0 {
			ready = append(ready, i)
		}
	}
	out := make([]string, 0)
	for len(ready) > 0 {
		sortByPriority(ready, m.priority, m.in.Parts)
		i := ready[0]
		ready = ready[1:]
		out = append(out, m.in.Parts[i].ID)
		for _, j := range adj[i] {
			indeg[j]--
			if indeg[j] == 0 {
				ready = append(ready, j)
			}
		}
	}
	return out
}

// sortByPriority 原地按下标对应的优先级排序，同优先级按部件 id 字典序。
func sortByPriority(idx []int, priority []int, parts []Part) {
	slices.SortFunc(idx, func(a, b int) int {
		if priority[a] != priority[b] {
			return priority[a] - priority[b]
		}
		if parts[a].ID != parts[b].ID {
			if parts[a].ID < parts[b].ID {
				return -1
			}
			return 1
		}
		return 0
	})
}
