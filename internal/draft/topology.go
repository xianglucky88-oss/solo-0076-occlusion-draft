package draft

import (
	"fmt"
	"slices"
)

type Key [2]int
type meshEdge struct {
	key   Key
	faces []int
}

func topology(faces []Triangle) ([]meshEdge, error) {
	links := make(map[Key][]int)
	for i, t := range faces {
		for side, a := range t {
			b := t[(side+1)%3]
			k := Key{min(a, b), max(a, b)}
			links[k] = append(links[k], i)
			if len(links[k]) > 2 {
				return nil, fmt.Errorf("边 %v 连接超过两张面", k)
			}
		}
	}
	out := make([]meshEdge, 0, len(links))
	for key, faces := range links {
		out = append(out, meshEdge{key, faces})
	}
	slices.SortFunc(out, func(a, b meshEdge) int {
		if a.key[0] != b.key[0] {
			return a.key[0] - b.key[0]
		}
		return a.key[1] - b.key[1]
	})
	return out, nil
}
