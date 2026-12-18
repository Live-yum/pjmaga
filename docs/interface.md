# 册间界面与前端构建

当前界面由 **Vue 3.5.47 + Ant Design Vue 4.2.6** 实现。材料、母版、生成记录和绑定清单用真实的 `Table`；基础信息和出件流程用 `Form` / `Form.Item` 搭配 `Input`、`Select`、`Upload`、`Checkbox`；删除和舍弃未保存内容用 `Modal`；快照用 `Descriptions`。使用官方中文 locale、系统字体及少量布局样式。未使用 CDN 或远程服务。

- 桌面保留项目侧栏；760 px 及以下可收起侧栏。1050 px 及以下表格将文件信息和操作合到一列，避免固定列挤出屏幕。文件名和哈希可断行。取消保留编辑并归还焦点；签名仍需当次许可。
- `frontend/package-lock.json` 锁定依赖与完整性摘要。构建用 Node 24.24.0、`npm ci --ignore-scripts`、Vite 8.4.4 和 Vue 插件。Docker 多阶段构建只将 `pm/static/dist` 拷入最终 Python 镜像。现有 SQLite、数据卷、附件结构和 OOXML 生成逻辑不变。
- 使用显式的 Ant Design Vue 组件入口；项目表单、文件工作区、模板、确认框和详情按需加载。通过本机 Python 发送构建产物，带哈希的静态资源可缓存，并预压缩 gzip。Ant Design Vue 4 的组件样式在浏览器内注册；仅主文档允许内联 CSS，脚本策略仍只允许同源文件，不允许内联脚本、eval 或外部连接。
- `tools/measure_frontend.py` 在三个全新 Chromium 上下文测量空首页：约 **104 KiB** gzip（两份 CSS/JS 请求，不含 HTML 与响应头）；包含全部延迟加载页的前端 CSS/JS 约 **276.6 KiB** gzip、约 **862 KiB** 未压缩。首页与表格不会一起下载，不能把全部包体当成首屏。实测耗时是本机 Chromium 的冷页面结果，不是所有机器或手机的承诺。CI 限制首屏 ≤155,000 字节、全包 gzip <340,000 字节，不用机器相关的绝对耗时设门槛。
- 保留真实 Word/Excel 生成、公式与签名、复用、重新打开验证；浏览器另测 320、390、768、1366 像素宽度和键盘取消、真实出件。手机测试为 Chromium 视口/触摸模拟，不等同于实机 Safari。Docker 验证禁网重启、离线镜像重导入及生产资源解压。不把样本资料存进仓库。
