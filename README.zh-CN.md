# TAV Workflow - 使用说明

[English](README.md) | 简体中文

## 概述

TAV（Think-Act-Verify，思考-执行-验证）是一个面向范围明确的软件变更的结构化工作流。它将分析、执行、验证三种职责分离，确保每一次非平凡的修改都基于证据、保持最小化、并在宣告完成前经过独立检查。

**版本**：3.25.0
**状态**：Stable

权威规范位于 [SKILL.md](skills/tav-workflow/SKILL.md)。本 README 面向读者提供概览；schema、命令表、输出契约只在 skill 文件中定义一次，此处仅作引用。

## 快速开始

当一个请求会改变代码、配置、依赖、测试、工作流或部署清单时，使用 TAV。

```text
用户请求："修复结算校验的 bug"

TAV 工作流：
1. Phase 0 检查 `docs/progress/MASTER.md` 中是否有进行中或已归档的 Spec-Driven 计划（所有层级），并检查 `.tav/state.json` 是否有可恢复的工作（仅 L1）。
2. Thinker 收集证据并写出原子化计划。
3. Actor 只执行计划内的修改。
4. Verifier 审查真实 diff，运行与技术栈匹配的检查，排查副作用。
5. Completion 报告修改文件、验证结果、跳过的检查与剩余风险。
```

## 适用场景

### 使用 TAV

- Bug 修复。
- 范围明确的功能实现。
- 目标行为明确的局部重构。
- 配置更新。
- 依赖或工作流调整。

### 使用其他方案

- 纯只读问答：直接回答。
- 满足下方 L2 路由规则的改造：先运行 `spec-driven-develop`，再对每个拆分后的任务应用 TAV。单独出现重写或迁移等关键词不足以升级。

## 任务分级

| 级别 | 范围 | 工作流 |
|------|------|--------|
| L0 | 微小改动或显而易见的单文件补丁 | 单遍轻量 TAV：收集证据、实施修改、运行基线检查。不创建状态文件。 |
| L1 | 跨多文件的标准 bug 修复或功能实现 | 完整的 Thinker -> Actor -> Verifier 工作流 |
| L2 | 满足至少两个升级信号，或满足高风险分阶段编排例外的两项条件 | 先 `spec-driven-develop`，再对每个拆分任务应用 TAV |

`L0/L1/L2` 是 TAV 按范围与风险划分的任务级别；它独立于 Spec-Driven Develop 的 `Tier 0/1/2` 交付批次调度级别，后者表示直接执行、单 Agent 委派或并行泳道。

默认需满足四项中的至少两项才进入 L2：跨 3 个及以上模块或破坏公共契约；跨多个会话或约 10 个以上文件；需要架构决策；或验收超出一个 TAV 周期。只有一项时仍走 TAV，除非不可逆数据转换、分阶段生产切流或多版本协议/schema 过渡还需要无法在一个 TAV 周期内安全验收或恢复、且必须分阶段独立验证。风险本身不会触发 L2；例外详情与独立授权边界见 [SKILL.md](skills/tav-workflow/SKILL.md)。

## 核心特性

- **角色分离**：只读的 Thinker、最小变更的 Actor、从 `git diff` 出发（而非 Actor 汇报）的独立 Verifier；安全敏感或返工两次的变更会升级为由独立 reviewer agent 进行验证。
- **困难故障诊断**：复杂、间歇性或性能故障先建立可精确变红的反馈环、最小化复现并排列可证伪假设；需要改文件的探针由一次性 diagnostic Actor 添加并清理，再把证据交回只读 Thinker。
- **按计划 seam 的 TDD**：行为变更通过 Thinker 选定的最高稳定公共边界，以一个纵向 red-green 切片为单位推进。
- **双轴审查**：机器门禁之后，Verifier 分开报告仓库 Standards 与任务 Spec，避免一个维度通过掩盖另一个维度失败。
- **状态持久化**：`.tav/state.json` 支持恢复被中断的 L1 工作；超过 7 天的状态视为过期。schema 见 [SKILL.md](skills/tav-workflow/SKILL.md) Phase 0，完整模板见 [references/templates/state.json](skills/tav-workflow/references/templates/state.json)。
- **会话归属与交接**：每个任务状态只有一名明确的 active writer，并记录 owner、workspace 和 owned paths。第二个对话必须先有明确 assignment 或用户认可的移交；不同 state 文件不隔离共享源码。handoff 状态复用已有任务记录和 TAV state。
- **独立授权门**：分支/worktree、commit、push、PR、远端 tracker 写入、部署和本地状态清理均需分别明确授权；任务分级不会自动授予权限。
- **原生任务跟踪**：进度映射到平台的真实任务工具（Claude Code 中为 `TaskCreate` / `TaskUpdate`）。
- **栈感知质量门禁**：验证命令基于仓库证据选择（lockfile、`pyproject.toml`、`Cargo.toml`、`go.mod`、CI 配置）。完整表格见[验证命令选择](skills/tav-workflow/references/verification-commands.md)。
- **错误恢复**：计划不匹配时返回 Thinker，门禁失败时返回 Actor，同一阻塞点失败两次触发 `[ESCALATION-REPORT]` 升级，关键安全问题阻断完成。
- **知识沉淀**：门禁通过后，将持久化的经验教训写入项目已解析的记忆面：优先既有声明，其次原生项目记忆；仅在项目已声明或用户明确选择时才使用 `docs/memory/`。glossary、决策笔记与 instruction 文件是按知识类型选择的目标，不参与记忆面优先级竞争。见 [SKILL.md](skills/tav-workflow/SKILL.md) Phase 4。
- **Spec-driven 互操作**：在 `spec-driven-develop` 项目内，镜像的 `spec-tav/v1` 契约会消费测试预期、受影响文件证据起点、交付批次与回滚边界；可恢复状态会记录并校验 Spec 来源，归档 MASTER tombstone 不会被当作活跃计划。见 [references/spec-driven-interop.md](skills/tav-workflow/references/spec-driven-interop.md)。

