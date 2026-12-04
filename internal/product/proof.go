package product

import (
	"fmt"
	"local/occlusion-draft/internal/draft"
	"local/occlusion-draft/internal/webkit"
	"math"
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
		"perspective": func(p webkit.Probe) error {
			in := perspectiveSample()
			var r draft.Report
			if e := p.Call("POST", endpoint, in, &r, 200); e != nil {
				return e
			}
			if r.Mode != "perspective" {
				return fmt.Errorf("应返回透视模式，实际 %q", r.Mode)
			}
			var ab []draft.Segment
			for _, seg := range r.Segments {
				if seg.Edge == [2]int{0, 1} {
					ab = append(ab, seg)
				}
			}
			if len(ab) < 3 {
				return fmt.Errorf("近面切过的锐脊应切成多段，实际 %d 段", len(ab))
			}
			// 近裁：首段起点比例应为 1/7（A 深度 1、B 深度 8、近面 2），末端锚定 1。
			if d := ab[0].From - 1.0/7.0; d > 1e-9 || d < -1e-9 {
				return fmt.Errorf("近裁起点比例错误：%.6f", ab[0].From)
			}
			if last := ab[len(ab)-1]; math.Abs(last.To-1.0) > 1e-9 {
				return fmt.Errorf("末端比例应锚定原边末端 1，实际 %.6f", last.To)
			}
			// 挡板只盖中段：首尾两段可见，中间存在隐线，且隐线后在重合带恢复可见。
			if len(ab[0].BlockedBy) != 0 || len(ab[len(ab)-1].BlockedBy) != 0 {
				return fmt.Errorf("挡板只应盖住锐脊中段，两端必须可见")
			}
			hidden, reVisibleAfterHidden := 0, false
			for i, seg := range ab {
				if len(seg.BlockedBy) > 0 {
					hidden++
					if i+1 < len(ab) && len(ab[i+1].BlockedBy) == 0 {
						reVisibleAfterHidden = true
					}
				}
			}
			if hidden == 0 {
				return fmt.Errorf("中段应被挡板遮挡")
			}
			if !reVisibleAfterHidden {
				return fmt.Errorf("应存在投影重合但板实际在边后的恢复可见段")
			}
			if r.Hidden < 1 || r.Visible < 1 {
				return fmt.Errorf("透视结果须同时含显线与隐线")
			}
			if !strings.Contains(r.SVG, `id="hidden"`) || !strings.Contains(r.VisibleSVG, `id="visible"`) {
				return fmt.Errorf("透视 SVG 缺少显隐图层")
			}
			return nil
		},
		"perspective-reject": func(p webkit.Probe) error {
			bad := perspectiveSample()
			bad.Focal = 0
			if e := p.Call("POST", endpoint, bad, nil, 422); e != nil {
				return e
			}
			bad = perspectiveSample()
			bad.Near = -2
			return p.Call("POST", endpoint, bad, nil, 422)
		},
		"topology": func(p webkit.Probe) error {
			in := sample()
			in.Triangles = append(in.Triangles, draft.Triangle{3, 5, 0})
			return p.Call("POST", endpoint, in, nil, 422)
		},
	}
}
