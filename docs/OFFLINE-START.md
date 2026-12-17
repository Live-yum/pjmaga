# 册间 · Windows x64 / Linux x86-64 离线启动

这个包是 GitHub Actions 从本仓库构建的 **Linux amd64** 容器镜像。Windows x64 上需要提前安装 Docker Desktop、启用 Linux 容器并运行 Docker；Linux x86-64 需要 Docker Engine + Compose v2。仅运行时不需要联网，也不需要安装 Office。Apple Silicon/ARM 原生构建请用源码仓库说明；此包未在真实 Docker Desktop 上验证。

1. 将整个包解压到普通文件夹，在解压目录打开终端。
2. 可用 `sha256sum -c SHA256SUMS` 核对文件。Windows PowerShell 可执行 `Get-FileHash .\pjmaga-linux-amd64.tar.gz -Algorithm SHA256`，对照 SHA256SUMS 内镜像一行。摘要用于发现传输错误，不是独立的代码签名。
3. 导入：`docker image load -i pjmaga-linux-amd64.tar.gz`。
4. 启动：`docker compose up -d --no-build --pull never`，打开 **http://127.0.0.1:8765**。
5. 新建项目，在「模板与出件」可上传包里的 `examples/delivery.docx`、`examples/quote.xlsx`，按字段绑定。示例不含真实客户、签名或合同。把“手写备注”绑定为留给手写，把“签收”绑定为签名图片；不用签名时会留下横线。
6. 停止：`docker compose down`，**不要加 -v**。升级或备份前先停应用，完整备份数据卷。重复使用同一目录或同一 Compose 项目名，避免换目录后 Compose 分配新的卷，看起来像“数据丢失”。

镜像不应直接暴露到内网或公网。不依赖任何外部 API。资料和签名只保存在本机数据卷。
