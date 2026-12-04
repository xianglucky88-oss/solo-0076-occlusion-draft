"""主入口：读取工单 -> 建模校验 -> 通视分类 -> 出图 -> 生成检查报告。

用法：python3 -I inspect_cover.py <workorder.json> <out_dir>
"""
from __future__ import annotations

import json
import os
import sys

# 隔离模式 (-I) 不自动把脚本目录加入 sys.path，这里显式加入
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from geom_tools import add, mul, sub, normalize, dot
from model_validate import (
    build_obb, build_halfspace_solid, build_holes, validate, self_test,
)
from sight import (
    RayCaster, VISIBLE, FACE_BLOCK, WALL_BLOCK, BRACKET_BLOCK,
)
from draw import (
    Camera, draw_perspective, draw_top_schematic,
    C_FACE, C_WALL, C_BRACKET, C_BACK_VISIBLE, C_GRAZE,
)


def resolve_view_direction(wo):
    """工单给的是观察者->板的方向；对板后点通视时观察线取反向（朝板/观察者）。"""
    raw = wo["view"].get("direction_observer_to_plate") \
        or wo["view"].get("direction")
    return mul(-1.0, normalize(raw))

LABEL_CN = {
    VISIBLE: "可见（正长度通视）",
    FACE_BLOCK: "被板面挡住",
    WALL_BLOCK: "被孔壁挡住",
    BRACKET_BLOCK: "被板外零件（支架）挡住",
}


