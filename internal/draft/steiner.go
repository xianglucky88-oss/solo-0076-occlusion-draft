package draft

import (
	"container/heap"
	"math"
	"slices"
)

type unionFind struct{ parent []int }

func newUnionFind(n int) unionFind {
	parent := make([]int, n)
	for i := range parent {
		parent[i] = i
	}
	return unionFind{parent}
}

func (u unionFind) find(x int) int {
	for u.parent[x] != x {
		u.parent[x] = u.parent[u.parent[x]]
		x = u.parent[x]
	}
	return x
}

func (u unionFind) union(a, b int) {
	ra, rb := u.find(a), u.find(b)
	if ra != rb {
		u.parent[ra] = rb
	}
}

func (u unionFind) clone() unionFind {
	return unionFind{slices.Clone(u.parent)}
}

type pricedEdge struct {
	u, v int
	w    float64
}

type arc struct {
	to int
	id int
	w  float64
}

type nodeDist struct {
	v int
	d float64
}

type nodeHeap []nodeDist

func (h nodeHeap) Len() int           { return len(h) }
func (h nodeHeap) Less(i, j int) bool { return h[i].d < h[j].d }
func (h nodeHeap) Swap(i, j int)      { h[i], h[j] = h[j], h[i] }
func (h *nodeHeap) Push(x any)        { *h = append(*h, x.(nodeDist)) }
func (h *nodeHeap) Pop() any {
	old := *h
	last := old[len(old)-1]
	*h = old[:len(old)-1]
	return last
}

// shortestPaths 以 dist 中已确定的值为源做多源 Dijkstra，
// 返回收敛后的距离与前驱（前驱边 id 与节点）。
func shortestPaths(adj [][]arc, dist []float64) ([]float64, []int, []int) {
	prevNode := make([]int, len(adj))
	prevEdge := make([]int, len(adj))
	for i := range prevNode {
		prevNode[i] = -1
		prevEdge[i] = -1
	}
	pending := &nodeHeap{}
	for v, d := range dist {
		if !math.IsInf(d, 1) {
			heap.Push(pending, nodeDist{v, d})
		}
	}
	for pending.Len() > 0 {
		cur := heap.Pop(pending).(nodeDist)
		if cur.d > dist[cur.v] {
			continue
		}
		for _, a := range adj[cur.v] {
			if next := cur.d + a.w; next < dist[a.to] {
				dist[a.to] = next
				prevNode[a.to] = cur.v
				prevEdge[a.to] = a.id
				heap.Push(pending, nodeDist{a.to, next})
			}
		}
	}
	return dist, prevNode, prevEdge
}

// steiner 用 Dreyfus–Wagner 动态规划求连接全部终端的最小成本。
func steiner(numNodes int, edges []pricedEdge, terminals []int) float64 {
	seen := map[int]bool{}
	terms := make([]int, 0, len(terminals))
	for _, t := range terminals {
		if !seen[t] {
			seen[t] = true
			terms = append(terms, t)
		}
	}
	if len(terms) <= 1 {
		return 0
	}
	adj := make([][]arc, numNodes)
	for i, e := range edges {
		adj[e.u] = append(adj[e.u], arc{to: e.v, id: i, w: e.w})
		adj[e.v] = append(adj[e.v], arc{to: e.u, id: i, w: e.w})
	}
	full := 1<<len(terms) - 1
	inf := math.Inf(1)
	dp := make([][]float64, full+1)
	for mask := range dp {
		dp[mask] = make([]float64, numNodes)
		for v := range dp[mask] {
			dp[mask][v] = inf
		}
	}
	for i, v := range terms {
		dp[1<<i][v] = 0
	}
	for mask := 1; mask <= full; mask++ {
		for sub := (mask - 1) & mask; sub > 0; sub = (sub - 1) & mask {
			other := mask ^ sub
			if other == 0 || sub > other {
				continue
			}
			a, b, c := dp[sub], dp[other], dp[mask]
			for v := 0; v < numNodes; v++ {
				if val := a[v] + b[v]; val < c[v] {
					c[v] = val
				}
			}
		}
		dp[mask], _, _ = shortestPaths(adj, dp[mask])
	}
	best := inf
	for v := 0; v < numNodes; v++ {
		if dp[full][v] < best {
			best = dp[full][v]
		}
	}
	return best
}
