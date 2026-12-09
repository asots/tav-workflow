# 统一变更分类标准

- **版本**: 1.5.0
- **适用 Skills**: tav-workflow 3.25.0+, spec-driven-develop 1.34.0+, write-notes-like-deepseek 1.4.0+
- **最后更新**: 2026-12-09

## 目的

为 tav-workflow、spec-driven-develop 和 write-notes-like-deepseek 提供统一的变更分类标准，避免三个 skills 使用不同的升级判定规则。

---

## 三级分类体系

| 级别 | 名称 | 典型场景 | 使用 Skill |
|------|------|---------|-----------|
| **L0** | 微调 | 单文件、~30 行以内、无运行时/契约/安全影响 | 轻量 TAV 单遍：引用证据、编辑、跑基线检查；不建状态文件、不写阶段模板 |
| **L1** | 任务 | 明确边界、单 TAV 周期可验收，未命中 L2 路由 | tav-workflow |
| **L2** | 项目 | 至少两个规模/复杂度信号，或满足高风险编排例外 | spec-driven-develop |

> 笔记必要性：L0 免**新建**决策笔记；但既有 implemented 笔记中被本次改动触及的符号、路径、默认值仍须原地同步，见 `write-notes-like-deepseek` §4。L0 不是“跳过 TAV”，而是单遍轻量 TAV。
> L0/L1/L2 决定执行与编排强度，不代替 WNLD 的笔记必要性判定。明显的局部实现修复可为 L1 而免新建笔记；真正的跨文件契约变更即使易回滚、没有备选也须记录。L2 记录项目层持久决定，不要求每个机械子任务各写一篇。

---

## L2 升级信号（Escalation Signals）

**默认判定规则**：至少满足**两个**规模/复杂度信号升级到 L2；不足两个时，仅在下述高风险编排例外的两个条件同时成立时升级。

| 信号 | 描述 | 示例 |
|------|------|------|
| **S1: 广度** | 跨 3+ 模块或破坏公共契约 | REST→gRPC 迁移涉及 API、Service、Client 三层 |
| **S2: 长度** | 跨多会话或 ~10+ 文件 | 整个认证系统重构，涉及 15 个文件 |
| **S3: 复杂度** | 需要架构决策（选型、分层、协议） | 选择状态管理方案（Redux vs MobX vs Zustand） |
| **S4: 验收** | 验收标准超出单 TAV 周期 | 需要性能基准、兼容性矩阵、多环境测试 |

### 高风险编排例外（High-Risk Orchestration Exception）

不足两个规模/复杂度信号时，只有以下两个条件**同时成立**才进入 L2：

1. 涉及不可逆数据转换、分阶段生产切流，或多版本协议/schema 过渡。
2. 安全验收、兼容顺序或回滚/前向恢复无法在单个完整 TAV 周期内界定，需要可分别验收的阶段。

路由前分别记录两个条件的证据；路线未决时使用 SDD 的条件式 Wayfinding。高风险本身不触发 L2：边界明确、可安全回滚的安全敏感变更，在默认信号不足两个时仍用 L1，并执行 TAV 的高风险验证。例外只改变工作流强度，不增加权限；生产写入、迁移执行、部署等外部操作仍须各自的明确授权。

### 边缘案例处理

| 案例 | 信号计数 | 分类 | 理由 |
|------|---------|------|------|
| 10 个文件，但都是复制粘贴同一模式 | S2 (1) | L1 | 无架构决策，可脚本化 |
| 2 个文件，但需要选择数据库 | S3 (1) | L1 | 架构决策可在 TAV Phase 1 处理 |
| 跨 4 个模块 + 需要新协议设计 | S1 + S3 (2) | L2 | 满足两个信号 |
| 单文件，需要 A/B 测试 + 性能监控，且不满足高风险例外 | S4 (1) | L1 | 不足两个信号，且无例外 |
| 两文件不可逆数据转换，验收和前向恢复必须分阶段 | S4 (1) + 高风险编排例外 | L2 | 例外两条件均有证据 |
| 单个登录校验修复，有明确测试且可安全回滚 | 0，安全敏感但无例外 | L1 | 高风险验证不等于项目级编排 |

---

## 分类决策树

```
开始
  ↓
四条 L1 边界都不触发？（不触及安全敏感面；不影响被编辑文件之外的运行时；不需要新增或加强测试；预计 ≤30 行且只改 1 个文件）
  ├─ 是 → L0（轻量 TAV 单遍：引用证据、编辑、跑基线检查；不建状态文件、不写阶段模板）
  └─ 否 ↓
      ↓
计算满足的 L2 信号数量（S1-S4）
  ↓
信号数量 ≥ 2？
  ├─ 是 → L2（使用 spec-driven-develop）
  └─ 否 → 高风险编排例外的两个条件同时成立？
              ├─ 是 → L2（使用 spec-driven-develop）
              └─ 否 → L1（使用 tav-workflow）
```

