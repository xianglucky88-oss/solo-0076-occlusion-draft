package draft

import (
	"fmt"
	"math"
	"slices"
)

const distanceEpsilon = 1e-8
const parameterEpsilon = 1e-9

func validate(input Input) error {
	if len(input.Vertices) < 3 || len(input.Vertices) > 1024 || len(input.Triangles) < 1 || len(input.Triangles) > 850 {
		return fmt.Errorf("网格须有 3–1024 个顶点和 1–850 张三角面")
	}
	if input.Crease < 1 || input.Crease > 179 {
		return fmt.Errorf("折边阈值须在 1 到 179 度之间")
	}
	for _, v := range append(slices.Clone(input.Vertices), input.View, input.Up) {
		for _, c := range v {
			if math.Abs(c) > 10000 || math.IsNaN(c) {
				return fmt.Errorf("坐标超出 ±10000 范围")
			}
		}
	}
	if norm(input.View) < distanceEpsilon || norm(input.Up) < distanceEpsilon || norm(cross(unit(input.View), unit(input.Up))) < 1e-6 {
		return fmt.Errorf("视向和上方必须非零且不共线")
	}
	seen := map[Triangle]bool{}
	for i, t := range input.Triangles {
		for _, index := range t {
			if index < 0 || index >= len(input.Vertices) {
				return fmt.Errorf("面 %d 引用不存在的顶点", i)
			}
		}
		if norm(cross(sub(input.Vertices[t[1]], input.Vertices[t[0]]), sub(input.Vertices[t[2]], input.Vertices[t[0]]))) < distanceEpsilon {
			return fmt.Errorf("面 %d 面积为零或过小", i)
		}
		k := t
		slices.Sort(k[:])
		if seen[k] {
			return fmt.Errorf("面 %d 重复", i)
		}
		seen[k] = true
	}
	return nil
}
