<div align="center">
  <img src="assets/cover.svg" width="100%" alt="DJI Transfer，按拍摄日期归档，随时查看每份素材的位置">
  <p><a href="README.md">English</a>　·　<strong>简体中文</strong>　·　<a href="https://github.com/salfetka8387/dji-transfer/releases">下载版本</a>　·　<a href="AGENTS.md">Codex 开发指南</a></p>
</div>

# DJI Transfer · macOS 影像素材管理

一天拍摄结束，存储卡快满了，Mac 里只有部分素材，Telegram 收藏夹里还有几组分卷。**哪些视频还没有完整备份？** 打开当天的文件夹，即可在同一行查看每条记录在存储卡、Mac 和 Telegram 中的状态。

**专为 Telegram Premium 归档流程设计。** 应用将单个上传文件的上限设为 **3.9 GB**（3,900,000,000 字节）。大文件通常按约 3.8 GB 拆分为 ZIP 分卷，末卷可能较小。保留原画质，无需重新编码。3.9 GB 是本应用采用的上限，账户实际可发送的大小还取决于 Telegram。

支持简体中文、English 和 Русский。点击右上角的圆形国旗切换语言，偏好会保存在当前浏览器中。项目由社区独立开发，与 DJI 或 Telegram 无隶属关系。

**查看每日文件数**　存储卡、Mac 和 Telegram 各自显示已有文件数和文件总数。视频和配套的 LRF 算两个文件，合为一条拍摄记录。临时文件会单独标注，完整的一组 ZIP 分卷只算一个源文件。进度条按字节显示传输进度，另列已核对的记录数。

![使用虚构旅行和文件名展示的中文媒体库](assets/library-zh.png)

## 整天下载与核对

点击每天卡片中的「下载当天素材」，查看可恢复的文件数和可用空间。文件保存在 `~/Downloads/DJI/YYYY-MM-DD/`。使用 Telegram 桌面版时，先在 DJI 中启动等待，再从收藏夹将附件按任意顺序下载到“下载”或“下载/Telegram Desktop”。每条记录的分卷和附属文件齐全后，程序会自动解压并保留已有文件。队列会列出缺少的附件和已还原的文件数。通过 Telegram API 连接并建立索引后，可直接下载。

「已送达」和「已核对」都按原始文件计数，包含 LRF 附属文件。22 段视频加 22 个 LRF 文件共计 44 个文件。仅确认送达无法解锁删除。全部选中文件核对完成后，点击「删除」，检查清单并在同一窗口确认。

点击存储卡、Mac 或 Telegram 的文件数可以查看该位置的清单。确认删除前可查看将保留的副本，最后一份副本需再次输入确认词。桌面版模式下请在 Telegram 内删除消息。直接删除需连接 API 并刷新索引。已核对的送达信息和本地校验结果分别显示。

## 从存储卡到收藏夹

| 场景 | 操作 |
| --- | --- |
| 刚结束拍摄 | 连接带有 DCIM 目录的相机或存储卡，按旅行和拍摄日期浏览新素材。 |
| 同一视频包含多个文件 | 原件和同名 LRF 等附属文件按同一条记录处理。可以单选、多选或批量传输。 |
| 单个视频超过应用上限 | 在 Mac 上准备 ZIP 分卷，以文件形式发送至 Telegram 收藏夹，保持分组开启。 |
| Mac 空间不足 | 查看清理建议。确认后才移除指定位置的副本。 |
| 需要重新剪辑 | 下载对应的全部分卷，再恢复原件。对重要素材建议比对恢复前后的 SHA-256。 |

![存储卡、Mac 和收藏夹之间的文件分组示例](assets/workflow.svg)

## 在另一台 Mac 上安装

需要 Git、Python 3.9 或更高版本，以及网络连接。推荐使用 Python 3.11 或 3.12。使用桌面版发送时，请在本机登录自己的 Telegram Desktop 账号。

```sh
git clone https://github.com/salfetka8387/dji-transfer.git
cd dji-transfer
python3 manage.py install
open "$HOME/Applications/DJI Transfer.app"
```

安装程序会获取已发布的最新版本，并为它创建独立的 Python 环境。以后直接从用户目录下的“应用程序”启动即可。在浏览器中打开[本地媒体库](http://127.0.0.1:17846/)，然后在右上角选择“简体中文”。

**使用 Codex 安装**　打开项目目录，向 Codex 发送以下要求。

> 请先阅读 AGENTS.md 和 docs/SETUP.md。在这台 Mac 上安装最新的已测试版本，启动应用并检查本地媒体库。不要上传或删除任何素材，也不要把个人目录、会话或账号信息提交到 Git。

两台电脑共享源代码与版本历史。媒体、登录会话、任务队列和本地目录分别保存在各自的 Mac 上。默认桌面版交接不会自动导入另一台电脑的收藏夹历史。请在新设备单独登录。需要重建远程索引时，可选用 Telegram API 模式并在本机输入自己的配置。

## 如何理解进度

上方显示从卡读取和准备文件的进度，下方显示 Telegram 传输估算。对于带有本地日志的顺序队列，百分比按字节计算，记录数按整条记录计算。蓝色分段表示等待核对，绿色分段表示已确认全部附件和 LRF。进度达到 100% 不代表已经完成下载还原验证。

在 Telegram Desktop 中选择“收藏夹”，以原文件发送并保持分组。等所有附件送达后，返回应用队列确认。核对文件名、分卷顺序、文件大小和送达标记。重要素材请在其他位置试恢复一份并比对校验和，再决定是否清理。

**删除操作可能绕过废纸篓。** 逐项检查日期、文件和存储位置。删除最后一份副本时还需要再次确认。请为不可替代的影像保留独立备份。

## 先试用演示版

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo.py
```

打开[只读演示](http://127.0.0.1:17847/)。演示只使用生成的数据，不会扫描真实存储卡或连接账号。按 Control-C 结束。

## 更新与回退

每次提交均有独立的 Git 标识。推送到主分支且通过测试后，GitHub Actions 会发布带版本号的版本。点击侧栏下方的版本按钮进行检查，待传输完成后再更新。也可以在项目目录中选择相应命令。

| 命令 | 操作 |
| --- | --- |
| `python3 manage.py list` | 查看已安装和已发布的版本 |
| `python3 manage.py update` | 更新到最新发布版本 |
| `python3 manage.py rollback` | 离线切换回上一个已安装版本 |
| `python3 manage.py rollback --version v0.1.1` | 回到指定版本，请替换为实际存在的标签 |

版本回退只切换应用代码和运行环境，无法恢复已删除的媒体。详见[更新与恢复指南](docs/VERSIONS.md)。

## 一起开发

欢迎提供相机兼容性测试、分卷恢复用例、翻译改进、无障碍体验建议和代码贡献。请使用虚构的文件名和测试数据，隐藏私人路径、头像和账号信息。

[开发路线图](ROADMAP.md) · [贡献指南](CONTRIBUTING.md) · [提交问题](https://github.com/salfetka8387/dji-transfer/issues/new/choose) · [隐私与安全](SECURITY.md) · [架构](docs/ARCHITECTURE.md) · [版本记录](CHANGELOG.md)

项目目前尚未指定开源许可证。
