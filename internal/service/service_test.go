package service

import (
	"strings"
	"testing"
)

func baseInput() Input {
	return Input{
		WorkOrderID: "T",
		Edges:       []Edge{{ID: "E1", Min: 0, Max: 100}},
		Views:       []string{"V1", "V2"},
		Parts: []Part{
			{ID: "A", Cost: 6, Priority: 1},
			{ID: "B", Cost: 8, Priority: 2},
			{ID: "S", Cost: 5, Priority: 3, Requires: []string{"P"}},
			{ID: "P", Cost: 3, Priority: 4},
		},
		Lines: []Line{{ID: "L1", Edge: "E1", Lo: 10, Hi: 40, Views: []string{"V1", "V2"}}},
	}
}

func TestFullCoverageAcrossTwoOccluders(t *testing.T) {
	in := baseInput()
	// 两个可拆件各遮一半，合起来连续覆盖整段；视角可行，需拆两件及前置。
	in.Occlusions = []Occlusion{
		{Part: "A", View: "V1", Edge: "E1", Span: Span{10, 25}},
		{Part: "S", View: "V1", Edge: "E1", Span: Span{25, 40}},
	}
	plan, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	if !plan.Feasible {
		t.Fatal("应可行")
	}
	got := map[string]bool{}
	for _, p := range plan.Removed {
		got[p] = true
	}
	for _, want := range []string{"A", "S", "P"} {
		if !got[want] {
			t.Errorf("应拆 %s，实际 %v", want, plan.Removed)
		}
	}
	// 前置 P 必须排在 S 之前。
	idx := map[string]int{}
	for i, p := range plan.Sequence {
		idx[p] = i
	}
	if idx["P"] >= idx["S"] {
		t.Errorf("拆卸顺序应 P 在 S 前，实际 %v", plan.Sequence)
	}
}

func TestGapMakesViewInfeasible(t *testing.T) {
	in := baseInput()
	// A 禁拆且在 V1 只遮住前段；B 在 V2 也禁拆。两个视角都被不可拆件阻断 → 整体无解。
	in.Parts[0].Forbidden = true // A
	in.Parts[1].Forbidden = true // B
	in.Occlusions = []Occlusion{
		{Part: "A", View: "V1", Edge: "E1", Span: Span{10, 25}},
		{Part: "B", View: "V2", Edge: "E1", Span: Span{10, 40}},
	}
	plan, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	if plan.Feasible {
		t.Fatal("两个视角都被禁拆件阻断，应整体无解")
	}
	if len(plan.Blocked) != 1 || plan.Blocked[0].LineID != "L1" {
		t.Fatalf("应报告 L1 受阻，实际 %+v", plan.Blocked)
	}
	// V1 的阻挡段应精确等于禁拆件 A 与必看区间的相交部分 [10,25]，体现区间级追查。
	v1 := plan.Blocked[0].Views[0]
	if v1.View != "V1" || len(v1.Blocks) != 1 {
		t.Fatalf("V1 应有一个阻挡段，实际 %+v", v1.Blocks)
	}
	if v1.Blocks[0].Span != (Span{10, 25}) {
		t.Fatalf("V1 阻挡段应为 [10,25]，实际 %+v", v1.Blocks[0].Span)
	}
}

func TestForbiddenPrerequisiteMakesSharedPartUnremovable(t *testing.T) {
	in := baseInput()
	// P 禁拆 → S 不可拆；两个视角都依赖 S，整条线无解。
	in.Parts[3].Forbidden = true
	in.Occlusions = []Occlusion{
		{Part: "S", View: "V1", Edge: "E1", Span: Span{10, 40}},
		{Part: "S", View: "V2", Edge: "E1", Span: Span{10, 40}},
	}
	plan, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	if plan.Feasible {
		t.Fatal("S 前置含禁拆件，应不可拆导致无解")
	}
	blk := plan.Blocked[0].Views[0].Blocks[0].Blockers[0]
	if blk.Part != "S" || blk.Removable || !strings.Contains(blk.Reason, "P") {
		t.Fatalf("追查记录应指出 S 因 P 不可拆，实际 %+v", blk)
	}
	if plan.Drafts[0].AfterRemoval {
		t.Fatal("无解时应保留未拆图纸")
	}
}

func TestCycleRejected(t *testing.T) {
	in := baseInput()
	in.Parts[0].Requires = []string{"B"}
	in.Parts[1].Requires = []string{"A"}
	if _, err := Solve(in); err == nil || !strings.Contains(err.Error(), "成环") {
		t.Fatalf("前置成环应被拒绝，实际 err=%v", err)
	}
}

