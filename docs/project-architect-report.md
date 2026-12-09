<!-- project-architect-skills sha256=05ab13525286a17d0f0ae190aa04de866da3008489a8769be780f43ca1d7f358 -->

# 项目治理报告

最终工作区复检（双语 README、订单交接演练与上轮导读、工程交接报告入口及其共用章节、工程交接 Skill 安装入口及样板交付目录、工程交接与报告渲染、订单样板的工程交接、维护导读与报告）。已修复 5 项，暂缓 1 项。

| 入口 | 问题或用例 | 当前状态 | 来源 | 实测 |
| --- | --- | --- | --- | --- |
| 订单样板的工程交接、维护导读与报告 | 收尾保留初检文件 | 已修复 | 本轮 | 初检　漏签 reconcile.py 后，实际对账已输出 A2，报告仍允许判为已修复。收尾　收尾漏签文件或改用文字标识时拒绝当前交付；在原清单上增加 archive.py 时正常生成状态。 |
| 工程交接与报告渲染 | 独立复验限制总体结论 | 已修复 | 本轮 | 初检　带 inspection 的摘要同时宣告暂无问题和独立复验未通过。收尾　初检和收尾遇到未通过或待确认的独立复验都显示实际原因，不给出全部无问题的结论。 |
| 订单样板的工程交接、维护导读与报告 | 独立交接识别过期观察 | 已修复 | 本轮 | 初检　把订单筛选改反后，独立交接仍输出原先的“通过”。收尾　当前交接和发布拒绝过期签名，历史报告可以读回，省略签名的原有记录仍可使用。 |
| 双语 README、订单交接演练与上轮导读 | 接手副本可补对账回归 | 已修复 | 本轮 | 初检　参与者基线为 0 项；此前可查到建议和观察员脚本，缺少可交给接手者实跑的回归示例。收尾　复制用例后常规测试发现 1 项；反转筛选或取消筛选都因 A2 进入结果而失败。 |
| 双语 README、订单交接演练与上轮导读 | 签名清单明确缺失路径 | 已修复 | 本轮 | 初检　原交接说明未标示签名中的缺失路径。第三轮签名样例出现后，独立接手者把 test_reconcile.py 读作漏发文件。收尾　当前说明明确 test_reconcile.py 核实时缺失，创建该文件会令旧签名失效。查历史时仅显示当时签名范围。 |
| 工程交接报告入口及其共用章节 | 定位交接章节的两个消费者 | 暂缓 | 本轮 | 现行产品图显示两种使用路径。实现图位于历史 v0.3，未显示单独交接和完整报告如何共用 handoff_section。 |

现有报告缺少可比较的上轮记录，本轮建立基线。

## 初检结果

| 质检项 | 是否通过 | 说明 |
| --- | --- | --- |
| 必要文档 | ❌ 未通过 | 旧导读引用观察员脚本；双语 README 能到达现行样例。 入口　双语 README、订单交接演练与上轮导读 |
| 架构图 | ❌ 未通过 | 现行产品图显示两种使用路径。实现图位于历史 v0.3，未显示单独交接和完整报告如何共用 handoff_section。 入口　工程交接报告入口及其共用章节 |
| 目录结构 | ✅ 通过 | 四个宿主目录均可交付相同 Skill。 入口　工程交接 Skill 安装入口及样板交付目录 |
| 代码异味 | ❌ 未通过 | 新旧摘要的复验分支曾输出冲突结论。 入口　工程交接与报告渲染 |
| 行为验证 | ❌ 未通过 | 签名范围和独立交接记录都能重现错误通过。 入口　订单样板的工程交接、维护导读与报告 |

## 2026-12-09 RSI 五轮评估

从 fd39d29 的 151 项全量测试通过开始。所选范围为双语 README、订单交接、四个安装入口、交接图，以及取证与报告脚本。上份报告没有机器可读的复检用例。订单基线仍是下载与归档含 A1、A2，对账仅含 A1。

| 轮次 | 改前可复现的问题 | 采纳后的结果 |
| --- | --- | --- |
| 1 | 漏签对账文件后还能保存“已修复” | 修后验收须覆盖初检文件，可追加新的调用方 |
| 2 | 导读复验失败时总体摘要仍宣告无问题 | 待确认和失败原因在初检、收尾均可见 |
| 3 | 改反筛选后仍能交付旧的“通过” | 独立交接可绑定取证版本，过期记录拒绝作为当前结果发布 |
| 4 | 接手者只能手测或借用交付目录外的观察员工具 | 可选用例能被 unittest 发现，能拦截 A2，原始教学基线仍可复现 |
| 5 | 新接手者把缺失的测试文件当成漏发文件 | 当前交接说明标出缺失路径，接手者复核后确认歧义消除 |

