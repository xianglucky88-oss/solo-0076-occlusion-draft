# 零件消隐描线台产品规格

从三角网格制作工程线图的制图者使用本工作台。制图者导入三角网格，从指定正交视向提取轮廓与折边，将每条边切分成前后关系恒定的子段，分别输出显隐图层和遮挡证据。

## 输入和产物

项目 JSON 包含 `vertices`（三维坐标）、`triangles`（三个从 0 开始的顶点索引）、`view`（朝向观察者的轴向）、`up`（纸面上方向）及 `crease`（折角门限，单位为度）。

选一个正交视向，查看线图、显隐计数和单边证据。隐藏层的开关同时作用于预览与 SVG 下载。另可下载全部子段证据，包括所属原始边与覆盖面。

## 计算规则

按拓扑识别轮廓、开边与折边。对每条投影边先求与候选三角形的二维交区间，再在相同参数上比较深度。剔除邻接面自遮挡，输出分段及覆盖面索引。投影退化为一点的边单独计数。

## 工作流

| 工作流 | 操作 | 成功表现 | 异常或反例 | 检查名 |
| --- | --- | --- | --- | --- |
| 按正交视向生成线图 | 切换视向或编辑输入 | 相同几何按选定坐标系重新投影 | 零轴与平行上方向被拒绝 | `camera` |
| 校验面与边关联 | 导入三角网格 | 建立有序网格拓扑后提取边界与折边 | 非流形、退化或越界索引会失败 | `topology` |
| 剔除内部三角化对角线 | 查看平直面轮廓 | 共面共享对角不在导出边中 | 把每条三角边都描出来时会出现虚假工程线 | `coplanar` |
| 离散遮挡证据与连续边段 | 检查后景底边的显隐 | 背景底边只在深度落后的局部被遮挡 | 把整条边视作原子会抹掉两段可见端 | `depth` |
| 导出完整或纯可见 SVG | 切换隐藏线并下载 | 纯可见版无隐藏组，证据仍可单独下载 | 层切换不会篡改分段或隐藏面归属 | `layer` |

## 模块与边界

`cmd/workbench` 启动进程。`internal/webkit` 负责 HTTP 协议、请求大小限制和检查入口。`internal/product` 负责 JSON 输入、调用领域逻辑和输出。`web/js` 负责表单、图形或播放控件和导出交互。

- `internal/draft/camera.go` 提供 `createCamera`。
- `internal/draft/clip.go` 提供 `inside`。
- `internal/draft/compose.go` 提供 `compose`。
- `internal/draft/depth.go` 提供 `inFront`。
- `internal/draft/features.go` 提供 `classify`。
- `internal/draft/render.go` 提供 `Render`。
- `internal/draft/svg.go` 提供 `svg`。
- `internal/draft/topology.go` 提供 `topology`。
- `internal/draft/validate.go` 提供 `validate`。
- `internal/draft/visibility.go` 提供 `occluders`。

## 验证

`./build/workbench -check all` 通过同一服务路由执行上述样例和失败分支。项目使用确定性合成数据，不需要账户、数据库或远程服务。独立测试套件留待后续维护。