> 调参、改文案、修拼写只有在四条 L1 边界都不触发时才判 L0；改变运行时默认或公共配置语义按 L1 处理。四条边界的权威定义见 `tav-workflow` SKILL § "L0 vs L1 boundary"。

---

## 实际案例映射

### L0 案例

| 请求 | 信号 | 分类 |
|------|------|------|
| "Fix typo in error message" | 0 | L0 |
| "Fix a documentation-only default note" | 0 | L0 |
| "Update README with new API endpoint" | 0 | L0 |

### L1 案例

| 请求 | 信号 | 分类 |
|------|------|------|
| "Bump timeout from 3s to 5s" | 0（单文件，但改变运行时默认） | L1 |
| "Fix null pointer in UserService" | 0（单模块、局部） | L1 |
| "Add email validation to signup form" | 0（单模块、<10 文件） | L1 |
| "Refactor AuthController to use strategy pattern" | S3（单模块内的结构决策） | L1 |
| "Add pagination to /users API" | 0-1（5-6 文件，未跨 3 模块） | L1 |

### L2 案例

| 请求 | 信号 | 分类 |
|------|------|------|
| "Migrate from REST to gRPC" | S1 (跨层) + S2 (15+ files) + S3 (协议) | L2 (3 signals) |
| "Rewrite frontend from React to Vue" | S1 (整个前端) + S2 (50+ files) + S4 (兼容性) | L2 (3 signals) |
| "Extract shared logic into microservice" | S1 (新服务边界) + S3 (服务拆分) + S4 (部署策略) | L2 (3 signals) |
| "Add caching layer with Redis" | S1 (跨模块) + S3 (缓存策略) | L2 (2 signals) |
| "Implement multi-tenancy" | S1 (全局影响) + S3 (数据隔离) + S4 (测试矩阵) | L2 (3 signals) |

---

## 中文触发词映射

### L2 中文触发词（需配合信号判定）

| 中文关键词 | 对应信号 | 说明 |
|-----------|---------|------|
| 整体重构 | S1 + S2 | 暗示跨模块 + 多文件 |
| 全项目重构 | S1 + S2 | 明确全局影响 |
| 跨模块迁移 | S1 | 明确跨模块 |
| 架构级改造 | S3 | 明确架构决策 |
| 大规模 XXX | S2 | 暗示多文件 |
| 规范驱动 XXX | 无固定信号 | 只是工作流偏好，按实际范围评估 |

**重要**：单独出现这些词不足以判定 L2，必须验证至少两个信号，或给出高风险编排例外两个条件的证据。

例如：
- "跨模块重构用户模块" → 仅验证出 S1，且无高风险例外 → L1
- "跨模块重构 + 需要选择新框架" → S1 + S3 (2 signals) → L2

---

## Skills 如何使用此标准

### TAV Workflow (Phase 0)

```markdown
## Phase 0: L2 信号判定

读取: references/change-classification.md（本 skill 的 references/ 目录内）

判定流程:
1. 检查四条 L0/L1 边界（见本文 "分类决策树"）
   - 四条都不触发 → L0：轻量 TAV 单遍（引用证据、编辑、跑基线检查；不建状态文件、不写阶段模板）
   - 任一触发 → 继续

2. 评估 L2 信号（S1-S4）
   - 满足 ≥ 2 个 → 默认停止并路由到 spec-driven-develop（仅当用户在获知信号与风险后仍明确坚持走 TAV 时，按 Q4 受控覆盖）
   - 满足 < 2 个且高风险编排例外两条件同时成立 → 记录证据，默认停止并路由到 spec-driven-develop（见 Q4 高风险例外边界）
   - 满足 < 2 个且不满足例外 → 继续 TAV Phase 1

3. 边缘案例：
   - 如果用户说"整体重构"但实际只改 3 个文件 → 以实际范围为准（L1）
   - 如果用户说"小调整"但实际跨 4 个模块且需架构决策 → S1 + S3，以证据判 L2
```

### Spec-Driven Develop (Phase 0)

```markdown
## Phase 0: 适用性验证

读取: references/change-classification.md（本 skill 的 references/ 目录内）

验证流程:
1. 评估 L2 信号和高风险编排例外
   - 满足 < 2 个且不满足例外 → 交回 tav-workflow（L0 按轻量单遍执行）
   - 满足 ≥ 2 个或例外两条件同时成立 → 继续 Phase 1

2. 告知用户:
   "检测到 X 个 L2 信号，或高风险编排例外: [列出对应证据]
   将使用 spec-driven-develop 7 阶段流程"
```

