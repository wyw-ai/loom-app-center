# 软件源规范

| 关注点 | 阅读入口 |
| --- | --- |
| 应用、工具包、套件、Registry 的职责 | [概念](concepts/catalog.md) |
| 仓库有更新、同名条目或绑定冲突时如何处理 | [来源与变更原则](principles/sources.md) |
| 标准 OI 如何添加 RA、复用服务，管理台和 Agent 如何配合 | [首次安装与复用](architecture/install.md#standard-oi) · [同步与安装](architecture/install.md) |
| 安装与版本追溯如何验收，哪些事不能算成功 | [目标](goals/acceptance.md) |
| 软件源维护者如何编写和校验条目及 Registry 包清单 | [清单字段](reference/catalog.md) |

本仓库交付[目录数据](../../catalog.json)、[离线校验](../../check_catalog.py)和[回归测试](../../test_catalog.py)。规范中的安装、执行与验收约定用于和 DevOps、OI 对接。具体站点的实现进度与实际结果以对应版本和任务回执为准。
