# 册间 · 离线项目台账（pjmaga）

在本机浏览器维护项目基础信息、甲乙方、设备/服务、材料和签名。将自己的 Word / Excel 模板绑定一次，生成独立的交付文件；更新台账不改写旧文件。中文界面，不需要 Office、数据库服务器、外部 API、账号或 CDN。前端使用 Vue 3 和 Ant Design Vue 原生组件。

## 启动

需要 Docker Engine + Compose v2，或 Windows/macOS 上的 Docker Desktop。首次构建需要联网拉取基础镜像、固定的 Python 依赖及 npm 锁定的构建依赖。**运行不需要联网，最终镜像只有 Python 和编译好的静态文件，没有 Node 或 npm。**

```sh
docker compose build
docker compose up -d --no-build
```

打开 **http://127.0.0.1:8765**。停止：`docker compose down`。**不要使用 `down -v`，那会删除数据卷。** 数据库存储在专用命名卷（容器内 `/data`）中，文件不是数据库 BLOB。只绑定宿主机回环地址；不要改成公网监听、做反向代理或开放给局域网多人使用。此版本没有用户鉴权及权限分区。

**下载离线包：** 在 [GitHub Actions 验证记录](../../actions/workflows/verify.yml) 打开最近成功的主线 push，在 Artifacts 下载 `pjmaga-offline-linux-amd64`（需登录 GitHub，保留 14 天）。内含镜像、离线 Compose、SHA-256 清单和两份示例母版。Windows x64 Docker Desktop 请使用 Linux 容器。按包内 START.md 操作，不必自行构建。

**自行制作离线镜像：** 在能联网、与目标 CPU 架构相同的机器按上面构建，再执行 `docker image save -o pjmaga-image.tar pjmaga:local`。将镜像 tar 与本仓库的 `compose.yaml` 拷到离线机器，用 `docker image load -i pjmaga-image.tar` 和 `docker compose up -d --no-build --pull never` 启动。目标机器须预先装好 Docker。不同 CPU 架构分别构建；未发布预构建多架构镜像。

**不使用 Docker：** 使用 Node.js 24.24.0 和 Python 3.12。从源码构建时，在仓库根目录执行：

```sh
npm --prefix frontend ci --ignore-scripts --no-fund
npm --prefix frontend run build
python -m pip install -r requirements.txt
python -m pm.server
```

`npm` 只在构建前端时使用。已有 `pm/static/dist/` 时，可直接断网运行 Python。升级时保留原数据目录或 Compose 命名卷，不用迁移。

默认仅监听 127.0.0.1:8765，写入当前目录的 `data/`。使用 `--data 路径` 指定存储位置。安装依赖需要联网或预先准备对应平台的 wheels。运行不依赖互联网。

## 从模板出一份文件

1. 「新建项目」：填项目名、甲乙方、订单号、金额、日期、负责人。可添加自定义字段（例如“交付地点”）和设备/服务明细。
2. 在「材料归档」选择文件并标明分类，如甲方来件、设备合格证、服务验收；文件原样下载，不尝试执行或预览。可以单独删除材料或签名。
3. 第一次使用可在「模板与出件」下载示例 Word 交付单、Excel 报价单，或上传自己的标准 `.docx` 或 `.xlsx`。可在 Office/WPS 给所需处写 `{{项目名称}}`、`{{合同编号}}`、`{{签收}}` 等**任意自定名称的标记**，不需要用程序字段名。
4. 点「绑定与生成」，按标记选项目字段、留给手写或签名。无需预埋标记：也可从已上传的 Word 正文/表格/页眉页脚选择**整个段落**，或选 Excel 工作表并输入 B12 等坐标（包括空单元格）。整段/整格绑定会替换原有文本；不要在已有标记、已有图片、公式单元格或合并范围的非左上角绑定。带多个字段的句子请用标记。数值金额标记/绑定独占 Excel 单元格时存数值，保留原数字格式；普通字段以文本写入，不会当公式执行。
   下一个项目不必再绑一遍：在「模板与出件」选择「从其他项目选择」，按模板名或项目名查找，复制母版和绑定到本项目。不会复制旧台账、签名或成品；如母版本身有固定客户文字，请先确认。缺失的自定义字段需在目标项目补齐、改绑或留给手写。
5. 「签名图片」可上传你有权使用的 PNG。签名标记请独占一段或一个单元格；每次出件都要选签名并确认授权，不选就留下横线。图片叠加不是 CA 证书签章，也不提供身份认证。原签名保存在本机卷中。
6. 点「生成并归档」，下载原格式文件。历史版本包含当时的项目数据、模板/签名摘要、绑定和生成文件 SHA-256；母版不变。文件在应用中没有覆盖接口，**不是**防本机管理员篡改的 WORM 存储。没有套打需要的材料保存在「材料归档」即可。

## 模板范围与运行边界

- 支持标准 OOXML `.docx/.xlsx`，不支持旧 `.doc/.xls`、加密、宏、活动嵌入对象、外部数据源、VML 或证书已签名母版。超出支持范围会报错；不移除宏后假装保真。只使用可信模板，文档中的已有公式和普通超链接不会被执行或移除。
- 只编辑相关 OOXML 部件；测试覆盖 Word 跨 run 标记、表格及页眉页脚，Excel 共享字符串、合并区域、原格式、公式、图表与签名图片并存。不会替你重算 Excel 公式，不保证 WPS/Word/Excel 的字体、分页或所有高级对象完全一致。真实外发文档请先在目标办公软件检查。
- 明细可从“设备与服务清单”字段输出文本摘要；本版未实现自动增删 Excel 报价明细行、任意 Word 坐标签章、PDF 转换、审批、多人共享和权限。手写为可打印横线，可在母版里预留更大空白。
- 上传上限：材料 96 MiB、模板 24 MiB、签名 2 MiB；最多 3000 个 ZIP 部件、解包 96 MiB、单 XML 12 MiB。可视位置列表最多 250 个，但标记仍扫描整个支持范围。一次只有一个重型套打/模板导入，超出会提示稍后重试。资料列表按 50 条分页。
- 资料属于本机 OS 账号；签名和数据未在应用层加密。敏感项目请使用磁盘加密、受控 OS 账号及离线备份。备份前先停止应用，**完整备份数据卷/数据目录**（包含 SQLite 与 `files/`）后再启动。恢复至空卷或新目录检验，不覆盖唯一副本。断电时可能有孤立文件；不要手动编辑数据库或文件名。

## 测试与选型

```sh
npm --prefix frontend ci --ignore-scripts --no-fund
npm --prefix frontend run build
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python tools/benchmark.py
# 可选浏览器 E2E
python -m pip install playwright==1.62.0
python -m playwright install chromium
python tests/browser_flow.py
python tests/browser_layout.py
python tools/measure_frontend.py
```

[查看 GitHub Actions](../../actions) · [选型和性能说明](docs/architecture.md) · [前端设计与构建](docs/interface.md)。所有示例和测试采用合成材料。仓库不包含实际项目文件、客户资料或签名。