---

## 维护协议

### 修改此标准时

1. 更新版本号（语义化版本）
2. 同时更新依赖此文档的 skills:
   - `tav-workflow/SKILL.md` § "Task Tiering" 与 § "L2 Escalation Signals"
   - `spec-driven-develop/SKILL.md` § "Escalation Signals"
   - `write-notes-like-deepseek/SKILL.md` § "红线"
3. 将本文件同步到每个 skill 的 `references/change-classification.md`，三份内容必须逐字一致；SDD 与 TAV 的 `scripts/verify.ps1` 会逐字节比对（CRLF 归一后），不一致即失败

### 版本兼容性

| change-classification.md | tav-workflow | spec-driven-develop | write-notes-like-deepseek |
|-------------------------|--------------|---------------------|---------------------------|
| 1.0.0 | 3.20.0+ | 1.29.0+ | 1.0.0+ |
| 1.1.0 | 3.20.0+ | 1.29.0+ | 1.0.0+ |
| 1.2.0 | 3.21.0+ | 1.30.0+ | 1.0.0+ |
| 1.3.0 | 3.22.0+ | 1.31.0+ | 1.1.0+ |
| 1.4.0 | 3.23.0+ | 1.32.0+ | 1.2.0+ |
| 1.5.0 | 3.25.0+ | 1.34.0+ | 1.4.0+ |

---

## 常见问题

### Q1: 用户说"小改"但实际很大，怎么办？

**A**: 以实际证据为准，而非用户描述。评估出 ≥2 个信号或满足高风险编排例外时，提示升级到 L2，即使用户说"小改"。

示例：
```
用户: "小改一下认证流程"
评估: 涉及 API、Service、DB 三层（S1）+ 12 个文件（S2）
决策: L2，提示使用 spec-driven-develop
回复: "虽然你说'小改'，但这个任务涉及 3 层架构和 12 个文件，
      满足 2 个 L2 信号，建议使用 spec-driven-develop 分解后执行。"
```

### Q2: 三个 skills 对同一任务的分类不一致怎么办？

**A**: 这不应该发生。三个 skills 都读取同一份 `change-classification.md`，使用完全相同的判定规则。如果发生不一致，说明其中一个 skill 的 Phase 0 实现有 bug，需要修复。

### Q3: "整体重构"这种词一定是 L2 吗？

**A**: 不一定。需要验证实际信号：
- "整体重构用户模块"但只改 5 个文件、可单周期验收、无架构决策或高风险例外 → 0 个信号 → L1
- "整体重构认证系统"涉及 API+Service+DB 三层 + 15 个文件 → S1 + S2 (2 signals) → L2

中文触发词只是**提示**，不是**决定性证据**。

### Q4: 如果用户坚持用 TAV 处理 L2 任务怎么办？

**A**: 默认规则是**停止并路由到 `spec-driven-develop`**。仅当 Agent 已向用户明确列出命中的 L2 信号与风险后，用户仍**显式坚持**走 TAV 时，允许按以下受控边界覆盖：

- **常规 L2（满足 ≥ 2 个规模/复杂度信号）**：必须以完整 **L1 TAV**（不得降级为 L0）执行，在 Thinker 输出与任务状态中记录被覆盖的信号与风险，且保持所有独立权限门禁不变；若单周期无法收敛验收，及时停止并建议切换 `spec-driven-develop`。
- **高风险编排例外（不可逆数据转换 / 分阶段生产切流 / 多版本协议过渡）**：不得借“坚持走 TAV”将需要分阶段独立验收的不可逆变更合并成一次无校验写入；若用户仍坚持，仅可针对单一、边界明确且可独立验证/恢复的切片执行 TAV，并保留所有外部写入与生产操作的独立授权门。

```text
用户已获知命中的 L2 信号/风险，仍明确坚持使用 tav-workflow。
按受控覆盖规则以完整 L1 执行并记录风险：
- TAV 单周期可能无法完成全部变更或跨会话治理
- 验收标准可能超出 Phase 3 单周期边界
- 若无法在单周期安全收敛，停止并切换 spec-driven-develop
```

---

**文档所有者**: tav-workflow, spec-driven-develop, write-notes-like-deepseek  
**审核周期**: 每季度或重大变更时  
**反馈渠道**: 在使用中遇到分类模糊的案例时，记录到 `.agents/notes/proposed/process/yyyy-mm-dd-classification-edge-cases.md`（日期为首次提出日）
