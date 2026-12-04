package product

import (
	"fmt"
	"local/occlusion-draft/internal/draft"
	"local/occlusion-draft/internal/webkit"
	"math"
	"net/http"
)

func cleanline(w http.ResponseWriter, r *http.Request) {
	var in draft.CleanInput
	if err := webkit.Decode(r, &in); err != nil {
		webkit.Problem(w, 400, err)
		return
	}
	out, err := draft.Cleanline(r.Context(), in)
	if err != nil {
		webkit.Problem(w, 422, err)
		return
	}
	webkit.JSON(w, 200, out)
}

// cleanlineSample 是确定性核对场景：主四面体的三条汇交棱（A、B、C 汇于 J）
// 与三条直连棱共面出图；遮挡板在 BC 中段挖出隐藏缝隙；交叉三角的棱在纸面上
// 跨过 CJ 却隔着不同深度；远处另有达到最短笔段的长件。
func cleanlineSample() draft.CleanInput {
	return draft.CleanInput{
		Input: draft.Input{
			Vertices: []draft.Vec{
				{-10, 0, 0}, {8, 6, 0}, {8, -6, 0}, {0, 0, 4},
				{3, -4, 3}, {5, -2, 3}, {3, -4, 6},
				{7, -2, 3}, {9, -2, 3}, {9, 2, 3}, {7, 2, 3},
				{15, 0, 0}, {60, 15, 0}, {60, -15, 0}, {40, 0, 10},
			},
			Triangles: []draft.Triangle{
				{0, 1, 2}, {1, 3, 2}, {0, 2, 3}, {0, 3, 1},
				{4, 5, 6},
				{7, 8, 9}, {7, 9, 10},
				{11, 12, 13}, {12, 14, 13}, {11, 13, 14}, {11, 14, 12},
			},
			View: draft.Vec{0, 0, 1}, Up: draft.Vec{0, 1, 0}, Crease: 35,
		},
		Order: draft.CleanOrder{Scale: 0.5, MinStroke: 10, Terminals: []int{0, 1, 2}},
	}
}

// cleanlineTieSample 让直连一笔与两段折线同长，核对平局时按原边编号与
// 原边上的起止顺序，在第一次不同的笔段处取保留它的结果。
func cleanlineTieSample() draft.CleanInput {
	return draft.CleanInput{
		Input: draft.Input{
			Vertices: []draft.Vec{
				{0, 0, 0}, {4, 0, 0}, {2, 0, 0},
				{1, 15, 0}, {3, 15, 0}, {2, -15, 0},
			},
			Triangles: []draft.Triangle{{0, 2, 3}, {2, 1, 4}, {0, 1, 5}},
			View:      draft.Vec{0, 0, 1}, Up: draft.Vec{0, 1, 0}, Crease: 35,
		},
		Order: draft.CleanOrder{Scale: 0.5, MinStroke: 10, Terminals: []int{0, 1}},
	}
}

func cleanlineCheck(p webkit.Probe) error {
	var scene draft.CleanInput
	if err := p.Call("GET", endpoint+"/cleanline/sample", nil, &scene, 200); err != nil {
		return err
	}
	var out draft.CleanReport
	if err := p.Call("POST", endpoint+"/cleanline", scene, &out, 200); err != nil {
		return err
	}
	if !out.Connected {
		return fmt.Errorf("三个指定顶点应在同一可见线网内连通")
	}
	if math.Abs(out.ExtraLen-15) > 1e-6 {
		return fmt.Errorf("隐藏缝隙不得接通，共用一段的额外保留应为 15，实际 %.4f", out.ExtraLen)
	}
	if !(out.ExtraLen < out.PairwiseLen) {
		return fmt.Errorf("逐对选最短连接应比共用一段费墨：%.4f 对 %.4f", out.PairwiseLen, out.ExtraLen)
	}
	if len(out.KeptShort) != 3 {
		return fmt.Errorf("应例外保留 3 段短段，实际 %d", len(out.KeptShort))
	}
	want := map[draft.Key]bool{{0, 3}: true, {1, 3}: true, {2, 3}: true}
	for _, id := range out.KeptShort {
		if !want[out.Strokes[id].Edge] {
			return fmt.Errorf("例外保留短段应能点回汇交原边，实际 %v", out.Strokes[id].Edge)
		}
	}
	removed, long := 0, 0
	for _, s := range out.Strokes {
		if !s.Kept {
			removed++
		}
		if s.Long && s.Kept {
			long++
		}
	}
	if removed == 0 || long == 0 {
		return fmt.Errorf("应既有清除的短段，也有达到最短长度而保留的笔段")
	}
	cross := false
	for _, c := range out.Crossings {
		hit := [2]draft.Key{c.EdgeA, c.EdgeB}
		if hit == [2]draft.Key{{4, 5}, {2, 3}} || hit == [2]draft.Key{{2, 3}, {4, 5}} {
			cross = true
			if math.Abs(c.DepthA-c.DepthB) < 0.5 {
				return fmt.Errorf("看上去连上的交叉应隔着不同深度，实际 %.3f 对 %.3f", c.DepthA, c.DepthB)
			}
		}
	}
	if !cross {
		return fmt.Errorf("应报告看上去连上但实际隔着不同深度的交叉")
	}
	isolated := scene
	isolated.Order.Terminals = []int{0, 1, 5}
	var fail draft.CleanReport
	if err := p.Call("POST", endpoint+"/cleanline", isolated, &fail, 200); err != nil {
		return err
	}
	if fail.Connected {
		return fmt.Errorf("纸面交叉隔着不同深度，不应算连上")
	}
	if len(fail.Groups) != 2 || len(fail.Groups[1]) != 1 || fail.Groups[1][0] != 5 {
		return fmt.Errorf("应指出被隔开的指定顶点 5，实际分组 %v", fail.Groups)
	}
	for _, s := range fail.Strokes {
		if !s.Kept {
			return fmt.Errorf("接不通时应保留清线前的图")
		}
	}
	var tie draft.CleanReport
	if err := p.Call("POST", endpoint+"/cleanline", cleanlineTieSample(), &tie, 200); err != nil {
		return err
	}
	if len(tie.KeptShort) != 1 || tie.Strokes[tie.KeptShort[0]].Edge != (draft.Key{0, 1}) {
		return fmt.Errorf("同长平局应在第一次不同的笔段处取保留它的结果，实际 %v", tie.KeptShort)
	}
	bad := scene
	bad.Order.Terminals = []int{2}
	if err := p.Call("POST", endpoint+"/cleanline", bad, nil, 422); err != nil {
		return err
	}
	return nil
}
