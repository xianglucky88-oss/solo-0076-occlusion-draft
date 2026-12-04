package draft

import (
	"cmp"
	"context"
	"fmt"
	"math"
	"slices"
)

// CleanOrder 是清线印样工单：纸面比例、最短笔段和二至六个指定源顶点。
type CleanOrder struct {
	Scale     float64 `json:"scale"`
	MinStroke float64 `json:"min_stroke"`
	Terminals []int   `json:"terminals"`
}

// CleanInput 把项目与工单一起提交。
type CleanInput struct {
	Input Input      `json:"input"`
	Order CleanOrder `json:"order"`
}

// Stroke 是一条原边上连续可见部分合成的一笔，按纸面长度计量。
type Stroke struct {
	ID       int     `json:"id"`
	Edge     Key     `json:"edge"`
	From     float64 `json:"from"`
	To       float64 `json:"to"`
	PaperLen float64 `json:"paper_len"`
	Long     bool    `json:"long"`
	Kept     bool    `json:"kept"`
	a, b     Point
	n0, n1   int
}

// Crossing 是纸面上看似相接的交叉；不同原边只在共同源顶点才真正接上，
// 纸面交叉、顶到被遮挡的端点、隔着隐藏缝隙都不算连上。
type Crossing struct {
	EdgeA  Key     `json:"edge_a"`
	EdgeB  Key     `json:"edge_b"`
	At     Point   `json:"at"`
	DepthA float64 `json:"depth_a"`
	DepthB float64 `json:"depth_b"`
	at     Point
}

// CleanReport 是清线印样结果。
type CleanReport struct {
	Connected   bool       `json:"connected"`
	Terminals   []int      `json:"terminals"`
	Scale       float64    `json:"scale"`
	MinStroke   float64    `json:"min_stroke"`
	Strokes     []Stroke   `json:"strokes"`
	KeptShort   []int      `json:"kept_short"`
	ExtraLen    float64    `json:"extra_len"`
	PairwiseLen float64    `json:"pairwise_len"`
	Groups      [][]int    `json:"groups"`
	Crossings   []Crossing `json:"crossings"`
	SVG         string     `json:"svg"`
}

const maxCleanCandidates = 300

func (in CleanInput) validate() error {
	order := in.Order
	if math.IsNaN(order.Scale) || order.Scale <= 0 || order.Scale > 1000 {
		return fmt.Errorf("纸面比例须在 0 到 1000 之间")
	}
	if math.IsNaN(order.MinStroke) || order.MinStroke <= 0 || order.MinStroke > 10000 {
		return fmt.Errorf("最短笔段须在 0 到 10000 之间")
	}
	if len(order.Terminals) < 2 || len(order.Terminals) > 6 {
		return fmt.Errorf("工单须给二至六个源顶点")
	}
	seen := map[int]bool{}
	for _, t := range order.Terminals {
		if t < 0 || t >= len(in.Input.Vertices) {
			return fmt.Errorf("源顶点 %d 超出网格顶点范围", t)
		}
		if seen[t] {
			return fmt.Errorf("源顶点 %d 重复", t)
		}
		seen[t] = true
	}
	return nil
}

// Cleanline 出清线印样：达到最短长度的笔段全部保留；其余短段只留让
// 指定顶点在同一可见线网内连通的一组，取额外保留总长度最小者；同长时
// 按原边编号与原边上的起止顺序，在第一次不同的笔段处取保留它的结果。
func Cleanline(ctx context.Context, in CleanInput) (CleanReport, error) {
	if err := in.validate(); err != nil {
		return CleanReport{}, err
	}
	segments, projected, _, err := linework(ctx, in.Input)
	if err != nil {
		return CleanReport{}, err
	}
	strokes := buildStrokes(segments, in.Order.Scale)
	net := newNetwork(strokes, in.Order.Terminals, in.Order.MinStroke, len(in.Input.Vertices))
	if len(net.candidates) > maxCleanCandidates {
		return CleanReport{}, fmt.Errorf("候选短段 %d 条超过 %d，请加大最短笔段或减少碎线", len(net.candidates), maxCleanCandidates)
	}
	report := CleanReport{
		Terminals: in.Order.Terminals,
		Scale:     in.Order.Scale,
		MinStroke: in.Order.MinStroke,
		KeptShort: make([]int, 0),
		Crossings: make([]Crossing, 0),
		Groups:    net.groups(),
	}
	if len(strokes) <= 2000 {
		report.Crossings = findCrossings(strokes, projected, in.Order.Scale)
	}
	report.Connected = len(report.Groups) == 1
	for _, id := range net.long {
		strokes[id].Kept = true
	}
	if report.Connected {
		base := net.solve(nil, nil)
		forcedIn := map[int]bool{}
		forcedOut := map[int]bool{}
		for _, id := range net.candidates {
			trial := net.solve(withID(forcedIn, id), forcedOut)
			if math.Abs(trial-base) <= 1e-9*math.Max(1, math.Abs(base)) {
				forcedIn[id] = true
			} else {
				forcedOut[id] = true
			}
		}
		for _, id := range net.candidates {
			if forcedIn[id] {
				strokes[id].Kept = true
				report.KeptShort = append(report.KeptShort, id)
			}
		}
		report.ExtraLen = base
		report.PairwiseLen = net.pairwise()
	} else {
		for i := range strokes {
			strokes[i].Kept = true
		}
	}
	report.Strokes = strokes
	report.SVG = cleanSVG(strokes, in.Order.Terminals, report.Groups, projected, report.Crossings, report.Connected)
	return report, nil
}