func TestSharedPartCheaperAndReused(t *testing.T) {
	in := baseInput()
	in.Edges = append(in.Edges, Edge{ID: "E2", Min: 0, Max: 100})
	in.Lines = append(in.Lines, Line{ID: "L2", Edge: "E2", Lo: 50, Hi: 80, Views: []string{"V1", "V2"}})
	// L1：V1 需 A(6)+S+P=14；V2 需 B(8)+S+P。L2：V1 仅需 S+P=8，V2 需 B(8)。
	// 两线都走 V1：A+S+P=14；L1走V2、L2走V1（共用 S+P）：B+S+P=16 不优；
	// 为让"共用 S"成为最优，令 A 更贵：A=12，则都走 V1 需 20，而 V2/V1 共用 S 为 16。
	in.Parts[0].Cost = 12
	in.Occlusions = []Occlusion{
		{Part: "A", View: "V1", Edge: "E1", Span: Span{10, 40}},
		{Part: "S", View: "V1", Edge: "E1", Span: Span{10, 40}},
		{Part: "B", View: "V2", Edge: "E1", Span: Span{10, 40}},
		{Part: "S", View: "V2", Edge: "E1", Span: Span{10, 40}},
		{Part: "S", View: "V1", Edge: "E2", Span: Span{50, 80}},
		{Part: "B", View: "V2", Edge: "E2", Span: Span{50, 80}},
	}
	plan, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	// 最优：L1 选 V2（B+S+P=16），L2 选 V1（复用 S+P），总 16。
	if !plan.Feasible || plan.TotalCost != 16 {
		t.Fatalf("应共用 S 得代价 16，实际 feasible=%v cost=%v", plan.Feasible, plan.TotalCost)
	}
	views := map[string]string{}
	for _, lp := range plan.LinePlans {
		views[lp.LineID] = lp.View
	}
	if views["L1"] != "V2" || views["L2"] != "V1" {
		t.Fatalf("两线应选不同视角，实际 %v", views)
	}
}

func TestZeroCostPart(t *testing.T) {
	in := baseInput()
	in.Parts[0].Cost = 0
	in.Lines[0].Views = []string{"V1"} // 只允许 V1，避免无遮挡视角被当作零成本选项
	in.Occlusions = []Occlusion{{Part: "A", View: "V1", Edge: "E1", Span: Span{10, 40}}}
	plan, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	if !plan.Feasible || plan.TotalCost != 0 || len(plan.Removed) != 1 || plan.Removed[0] != "A" {
		t.Fatalf("零代价件应可拆且总代价 0，实际 feasible=%v cost=%v removed=%v", plan.Feasible, plan.TotalCost, plan.Removed)
	}
}

func TestNegativeCostRejected(t *testing.T) {
	in := baseInput()
	in.Parts[0].Cost = -1
	if _, err := Solve(in); err == nil || !strings.Contains(err.Error(), "非负") {
		t.Fatalf("负代价应被拒绝，实际 err=%v", err)
	}
}

func TestViewWithoutRecordIsNotTreatedAsFree(t *testing.T) {
	in := baseInput()
	// 只在 V1 有遮挡记录；V2 对该线无任何记录，应判为看不到，而不是零成本可行。
	in.Occlusions = []Occlusion{{Part: "A", View: "V1", Edge: "E1", Span: Span{10, 40}}}
	plan, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	if !plan.Feasible {
		t.Fatalf("V1 可拆 A 应可行，实际受阻 %+v", plan.Blocked)
	}
	if plan.LinePlans[0].View != "V1" || len(plan.Removed) != 1 || plan.Removed[0] != "A" {
		t.Fatalf("应选 V1 并拆 A，实际 view=%s removed=%v", plan.LinePlans[0].View, plan.Removed)
	}
	for _, a := range plan.LinePlans[0].Assessments {
		if a.View == "V2" {
			if a.Feasible || len(a.Blocks) != 1 || !strings.Contains(a.Blocks[0].Note, "无法从此视角查看") {
				t.Fatalf("V2 应判为看不到，实际 %+v", a)
			}
		}
	}
}

func TestTieBreakSpareHighPriority(t *testing.T) {
	in := Input{
		WorkOrderID: "TIE",
		Edges:       []Edge{{ID: "E1", Min: 0, Max: 100}},
		Views:       []string{"V1", "V2"},
		Parts: []Part{
			{ID: "D", Cost: 5, Priority: 1},
			{ID: "E", Cost: 5, Priority: 2},
		},
		Occlusions: []Occlusion{
			{Part: "D", View: "V1", Edge: "E1", Span: Span{10, 40}},
			{Part: "E", View: "V2", Edge: "E1", Span: Span{10, 40}},
		},
		Lines: []Line{{ID: "L1", Edge: "E1", Lo: 10, Hi: 40, Views: []string{"V1", "V2"}}},
	}
	spare, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	// 默认保住高优先级 D（不拆），改拆 E。
	if len(spare.Removed) != 1 || spare.Removed[0] != "E" || spare.LinePlans[0].View != "V2" {
		t.Fatalf("spare 模式应拆 E 走 V2，实际 %v / %s", spare.Removed, spare.LinePlans[0].View)
	}
	in.TieBreak = "remove-high-priority"
	remove, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	if len(remove.Removed) != 1 || remove.Removed[0] != "D" || remove.LinePlans[0].View != "V1" {
		t.Fatalf("remove 模式应拆 D 走 V1，实际 %v / %s", remove.Removed, remove.LinePlans[0].View)
	}
}

func TestSameEdgeMultiplePartsTracedSeparately(t *testing.T) {
	in := baseInput()
	in.Lines[0].Views = []string{"V1"}
	in.Occlusions = []Occlusion{
		{Part: "A", View: "V1", Edge: "E1", Span: Span{10, 30}},
		{Part: "B", View: "V1", Edge: "E1", Span: Span{20, 40}},
	}
	plan, err := Solve(in)
	if err != nil {
		t.Fatal(err)
	}
	if !plan.Feasible {
		t.Fatal("应可行")
	}
	// 拆掉 A、B 后 V1 图纸不应再有这两件的遮挡记录。
	for _, d := range plan.Drafts {
		if d.View != "V1" {
			continue
		}
		for _, c := range d.RemainingCovers {
			if c.Part == "A" || c.Part == "B" {
				t.Fatalf("已拆件 %s 不应残留在图纸", c.Part)
			}
		}
	}
}
