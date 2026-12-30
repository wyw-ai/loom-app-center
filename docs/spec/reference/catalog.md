# catalog.json v1

[正式目录](../../../catalog.json)是 UTF-8 JSON，使用 LF 行尾。一个软件源发布一份目录。字段名区分大小写，同一对象中不允许重名键。下面描述本仓库的发布检查。客户端还会按版本和站点策略校验。

| 根字段 | 约定 |
| --- | --- |
| `version` | 整数 `1`，表示文件格式 |
| `id`、`name` | 软件源的标识和显示名。Loom 官方为 `loom` 和 `Loom 官方` |
| `items` | 非空条目数组，每个条目的 `id` 在此文件内唯一 |

## 每项都填写

| 字段 | 约定 |
| --- | --- |
| `id`、`icon` | 条目标识和图标名。标识以小写字母开头，仅含小写字母、数字、点、下划线、中划线，最长 63 个字符 |
| `kind` | `app`、`toolkit`、`suite` 三选一 |
| `version` | 三段数字字符串，如 `1.0.0`。更改安装内容时递增条目版本 |
| `name`、`description`、`category`、`requirements` | 非空单行文本，分别表示名称、用途、展示分类、准备条件 |
| `platforms` | 支持的平台标识数组。本源使用 `linux` 和 `windows`，表示声明覆盖的平台 |

## 按类型填写

- 应用填写 `group`（`loom` 或 `infra`）和 `source`，可用 `launch` 补充启动说明。`source.official` 与条目标识一致，供站点匹配获准的来源。再选择一项上游定位方式。GitHub 使用 `repository` 的 HTTPS 仓库地址，wyw-ai 的应用必须填写 `manifest` 的仓库相对路径。外部仓库无清单时由环境提供运行适配。容器使用 `image`，包含具体标签或摘要，发布前核实实际制品。
- 工具包填写 `requires`，以标识数组列出本机能力。Docker 运行节点使用 `docker`、`compose`、`executor`，Windows 构建机使用 `git`、`python`、`oic`、`build-use`、`msvc`。其中 `python` 对应构建节点的 Python 3.10+。能力名交给目标机上已有的适配器识别。
- 套件填写 `members`，以有序数组引用同一软件源中的条目标识。支持嵌套，禁止缺失成员和循环引用。每个成员都要覆盖套件声明的平台。应用实际部署顺序受依赖和就绪状态约束。

单份清单最多 1 MiB、500 项。平台、能力和成员列表各自最多 128 项，不能为空或包含重复值。嵌套路径包含叶节点在内最多 12 层。软件源名称最多 100 个字符，单项文本最多 500 个字符，清单路径和镜像名最多 256 个字符。校验程序拒绝此规范之外的字段。

## 派生软件源

第三方仓库请改用自己的软件源 `id` 和 `name`，移除应用的 `source.official` 字段。DevOps 将 `loom` 保留给 `https://github.com/wyw-ai/loom-app-center`，并独立核对订阅地址和站点授权。应用的源码仓库与商店的软件源仓库可以不同。站点需要将第三方应用绑定到当地核准的发布来源。

## registry.json

version 固定为 1。repositories 中每项只包含 repository 和 packages，前者是 GitHub 仓库 HTTPS 地址，后者由 app/包名、bundle/包名组成。同一个仓库中类型与包名组合唯一。该文件不携带构建命令、凭据、环境或版本，不新增应用商店服务条目。