## 架构

```text
用户请求
    |
Phase 0: 连续性检查
    |-- 所有层级：检查 `docs/progress/MASTER.md` 中进行中或已归档的计划
    |-- L1：相关且未过期时加载 `.tav/state.json`
    |
Phase 1: Thinker
    |-- 证据、诊断，必要时建立困难故障反馈环
    |-- 待办清单、风险、测试 seam、验证计划
    |
Phase 2: Actor
    |-- 只做计划内的最小编辑；需要时执行纵向 red-green 切片
    |
Phase 3: Verifier
    |-- git diff、机器门禁、Standards/Spec 双轴审查、安全检查
    |
Phase 4: Completion
    |-- 知识沉淀、最终报告、获授权的状态清理/归档
```

## 状态文件

位置：`.tav/state.json`（仅当工作可能跨会话或多次迭代时创建）。

建议的 `.gitignore` 条目：

```gitignore
.tav/
```

若 `docs/memory/` 被选为仓库记忆面，它需要随仓库提交，**不要**将其加入 `.gitignore`。

## 示例

- [examples/bug-fix.md](skills/tav-workflow/examples/bug-fix.md) - Verifier 捕获不完整修复的两轮迭代，含完整知识沉淀链路演示。
- [examples/rate-limiting.md](skills/tav-workflow/examples/rate-limiting.md) - 完整 L1 演练，含状态文件演化。
- [examples/refactoring.md](skills/tav-workflow/examples/refactoring.md) - 行为保持的提取重构，含计划不匹配恢复演示。
- [examples/l0-quick-patch.md](skills/tav-workflow/examples/l0-quick-patch.md) - L0 轻量单遍流程，不建状态文件。
- [examples/l1-with-ocr-and-note.md](skills/tav-workflow/examples/l1-with-ocr-and-note.md) - 聚焦 L1 协议节选，演示 OCR Standards 委派与 Phase 4 决策笔记闭环。
- [examples/two-strike-escalation.md](skills/tav-workflow/examples/two-strike-escalation.md) - 两次同阻塞失败触发 `[ESCALATION-REPORT]` 与验证独立性升级。

## 文档

- [SKILL.md](skills/tav-workflow/SKILL.md) - 完整技能规范（单一真理源）。
- [CHANGELOG.md](CHANGELOG.md) - 版本历史。
- [实现指南](skills/tav-workflow/references/implementation-guide.md) - 操作细节。
- [验证命令选择](skills/tav-workflow/references/verification-commands.md) - 栈和 IaC 门禁选择。
- [状态模板](skills/tav-workflow/references/templates/state.json) - 持久化状态 schema。
- [Thinker 输出](skills/tav-workflow/references/templates/thinker-output.md) / [Actor 输出](skills/tav-workflow/references/templates/actor-output.md) / [Verifier 输出](skills/tav-workflow/references/templates/verifier-output.md) - 阶段输出格式。
- [Owned-Paths 写前护栏 Hook](skills/tav-workflow/scripts/check-owned-paths-hook.py) - 可选显式启用的打包 `PreToolUse` 护栏，按 `coordination.owned_write_paths` 拦截越界编辑（仓库入口见 [scripts/check-owned-paths-hook.py](scripts/check-owned-paths-hook.py)，自测见 [test-owned-paths-hook.py](scripts/test-owned-paths-hook.py)）。
- [CONTRIBUTING.md](CONTRIBUTING.md) - 如何编辑本技能并运行文档自检。

## 许可证

[MIT](LICENSE)

---

**TAV Workflow v3.25.0**
*Think-Act-Verify：基于证据的变更、最小化执行、经验证的完成。*