func withID(set map[int]bool, id int) map[int]bool {
	next := make(map[int]bool, len(set)+1)
	for k, v := range set {
		next[k] = v
	}
	next[id] = true
	return next
}

// buildStrokes 把每条原边上连续可见的部分合为一笔，隐藏间隙断开。
func buildStrokes(segments []Segment, scale float64) []Stroke {
	byEdge := make(map[Key][]Segment)
	for _, segment := range segments {
		if len(segment.BlockedBy) == 0 {
			byEdge[segment.Edge] = append(byEdge[segment.Edge], segment)
		}
	}
	keys := make([]Key, 0, len(byEdge))
	for key := range byEdge {
		keys = append(keys, key)
	}
	slices.SortFunc(keys, func(a, b Key) int {
		if a[0] != b[0] {
			return a[0] - b[0]
		}
		return a[1] - b[1]
	})
	strokes := make([]Stroke, 0, len(byEdge))
	for _, key := range keys {
		runs := byEdge[key]
		slices.SortFunc(runs, func(a, b Segment) int {
			return cmp.Compare(a.From, b.From)
		})
		from, to := runs[0].From, runs[0].To
		a, b := runs[0].A, runs[0].B
		length := spanLength(runs[0].A, runs[0].B)
		flush := func() {
			strokes = append(strokes, Stroke{ID: len(strokes), Edge: key, From: from, To: to, PaperLen: length * scale, a: a, b: b})
		}
		for _, run := range runs[1:] {
			if run.From <= to+parameterEpsilon {
				to = run.To
				b = run.B
				length += spanLength(run.A, run.B)
				continue
			}
			flush()
			from, to, a, b = run.From, run.To, run.A, run.B
			length = spanLength(run.A, run.B)
		}
		flush()
	}
	return strokes
}

func spanLength(a, b Point) float64 {
	return math.Hypot(a[0]-b[0], a[1]-b[1])
}

// network 把笔段端点编成节点：落在网格源顶点上的端点共享节点，
// 隐藏间隙造成的断点各自独立，纸面交叉不产生节点。
type network struct {
	strokes    []Stroke
	candidates []int
	long       []int
	terminals  []int
	uf0        unionFind
}

func newNetwork(strokes []Stroke, terminals []int, minStroke float64, numVertices int) network {
	uf := newUnionFind(numVertices + 2*len(strokes))
	next := numVertices
	net := network{strokes: strokes, terminals: terminals}
	for i := range strokes {
		s := &strokes[i]
		if s.From <= parameterEpsilon {
			s.n0 = s.Edge[0]
		} else {
			s.n0 = next
			next++
		}
		if s.To >= 1-parameterEpsilon {
			s.n1 = s.Edge[1]
		} else {
			s.n1 = next
			next++
		}
		if s.PaperLen >= minStroke-1e-9 {
			s.Long = true
			net.long = append(net.long, i)
			uf.union(s.n0, s.n1)
		} else {
			net.candidates = append(net.candidates, i)
		}
	}
	net.uf0 = uf
	return net
}

// solve 求在强制保留 forcedIn、禁用 forcedOut 的候选短段中，
// 连通全部指定顶点所需的最小额外保留总长度。
func (net network) solve(forcedIn, forcedOut map[int]bool) float64 {
	uf := net.uf0.clone()
	offset := 0.0
	for _, id := range net.candidates {
		if forcedIn[id] {
			s := net.strokes[id]
			uf.union(s.n0, s.n1)
			offset += s.PaperLen
		}
	}
	index := map[int]int{}
	remap := func(node int) int {
		root := uf.find(node)
		i, ok := index[root]
		if !ok {
			i = len(index)
			index[root] = i
		}
		return i
	}
	edges := make([]pricedEdge, 0, len(net.candidates))
	for _, id := range net.candidates {
		if forcedIn[id] || forcedOut[id] {
			continue
		}
		s := net.strokes[id]
		u, v := remap(s.n0), remap(s.n1)
		if u != v {
			edges = append(edges, pricedEdge{u, v, s.PaperLen})
		}
	}
	terminals := make([]int, 0, len(net.terminals))
	for _, t := range net.terminals {
		terminals = append(terminals, remap(t))
	}
	return offset + steiner(len(index), edges, terminals)
}

