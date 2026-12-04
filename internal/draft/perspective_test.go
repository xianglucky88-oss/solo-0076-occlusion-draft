package draft

import (
	"context"
	"math"
	"testing"
)

// 验收几何：楔体锐脊折边 AB（两端离眼距离差异大、被近面切过）
// + 同样跨近面的斜薄挡板，板只盖 AB 中段，且带内出现前后翻转
// （存在投影重合但板实际在边后的部分）。
func buildInspectionScene() Input {
	Y := 1.5
	A := Vec{0, Y, 1}
	B := Vec{0, Y, 8}
	LA := Vec{0, -0.5, 1}
	LB := Vec{0, -0.5, 8}
	RA := Vec{0.45, -0.35, 1}
	RB := Vec{0.45, -0.35, 8}
	verts := []Vec{A, B, LA, LB, RA, RB}
	tris := []Triangle{
		{0, 2, 3}, {0, 3, 1},
		{0, 1, 5}, {0, 5, 4},
		{2, 4, 5}, {2, 5, 3},
		{0, 4, 2}, {1, 3, 5},
	}

	// 斜薄板：中心面 z = m*x + c，跨近面（中心近端 1.8 < 2）。
	m, c, w, y0, y1, h := 1.5, 3.6, 1.2, 1.30, 1.55, 0.02
	plane := func(x, y float64) Vec { return Vec{x, y, m*x + c} }
	center := []Vec{plane(-w, y0), plane(-w, y1), plane(w, y1), plane(w, y0)}
	n := unit(cross(sub(center[1], center[0]), sub(center[2], center[0])))
	off := func(sgn float64) []Vec {
		layer := make([]Vec, 4)
		for i, p := range center {
			layer[i] = Vec{p[0] + sgn*h*n[0], p[1] + sgn*h*n[1], p[2] + sgn*h*n[2]}
		}
		return layer
	}
	front, back := off(1), off(-1)
	base := len(verts)
	verts = append(verts, front...)
	verts = append(verts, back...)
	f, b := [4]int{base, base + 1, base + 2, base + 3},
		[4]int{base + 4, base + 5, base + 6, base + 7}
	plateTris := []Triangle{
		{f[0], f[1], f[2]}, {f[0], f[2], f[3]},
		{b[0], b[2], b[1]}, {b[0], b[3], b[2]},
	}
	for i := 0; i < 4; i++ {
		j := (i + 1) % 4
		plateTris = append(plateTris,
			Triangle{f[i], b[i], b[j]}, Triangle{f[i], b[j], f[j]})
	}
	tris = append(tris, plateTris...)

	eye := Vec{0, 0, 0}
	return Input{
		Vertices: verts, Triangles: tris,
		View: Vec{0, 0, 1}, Up: Vec{0, 1, 0}, Crease: 35,
		Eye: &eye, Focal: 1.0, Near: 2.0,
	}
}

func approx(t *testing.T, name string, got, want, tol float64) {
	t.Helper()
	if math.Abs(got-want) > tol {
		t.Errorf("%s = %.6f，期望 %.6f（容差 %.1e）", name, got, want, tol)
	}
}

