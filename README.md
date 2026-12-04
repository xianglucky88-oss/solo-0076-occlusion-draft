# 零件消隐描线台

制图者导入三角网格，从指定正交视向提取轮廓与折边，将每条边切分成前后关系恒定的子段，分别输出显隐图层和遮挡证据。

## 在 Linux 上启动

安装 Go 1.23 或以上版本和现代浏览器。运行使用 Go 标准库和嵌入式静态资源。

```sh
mkdir -p build && CGO_ENABLED=0 go build -o build/workbench ./cmd/workbench
./build/workbench -addr 127.0.0.1:8080
```

浏览器打开 `http://127.0.0.1:8080`；并行启动多个仓库时，为每个进程指定不同的 `-addr` 端口。页面会自动打开内置样例。

选一个正交视向，查看线图、显隐计数和单边证据。隐藏层的开关同时作用于预览与 SVG 下载。另可下载全部子段证据，包括所属原始边与覆盖面。

## 项目输入

项目 JSON 包含 `vertices`（三维坐标）、`triangles`（三个从 0 开始的顶点索引）、`view`（朝向观察者的轴向）、`up`（纸面上方向）及 `crease`（折角门限，单位为度）。

通过 `GET /api/occlusion-draft/sample` 获取内置项目 JSON。将同结构的 JSON 提交到 `POST /api/occlusion-draft` 可得到工作流结果或可读错误。服务默认仅监听本机。浏览器前端使用 HTML、CSS 和原生 JavaScript 模块。

## 清线印样

工单 JSON 包含 `input`（项目）与 `order`：`scale`（纸面比例）、`min_stroke`（最短笔段，纸面长度）、`terminals`（二至六个源顶点索引）。提交到 `POST /api/occlusion-draft/cleanline` 得到清线印样：达到最短长度的笔段全部保留，例外保留的短段让指定顶点在同一可见线网内连通且额外保留总长最小；纸面交叉、被遮挡端点与隐藏缝隙都不算接通，接不通时指出被隔开的指定顶点并保留清线前的图。`GET /api/occlusion-draft/cleanline/sample` 获取内置工单。

## 运行检查

```sh
./build/workbench -check all
```

`-check` 也接受单个工作流名。检查通过生产 HTTP 入口，使用内置确定性数据。详细规则和工作流见 `PROJECT_SPEC.md`。独立测试套件留待后续维护。
