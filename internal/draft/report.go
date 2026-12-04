package draft

type Segment struct {
	Edge      Key     `json:"edge"`
	Feature   Feature `json:"feature"`
	From      float64 `json:"from"`
	To        float64 `json:"to"`
	A         Point   `json:"a"`
	B         Point   `json:"b"`
	BlockedBy []int   `json:"blocked_by"`
}
type Report struct {
	Segments   []Segment `json:"segments"`
	Visible    int       `json:"visible"`
	Hidden     int       `json:"hidden"`
	Skipped    int       `json:"skipped"`
	Mode       string    `json:"mode,omitempty"`
	SVG        string    `json:"svg"`
	VisibleSVG string    `json:"visible_svg"`
}