func TestPerspectiveInspection(t *testing.T) {
	in := buildInspectionScene()
	rep, err := Render(context.Background(), in)
	if err != nil {
		t.Fatalf("Render 透视失败: %v", err)
	}
	if rep.Mode != "perspective" {
		t.Fatalf("模式应为 perspective，实际 %q", rep.Mode)
	}

	cam := createPerspectiveCamera(*in.Eye, in.View, in.Up, in.Focal, in.Near)
	A, B := in.Vertices[0], in.Vertices[1]
	_, _, t0, t1, ok := clipEdge(cam, A, B)
	if !ok {
		t.Fatal("AB 应跨近面而非整体被裁")
	}
	approx(t, "近裁起点比例 t0", t0, 1.0/7.0, 1e-9)
	if math.Abs(t1-1.0) > 1e-9 {
		t.Errorf("远端未被裁，t1 应为 1，实际 %.6f", t1)
	}

	// 收集 AB（边 0-1）的全部子段，保持沿原边顺序。
	var ab []Segment
	edgeKeys := map[Key]bool{}
	for _, s := range rep.Segments {
		edgeKeys[s.Edge] = true
		if s.Edge == (Key{0, 1}) {
			ab = append(ab, s)
		}
	}
	if len(ab) < 3 {
		t.Fatalf("AB 至少应切成可见-隐藏-可见多段，实际 %d 段", len(ab))
	}

	hasHidden, hasVisible := false, false
	minFrom, maxTo := 2.0, 0.0
	hiddenThenVisible := false
	for i, s := range ab {
		if s.From < t0-1e-9 || s.To > t1+1e-9 {
			t.Errorf("子段 %d 参数 [%.4f,%.4f] 越出近裁域 [%.4f,%.4f]", i, s.From, s.To, t0, t1)
		}
		// 端点必须是对应原边位置的真实透视投影。
		wantA := cam.project(mix3(A, B, s.From)).p
		wantB := cam.project(mix3(A, B, s.To)).p
		for d := 0; d < 2; d++ {
			if math.Abs(s.A[d]-wantA[d]) > 1e-9 || math.Abs(s.B[d]-wantB[d]) > 1e-9 {
				t.Errorf("子段 %d 端点不是原边位置的真实投影", i)
			}
		}
		hidden := len(s.BlockedBy) > 0
		hasHidden = hasHidden || hidden
		hasVisible = hasVisible || !hidden
		if hidden && i+1 < len(ab) && len(ab[i+1].BlockedBy) == 0 {
			hiddenThenVisible = true // 遮挡后在投影带内重新可见 = 板翻到边后
		}
		minFrom = math.Min(minFrom, s.From)
		maxTo = math.Max(maxTo, s.To)
	}
	if !hasHidden || !hasVisible {
		t.Error("AB 必须同时含显线与隐线")
	}
	if !hiddenThenVisible {
		t.Error("应存在投影重合但板实际在边后（隐段后于重合带内恢复可见）")
	}
	approx(t, "首段起点锚定近裁点", minFrom, t0, 1e-9)
	approx(t, "末段终点锚定原边末端", maxTo, 1.0, 1e-9)

	// 挡板只盖中段：第一段与最后一段都必须可见。
	if len(ab[0].BlockedBy) != 0 || len(ab[len(ab)-1].BlockedBy) != 0 {
		t.Error("挡板只应盖住 AB 中段，两端须可见")
	}

	// 近裁产生的新边/对角线不得成为工程边：出图边集合只能来自网格拓扑。
	topoEdges, err := topology(in.Triangles)
	if err != nil {
		t.Fatal(err)
	}
	topoSet := map[Key]bool{}
	for _, e := range topoEdges {
		topoSet[e.key] = true
	}
	for k := range edgeKeys {
		if !topoSet[k] {
			t.Errorf("出现非网格工程边 %v（近裁对角线被误当工程边）", k)
		}
	}
}

// 整条边都在最近距离之内时不出图。
func TestEdgeFullyInsideNearSkipped(t *testing.T) {
	in := buildInspectionScene()
	in.Near = 9.0 // 近面推到所有几何之外
	rep, err := Render(context.Background(), in)
	if err != nil {
		t.Fatal(err)
	}
	if len(rep.Segments) != 0 || rep.Skipped == 0 {
		t.Errorf("全部边落入近面内时应跳过，得到 %d 段、skipped=%d", len(rep.Segments), rep.Skipped)
	}
}

// 同一网格在正交模式下仍可出图（回归），且折边判定不依赖投影方式。
func TestOrthoStillWorks(t *testing.T) {
	in := buildInspectionScene()
	in.Eye = nil
	in.Focal, in.Near = 0, 0
	rep, err := Render(context.Background(), in)
	if err != nil {
		t.Fatal(err)
	}
	if rep.Mode != "" || len(rep.Segments) == 0 {
		t.Fatalf("正交回归异常: mode=%q segments=%d", rep.Mode, len(rep.Segments))
	}
}

// 透视参数校验：缺焦距或非正最近距离应被拒绝。
func TestPerspectiveValidation(t *testing.T) {
	base := buildInspectionScene()
	bad := base
	bad.Focal = 0
	if _, err := Render(context.Background(), bad); err == nil {
		t.Error("焦距非正应被拒绝")
	}
	bad = base
	bad.Near = -1
	if _, err := Render(context.Background(), bad); err == nil {
		t.Error("负的最近距离应被拒绝")
	}
}
