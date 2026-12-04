package draft

import (
	"context"
	"fmt"
	"math"
)

// linework 是描线主管线：校验、拓扑、投影并逐边切分显隐子段。
// 返回全部子段、投影顶点（含深度）与投影退化为点的边数。
func linework(ctx context.Context, input Input) ([]Segment, []vertex, int, error) {
	if err := validate(input); err != nil {
		return nil, nil, 0, err
	}
	edges, err := topology(input.Triangles)
	if err != nil {
		return nil, nil, 0, err
	}
	cam := createCamera(input.View, input.Up)
	projected := projectAll(cam, input.Vertices)
	faces := createFaces(input, projected)
	segments := make([]Segment, 0)
	skipped := 0
	for _, item := range edges {
		if err := ctx.Err(); err != nil {
			return nil, nil, 0, err
		}
		kind := classify(item, faces, cam, input.Crease)
		if kind == "" {
			continue
		}
		a, b := projected[item.key[0]], projected[item.key[1]]
		if math.Hypot(a.p[0]-b.p[0], a.p[1]-b.p[1]) < distanceEpsilon {
			skipped++
			continue
		}
		for _, segment := range compose(item, kind, a, b, occluders(item, a, b, faces)) {
			if len(segments) >= 16000 {
				return nil, nil, 0, fmt.Errorf("描线超出 16000 子段，请减少三角面或换视向")
			}
			segments = append(segments, segment)
		}
	}
	return segments, projected, skipped, nil
}

func Render(ctx context.Context, input Input) (Report, error) {
	segments, _, skipped, err := linework(ctx, input)
	if err != nil {
		return Report{}, err
	}
	out := Report{Segments: segments, Skipped: skipped}
	for _, segment := range segments {
		if len(segment.BlockedBy) == 0 {
			out.Visible++
		} else {
			out.Hidden++
		}
	}
	out.SVG = svg(out.Segments, true)
	out.VisibleSVG = svg(out.Segments, false)
	return out, nil
}
