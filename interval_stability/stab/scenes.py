"""两个核对场景（确定性合成装配）。

场景一 small-plate：长方体主体 + 薄小遮挡板 + 宽遮挡板。
  - 小挡板只在很窄的角域遮住一条稳定折边（名义角被遮、区间两端露出），
    且遮挡区沿边参数 u 夹出零宽擦角点；
  - 宽挡板把另一条边在整个视角区间始终遮住（不入稳定实线）。
场景二 tangent-crease：五棱柱，含一条近切向折边，面事件恰好落在 θ=0，
  产生 折边<->轮廓 的精确相切分界；另含一条 θ=0 恰好切到不入线的边；
  并构造零根（零宽角区间）退化以验证数值路径。
"""

import math

from .geometry import box, prism, Sheet, Body, Scene

DEG = math.pi / 180.0

# 工单：绕 z 轴转动区间（度）与名义角
SCENE1_RANGE = (2.0, 22.0)
SCENE1_NOMINAL = 12.0
SCENE2_RANGE = (-8.0, 8.0)
SCENE2_NOMINAL = 0.0
SCENE3_RANGE = (-10.0, 10.0)
SCENE3_NOMINAL = 5.0


def build_scene1():
    # 主体长方体
    main = box("主体", (0.0, 0.0, 0.0), (2.0, 1.2, 3.0))

    # 薄小遮挡板：薄板，位于主体前方；只在窄角域遮住主体竖边 (1,5) 的中段
    small = box("小挡板", (1.70, -0.55, 0.08), (0.10, 0.24, 0.90))

    # 宽遮挡板：低高度带、y>0 一侧的横跨墙，全区间遮住主体竖边 (2,6) 的下段，
    # 但不碰到 y=-0.6 一侧的竖边 (1,5)（那条边留给小挡板做窄角域核对）
    wide = box("宽挡板", (1.55, 1.35, -1.20), (0.10, 2.3, 0.55))

    from .geometry import Scene
    return Scene("small-plate", [main, small, wide])


def build_scene2():
    # 五边形截面（逆时针），其中一条边法线纯 +y，事件角恰为 θ=0
    poly = [
        (-1.1, -0.9),
        (1.1, -0.9),
        (1.1, 0.0),    # 边 (1.1,-.9)->(1.1,0) 法线 +y
        (0.55, 0.85),
        (-0.85, 0.7),
    ]
    prism_body = prism("五棱柱", poly, -1.0, 1.0)

    # 近切向薄立板：从 +y 侧贴近五棱柱的竖边 (1.1, 0)，
    # 只在 θ≈0 的窄角域遮住该边（约 -1.9°..+1.9°），
    # 遮挡在板的两条竖棱处恰好相切，沿边产生两个零宽擦角点
    tangent_plate = box("切向立板", (2.20, 0.0, 0.20), (0.12, 0.07, 1.20))

    from .geometry import Scene
    return Scene("tangent-crease", [prism_body, tangent_plate])


def build_scene3():
    """严格零宽角区间：主体 + 零厚度墙。

    墙平面法向取 n，使 n·v(θ*)=0 的 θ*=5° 落在工单区间 (-10°,10°) 内，
    且名义角就取 θ*。墙只在该单一角度与视线平行、挡住主体竖边中段；
    偏离任意小角度墙都呈侧面（厚度为零）而不遮挡 —— 角区间宽度严格为零。
    """
    main = box("主体", (0.0, 0.0, 0.0), (2.0, 1.2, 3.0))

    theta_star = SCENE3_NOMINAL * DEG
    # n·v = 0 => n_x cosθ* + n_y sinθ* = 0，取 n=(sinθ*, -cosθ*, 0)
    nx, ny = math.sin(theta_star), -math.cos(theta_star)
    # 被遮边点取主体 +x 竖边 (1.0, 0.6, 0)；墙平面必须经过它，
    # 故墙心 = 边点沿视线向前平移一段（平移方向 v 与 n 垂直，不改变 n·p+d）
    edge_point = (1.0, 0.6, 0.0)
    vstar = (math.cos(theta_star), math.sin(theta_star), 0.0)
    center = (
        edge_point[0] + 0.6 * vstar[0],
        edge_point[1] + 0.6 * vstar[1],
        0.0,
    )
    # 校验共面
    assert abs(nx * edge_point[0] + ny * edge_point[1]
               - (nx * center[0] + ny * center[1])) < 1e-9
    # 墙平面内两个正交方向：沿墙走向 t=v*（与 n 垂直），竖直 z
    tx, ty = vstar[0], vstar[1]
    half_len, half_h = 0.9, 1.0
    corners = []
    for s in (-1, 1):
        for sz in (-1, 1):
            corners.append((
                center[0] + s * half_len * tx,
                center[1] + s * half_len * ty,
                center[2] + sz * half_h,
            ))
    # 规整为矩形顺序 a,b,c,d
    a, b, c, d = corners[0], corners[2], corners[3], corners[1]
    sheet = Sheet("零厚墙", [a, b, c, d])

    from .geometry import Scene
    return Scene("zero-width", [main, sheet])
