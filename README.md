# Context Continuity by 灵动科技

[简体中文](README.md) | [English](README_EN.md)

> 让长时间运行的 AI 编程任务可恢复、可验证，并能更安全地继续执行。

**灵动科技**开源项目。

![真实场景上下文缩减效果](assets/real-world-results-hero.png)

Context Continuity 将原生上下文压缩、持久化检查点、恢复保护和有边界的阶段交接结合起来。它不会扩大模型的上下文窗口，而是在减少历史上下文重复传递的同时，让长任务保持可恢复性。

## 真实场景结果

一次实测的原生上下文压缩将活动上下文从 `294,828` tokens 降至 `24,165` tokens：

- 上下文缩减：`91.8%`；
- 后续请求不再重复传递的历史上下文：`270,663` tokens；
- 当前运行样本观察周期：连续 5 天；
- 该样本中已完成的受管任务：155 个。

这是活动上下文缩减指标，并不代表 API 总费用下降了 91.8%。具体边界请参阅[测量方法](docs/token-methodology.md)。

## 仓库状态

本目录是公开仓库的唯一事实来源。当前版本 `0.1.0` 为 Alpha 候选版本。

只有可公开内容属于此仓库。内部研究历史、运行时检查点、机器专属配置、私有证据和未脱敏源码均保留在仓库之外，禁止复制进公开发布内容。

## 仓库结构

```text
.
├── README.md
├── README_EN.md
├── LICENSE
├── CHANGELOG.md
├── SECURITY.md
├── CONTRIBUTING.md
├── pyproject.toml
├── assets/
├── docs/
├── examples/
├── hooks/
├── integrations/
│   └── serena/
├── skill/
├── src/
│   └── context_continuity/
└── tests/
```

## 公开边界

本仓库允许包含：

- 参数化、可独立运行的源码；
- 公开的 Skill 与 Hook 文件；
- 依赖边界明确的可选集成；
- 合成示例和已脱敏证据；
- 无需私有服务或本机绝对路径即可运行的测试；
- 公开文档和媒体资源。

本仓库禁止包含：

- 运行时检查点目录、锁、缓存、日志或截图；
- 凭据、Cookie、Token、私有路径、个人数据或客户数据；
- 机器专属配置或用户主目录绝对路径；
- 内部数据库、服务注册表、部署记录或原始会话；
- 仍依赖私有工作区结构的源码。

## 发布门禁

首次公开发布前，[发布计划](docs/release-plan.md)中的所有项目都必须通过。尤其是抽取后的软件包必须能在无法访问私有开发工作区的干净环境中安装和运行。

## 安装 Python CLI

克隆本仓库后运行：

```bash
python3 -m pip install .
```

在项目默认的 `.context-continuity/` 目录中创建检查点：

```bash
context-checkpoint init \
  --title "Ship the accepted result" \
  --objective "Deliver a verified result" \
  --acceptance "Targeted checks pass" \
  --scope "Only the approved project" \
  --constraint "Do not broaden permissions" \
  --pending "Complete implementation" \
  --next-action "Inspect the target source"
```

设置 `CONTEXT_CONTINUITY_STATE_DIR` 可指定其他状态目录。运行 `context-checkpoint --help` 可查看全部命令。

升级、卸载、恢复和故障排查请参阅[用户指南](docs/user-guide.md)。

## 安装 Codex Skill 与 Hook

将 `skill/` 复制到目标项目的 `.codex/skills/context-continuity/`，将 `hooks/continuity_guard.py` 复制到 `.codex/hooks/`，然后按照当前 Codex Hook 配置格式，为 `SessionStart` 和 `UserPromptSubmit` 注册该 Hook。

Hook 默认使用 `.context-continuity/` 和项目本地的 Skill 脚本。可通过 `CONTEXT_CONTINUITY_STATE_DIR` 和 `CONTEXT_CONTINUITY_CHECKPOINT_SCRIPT` 覆盖这两个位置。

## 公开资源

- [PNG 主视觉图](assets/real-world-results-hero.png)
- [可编辑 SVG 主视觉图](assets/real-world-results-hero.svg)

## 许可证

本项目采用 [MIT License](LICENSE) 开源。
