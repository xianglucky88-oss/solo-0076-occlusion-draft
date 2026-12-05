// Package service 求解检修线拆挡方案：
// 在拆卸前置、禁拆件与视角限制下，找总拆卸代价最小且可依次拆开的部件集合，
// 使每条检修线的必看区间在同一个允许视角中连续露出，并给出视角、图纸与追查证据。
package service

// Span 是以原边坐标表示的闭区间 [Lo, Hi]。
type Span struct {
	Lo float64 `json:"lo"`
	Hi float64 `json:"hi"`
}

// Part 是工单中的一个部件（挡片）。
type Part struct {
	ID        string   `json:"id"`
	Cost      float64  `json:"cost"`      // 非负拆卸代价
	Priority  int      `json:"priority"`  // 部件优先级，数值越小越优先
	Forbidden bool     `json:"forbidden"` // 禁止拆卸
	Requires  []string `json:"requires"`  // 必须先拆的部件（直接前置）
	Label     string   `json:"label,omitempty"`
}

// Edge 是一条原边，坐标沿原边从 Min 到 Max。
type Edge struct {
	ID    string  `json:"id"`
	Min   float64 `json:"min"`
	Max   float64 `json:"max"`
	Label string  `json:"label,omitempty"`
}

// Occlusion 记录某部件在某视角下对某原边一段区间的遮挡。
// 同一原边可由多个部件分别留下记录，互不合并，便于逐件追查。
type Occlusion struct {
	Part string `json:"part"`
	View string `json:"view"`
	Edge string `json:"edge"`
	Span Span   `json:"span"`
}

// Line 是一条检修线：Edge 上 [Lo,Hi] 的必看区间，Views 为允许视角。
type Line struct {
	ID    string   `json:"id"`
	Edge  string   `json:"edge"`
	Lo    float64  `json:"lo"`
	Hi    float64  `json:"hi"`
	Views []string `json:"views"`
	Label string   `json:"label,omitempty"`
}

// Input 是一张完整工单。
type Input struct {
	WorkOrderID string      `json:"work_order_id"`
	Edges       []Edge      `json:"edges"`
	Parts       []Part      `json:"parts"`
	Views       []string    `json:"views"`
	Occlusions  []Occlusion `json:"occlusions"`
	Lines       []Line      `json:"lines"`
	// TieBreak 控制同代价时的取舍：
	// "spare-high-priority"（默认）优先保住高优先级件（不拆优先级数值小的件）；
	// "remove-high-priority" 反之，优先让高优先级件入拆。
	TieBreak string `json:"tie_break,omitempty"`
}

// Block 是必看区间上仍未露出的一段连续坐标，附带造成阻挡的部件追查记录。
type Block struct {
	Span     Span      `json:"span"`
	Blockers []Blocker `json:"blockers"`
	Note     string    `json:"note,omitempty"` // 无挡片时说明原因，如该视角看不到此线
}

// Blocker 是单个部件对某段坐标的独立遮挡记录（同原边多件分别列出）。
type Blocker struct {
	Part      string `json:"part"`
	View      string `json:"view"`
	Edge      string `json:"edge"`
	Span      Span   `json:"span"`
	Removable bool   `json:"removable"`
	Reason    string `json:"reason,omitempty"` // 不可拆原因：禁拆、前置链含禁拆件、前置成环
}

// ViewAssessment 是某条检修线在某个候选视角下的可行性评估。
type ViewAssessment struct {
	View              string   `json:"view"`
	Feasible          bool     `json:"feasible"`
	RequiredParts     []string `json:"required_parts"`      // 露出该线需拆的部件（含前置闭包）
	DirectBlockers    []string `json:"direct_blockers"`     // 直接遮住必看区间的部件（去重）
	Blocks            []Block  `json:"blocks,omitempty"`    // 不可拆件造成的剩余阻挡区间
	CoveredByRemovals []Span   `json:"covered_by_removals"` // 可由拆卸露出的区间
}

// LinePlan 是单条检修线的最终选择。
type LinePlan struct {
	LineID         string           `json:"line_id"`
	Edge           string           `json:"edge"`
	Required       Span             `json:"required_span"`
	View           string           `json:"view"`
	ExposedSpan    Span             `json:"exposed_span"`
	RequiredParts  []string         `json:"required_parts"`
	DirectBlockers []string         `json:"direct_blockers"`
	Evidence       []Occlusion      `json:"evidence"` // 拆掉的挡片在该视角的原始遮挡记录
	Assessments    []ViewAssessment `json:"assessments"`
}

// BlockedLine 是无解时受阻的检修线说明。
type BlockedLine struct {
	LineID string           `json:"line_id"`
	Edge   string           `json:"edge"`
	Span   Span             `json:"span"`
	Reason string           `json:"reason"`
	Views  []ViewAssessment `json:"blocked_views"`
}

// Plan 是求解结果。
type Plan struct {
	WorkOrderID string        `json:"work_order_id"`
	Feasible    bool          `json:"feasible"`
	Reason      string        `json:"reason,omitempty"`
	TotalCost   float64       `json:"total_cost"`
	Removed     []string      `json:"removed_parts"`
	Sequence    []string      `json:"disassembly_sequence"`
	LinePlans   []LinePlan    `json:"line_plans,omitempty"`
	Blocked     []BlockedLine `json:"blocked,omitempty"`
	Drafts      []Draft       `json:"drafts"`
	TieBreak    string        `json:"tie_break"`
}

// Draft 是一张视角图纸：标记各检修线所选视角与原边区间，并逐件保留遮挡追查。
type Draft struct {
	View            string       `json:"view"`
	AfterRemoval    bool         `json:"after_removal"`
	EdgeBands       []EdgeBand   `json:"edge_bands"`
	RemainingCovers []CoverTrace `json:"remaining_covers"`
	SVG             string       `json:"svg"`
}

// EdgeBand 是图纸上一条检修线在某原边上的必看/露出区间。
type EdgeBand struct {
	LineID string `json:"line_id"`
	Edge   string `json:"edge"`
	Span   Span   `json:"span"`
	State  string `json:"state"` // "exposed" 或 "blocked"
}

// CoverTrace 保留未拆挡片的逐条遮挡记录（不合并）。
type CoverTrace struct {
	Part string `json:"part"`
	View string `json:"view"`
	Edge string `json:"edge"`
	Span Span   `json:"span"`
}
