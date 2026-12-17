# 技术取舍与验证边界

## 为什么不直接安装 NocoBase 3

2026-12-17 对比了官方[社区版说明](https://www.nocobase.com/pricing/)与 [Core 模板插件文档](https://docs.nocobase.com/core/using-plugins/automation/template-print/)。社区版包含此能力的基础包，但 **3 的这个包是开发指引，不是现成的渲染器、上传界面或打印接口**。不要把另一个产品线的配置教程直接套用到 Core 3。

实际运行 `npm view @nocobase/app-plugin-template-print@latest version dist.unpackedSize` 和 `npm pack @nocobase/app-plugin-template-print@0.0.2-beta.4 --dry-run --ignore-scripts --json`：该版本共 8 个文件、解包 59,731 字节，只有许可证、包元数据、README、Skill 和 4 份参考说明；不含客户端/服务端实现。该测试不是启动完整 NocoBase，也没有得出其进程内存、速度或不能离线运行的结论。

如果需要 SSO、团队权限和审批，NocoBase 值得重新评估。但对于单人离线材料归档，自己实现模板引擎的成本并不会因为安装它而消失。本版选择一个 Python 进程、SQLite 和普通文件，前端无构建步骤、运行时第三方包只有 lxml 与 Pillow。Office 由文档格式接入，不自动化桌面 Office；不启用模型、PDF 转换器和数据库服务。

## 小内存与可复测指标

- 文件上传、下载及未修改的 ZIP 部件以 128 KiB 分块复制；数据库不吞整份材料。只在套打时解析需要的 Office XML，签名受像素/体积上限约束；重型操作串行，HTTP 活动请求上限 8。模板 XML 仍需要内存树，**不把传输内存声称为整个进程的内存上限**。
- 在开发环境的 Linux/Python 3.12 上，32 MiB 合成材料、每种策略各 3 个独立进程：一次性读入复制+SHA-256 的 Python 分配峰值 **32.009 MiB**；实际归档传输函数为 **0.259 MiB**。中位耗时分别为 **45.02 ms / 33.00 ms**，两个输出 SHA-256 相同。耗时随磁盘缓存和负载变化，不设绝对速度门槛。仓库起初为空，基线是一份明确的整块读取对照实现，并非产品旧版本。运行 `python tools/benchmark.py` 复测。
- SQLite 使用 WAL、短事务、分页和项目/文件索引。生成记录按新 ID 写入，记录项目版本、绑定、签名摘要和最终文件摘要。图片签名只在用户当次勾选后使用，且不可跨项目引用。
- 测试分四层：HTTP → 独立 Office 解析器重开文件；Windows/macOS/Linux 同套用例；真实 Chromium 从新建项目到下载；Docker 禁用网络后生成、重启并复核持久化以及 Compose 默认入口。以每个提交的 Actions 实际结果为准。
- 没有在商业版 Word、Excel 或 WPS 桌面端人工验证分页与打印结果；不保证全部 OOXML 扩展原样显示。没有声称在 Windows/macOS Docker Desktop 实机、ARM 或客户真实合同上跑过本次测试。

## 明确的下一步

1. 用脱敏的企业母版增加版式回归，例如跨页表、密集页眉图片、真实报价公式与需手写处。无需将原始客户资料提交到公开仓库。
2. 复杂的多行报价与重复明细不能靠盲目插行实现：要同时处理合并区域、跨行引用、表格样式、图表数据源、打印范围和换页。
3. 若未来要多人联网：先增加认证、项目级授权、签名访问审计与加密备份，不应仅修改监听地址。
