package draft

type Triangle [3]int
type Input struct {
	Vertices  []Vec      `json:"vertices"`
	Triangles []Triangle `json:"triangles"`
	View      Vec        `json:"view"`
	Up        Vec        `json:"up"`
	Crease    float64    `json:"crease"`
}
