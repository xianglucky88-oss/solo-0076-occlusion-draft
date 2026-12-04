package product

import (
	"fmt"
	"local/occlusion-draft/internal/draft"
	"local/occlusion-draft/internal/webkit"
	"strings"
)

func checks() map[string]webkit.Check {
	return map[string]webkit.Check{
		"depth": func(p webkit.Probe) error {
			var out draft.Report
			var in draft.Input
			if e := p.Call("GET", endpoint+"/sample", nil, &in, 200); e != nil {
				return e
			}
			if e := p.Call("POST", endpoint, in, &out, 200); e != nil {
				return e
			}
			bools := map[bool]bool{}
			for _, seg := range out.Segments {
				if seg.Edge == [2]int{0, 1} {
					bools[len(seg.BlockedBy) > 0] = true
				}
			}
			if len(bools) != 2 || out.Visible < 1 || out.Hidden < 1 {
				return fmt.Errorf("底边应该只有中间被遮挡")
			}
			return nil
		},
		"layer": func(p webkit.Probe) error {
			var r draft.Report
			if e := p.Call("POST", endpoint, sample(), &r, 200); e != nil {
				return e
			}
			if !strings.Contains(r.SVG, `id="hidden"`) || strings.Contains(r.VisibleSVG, `id="hidden"`) || !strings.Contains(r.VisibleSVG, `id="visible"`) {
				return fmt.Errorf("图层丢失或串入纯可见导出")
			}
			return nil
		},
		"coplanar": func(p webkit.Probe) error {
			in := sample()
			in.Triangles = []draft.Triangle{{7, 8, 9}, {7, 9, 10}}
			var r draft.Report
			if e := p.Call("POST", endpoint, in, &r, 200); e != nil {
				return e
			}
			if r.Visible != 4 || r.Hidden != 0 {
				return fmt.Errorf("共面三角片的对角线不应出图")
			}
			return nil
		},
		"camera": func(p webkit.Probe) error {
			in := sample()
			in.Up = in.View
			return p.Call("POST", endpoint, in, nil, 422)
		},
		"topology": func(p webkit.Probe) error {
			in := sample()
			in.Triangles = append(in.Triangles, draft.Triangle{3, 5, 0})
			return p.Call("POST", endpoint, in, nil, 422)
		},
		"cleanline": cleanlineCheck,
	}
}