每轮在隔离副本对同一条固定用例做改前、改后各两次回放，五条均是改前两次失败、改后两次通过。五轮共存后，又在原始源码和交付源码各重放五条用例。最终全量 156 项通过，无跳过。回执中保留命令、耗时、退出码、实际输出及冻结用例的哈希。[逐轮执行回执](evaluations/2026-12-09-rsi.json)

### 独立接手结果

新上下文只拿到订单目录和交接说明，任务是为下载和对账追加 state 列。仅修改共享写出函数，下载实测为 A1/settled、A2/cancelled，对账仅为 A1/settled，归档与改前逐字节相同。观察员另行解析了三份 CSV。接手者指出的文件清单歧义触发了第五轮。接手者是一个独立 Agent，真人完成率和定位用时仍待测量。

### 后续方向与验收顺序

1. 先做已有方案里的五人交叉试点。记录首次正确定位时间、是否通过三个入口、能否解释调用关系。按既定口径比较启用和未启用 Skill 的结果，再决定优先改哪段导读。[试点操作与指标](examples/order-handover/README.md#真人试点)
2. 选择一个有持久数据的真实原型，事先约定使用角色、运行环境和恢复预期。让新接手者复现一次主要操作和一次恢复，分别登记已验证的边界与卡点。此轮的本地 CSV 样板没有验证这些条件。
3. 下次修改报告章节时补一张现行实现图，标出独立交接、完整报告、共用渲染函数与发布校验。用两个 CLI 的集成用例核对连线。三种宿主的完整会话验收优先覆盖团队实际使用的工具，本次安装测试覆盖的是项目目录与 CLI。

## 治理计划

本轮选定 5 项检查范围，完整核对 5 项。

| 检查项 | 模块或入口 | 核对情况 | 原因 |
| --- | --- | --- | --- |
| 必要文档 | 双语 README、订单交接演练与上轮导读 | 已查 |  |
| 架构图 | 工程交接报告入口及其共用章节 | 已查 |  |
| 目录结构 | 工程交接 Skill 安装入口及样板交付目录 | 已查 |  |
| 代码异味 | 工程交接与报告渲染 | 已查 |  |
| 行为验证 | 订单样板的工程交接、维护导读与报告 | 已查 |  |

本轮按以下顺序执行 5 项。

### 1. 收尾保留初检文件

- **优先理由**　漏签 reconcile.py 后，实际对账已输出 A2，报告仍允许判为已修复。
- **维护影响**　收尾漏签文件或改用文字标识时拒绝当前交付；在原清单上增加 archive.py 时正常生成状态。
- **核对依据**　skills/project-architect-skills/scripts/round_recheck.py
- **目标与范围**　skills/project-architect-skills/scripts/round_recheck.py
- **改前基线**　漏签 reconcile.py 后，实际对账已输出 A2，报告仍允许判为已修复。
- **执行步骤**　收尾校验沿用或扩展初检文件清单，保留历史报告的查看入口。
- **验收方法**　python3 -B -m unittest discover -s tests -p test_round_recheck.py -k final_snapshot_keeps
- **回退办法**　恢复本轮涉及的源码、说明和对应测试；改前版本 fd39d29。

### 2. 独立复验限制总体结论

- **优先理由**　带 inspection 的摘要同时宣告暂无问题和独立复验未通过。
- **维护影响**　初检和收尾遇到未通过或待确认的独立复验都显示实际原因，不给出全部无问题的结论。
- **核对依据**　skills/project-architect-skills/scripts/governance_report.py
- **目标与范围**　skills/project-architect-skills/scripts/governance_report.py
- **改前基线**　带 inspection 的摘要同时宣告暂无问题和独立复验未通过。
- **执行步骤**　在生成当轮摘要时使用已核对的独立复验状态。
- **验收方法**　python3 -B -m unittest discover -s tests -p test_round_recheck.py -k guide_replay_limits
- **回退办法**　恢复本轮涉及的源码、说明和对应测试；改前版本 e3cb2a0。

### 3. 独立交接识别过期观察

- **优先理由**　把订单筛选改反后，独立交接仍输出原先的“通过”。
- **维护影响**　当前交接和发布拒绝过期签名，历史报告可以读回，省略签名的原有记录仍可使用。
- **核对依据**　skills/project-architect-skills/scripts/engineering_handoff.py
- **目标与范围**　skills/project-architect-skills/scripts/engineering_handoff.py
- **改前基线**　把订单筛选改反后，独立交接仍输出原先的“通过”。
- **执行步骤**　允许在 handoff.snapshot 记录取证时的文件清单与内容签名。
- **验收方法**　python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k signed_handoff
- **回退办法**　恢复本轮涉及的源码、说明和对应测试；改前版本 1293701。

### 4. 接手副本可补对账回归

- **优先理由**　参与者基线为 0 项；此前可查到建议和观察员脚本，缺少可交给接手者实跑的回归示例。
- **维护影响**　复制用例后常规测试发现 1 项；反转筛选或取消筛选都因 A2 进入结果而失败。
- **核对依据**　docs/examples/order-handover/README.md
- **目标与范围**　docs/examples/order-handover/README.md
- **改前基线**　参与者基线为 0 项；此前可查到建议和观察员脚本，缺少可交给接手者实跑的回归示例。
- **执行步骤**　在观察员目录提供可单独复制的用例，并说明如何在接手副本验证红绿结果。
- **验收方法**　python3 -B -m unittest discover -s tests -p test_order_handover.py -k recipient_regression
- **回退办法**　恢复本轮涉及的源码、说明和对应测试；改前版本 3c33b4f。

### 5. 签名清单明确缺失路径

- **优先理由**　原交接说明未标示签名中的缺失路径。第三轮签名样例出现后，独立接手者把 test_reconcile.py 读作漏发文件。
- **维护影响**　当前说明明确 test_reconcile.py 核实时缺失，创建该文件会令旧签名失效。查历史时仅显示当时签名范围。
- **核对依据**　skills/project-architect-skills/scripts/engineering_handoff.py
- **目标与范围**　skills/project-architect-skills/scripts/engineering_handoff.py
- **改前基线**　原交接说明未标示签名中的缺失路径。第三轮签名样例出现后，独立接手者把 test_reconcile.py 读作漏发文件。
- **执行步骤**　在已复算签名的交接说明中区分存在和缺失的路径。
- **验收方法**　python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k handoff_marks_absent
- **回退办法**　恢复本轮涉及的源码、说明和对应测试；改前版本 9590e6c。

### 未纳入本轮执行

| 发现 | 状态 | 原因 | 维护影响 | 核对依据 |
| --- | --- | --- | --- | --- |
| 定位交接章节的两个消费者 | 暂缓 | 当前可通过贡献指南与组合报告用例定位。下次修改此模块时补当前实现图。 | 只看图追踪依赖时容易漏验完整报告。 | docs/project-architect-skills-PRD-v0.4.md、skills/project-architect-skills/scripts/governance_report.py |

## 执行复核

### 1. 收尾保留初检文件

**结果**　通过

**实际改动**　收尾校验沿用或扩展初检文件清单，保留历史报告的查看入口。

| 验收 | 实际操作 | 预期 | 观察结果 | 结论 |
| --- | --- | --- | --- | --- |
| 结构 | 核对调用位置及对应测试 | skills/project-architect-skills/scripts/round_recheck.py | 收尾校验沿用或扩展初检文件清单，保留历史报告的查看入口。 | 通过 |
| 行为 | python3 -B -m unittest discover -s tests -p test_round_recheck.py -k final_snapshot_keeps | 收尾漏签文件或改用文字标识时拒绝当前交付；在原清单上增加 archive.py 时正常生成状态。 | 两次改前回放均失败，两次改后回放均通过。 | 通过 |

### 2. 独立复验限制总体结论

**结果**　通过

**实际改动**　在生成当轮摘要时使用已核对的独立复验状态。

| 验收 | 实际操作 | 预期 | 观察结果 | 结论 |
| --- | --- | --- | --- | --- |
| 结构 | 核对调用位置及对应测试 | skills/project-architect-skills/scripts/governance_report.py | 在生成当轮摘要时使用已核对的独立复验状态。 | 通过 |
| 行为 | python3 -B -m unittest discover -s tests -p test_round_recheck.py -k guide_replay_limits | 初检和收尾遇到未通过或待确认的独立复验都显示实际原因，不给出全部无问题的结论。 | 两次改前回放均失败，两次改后回放均通过。 | 通过 |

### 3. 独立交接识别过期观察

**结果**　通过

**实际改动**　允许在 handoff.snapshot 记录取证时的文件清单与内容签名。

| 验收 | 实际操作 | 预期 | 观察结果 | 结论 |
| --- | --- | --- | --- | --- |
| 结构 | 核对调用位置及对应测试 | skills/project-architect-skills/scripts/engineering_handoff.py | 允许在 handoff.snapshot 记录取证时的文件清单与内容签名。 | 通过 |
| 行为 | python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k signed_handoff | 当前交接和发布拒绝过期签名，历史报告可以读回，省略签名的原有记录仍可使用。 | 两次改前回放均失败，两次改后回放均通过。 | 通过 |

### 4. 接手副本可补对账回归

**结果**　通过

**实际改动**　在观察员目录提供可单独复制的用例，并说明如何在接手副本验证红绿结果。

| 验收 | 实际操作 | 预期 | 观察结果 | 结论 |
| --- | --- | --- | --- | --- |
| 交接 | python3 -B -m unittest discover -s tests -p test_order_handover.py -k recipient_regression | 复制用例后常规测试发现 1 项；反转筛选或取消筛选都因 A2 进入结果而失败。 | 使用新副本完成 0 项、1 项通过、两种错误退出 1 的对照。 | 通过 |

### 5. 签名清单明确缺失路径

**结果**　通过

**实际改动**　在已复算签名的交接说明中区分存在和缺失的路径。

| 验收 | 实际操作 | 预期 | 观察结果 | 结论 |
| --- | --- | --- | --- | --- |
| 结构 | 核对调用位置及对应测试 | skills/project-architect-skills/scripts/engineering_handoff.py | 在已复算签名的交接说明中区分存在和缺失的路径。 | 通过 |
| 行为 | python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k handoff_marks_absent | 当前说明明确 test_reconcile.py 核实时缺失，创建该文件会令旧签名失效。查历史时仅显示当时签名范围。 | 两次改前回放均失败，两次改后回放均通过。 | 通过 |

## 维护导读

### 调整工程交接说明或取证版本校验

- **当前入口**　skills/project-architect-skills/scripts/engineering_handoff.py::handoff_section
- **受影响的调用方**　governance_report.py 的 --handoff 交付独立说明，--write 在完整报告中复用该章节。直接输出完整报告可查看历史记录。
- **核对依据**　skills/project-architect-skills/scripts/governance_report.py、tests/test_engineering_handoff.py

自查步骤

1. python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -v
2. python3 -B -m unittest discover -s tests -p test_round_recheck.py -v

### 在接手的订单项目中修改当前 CSV 格式

- **当前入口**　docs/examples/order-handover/project/order_csv.py::write_orders
- **受影响的调用方**　下载与对账共用 write_orders，历史归档独立写出。
- **核对依据**　docs/examples/order-handover/project/orders.py、docs/examples/order-handover/project/reconcile.py、docs/examples/order-handover/project/archive.py

自查步骤

1. 在接手副本根目录分别运行以下命令。下载应有 A1、A2，对账仅有 A1，归档表头保持 order_id,customer,amount。

**步骤 2**

~~~
python3 -B orders.py
python3 -B reconcile.py
python3 -B archive.py
~~~


## 本轮复检依据

初检工作区　sha256:2f4ce59bc3e75133c69400907e1bf28e9f15ae98d38d7ae0021eb2c6e269d2ea

交付工作区　sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0

交付版本核对文件　docs/diagrams/engineering-handoff.drawio、docs/examples/order-handover/README.md、docs/examples/order-handover/handoff.json、docs/examples/order-handover/project/README.md、docs/examples/order-handover/project/archive.py、docs/examples/order-handover/project/order_csv.py、docs/examples/order-handover/project/orders.py、docs/examples/order-handover/project/reconcile.py、docs/examples/order-handover/regression/test_reconcile.py、docs/examples/order-handover/verify.py、docs/project-architect-skills-PRD-v0.4.md、skills/project-architect-skills/scripts/engineering_handoff.py、skills/project-architect-skills/scripts/governance_plan.py、skills/project-architect-skills/scripts/governance_report.py、skills/project-architect-skills/scripts/plan_evidence.py、skills/project-architect-skills/scripts/report_fields.py、skills/project-architect-skills/scripts/report_publication.py、skills/project-architect-skills/scripts/round_recheck.py、tests/test_engineering_handoff.py、tests/test_order_handover.py、tests/test_round_recheck.py

**收尾保留初检文件**　python3 -B -m unittest discover -s tests -p test_round_recheck.py -k final_snapshot_keeps

预期　收尾漏签文件或改用文字标识时拒绝当前交付；在原清单上增加 archive.py 时正常生成状态。

实测　收尾漏签文件或改用文字标识时拒绝当前交付；在原清单上增加 archive.py 时正常生成状态。

**独立复验限制总体结论**　python3 -B -m unittest discover -s tests -p test_round_recheck.py -k guide_replay_limits

预期　初检和收尾遇到未通过或待确认的独立复验都显示实际原因，不给出全部无问题的结论。

实测　初检和收尾遇到未通过或待确认的独立复验都显示实际原因，不给出全部无问题的结论。

**独立交接识别过期观察**　python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k signed_handoff

预期　当前交接和发布拒绝过期签名，历史报告可以读回，省略签名的原有记录仍可使用。

实测　当前交接和发布拒绝过期签名，历史报告可以读回，省略签名的原有记录仍可使用。

**接手副本可补对账回归**　python3 -B -m unittest discover -s tests -p test_order_handover.py -k recipient_regression

预期　复制用例后常规测试发现 1 项；反转筛选或取消筛选都因 A2 进入结果而失败。

实测　复制用例后常规测试发现 1 项；反转筛选或取消筛选都因 A2 进入结果而失败。

**签名清单明确缺失路径**　python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k handoff_marks_absent

预期　当前说明明确 test_reconcile.py 核实时缺失，创建该文件会令旧签名失效。查历史时仅显示当时签名范围。

实测　当前说明明确 test_reconcile.py 核实时缺失，创建该文件会令旧签名失效。查历史时仅显示当时签名范围。

**定位交接章节的两个消费者**　从 v0.4 PRD 的交接图对照 governance_report.py 的两处 handoff_section 调用。

预期　维护者能从当前实现图识别两处消费者。

实测　现行产品图显示两种使用路径。实现图位于历史 v0.3，未显示单独交接和完整报告如何共用 handoff_section。

**四个安装入口生成相同交接说明**　分别从四种技能目录复制安装，并从同一订单项目运行 --handoff。

预期　四份输出与源码入口逐字相同。

实测　四份均相同。

<!-- project-architect-recheck-v1 {"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0","initial_workspace":"sha256:2f4ce59bc3e75133c69400907e1bf28e9f15ae98d38d7ae0021eb2c6e269d2ea","coverage":{"selected":[{"check":"必要文档","unit":"双语 README、订单交接演练与上轮导读"},{"check":"架构图","unit":"工程交接报告入口及其共用章节"},{"check":"目录结构","unit":"工程交接 Skill 安装入口及样板交付目录"},{"check":"代码异味","unit":"工程交接与报告渲染"},{"check":"行为验证","unit":"订单样板的工程交接、维护导读与报告"}],"results":[{"check":"必要文档","unit":"双语 README、订单交接演练与上轮导读","status":"已查","verdict":"通过"},{"check":"架构图","unit":"工程交接报告入口及其共用章节","status":"已查","verdict":"未通过"},{"check":"目录结构","unit":"工程交接 Skill 安装入口及样板交付目录","status":"已查","verdict":"通过"},{"check":"代码异味","unit":"工程交接与报告渲染","status":"已查","verdict":"通过"},{"check":"行为验证","unit":"订单样板的工程交接、维护导读与报告","status":"已查","verdict":"通过"}]},"cases":[{"target":"收尾保留初检文件","check":"行为验证","unit":"订单样板的工程交接、维护导读与报告","operation":"python3 -B -m unittest discover -s tests -p test_round_recheck.py -k final_snapshot_keeps","expected":"收尾漏签文件或改用文字标识时拒绝当前交付；在原清单上增加 archive.py 时正常生成状态。","result":"通过","observed":"收尾漏签文件或改用文字标识时拒绝当前交付；在原清单上增加 archive.py 时正常生成状态。","decision":"已修复","fixed":true,"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0"},{"target":"独立复验限制总体结论","check":"代码异味","unit":"工程交接与报告渲染","operation":"python3 -B -m unittest discover -s tests -p test_round_recheck.py -k guide_replay_limits","expected":"初检和收尾遇到未通过或待确认的独立复验都显示实际原因，不给出全部无问题的结论。","result":"通过","observed":"初检和收尾遇到未通过或待确认的独立复验都显示实际原因，不给出全部无问题的结论。","decision":"已修复","fixed":true,"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0"},{"target":"独立交接识别过期观察","check":"行为验证","unit":"订单样板的工程交接、维护导读与报告","operation":"python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k signed_handoff","expected":"当前交接和发布拒绝过期签名，历史报告可以读回，省略签名的原有记录仍可使用。","result":"通过","observed":"当前交接和发布拒绝过期签名，历史报告可以读回，省略签名的原有记录仍可使用。","decision":"已修复","fixed":true,"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0"},{"target":"接手副本可补对账回归","check":"必要文档","unit":"双语 README、订单交接演练与上轮导读","operation":"python3 -B -m unittest discover -s tests -p test_order_handover.py -k recipient_regression","expected":"复制用例后常规测试发现 1 项；反转筛选或取消筛选都因 A2 进入结果而失败。","result":"通过","observed":"复制用例后常规测试发现 1 项；反转筛选或取消筛选都因 A2 进入结果而失败。","decision":"已修复","fixed":true,"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0"},{"target":"签名清单明确缺失路径","check":"必要文档","unit":"双语 README、订单交接演练与上轮导读","operation":"python3 -B -m unittest discover -s tests -p test_engineering_handoff.py -k handoff_marks_absent","expected":"当前说明明确 test_reconcile.py 核实时缺失，创建该文件会令旧签名失效。查历史时仅显示当时签名范围。","result":"通过","observed":"当前说明明确 test_reconcile.py 核实时缺失，创建该文件会令旧签名失效。查历史时仅显示当时签名范围。","decision":"已修复","fixed":true,"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0"},{"target":"定位交接章节的两个消费者","check":"架构图","unit":"工程交接报告入口及其共用章节","operation":"从 v0.4 PRD 的交接图对照 governance_report.py 的两处 handoff_section 调用。","expected":"维护者能从当前实现图识别两处消费者。","result":"未通过","observed":"现行产品图显示两种使用路径。实现图位于历史 v0.3，未显示单独交接和完整报告如何共用 handoff_section。","decision":"暂缓","fixed":false,"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0","deferred":true},{"target":"四个安装入口生成相同交接说明","check":"目录结构","unit":"工程交接 Skill 安装入口及样板交付目录","operation":"分别从四种技能目录复制安装，并从同一订单项目运行 \u002d\u002dhandoff。","expected":"四份输出与源码入口逐字相同。","result":"通过","observed":"四份均相同。","decision":"通过","fixed":false,"workspace":"sha256:4644e763a0d2aeaebcf7f1b1e476e35a5e6f191dbb390dfe575a9f576a1243f0"}],"files":["docs/diagrams/engineering-handoff.drawio","docs/examples/order-handover/README.md","docs/examples/order-handover/handoff.json","docs/examples/order-handover/project/README.md","docs/examples/order-handover/project/archive.py","docs/examples/order-handover/project/order_csv.py","docs/examples/order-handover/project/orders.py","docs/examples/order-handover/project/reconcile.py","docs/examples/order-handover/regression/test_reconcile.py","docs/examples/order-handover/verify.py","docs/project-architect-skills-PRD-v0.4.md","skills/project-architect-skills/scripts/engineering_handoff.py","skills/project-architect-skills/scripts/governance_plan.py","skills/project-architect-skills/scripts/governance_report.py","skills/project-architect-skills/scripts/plan_evidence.py","skills/project-architect-skills/scripts/report_fields.py","skills/project-architect-skills/scripts/report_publication.py","skills/project-architect-skills/scripts/round_recheck.py","tests/test_engineering_handoff.py","tests/test_order_handover.py","tests/test_round_recheck.py"],"initial_coverage":{"selected":[{"check":"必要文档","unit":"双语 README、订单交接演练与上轮导读"},{"check":"架构图","unit":"工程交接报告入口及其共用章节"},{"check":"目录结构","unit":"工程交接 Skill 安装入口及样板交付目录"},{"check":"代码异味","unit":"工程交接与报告渲染"},{"check":"行为验证","unit":"订单样板的工程交接、维护导读与报告"}],"results":[{"check":"必要文档","unit":"双语 README、订单交接演练与上轮导读","status":"已查","verdict":"未通过"},{"check":"架构图","unit":"工程交接报告入口及其共用章节","status":"已查","verdict":"未通过"},{"check":"目录结构","unit":"工程交接 Skill 安装入口及样板交付目录","status":"已查","verdict":"通过"},{"check":"代码异味","unit":"工程交接与报告渲染","status":"已查","verdict":"未通过"},{"check":"行为验证","unit":"订单样板的工程交接、维护导读与报告","status":"已查","verdict":"未通过"}]}} -->
