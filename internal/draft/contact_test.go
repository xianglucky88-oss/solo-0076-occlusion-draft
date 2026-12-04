package draft

import (
	"context"
	"testing"
)

// 同深接触不挡：遮挡面与目标边所在射线在同一深度接触（u≈0 或共面）时，
// 不应把边判为隐藏；只有面严格位于眼位与边之间才遮挡。
func TestSameDepthContactDoesNotOcclude(t *testing.T) {
	// 一条纵向折边 AB（眼在原点，朝 +z）。
	A := Vec{0, 0.2, 3}
	B := Vec{0, 0.2, 6}
	// 与 AB 完全共面的一片三角（位于同一平面 z 向），法向朝侧向，
	// 从眼位到 AB 的射线与该面平行 -> 眼位射线分母趋零，只能接触不能遮挡。
	C := Vec{0.5, -0.4, 3}
	D := Vec{0.5, -0.4, 6}
	E := Vec{0.5, 0.8, 4.5}
	// 让 AB 成为两三角共享的折边：再补一张邻接面。
	F := Vec{-0.5, -0.4, 3}
	G := Vec{-0.5, -0.4, 6}
	verts := []Vec{A, B, C, D, E, F, G}
	tris := []Triangle{
		{0, 2, 3}, {0, 3, 1}, // 右侧含 AB
		{0, 1, 6}, {0, 6, 5}, // 左侧含 AB，形成折角
		{2, 4, 3}, // 与 AB 同深度带、法向朝侧的接触片
	}
	eye := Vec{0, 0, 0}
	in := Input{
		Vertices: verts, Triangles: tris,
		View: Vec{0, 0, 1}, Up: Vec{0, 1, 0}, Crease: 30,
		Eye: &eye, Focal: 1.0, Near: 1.0,
	}
	rep, err := Render(context.Background(), in)
	if err != nil {
		t.Fatal(err)
	}
	for _, s := range rep.Segments {
		if s.Edge == (Key{0, 1}) && len(s.BlockedBy) != 0 {
			t.Errorf("同深/平行接触的面不应遮挡 AB，却得到 blocked=%v", s.BlockedBy)
		}
	}
}

// 近裁产生的新边/对角线绝不进入工程边集合：所有出图边都必须来自网格拓扑。
func TestNearClipDiagonalsAreNotEngineeringEdges(t *testing.T) {
	in := buildInspectionScene()
	rep, err := Render(context.Background(), in)
	if err != nil {
		t.Fatal(err)
	}
	topo, err := topology(in.Triangles)
	if err != nil {
		t.Fatal(err)
	}
	allowed := map[Key]bool{}
	for _, e := range topo {
		allowed[e.key] = true
	}
	seen := map[Key]bool{}
	for _, s := range rep.Segments {
		seen[s.Edge] = true
		if !allowed[s.Edge] {
			t.Fatalf("近裁对角线 %v 被当成工程边出图", s.Edge)
		}
	}
	if len(seen) == 0 {
		t.Fatal("应至少有工程边出图")
	}
}