// groups 在长笔段与全部候选短段都用上的前提下，看指定顶点分成几组。
func (net network) groups() [][]int {
	uf := net.uf0.clone()
	for _, id := range net.candidates {
		s := net.strokes[id]
		uf.union(s.n0, s.n1)
	}
	groups := make([][]int, 0, len(net.terminals))
	seen := map[int]int{}
	for _, t := range net.terminals {
		root := uf.find(t)
		if g, ok := seen[root]; ok {
			groups[g] = append(groups[g], t)
		} else {
			seen[root] = len(groups)
			groups = append(groups, []int{t})
		}
	}
	return groups
}

// pairwise 逐对选最短连接：每个指定顶点到首顶点的最短路径取并集，
// 量并集的总纸面长度，用来与共用一段的连法核对墨量。
func (net network) pairwise() float64 {
	uf := net.uf0.clone()
	index := map[int]int{}
	remap := func(node int) int {
		root := uf.find(node)
		i, ok := index[root]
		if !ok {
			i = len(index)
			index[root] = i
		}
		return i
	}
	terms := make([]int, len(net.terminals))
	for i, t := range net.terminals {
		terms[i] = remap(t)
	}
	type link struct {
		u, v, id int
		w        float64
	}
	links := make([]link, 0, len(net.candidates))
	for _, id := range net.candidates {
		s := net.strokes[id]
		u, v := remap(s.n0), remap(s.n1)
		if u != v {
			links = append(links, link{u, v, id, s.PaperLen})
		}
	}
	adj := make([][]arc, len(index))
	for _, l := range links {
		adj[l.u] = append(adj[l.u], arc{to: l.v, id: l.id, w: l.w})
		adj[l.v] = append(adj[l.v], arc{to: l.u, id: l.id, w: l.w})
	}
	src := terms[0]
	dist := make([]float64, len(adj))
	for i := range dist {
		dist[i] = math.Inf(1)
	}
	dist[src] = 0
	_, prevNode, prevEdge := shortestPaths(adj, dist)
	used := map[int]bool{}
	for _, node := range terms[1:] {
		if math.IsInf(dist[node], 1) {
			return math.Inf(1)
		}
		for node != src {
			used[prevEdge[node]] = true
			node = prevNode[node]
		}
	}
	total := 0.0
	for id := range used {
		total += net.strokes[id].PaperLen
	}
	return total
}

// findCrossings 找出纸面上看似相接的交叉。共同源顶点处是真实接头，
// 其余交叉（包括顶到被遮挡端点）都只记录、不接通。
func findCrossings(strokes []Stroke, projected []vertex, scale float64) []Crossing {
	out := make([]Crossing, 0)
	for i := 0; i < len(strokes); i++ {
		for j := i + 1; j < len(strokes); j++ {
			a, b := strokes[i], strokes[j]
			if a.Edge == b.Edge {
				continue
			}
			p, ta, tb, ok := crossPoint(a.a, a.b, b.a, b.b)
			if !ok {
				continue
			}
			if shared := sharedVertex(a.Edge, b.Edge); shared >= 0 {
				joint := projected[shared].p
				if math.Hypot(p[0]-joint[0], p[1]-joint[1]) < 1e-6 {
					continue
				}
			}
			out = append(out, Crossing{
				EdgeA:  a.Edge,
				EdgeB:  b.Edge,
				At:     Point{p[0] * scale, p[1] * scale},
				DepthA: depthAt(a, ta, projected),
				DepthB: depthAt(b, tb, projected),
				at:     p,
			})
		}
	}
	return out
}

func sharedVertex(a, b Key) int {
	for _, x := range a {
		for _, y := range b {
			if x == y {
				return x
			}
		}
	}
	return -1
}

func depthAt(s Stroke, t float64, projected []vertex) float64 {
	g := s.From + t*(s.To-s.From)
	z0 := projected[s.Edge[0]].z
	z1 := projected[s.Edge[1]].z
	return z0 + g*(z1-z0)
}

func crossPoint(a, b, c, d Point) (Point, float64, float64, bool) {
	r := Point{b[0] - a[0], b[1] - a[1]}
	s := Point{d[0] - c[0], d[1] - c[1]}
	den := r[0]*s[1] - r[1]*s[0]
	if math.Abs(den) < distanceEpsilon {
		return Point{}, 0, 0, false
	}
	t := ((c[0]-a[0])*s[1] - (c[1]-a[1])*s[0]) / den
	u := ((c[0]-a[0])*r[1] - (c[1]-a[1])*r[0]) / den
	if t < -parameterEpsilon || t > 1+parameterEpsilon || u < -parameterEpsilon || u > 1+parameterEpsilon {
		return Point{}, 0, 0, false
	}
	return Point{a[0] + t*r[0], a[1] + t*r[1]}, t, u, true
}
