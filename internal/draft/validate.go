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
	toCheck := append(slices.Clone(input.Vertices), input.View, input.Up)
	if input.Eye != nil {
		toCheck = append(toCheck, *input.Eye)
	}
	for _, v := range toCheck {
		for _, c := range v {
			if math.Abs(c) > 10000 || math.IsNaN(c) {
				return fmt.Errorf("坐标超出 ±10000 范围")
			}
		}
	}
	if norm(input.View) < distanceEpsilon || norm(input.Up) < distanceEpsilon || norm(cross(unit(input.View), unit(input.Up))) < 1e-6 {
		return fmt.Errorf("视向和上方必须非零且不共线")
	}
	if input.perspective() {
		if input.Focal <= 0 {
			return fmt.Errorf("透视模式焦距必须为正数")
		}
		if input.Near <= 0 {
			return fmt.Errorf("透视模式最近绘图距离必须为正数")
		}
		if math.IsNaN(input.Focal) || math.IsNaN(input.Near) {
			return fmt.Errorf("焦距或最近距离不是有效数字")
		}
		toward := unit(input.View)
		for i, v := range input.Vertices {
			if dot(sub(v, *input.Eye), toward) <= distanceEpsilon {
				return fmt.Errorf("顶点 %d 不在眼位前方，无法透视投影", i)
			}
		}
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
