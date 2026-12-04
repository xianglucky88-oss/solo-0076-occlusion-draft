package draft

import (
	"context"
	"testing"
)

// 一张严格位于眼位与目标边之间的前置面，应把投影重合段判为隐藏。
func TestForegroundFaceOccludes(t *testing.T) {
	// 目标工程边 AB：一条折边，深度 4..7，位于 x≈0。
	A := Vec{0, 0.3, 4}
	B := Vec{0, 0.3, 7}
	LA := Vec{-0.4, -0.3, 4}
	LB := Vec{-0.4, -0.3, 7}
	RA := Vec{0.4, -0.3, 4}
	RB := Vec{0.4, -0.3, 7}
	verts := []Vec{A, B, LA, LB, RA, RB}
	tris := []Triangle{
		{0, 2, 3}, {0, 3, 1},
		{0, 1, 5}, {0, 5, 4},
		{2, 4, 5}, {2, 5, 3},
	}
	// 前置遮挡面：在 z=2 的竖直三角，屏幕上横跨 AB 的中段，且与 AB 不邻接。
	// AB 屏幕 y=0.3/z 落在 [0.043,0.075]；取三角屏幕 y 覆盖该带。
	P0 := Vec{-0.6, 0.02, 2}
	P1 := Vec{0.6, 0.02, 2}
	P2 := Vec{0.0, 0.10, 2}
	base := len(verts)
	verts = append(verts, P0, P1, P2)
	tris = append(tris, Triangle{base, base + 1, base + 2})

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
	var hidden int
	for _, s := range rep.Segments {
		if s.Edge == (Key{0, 1}) && len(s.BlockedBy) > 0 {
			hidden++
		}
	}
	if hidden == 0 {
		t.Fatal("严格前置的面应在投影重合段遮挡 AB")
	}
}
