# AgentPitch

[English](README.md) | 简体中文

[![CI](https://github.com/gangtao/AgentPitch/actions/workflows/ci.yml/badge.svg)](https://github.com/gangtao/AgentPitch/actions/workflows/ci.yml)
[![Release](https://github.com/gangtao/AgentPitch/actions/workflows/release.yml/badge.svg)](https://github.com/gangtao/AgentPitch/actions/workflows/release.yml)
[![Docker Image](https://ghcr-badge.egpl.dev/gangtao/agentpitch/latest_tag?trim=major&label=docker)](https://github.com/gangtao/AgentPitch/pkgs/container/agentpitch)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)

由大语言模型驱动的足球模拟：场上每名球员都是一个 AI 智能体。你自己或大模型把战术写成代码，比赛把它踢出来。

![中文界面里的一场比赛](docs/imgs/match/match_zh.png)

## 特点

- **战术就是代码。** 大模型（或者你）用 Python、JavaScript 或 Rust 为每支球队写一个 `decide()` 函数。它在沙箱里运行，每帧为每名球员调用一次。
- **3D 物理。** 皮球会飞行、旋转、弹跳、滚动，也会打在门框上。球员有惯性、身高和弹跳，高球要靠争顶。
- **真实的比赛规则。** 越位、犯规和红黄牌、定位球、换人、伤病，杯赛还有加时赛和点球大战。
- **2D 和 3D 回放。** 在浏览器里观看，镜头自由，有事件列表和技术统计。任何比赛都能导出成一个 HTML 文件。
- **各种赛事。** 单场比赛、系列赛、杯赛和联赛。
- **战术包。** 把一家俱乐部或整个联赛连同战术装进一个文件，可以导入别人的，也可以分享自己的。
- **你的语言。** 界面、回放、战术指南和战术设置都有英文和简体中文；增加一种语言[只需再加一个文件](docs/design.md#languages)。
- **可以重现。** 种子、战术和配置相同，比赛就完全相同。

## 两个工作区

| 工作区 | 在这里做什么 |
|---|---|
| **设计** | 组建球队和球员，用设置描述战术，自己写或让大模型写战术代码，查看战术指南，连接模型 |
| **比赛** | 用它们踢单场比赛、系列赛、杯赛和联赛，设置比赛配置和规则 |

语言跟随浏览器，也可以在右上角切换。

## 平台与内容

这个仓库是平台：引擎、设计工具和回放。球队、战术和比赛录像属于内容。你可以自己做，也可以导入[战术包](docs/packs.md)：一个文件装着一家俱乐部或整个联赛，导入后它的球队在每种比赛里都能选。

```bash
agent-pitch pack install river-league-1.0.pitchpack      # 或者 设计 → 球队 → 导入战术包
```

在数据文件夹里，它们就是普通文件：

| 内容 | 位置 |
|---|---|
| 球队和球员 | `data/configs/teams/<team>.yaml` |
| 战术 | `data/strategies/<strategy>.yaml`（描述式），`.py`、`.js` 或 `.rs`（代码） |

球队文件写明它使用的战术，所以在单场比赛、系列赛、杯赛和联赛里只需要选球队。想试别的战术，就复制一支球队，给复制的球队换上那套战术。平台自带两支虚构的十一人制球队和两支五人制球队，它们使用基础战术 `baseline`。

## 文档

| 文档 | 内容 |
|-----|-------------|
| [比赛](docs/matches.zh-CN.md) | 进行和回放单场比赛 |
| [描述战术](docs/tactics.zh-CN.md) | 用阵型、风格、球队和球员设置代替代码 |
| [设计与架构](docs/design.md)（英文） | 系统分层、数据流、沙箱内部和主要设计决定 |
| [战术代码](docs/strategies.md)（英文） | 编写、修改和管理战术 |
| [战术包](docs/packs.md)（英文） | 导入和制作战术包 |
| [系列赛](docs/arena.md)、[杯赛](docs/cup.md)、[联赛](docs/league.md)（英文） | 各种赛事 |
| [球队、模型和设置](docs/config.md)（英文） | 球队和球员、模型服务商、比赛配置和规则 |

## 工作原理

每名球员运行一个 `decide(game_state, player_state, history)` 回调。编写和运行是分开的，就像程序的设计时和运行时：

- **设计时。** 组建球队，用设置描述它的战术，或者把战术写成代码：自己写，或者让大模型用 Python、JavaScript 或 Rust 来写。球员和战术是一体的：战术给每名球员分配角色。
- **运行时。** 在单场比赛、系列赛、杯赛或联赛里，球队执行自己的战术。这时不会调用大模型，战术也不会改变，所以结果属于这支球队和它的战术。

所有战术都在对应语言的沙箱里运行，接触不到宿主机。

```
两支球队，各带一套战术，加上一份比赛配置
  → 沙箱                    （编译并缓存回调）
  → 帧引擎                  （一帧一帧运行到比赛结束）
      每一帧：生成快照 → 沙箱执行 → 动作
               → 动作结算
               → 3D 物理        （皮球飞行、球员惯性、身体接触）
               → 比赛日志记录这一帧
  → 回放和技术统计
```

## 需要什么

- Python 3.11 以上
- 要让大模型写战术：任一受支持服务商的 API 密钥（OpenAI、Anthropic、Gemini、DeepSeek、OpenRouter），或者本地的 Ollama。自带的 `baseline` 战术不需要。
- 只有 Rust 战术才需要：带 `wasm32-wasip1` 目标的 [Rust 工具链](https://rustup.rs)

## 快速开始

**什么都没装？** 从 v0.8.0 起，每个版本都提供 macOS（Apple 芯片）、Windows 和 Linux 的独立程序，自带所需的一切，包括 Python，不联网也能用。从 [releases](https://github.com/gangtao/AgentPitch/releases) 下载、解压，运行 `agentpitch`，浏览器会自动打开。程序没有签名，macOS 和 Windows 首次启动时会询问，包里的 `README.txt` 说明了怎么做。球队、战术和比赛保存在用户主目录的 `AgentPitch` 文件夹里。只有两件事需要另外准备：写战术的模型（API 密钥，或本机上的模型）和 Rust 战术（Rust 编译器）。

一行命令，不用克隆仓库。使用 Docker 运行最新版本：

```bash
docker run --rm -p 8765:8765 -v "$PWD/data:/app/data" ghcr.io/gangtao/agentpitch:latest
```

或者用 [uv](https://docs.astral.sh/uv/) 运行主分支的最新代码（`--refresh` 会检查有没有比上次更新的版本）：

```bash
uvx --refresh --python 3.12 --from "agent-pitch[all] @ git+https://github.com/gangtao/AgentPitch" agent-pitch serve
```

两种方式都把球队、战术和比赛保存在当前目录的 `data` 文件夹里。如果已经克隆了仓库：

```bash
# 1. 安装，包含全部沙箱（QuickJS 运行 JS，Wasmtime 运行 WASM）
make install          # pip install -e '.[all]'；只用 Python 战术时：pip install -e .

# 2. 启动界面 http://localhost:8765
make serve
```

在浏览器里打开 `http://localhost:8765`。想马上看一场比赛，就到 **比赛 → 开始新比赛**，点击 **开始比赛**。表单已经选好两支球队和比赛配置 `11v11-18min`，两支球队都使用自带的 `baseline` 战术。

想自己生成战术，请打开 **设计 → 模型**，填写服务商的 API 密钥。密钥只保存在本机的 `data/.secrets.json`，也只发送给那家服务商。

## 命令行

| 命令 | 作用 |
|---------|-------------|
| `agent-pitch serve` | 启动服务器和浏览器界面（端口 8765） |
| `agent-pitch run` | 踢一场或多场比赛：`--config data/configs/11v11-18min.yaml --team-a red --team-b blue`，加 `--season-length N` 可连踢 N 场 |
| `agent-pitch generate-strategy` | 让大模型写一套战术 |
| `agent-pitch cup-run` | 进行一项杯赛 |
| `agent-pitch league-run` | 进行一项联赛 |
| `agent-pitch pack` | 安装、列出、移除和制作[战术包](docs/packs.md) |
| `agent-pitch check-match` | 找出只控球不射门、或只靠一人射门的球队 |
| `agent-pitch share-shots` | 把一套战术的射门分散给多名进攻球员 |

## 独立回放

`tools/match-viewer.html` 是一个独立的 HTML 文件，不需要服务器就能回放任何保存下来的比赛，直接用浏览器打开即可。

**选择文件夹**：选中一场比赛的目录（里面有 `meta.json` 和录像 `events.jsonl.gz`）：

```
打开 tools/match-viewer.html → 点击“选择比赛文件夹” → 选 data/matches/<match_id>/
```

**单文件**：把比赛数据装进一个可以分享的 HTML 文件：

```bash
python tools/bundle_match.py data/matches/<match_id>
# → tools/match-viewer-bundled-<match_id>.html  （打开就能看，18 分钟的模拟约 2 MB）
```

这个文件不依赖任何服务器。语言跟随浏览器，可以在右下角切换。比赛数据是压缩的，需要 2023 年以后的浏览器；文件里不包含战术，所以分享比赛不会泄露战术。

## 支持的模型服务商

| 服务商 | 说明 |
|----------|-------|
| OpenAI | `OPENAI_API_KEY` |
| Anthropic | `ANTHROPIC_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| DeepSeek | 兼容 OpenAI，`DEEPSEEK_API_KEY` |
| OpenRouter | 兼容 OpenAI，`OPENROUTER_API_KEY` |
| Ollama | 本地运行，不需要密钥 |

## 战术代码的语言

| 扩展名 | 沙箱 | 额外依赖 |
|-----------|---------|-----------------|
| `.py` | RestrictedPython | 始终可用 |
| `.js` | QuickJS | `pip install -e '.[js]'` |
| `.rs` | Wasmtime（把 Rust 编译成 WASM） | `pip install -e '.[wasm]'` |

## Docker

```bash
# 用 docker compose 构建并运行
make docker-build && make docker-up

# 或者构建并运行单独的镜像
make docker-image && make docker-run
```

容器把 `./data` 挂载为数据卷，战术和配置会一直保留。镜像里已经包含 Rust 工具链。

## 参与贡献

环境搭建、测试和提交 pull request 的说明见 [CONTRIBUTING.md](CONTRIBUTING.md)（英文）。

## 致谢

3D 视图里球员的动作和身体取自：

- **100STYLE**，作者 Ian Mason、Sebastian Starke、Taku Komura（[Zenodo](https://zenodo.org/record/8127870)），[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)。有改动：截取单个步态周期，取平均并首尾相接，换到我们的人体模型上，并调整了步长、躯干和手臂。
- **Gameplay Football**，作者 Bastiaan Konings Schuiling，公有领域（Unlicense）：转身、急停、起跑、射门、传球、停球、带球和抢断。
- **CMU 图形实验室动作捕捉数据库**：助跑踢球，以及慢跑和跑步的步态。The data used in this project was obtained from [mocap.cs.cmu.edu](http://mocap.cs.cmu.edu). The database was created with funding from NSF EIA-0196217. 有改动：截取片段，换到我们的人体模型上，并做了左右镜像；步态取平均、首尾相接，并按不同速度调整。
- **MakeHuman**，作者 MakeHuman 团队（[GitHub](https://github.com/makehumancommunity/makehuman)），[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.zh-hans)：球员的身体。有改动：混合了几种体型，穿上球衣，减少了三角形（[详情](tools/body/SOURCES.md)）。

来源和全部改动见 [tools/motion/clips/SOURCES.md](tools/motion/clips/SOURCES.md)。

## 许可证

Apache 2.0，见 [LICENSE](LICENSE)。
