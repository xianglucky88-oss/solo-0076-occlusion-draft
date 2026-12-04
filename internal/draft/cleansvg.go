package draft

import (
	"fmt"
	"strings"
)

// cleanSVG 出清线印样图：连通时只画保留的笔段（例外保留的短段加重上色），
// 接不通时保留清线前的图（全部笔段），并标出指定顶点分组与纸面交叉。
func cleanSVG(strokes []Stroke, terminals []int, groups [][]int, projected []vertex, crossings []Crossing, connected bool) string {
	const width, height, padding = 900.0, 600.0, 32.0
	box := box{lo: Point{0, 0}, hi: Point{1, 1}}
	if len(strokes) > 0 {
		box = extent(strokes[0].a, strokes[0].b)
		for _, s := range strokes[1:] {
			for _, p := range []Point{s.a, s.b} {
				for i := 0; i < 2; i++ {
					box.lo[i] = min(p[i], box.lo[i])
					box.hi[i] = max(p[i], box.hi[i])
				}
			}
		}
	}
	fit := min((width-2*padding)/max(distanceEpsilon, box.hi[0]-box.lo[0]), (height-2*padding)/max(distanceEpsilon, box.hi[1]-box.lo[1]))
	convert := func(p Point) Point {
		return Point{width/2 + (p[0]-(box.lo[0]+box.hi[0])/2)*fit, height/2 - (p[1]-(box.lo[1]+box.hi[1])/2)*fit}
	}
	var out strings.Builder
	out.WriteString(`<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="清线印样" viewBox="0 0 900 600">`)
	out.WriteString(`<path fill="#faf8f0" d="M0 0h900v600H0z"/>`)
	draw := func(id, color string, pen float64, dash string, keep func(Stroke) bool) {
		fmt.Fprintf(&out, `<g id="%s" fill="none" stroke="%s" stroke-width="%.1f"`, id, color, pen)
		if dash != "" {
			fmt.Fprintf(&out, ` stroke-dasharray="%s"`, dash)
		}
		out.WriteString(` stroke-linecap="round">`)
		for _, s := range strokes {
			if !keep(s) {
				continue
			}
			a, b := convert(s.a), convert(s.b)
			fmt.Fprintf(&out, `<path d="M%.4f %.4f L%.4f %.4f"/>`, a[0], a[1], b[0], b[1])
		}
		out.WriteString(`</g>`)
	}
	if connected {
		draw("kept", "#182b3e", 1.8, "", func(s Stroke) bool { return s.Kept && s.Long })
		draw("extra", "#b3541e", 2.4, "", func(s Stroke) bool { return s.Kept && !s.Long })
	} else {
		draw("kept", "#182b3e", 1.8, "", func(s Stroke) bool { return s.Long })
		draw("preclean", "#6b7a8c", 1.4, "5 4", func(s Stroke) bool { return !s.Long })
	}
	groupOf := map[int]int{}
	for g, group := range groups {
		for _, t := range group {
			groupOf[t] = g
		}
	}
	out.WriteString(`<g id="terminals">`)
	for _, t := range terminals {
		color := "#205a92"
		if groupOf[t] > 0 {
			color = "#9e2321"
		}
		p := convert(projected[t].p)
		fmt.Fprintf(&out, `<circle cx="%.4f" cy="%.4f" r="5" fill="%s"/>`, p[0], p[1], color)
	}
	out.WriteString(`</g>`)
	out.WriteString(`<g id="crossings" stroke="#9e2321" stroke-width="1.4">`)
	for _, c := range crossings {
		p := convert(c.at)
		fmt.Fprintf(&out, `<path d="M%.4f %.4f L%.4f %.4f M%.4f %.4f L%.4f %.4f"/>`, p[0]-5, p[1]-5, p[0]+5, p[1]+5, p[0]-5, p[1]+5, p[0]+5, p[1]-5)
	}
	out.WriteString(`</g></svg>`)
	return out.String()
}
