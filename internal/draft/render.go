package draft

import (
	"context"
	"fmt"
	"math"
)

func Render(ctx context.Context, input Input) (Report, error) {
	if err := validate(input); err != nil {
		return Report{}, err
	}
	edges, err := topology(input.Triangles)
	if err != nil {
		return Report{}, err
	}
	if input.perspective() {
		return renderPerspective(ctx, input, edges)
	}
	return renderOrtho(ctx, input, edges)
}

func renderOrtho(ctx context.Context, input Input, edges []meshEdge) (Report, error) {
	cam := createCamera(input.View, input.Up)
	vertices := projectAll(cam, input.Vertices)
	faces := createFaces(input, vertices)
	out := Report{Segments: make([]Segment, 0)}
	for _, item := range edges {
		if err := ctx.Err(); err != nil {
			return Report{}, err
		}
		kind := classify(item, faces, cam, input.Crease)
		if kind == "" {
			continue
		}
		a, b := vertices[item.key[0]], vertices[item.key[1]]
		if math.Hypot(a.p[0]-b.p[0], a.p[1]-b.p[1]) < distanceEpsilon {
			out.Skipped++
			continue
		}
		project := func(t float64) Point { return mix(a.p, b.p, t) }
		for _, segment := range compose(item, kind, 0, 1, project, occluders(item, a, b, faces)) {
			if len(out.Segments) >= 16000 {
				return Report{}, fmt.Errorf("描线超出 16000 子段，请减少三角面或换视向")
			}
			if len(segment.BlockedBy) == 0 {
				out.Visible++
			} else {
				out.Hidden++
			}
			out.Segments = append(out.Segments, segment)
		}
	}
	out.SVG = svg(out.Segments, true)
	out.VisibleSVG = svg(out.Segments, false)
	return out, nil
}

func renderPerspective(ctx context.Context, input Input, edges []meshEdge) (Report, error) {
	cam := createPerspectiveCamera(*input.Eye, input.View, input.Up, input.Focal, input.Near)
	vertices := projectAll(cam, input.Vertices)
	faces := createFaces(input, vertices)
	out := Report{Segments: make([]Segment, 0), Mode: "perspective"}

	for _, item := range edges {
		if err := ctx.Err(); err != nil {
			return Report{}, err
		}
		kind := classify(item, faces, cam, input.Crease)
		if kind == "" {
			continue
		}
		A, B := input.Vertices[item.key[0]], input.Vertices[item.key[1]]
		c0, c1, t0, t1, ok := clipEdge(cam, A, B)
		if !ok {
			// 整条原边都在最近绘图距离之内：不出图。
			out.Skipped++
			continue
		}
		pa, pb := cam.project(c0).p, cam.project(c1).p
		if math.Hypot(pa[0]-pb[0], pa[1]-pb[1]) < distanceEpsilon {
			out.Skipped++
			continue
		}
		zA, zB := cam.depth(A), cam.depth(B)
		// 真实投影：任意原边参数 t 的世界点重新投影，保证端点是实际投影。
		project := func(t float64) Point { return cam.project(mix3(A, B, t)).p }
		covers := perspectiveOccluders(cam, item, A, B, zA, zB, pa, pb, t0, t1, faces)
		for _, segment := range compose(item, kind, t0, t1, project, covers) {
			if len(out.Segments) >= 16000 {
				return Report{}, fmt.Errorf("描线超出 16000 子段，请减少三角面或换视向")
			}
			if len(segment.BlockedBy) == 0 {
				out.Visible++
			} else {
				out.Hidden++
			}
			out.Segments = append(out.Segments, segment)
		}
	}
	out.SVG = svg(out.Segments, true)
	out.VisibleSVG = svg(out.Segments, false)
	return out, nil
}