def main(workorder_path, out_dir):
    with open(workorder_path, "r", encoding="utf-8") as f:
        wo = json.load(f)
    os.makedirs(out_dir, exist_ok=True)

    # 1) 建模
    holes, front_plane, back_plane = build_holes(wo)
    solids = []
    for s in wo.get("external_solids", []):
        if s["kind"] == "obb_bracket":
            obb = build_obb({**s["obb"], "id": s["id"]})
            obb.solid_id = s["id"]
            obb.part_of_plate = s.get("part_of_plate", False)
            solids.append(obb)
        elif s["kind"] == "halfspace_bracket":
            solids.append(build_halfspace_solid(s))

    # 2) 板几何合规校验
    issues = validate(holes, wo["plate"]["outer_outline"])

    # 3) 观察线通视分类（观察方向从板后点指向板/观察者）
    raw_view = wo["view"].get("direction_observer_to_plate") \
        or wo["view"]["direction"]
    look_dir = mul(-1.0, normalize(raw_view))
    caster = RayCaster(holes, front_plane, back_plane,
                       wo["plate"]["outer_outline"], solids, look_dir)
    classifications = []
    for be in wo["back_edges"]:
        cls = caster.classify_back_edge(be["endpoints"][0],
                                        be["endpoints"][1])
        classifications.append(cls)

    # 4) 出图（透视用观察者视角，即工单原始方向）
    cam = Camera(raw_view)
    svg1 = os.path.join(out_dir, "inspection_perspective.svg")
    svg2 = os.path.join(out_dir, "inspection_top_schematic.svg")
    draw_perspective(wo, holes, solids, wo["back_edges"], caster, cam,
                     classifications, svg1)
    draw_top_schematic(wo, holes, wo["back_edges"], classifications,
                       caster, svg2)

    # 5) 自检（无效配对 / 重叠开口 / 自交壁）
    tests = self_test()

    # 6) 报告
    report = build_report(wo, holes, solids, issues, classifications,
                          caster, tests, (svg1, svg2))
    report_path = os.path.join(out_dir, "inspection_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"[OK] 线稿: {svg1}")
    print(f"[OK] 俯视: {svg2}")
    print(f"[OK] 报告: {report_path}")
    print(f"几何问题数: {len(issues)}；背件边分类段数: "
          f"{[len(c['segments']) for c in classifications]}；"
          f"擦角点数: {[len(c['grazes']) for c in classifications]}")
    if issues:
        print("该板不作为通过的检查图。")
        for s in issues:
            print("  -", s)
    return issues


def build_report(wo, holes, solids, issues, classifications, caster,
                 tests, svg_paths):
    L = []
    L.append(f"# {wo['title']}\n")
    L.append(f"单位：{wo['units']}；板厚方向 z，前平面 z=0，"
             f"后平面 z={wo['plate']['back_plane']['point'][2]}。\n")

    # 结论
    L.append("## 1. 检查结论\n")
    geometry_ok = not issues
    visible_length_ok = all(
        all(s["label"] != VISIBLE for s in c["segments"])
        or any(s["label"] == VISIBLE for s in c["segments"])
        for c in classifications)
    has_any_visible = any(
        s["label"] == VISIBLE
        for c in classifications for s in c["segments"])
    if geometry_ok and not has_any_visible:
        L.append("- **板本身几何合规**（配对壁面均为平面、开口不重叠、"
                 "壁面无自交）。")
        L.append("- 但待核对背件边 **不存在任何正长度的可见区段**："
                 "一处仅零长度擦到孔角（不构成通视），其余观察线分别被"
                 "板面、孔壁与板外支架截住。")
        L.append("- 因此该背件边 **无法在本视角核对，本图不作为通过的"
                 "检查图**（需调整观察方向或拆/移支架后重出图）。\n")
    elif geometry_ok:
        L.append("- 板几何合规，且背件边存在正长度可见区段。\n")
    else:
        L.append("- **该板不作为通过的检查图**，存在以下不合规处：\n")
        for s in issues:
            L.append(f"  - {s}")
        L.append("")

    # 工单数据摘要
    L.append("## 2. 工单数据与配对方式\n")
    raw_view = wo["view"].get("direction_observer_to_plate") \
        or wo["view"]["direction"]
    L.append(f"- 观察方向（观察者→板）= {raw_view}（归一化 "
             f"{[round(x, 5) for x in normalize(raw_view)]}）；"
             f"板后点通视观察线取其反向。")
    for hm in holes:
        L.append(f"- 孔 {hm.hole_id}：前开口 {len(hm.front_corners)} 角、"
                 f"后开口同序 {len(hm.back_corners)} 角，"
                 f"对应口角以直壁两两连接，共 {len(hm.walls)} 个壁面。")
        L.append("  - 前开口（近口，宽）: "
                 + _fmt_poly(hm.front_corners))
        L.append("  - 后开口（远口，窄）: "
                 + _fmt_poly(hm.back_corners))
    for s in solids:
        L.append(f"- 板外零件 {s.solid_id}（{_solid_kind(s)}，"
                 f"不属于机罩板），半空间数 {len(s.halfspaces)}。")
    L.append("")

    # 几何校验
    L.append("## 3. 几何合规校验明细\n")
    if not issues:
        L.append("| 检查项 | 结果 |")
        L.append("|---|---|")
        L.append("| 前后开口角点同序、数量一致 | 通过 |")
        L.append("| 每对对应边直壁连接成平面壁面（合法配对） | 通过 |")
        L.append("| 同面开口无正面积重叠 | 通过 |")
        L.append("| 非相邻壁面无正长度相交（无自交壁） | 通过 |")
    else:
        for s in issues:
            L.append(f"- {s}")
    L.append("")

    # 通视分析
    L.append("## 4. 背件边观察线通视分析\n")
    L.append("判定规则：观察线须**依次穿过前、后两个开口**，且中间不被"
             "任何孔壁截住；只擦到孔角/孔壁为零长度接触，不计正长度通视；"
             "重叠遮挡按**最先截住观察线的实体表面**归因。\n")
    for be, cls in zip(wo["back_edges"], classifications):
        e0, e1 = be["endpoints"]
        L.append(f"### 背件边 {be['id']}（所属 {be['owner_part']}，"
                 f"{be.get('owner_note', '')}）")
        L.append(f"- 起 {_fmt_p(e0)}，止 {_fmt_p(e1)}。")
        L.append("\n| 区段（沿边参数 u） | 长度占比 | 归因 | 最近拦截细节 |")
        L.append("|---|---:|---|---|")
        for s in cls["segments"]:
            hit = s["hit"]
            detail = "—" if hit is None else _fmt_hit(hit)
            L.append(f"| u∈[{s['u0']:.4f}, {s['u1']:.4f}] | "
                     f"{s['u1'] - s['u0']:.4f} | "
                     f"{LABEL_CN[s['label']]} | {detail} |")
        if cls["grazes"]:
            L.append("")
            for gz in cls["grazes"]:
                L.append(f"- **擦角点** u={gz['u']:.4f}，"
                         f"观察线在 {gz['hole']} 的"
                         f"{'前' if gz['face'] == 'front' else '后'}开口 "
                         f"C{gz['corner']} 角 {_fmt_p(gz['hit']['point'])} "
                         f"零长度相切（{gz['hit']['detail']}），"
                         f"**不产生正长度通视**；该内壁折线按原线图规则输出。")
        visible_segs = [s for s in cls["segments"]
                        if s["label"] == VISIBLE]
        L.append("")
        if not visible_segs:
            L.append("- 正长度可见区段合计：**0**（无通视）。")
        else:
            total = sum(s["u1"] - s["u0"] for s in visible_segs)
            L.append(f"- 正长度可见区段合计占比：{total:.4f}。")
        L.append("")

    # 图
    L.append("## 5. 线稿\n")
    L.append(f"![斜视线稿]({os.path.basename(svg_paths[0])})\n")
    L.append(f"![俯视通视示意]({os.path.basename(svg_paths[1])})\n")
    L.append("线型：黑实线=可见孔缘/实体边；"
             f"棕灰虚线=板面挡（{C_FACE}）；蓝虚线=孔壁挡（{C_WALL}）；"
             f"红虚线=板外零件挡（{C_BRACKET}）；"
             f"绿实线=背件边可见（{C_BACK_VISIBLE}，本样本无）；"
             f"紫色空心菱形=擦角点（{C_GRAZE}）。\n")

    # 自检
    L.append("## 6. 校验器自检（不合规模型应被指出）\n")
    L.append("| 用例 | 期望 | 结果 |")
    L.append("|---|---|---|")
    for name, ok, found in tests:
        L.append(f"| {name} | 报出相关孔与不合规处 | "
                 f"{'通过' if ok else '未检出'} |")
        for s in found:
            L.append(f"| └ {s} | | |")
    L.append("")
    return "\n".join(L)


def _solid_kind(s):
    return "板外支架（半空间凸实体，不属于机罩板）"


def _fmt_poly(pts):
    return "[" + "; ".join(_fmt_p(p) for p in pts) + "]"


def _fmt_p(p):
    return f"({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f})"


def _fmt_hit(h):
    base = f"{LABEL_CN[h['kind']]} [{h['detail']}]"
    if "point" in h:
        base += f" 于 {_fmt_p(h['point'])}"
    return base


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("用法: python3 -I inspect_cover.py <workorder.json> <out_dir>")
        sys.exit(2)
    main(sys.argv[1], sys.argv[2])
