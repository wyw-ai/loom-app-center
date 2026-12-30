# Loom 应用商店 · 官方软件源

这个仓库向 DevOps 提供 [catalog.json](catalog.json)。它列出可以选择的应用、工具包和套件。实际能安装哪些内容，取决于所选环境、设备、发行版本和授权。

「Loom 全家桶」包含 PostgreSQL、Redis、OI Server、OI Client、OI Registry、Remote Agent、Loom Chat 和 Loom DevOps。所有成员使用公开来源。配置其他软件源后，新增条目按来源单独展示，官方套件的成员保持不变。

标准 OI 将 DevOps 作为默认管理入口。第一次使用时，在「应用商店」选择初始化的环境，可以直接预览目标应用。需要 Agent 时选 Remote Agent，也可按需预览 Loom 全家桶。检查计划中的复用、安装和受阻项，已有的健康服务应保留当前版本。参见[首次安装与复用](docs/spec/architecture/install.md#standard-oi)。

在支持应用商店的 DevOps 中，先到「设置 → 软件源管理」检查是否已订阅 Loom 官方。手动添加时使用 `https://github.com/wyw-ai/loom-app-center`。检查要同步的分支或提交，避免重复添加。私有软件源使用 DevOps 已有的 GitHub App 授权。

| 想做什么 | 在应用商店选择 | 确认前看什么 |
| --- | --- | --- |
| 上线一个服务 | 应用，例如 Chat 或 PostgreSQL | 来源、制品、依赖、数据位置和环境 |
| 给一台机器增加能力 | 工具包 → Docker 运行节点或 Windows 构建机 | 已有能力、拟安装项、授权和目标主机 |
| 一次配置多个应用 | 套件 → Loom 最小环境、Loom 协作环境或 Loom 全家桶 | 复用哪些资源、哪些成员待发布、阻塞原因 |

可以直接让 Agent 做同一件事，例如“看看这台 Windows 做构建机还缺什么，先别安装”。只同步软件源不会安装组件或升级现有应用。

[Registry 包清单](registry.json) 单独列出受管源码和包名。订阅后可在 DevOps 分发仓库预览源码构建。构建、上架和设备安装分别进行。

## 维护目录

编辑根目录的 `catalog.json`，按[字段约定](docs/spec/reference/catalog.md)更新条目版本，检查嵌套引用。套件只能引用同一文件中的成员。新增或修改仓库地址时，确认无需登录即可读取应用仓库，再更新 `test_catalog.py` 里的公开来源列表。使用 Python 3.10 或以上版本在仓库根目录执行离线校验。

```sh
python -B check_catalog.py
python -B -m unittest -v
```

[校验程序](check_catalog.py) 输出分类数量和原始文件摘要，也可接收另一个待检查的 JSON 文件路径。生成摘要时保留 UTF-8 和 LF 行尾。提交和拉取请求会触发[目录检查](.github/workflows/catalog.yml)。检查不访问上游应用、不运行安装程序，也不证明设备已就绪。

要准备新的软件源、排查跨源同名条目或核对安装回执，请查看[设计与维护规范](docs/spec/README.md)。
