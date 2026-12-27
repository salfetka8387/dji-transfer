# 在另一台 Mac 上设置 DJI Transfer

[English](SETUP.md) · [Русский](SETUP.ru.md) · [简体中文](SETUP.zh-CN.md)

## 先明确要做什么

在目标 Mac 上启动 Codex 的**本地会话**。把[项目仓库](https://github.com/salfetka8387/dji-transfer)的地址发给 Codex，或直接打开本地项目目录。仅有 GitHub 访问权限的会话可以查看项目。要安装并打开应用，Codex 还需要能使用这台 Mac 的终端和桌面。[Codex 项目指令](https://developers.openai.com/codex/guides/agents-md/)写在 [AGENTS.md](../AGENTS.md) 中。

> 请使用 https://github.com/salfetka8387/dji-transfer 在这台 Mac 上设置 DJI Transfer。先阅读 AGENTS.md 并检查环境。如果这台 Mac 从未安装过 DJI Transfer，请安装已通过验证的最新版本，打开应用并验证安装结果。保留已有的工作，不要操作我的媒体文件或 Telegram 账号。

| 目标 | 第一步 | 完成标准 |
| --- | --- | --- |
| 了解项目 | 阅读 [AGENTS.md](../AGENTS.md)、[架构说明](ARCHITECTURE.md)和最新的[版本记录](../CHANGELOG.zh-CN.md) | 说明当前版本、未完成的工作和下一步计划。保持这台 Mac 的现状。 |
| 安装并打开应用 | 按下文步骤检查 | 当前版本的标签与提交一致，本地服务有响应，控制面板可以打开。 |
| 开发或测试 | 在独立分支中按照[构建与测试指南](../CONTRIBUTING.md#build-and-test)操作 | 使用生成的测试数据通过全部检查。已安装的应用保持原样。 |
| 使用应用 | 阅读[传输指南](WORKFLOW.md) | 说明文件来源、目标位置和核对方式。收到明确要求后才能操作真实文件。 |
| 更新、回退或发布 | 阅读[版本指南](VERSIONS.md) | 报告确切的提交标识、版本号和检查结果。发布和安装分开处理。 |

## 首次安装

需要 macOS、Git 和包含 `venv` 与 `ensurepip` 的 Python 3.9 或更高版本，还需要能访问 GitHub 和 PyPI。Python 3.11 和 3.12 与持续集成环境使用的版本一致。如果缺少 Apple 开发者工具，运行 `xcode-select --install`，由用户按系统提示完成安装。安装应用无需 Chrome、Node 或 npm，也不必连接相机或登录 Telegram。

1. 运行 `git --version` 和 `python3 --version` 检查版本。仅在本机还没有项目副本时克隆仓库。源码应单独存放，避开相机存储设备、媒体库、“下载”和 Application Support 文件夹。

```sh
mkdir -p "$HOME/Developer"
cd "$HOME/Developer"
git clone https://github.com/salfetka8387/dji-transfer.git
cd dji-transfer
```

2. 阅读项目根目录下的 `AGENTS.md`，在本机查看 `git status -sb` 的输出。保留所有未提交的工作。如果现有副本有改动，或你不熟悉其中的内容，请另行克隆一份干净的副本用于安装。获取更新前，确认 origin 指向官方仓库。切勿泄露远程地址中可能包含的凭据。对于已有且可信的副本，运行 `git fetch origin main --tags` 获取标签。仅当 `git branch --show-current` 输出 `main` 且工作区干净时，才运行 `git merge --ff-only origin/main`。确认 `git rev-parse HEAD` 和 `git rev-parse origin/main` 的输出相同。如果当前分支不是主分支或提交不一致，请保留原来的工作区，另行克隆仓库。然后重新阅读项目指令。

3. 运行下方的只读检查。它会检查本地项目副本、应用安装标记和本地服务的健康检查接口。加上 `--online` 后，还会核对最新公开稳定版、本地和远程 Git 标签以及对应的 GitHub Actions 成功运行记录。检查不会打开媒体目录、队列、Telegram 会话或日志。

```sh
python3 -B scripts/doctor.py --online
```

4. 仅当这台 Mac 从未安装过此应用，且用户已要求安装并启动时，才逐条执行检查结果中列出的三条命令。遇到第一个错误就停止。第一条命令通过 `manage.py install --version` 指定已验证的标签，在独立的私有 Python 环境中准备运行所需的文件。第二条命令打开 `~/Applications/DJI Transfer.app`。第三条命令使用同一标签运行 `scripts/doctor.py --verify`，核对 `current/VERSION` 和 `current/COMMIT` 是否与该标签一致，并等待服务响应。

5. 确认[控制面板](http://127.0.0.1:17846/)能打开，并核对侧栏显示的版本。服务标识应为 `DJI Library 2`，可通过 `/health` 接口查看。仅凭健康检查结果无法确定具体版本。请勿截图、导出页面内容或披露私人文件名。可在顶栏选择 English、Русский 或简体中文。媒体库可能为空。启动应用后，它会在本机查找已挂载的存储卡和媒体库。由用户自行决定是否授予 macOS 文件夹访问权限。

报告已安装的版本标签、提交标识、服务状态以及是否有可回退的上一版本。安装过程不包括登录、同步、传输真实文件或删除文件。请保留基础 Python 环境。启动器在本机为当前用户构建。请保持 Gatekeeper 开启。

## 已有安装或应用数据

运行 `python3 -B scripts/doctor.py` 可在不连接 GitHub 的情况下进行本地检查。如果发现已安装的版本、残留的应用数据、来源不明的启动器或端口被占用，请分别处理。切勿为了让安装检查通过而覆盖文件夹、终止服务或重置媒体目录。

- **已安装应用。** 使用 `--online` 比对当前版本。如果已经是最新版本，无需重新安装。重新启动已停止的服务可能会继续执行排队的传输或待处理的下载。确认安全后再启动。关闭浏览器标签页不会停止后台任务。
- **用户要求更新。** 先完成传输、核对和 Telegram 登录，处理完所有待确认的文件组，并解决队列中的警告。服务停止后无法报告队列是否空闲。确认安全后，运行 `python3 -B manage.py update --version TAG`，将 `TAG` 换成已验证的标签。打开启动器，再运行 `python3 -B scripts/doctor.py --verify TAG`。确认上一版本仍可用。
- **用户要求回退。** 如果队列空闲，且已确认上一版本，运行 `python3 -B manage.py rollback`。随后验证回退后的版本。首次安装没有上一版本。切换版本无法恢复已删除的媒体文件。
- **归属不明或应用状态受损。** 保持现状。按照[恢复指南](VERSIONS.md)处理，并说明具体受阻原因。请勿披露私人路径或日志内容。
- **首次安装中断。** 下载失败可能留下应用数据目录，检查工具会停止。仅当亲自确认首次安装前没有旧数据、启动器和版本链接尚未创建且服务未运行时，才可重试。修复网络或依赖问题，再次在 GitHub 上核对标签，然后用原先验证过的标签重新运行 `python3 -B manage.py install --version TAG`。切勿删除数据目录或手动修改版本链接。如果不确定之前的状态，请停止操作并说明情况。

## 在两台 Mac 上使用

| 通过 Git 共享 | 各台 Mac 单独保管 |
| --- | --- |
| 源码、指南、测试、生成的插图和版本标签 | 媒体文件、预览、媒体目录、下载内容、队列、核对记录、凭据和会话 |

请在每台 Mac 上分别登录。将应用状态数据保存在 Git 仓库和同步文件夹之外。切勿让两台电脑同时使用同一张实体存储卡。开始下一批传输前，先确认哪些素材已经归档。

默认使用 **Telegram 桌面版**。应用将单个发送文件的上限设为 3.9 GB，分卷目标大小为 3.8 GB。仅登录桌面版无法重建以往的所有文件组。如用户有此要求，可从第一台 Mac 导出 DJI 清单，通过私密方式传给第二台 Mac 并导入，也可以使用从收藏夹导出的 JSON 文件。导入内容包括文件名、日期和大小。核对凭据和删除权限保留在原来的 Mac 上。

**Telegram API（可选）。** 用户直接在本地应用中输入凭据。登录成功后会开始同步索引。切勿将登录验证码、API 密钥、两步验证密码或会话文件发到聊天中或提交到 Git。详见[桌面版权限与恢复](WORKFLOW.md#desktop-assistance)。

## 文件存放位置

| 位置 | 用途 |
| --- | --- |
| `~/Applications/DJI Transfer.app` | 本地启动器 |
| `~/Library/Application Support/DJI Transfer/` | 媒体目录、队列、日志、会话和私有暂存区 |
| 上述文件夹中的 `versions/<tag>/` | 单个版本及其独立的 Python 环境 |
| 上述文件夹中的 `current` 和 `previous` | 分别指向当前版本和上一版本 |
| `~/Movies/DJI/` | 本地媒体库 |
| `~/Downloads/Telegram Desktop/` | 桌面版下载文件夹 |
| `~/Movies/DJI Transfer/Входящие/` | 备用收件箱 |

## 常见问题

- **无法访问 GitHub 或标签不一致。** 查看[发布页面](https://github.com/salfetka8387/dji-transfer/releases)和 [Actions](https://github.com/salfetka8387/dji-transfer/actions/workflows/release.yml)。等网络恢复、API 限流解除或待处理的任务完成后再重试。请先验证版本标签，再安装对应版本。`manage.py list` 列出 Git 标签，在尚未安装应用的 Mac 上可能显示 `dev`。
- **端口被占用。** 在本机查看 `lsof -nP -iTCP:17846 -sTCP:LISTEN` 的输出。不要终止来源不明的进程。演示版使用模拟数据，在端口 17847 独立运行。
- **找不到相机。** 在“访达”中查看相机和 DCIM 目录，并检查目标文件夹或可移动宗卷的访问权限。刷新控制面板。
- **还原一直在等待。** 核对完整文件名、重名文件的后缀和目标文件夹。等待下载完成后再重试。
- **没有写入权限。** 克隆公开仓库和安装应用无需仓库所有者的凭据。如需贡献代码，请使用自己的仓库副本（fork）或已获授权的分支。切勿在克隆地址中加入令牌。
