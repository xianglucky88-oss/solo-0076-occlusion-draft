package service

import (
	"fmt"
	"strings"
)

const (
	svgWidth  = 920.0
	svgPadX   = 70.0
	rowHeight = 110.0
	topPad    = 70.0
)

type renderer struct {
	ranges map[string]Span
}

// renderSVG 生成单视角图纸。bands 为该视角下的检修线区间，covers 为未拆挡片记录。
func renderSVG(view string, afterRemoval bool, layout map[string]int, ranges map[string]Span, bands []EdgeBand, covers []CoverTrace) string {
	r := &renderer{ranges: ranges}
	edges := orderedEdges(layout)
	height := topPad + float64(len(edges))*rowHeight + 40
	var b strings.Builder
	fmt.Fprintf(&b, `<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="视角 %s 检修图纸" viewBox="0 0 %.0f %.0f">`, view, svgWidth, height)
	b.WriteString(`<rect width="100%" height="100%" fill="#faf8f0"/>`)
	state := "拆件后"
	if !afterRemoval {
		state = "未拆（保留原图纸）"
	}
	fmt.Fprintf(&b, `<text x="%.0f" y="34" font-family="sans-serif" font-size="20" fill="#182b3e">视角 %s · %s</text>`, svgPadX, view, state)
	b.WriteString(legend())

	for _, edgeID := range edges {
		row := layout[edgeID]
		y := topPad + float64(row)*rowHeight + 30
		r.drawEdgeRow(&b, edgeID, y, bandsForEdge(bands, edgeID), coversForEdge(covers, edgeID))
	}
	b.WriteString(`</svg>`)
	return b.String()
}

func legend() string {
	var b strings.Builder
	b.WriteString(`<g font-family="sans-serif" font-size="12">`)
	fmt.Fprintf(&b, `<rect x="%.0f" y="20" width="16" height="12" fill="#2f7d4f" opacity="0.85"/>`, svgWidth-300)
	fmt.Fprintf(&b, `<text x="%.0f" y="30" fill="#182b3e">已露出检修区间</text>`, svgWidth-278)
	fmt.Fprintf(&b, `<rect x="%.0f" y="20" width="16" height="12" fill="#b0413e" opacity="0.85"/>`, svgWidth-170)
	fmt.Fprintf(&b, `<text x="%.0f" y="30" fill="#182b3e">受阻区间</text>`, svgWidth-148)
	b.WriteString(`</g>`)
	return b.String()
}

func (r *renderer) drawEdgeRow(b *strings.Builder, edgeID string, y float64, bands []EdgeBand, covers []CoverTrace) {
	er := r.ranges[edgeID]
	fmt.Fprintf(b, `<text x="16" y="%.2f" font-family="sans-serif" font-size="14" fill="#182b3e">原边 %s</text>`, y+4, edgeID)
	x0, x1 := svgPadX, svgWidth-svgPadX
	fmt.Fprintf(b, `<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#182b3e" stroke-width="2"/>`, x0, y, x1, y)
	fmt.Fprintf(b, `<text x="%.2f" y="%.2f" font-family="sans-serif" font-size="11" fill="#5a6b7b">%.3g</text>`, x0, y+22, er.Lo)
	fmt.Fprintf(b, `<text x="%.2f" y="%.2f" text-anchor="end" font-family="sans-serif" font-size="11" fill="#5a6b7b">%.3g</text>`, x1, y+22, er.Hi)

	for _, band := range bands {
		color := "#2f7d4f"
		if band.State == "blocked" {
			color = "#b0413e"
		}
		ax, aw := r.mapSpan(band.Span, er)
		fmt.Fprintf(b, `<rect x="%.2f" y="%.2f" width="%.2f" height="14" rx="3" fill="%s" opacity="0.85"/>`, ax, y-7, aw, color)
		fmt.Fprintf(b, `<text x="%.2f" y="%.2f" font-family="sans-serif" font-size="11" fill="%s">%s [%.3g, %.3g]</text>`, ax, y-12, color, band.LineID, band.Span.Lo, band.Span.Hi)
	}
	// 未拆挡片逐件画在基线下方，多件分层错开，同原边多件可分别追查。
	for i, c := range covers {
		cx, cw := r.mapSpan(c.Span, er)
		dy := float64(i%3+1) * 16
		fmt.Fprintf(b, `<rect x="%.2f" y="%.2f" width="%.2f" height="10" rx="2" fill="#8a6d3b" opacity="0.7"/>`, cx, y+8+dy, cw)
		fmt.Fprintf(b, `<text x="%.2f" y="%.2f" font-family="sans-serif" font-size="10" fill="#6b5320">%s</text>`, cx, y+16+dy, c.Part)
	}
}

func (r *renderer) mapSpan(s Span, er Span) (x, w float64) {
	x0, x1 := svgPadX, svgWidth-svgPadX
	frac := func(v float64) float64 {
		if er.Hi-er.Lo <= coordEpsilon {
			return x0
		}
		return x0 + (v-er.Lo)/(er.Hi-er.Lo)*(x1-x0)
	}
	return frac(s.Lo), frac(s.Hi) - frac(s.Lo)
}

func orderedEdges(layout map[string]int) []string {
	ids := make([]string, len(layout))
	for id, i := range layout {
		ids[i] = id
	}
	return ids
}

func bandsForEdge(bands []EdgeBand, edge string) []EdgeBand {
	out := make([]EdgeBand, 0)
	for _, b := range bands {
		if b.Edge == edge {
			out = append(out, b)
		}
	}
	return out
}

func coversForEdge(covers []CoverTrace, edge string) []CoverTrace {
	out := make([]CoverTrace, 0)
	for _, c := range covers {
		if c.Edge == edge {
			out = append(out, c)
		}
	}
	return out
}
