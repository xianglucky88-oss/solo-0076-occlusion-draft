package draft

type Triangle [3]int

type Input struct {
	Vertices  []Vec      `json:"vertices"`
	Triangles []Triangle `json:"triangles"`
	View      Vec        `json:"view"`
	Up        Vec        `json:"up"`
	Crease    float64    `json:"crease"`

	// 透视检修参数，全部可选：
	// Eye 给出实际眼位（原点也是合法眼位）；Focal 为焦距（>0）；
	// Near 为正的最近绘图距离（>0）。提供 Eye 即按透视出图，否则沿用正交投影。
	Eye   *Vec    `json:"eye,omitempty"`
	Focal float64 `json:"focal,omitempty"`
	Near  float64 `json:"near,omitempty"`
}

// perspective 报告本次输入是否要求透视投影。
func (in Input) perspective() bool {
	return in.Eye != nil
}
