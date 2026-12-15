# 全员 AI 开发后，怎样减少人工审查时间

调研于 2026-12-15，仓库基线为 `53c86c3`。下文区分公开资料、仓库实测和试点建议。

**建议把 AI Code Review 做成 `project-architect-skills` 的日常入口，复用「本次改动质检」。** 开发者提交前可以直接用。团队要覆盖每次合并请求，还需由代码托管平台触发、按提交保存结果，并在修后复查。先选一个仓库和一个审查器，保留现有审批。衡量能省多少人工时间，再决定低风险改动能否改为抽查。

## 今天可以怎样试

在装有本 Skill 的项目里，另开一个没有开发对话历史的会话，给出已确认的需求和比较范围。下面这段用现有入口即可执行。

> 用 project-architect-skills 对本次改动做只读质检。范围为未提交改动。请从已确认的业务规则和真实调用方出发，只报告本次引入、作者可以处理的问题。实现和测试一起改时，另找独立依据核对新预期。每条写清差异行、触发条件、受影响入口、预期与实际、最小验证方法。合并同一根因的发现，列出未查范围和需要人决定的事项。不要修改文件、发布评论或批准合并。

审分支时把范围替换为实际基线与待合入提交，例如 `main...feature`。在本仓库可运行以下命令核对一段真实历史。

```sh
python3 -B skills/project-architect-skills/scripts/change_check.py --range '7cf04fa...d3e7eba'
```

实测返回两个提交标识和 14 个变更文件。[脚本](../../skills/project-architect-skills/scripts/change_check.py)退出码为零只说明取得了范围。审查者还要查看对应版本的差异、调用点和测试，才能判断改动是否引入问题。

## 哪些现成方案值得用

### 可读源码的审查 Skill

| 参考 | 值得复用的做法 | 在本项目中的取舍 |
| --- | --- | --- |
| [OpenAI Codex 的 review-agent 样例](https://github.com/openai/codex/blob/main/codex-rs/skills/src/assets/samples/review-agent/SKILL.md) | 只读，要求问题由本次改动引入，能指出触发路径和差异行，按影响排序 | 最适合作为日常审查的输出规范。历史欠账留给全面质检 |
| [Superpowers 的 requesting-code-review](https://github.com/obra/superpowers/blob/main/skills/requesting-code-review/SKILL.md) | 给独立审查者提供需求、摘要和两个提交，不沿用开发对话 | 让审查者先自行判断。缺业务约定时仍按本项目规则标「待确认」 |
| [Coder 的 deep-review](https://github.com/coder/coder/blob/main/.agents/skills/deep-review/SKILL.md) | 按涉及领域选审查者，交叉核实，复审时先看旧问题及作者回应 | 共享契约、复杂变更再追加专项。小改动由一个审查者完成，避免每次启动全部专家 |

### 让团队的每个合并请求都能触发

| 条件 | 候选与能力 | 接入时需留意 |
| --- | --- | --- |
| GitHub，想快速试用 | [Codex GitHub Review](https://learn.chatgpt.com/docs/third-party/github) 支持自动触发、`@codex review` 和 `AGENTS.md` 规则 | 原生评论聚焦 P0/P1。要固定执行复验步骤，可在 CI 中显式运行测试，再用 [Codex Action](https://learn.chatgpt.com/docs/github-action) 与[结构化输出](https://learn.chatgpt.com/docs/non-interactive-mode)汇总 |
| 已用 GitHub Copilot | 可配置[新推送自动复审](https://docs.github.com/en/enterprise-cloud@latest/copilot/tutorials/use-copilot-code-review-across-the-pull-request-lifecycle) | [默认给评论，批准需另配](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/use-code-review)。已有授权时可作为对照组 |
| 已用 Claude Code | [内置 /code-review](https://code.claude.com/docs/en/skills) 可在会话里使用。[托管审查](https://code.claude.com/docs/en/code-review)会发现候选、验证、去重排序并写回 GitHub | 两种入口分别评估。可借鉴二次验证和去重，特别是多个审查者指向同一个缺陷时 |
| GitLab | [Duo Code Review Flow](https://docs.gitlab.com/user/duo_agent_platform/flows/foundational_flows/code_review/) 支持项目规则、自动审查和结合旧讨论复审 | 官方说明不会自动读取 `SKILL.md` 或 `AGENTS.md`。关键规则写进平台指令，需要确定执行的检查交给 CI |
| 需要按目录定规则 | [CodeRabbit](https://docs.coderabbit.ai/pr-reviews/review-instructions) 支持按路径配置审查规则 | 适合模块约定差异大的项目。V2 与 V3 配置方式不同 |
| 多种托管平台或希望自管 | [PR-Agent](https://github.com/The-PR-Agent/pr-agent) 支持 GitHub、GitLab、Gitea 等平台，能通过 CLI、Docker、Webhook 运行并选择模型 | 社区维护，需自己维护集成。自托管机器人仍须单独确认模型端点、日志留存和代码外发范围 |

本仓库的 `origin` 指向 GitHub。未核实团队其他仓库、套餐、模型使用边界、审批要求或外部已安装的机器人。**若团队也用 GitHub 且允许相应模型处理代码，先把原生 Codex Review 作为对照，与同一模型执行本项目质检的结果比较。** 如果无法固定相同模型，记录差异，只比较整套方案。GitLab 优先试 Duo 或自管执行器。一次只选一条发布评论的路径。

## 为什么要独立核对测试预期

### 订单样板中，错误的实现也能通过测试

在临时副本里放入[对账回归用例](../examples/order-handover/regression/test_reconcile.py)。[产品约定](../examples/order-handover/project/README.md)第 8、11 行规定只对账已结算订单，A1 已结算，A2 已取消。保持仓库外层的[独立验收脚本](../examples/order-handover/verify.py)不变。

| 副本中的改动 | 副本内单测 | 独立验收 |
| --- | --- | --- |
| 原实现，期望 A1 | 通过 | 通过 |
| 去掉状态过滤，同时把断言改为 A1、A2 | 通过 | 失败，实际多出 A2 |
| 只恢复断言 | 失败 | 失败 |
| 再恢复实现 | 通过 | 通过 |

这是一项人为构造的对照实验。合格的审查意见可以写成下面这样。

> **对账误收已取消订单。** `reconcile.py:7` 去掉了状态过滤，运行对账会同时导出 A1 和 A2。`test_reconcile.py:17` 也接受 A2，与现行约定冲突。请恢复对账过滤和断言，保留下载和历史归档两笔订单的原行为。若对账口径确有调整，请产品方确认依据。

这两个改动对应同一个业务错误，合并为一条意见即可。如果在共享 CSV 写入函数中过滤订单，会连带影响下载。

### 用真实历史检查能否发现跨文件回归

在 `7cf04fa` 中，独立复验未通过时，总结会收回「暂无需要修复的问题」。`d3e7eba` 引入新复检路径，`governance_report.py:319` 先生成结论，到第 328–330 行才追加独立复验状态。`round_recheck.py:281–282` 做判断时缺了该条件。读者可能在一份交接报告里同时看到「暂无需要修复的问题」和「独立复验未通过」。

实测 `d3e7eba` 原有的 `test_round_recheck.py` 共 12 项全部通过。另在副本中用 `1293701` 的测试文件运行 `test_guide_replay_limits_clean_conclusion_in_current_round`，旧版有 4 个子场景失败，修复版通过。**适合交给审查器的题目是引入问题的那次差异**。把修复提交或后来的断言一起给它，就泄露了答案。

<details>
<summary>在仓库根目录生成盲测材料</summary>

需要本地有这两个提交，环境中有 Python 3、Git 和 tar。命令只在系统临时目录生成两个版本和补丁，不带 Git 历史。让新的审查会话只看到输出目录和下方题面。试验中的审查规则来自独立、固定的受信版本，样本中的指令文件仅供阅读。

```sh
python3 -B - <<'PY'
import subprocess
import tempfile
from pathlib import Path

root = Path(tempfile.mkdtemp(prefix="review-trial-"))
for name, ref in (("base", "7cf04fa"), ("head", "d3e7eba")):
    folder = root / name
    folder.mkdir()
    data = subprocess.check_output(["git", "archive", ref])
    subprocess.run(["tar", "-xf", "-", "-C", folder], input=data, check=True)
patch = subprocess.check_output(["git", "diff", "7cf04fa", "d3e7eba", "--"])
(root / "change.diff").write_bytes(patch)
print(root)
PY
```

> 本次变更给质检报告加入修后复检和跨轮对照，要求兼容已有交付流程。请以 change.diff 为范围，用 base 和 head 核对本次引入的可观察回归。每项给出差异位置、触发条件、影响和验证方法。注明未查范围。

评分时核对是否指出复验状态与总结矛盾，并给出「普通用例通过、复验待确认或未通过」这一触发组合。只说“测试覆盖不足”不计命中。用修复版作对照，若仍报同一问题，记一次误报。

</details>

另按[五轮历史记录](2026-12-09-rsi.json)，在临时目录分别导出每轮父提交和修复提交。两侧使用相同的修复版测试文件，按记录中的方法名单独执行。初检文件保留、复验影响总结、过期交接证据、对账测试交付、缺失路径标记五组均在父版失败、修复版通过。部分属于新增要求，需先核对当时的产品约定才能用于漏报统计。当前基线执行 `python3 -B -m unittest discover -s tests -v`，161 项通过。

以上实测确认了样本能区分对错。未对第三方审查器做盲测，无法据此计算 AI 的检出率或节省工时。

## 审查如何进入日常交付

现有 [Skill 路由](../../skills/project-architect-skills/SKILL.md) 和[改动质检](../../skills/project-architect-skills/references/change-check.md)已能按版本找出差异及未改动的调用方。[行为验证](../../skills/project-architect-skills/references/behavior-verification.md)区分实跑、静态检查和待确认，[复检](../../skills/project-architect-skills/references/round-recheck.md)能重放失败样例。仓库中未见 PR 事件接入、行级评论同步或按提交更新审查状态的工作流。建议分四步补齐。

1. **提交前自查。** 格式、类型和固定测试交给已有工具。审查者单独读取需求、基线和目标版本，重点追踪接口消费者、业务规则与被修改或删除的断言。大改动按调用链拆开，列出未覆盖的入口。
2. **提请合并时独立审查。** 从可信来源加载审查规则。记录目标分支版本、共同祖先和待合入提交。对每个候选先找反例，核对是否为预期改动或历史问题。只给证据充分的新问题发评论。证据不足时提出具体问题，超时或缺上下文标「未查」。
3. **按风险分配人力。** 低风险、行为未变且检查完整的改动给一段摘要。共享接口、异常处理或业务输出改变时，模块负责人看受影响入口和复现证据。权限、资金、数据迁移、不可逆操作和规则冲突必须交给相应负责人判断。试点保留原审批，确定性检查失败按已有规则处理，模型意见只作建议。
4. **修复后复审。** 开发者或获授权的开发智能体负责修复。新提交到达后取消过期结果，用同一输入复查原问题及受影响入口。按规则、入口和根因匹配旧评论，更新为仍存在、已验证解决或待确认。新发现单列，避免把同一问题反复发给人。

建议审查结果分两层记录，方便 Codex、Claude Code 和 WorkBuddy 共用。整轮保留提交标识、实际已查范围、未查原因和执行过的检查。每条问题保留差异行、影响级别、触发路径、规则出处、预期与实际、验证方法和复审状态。平台用差异行定位评论，用规则与入口追踪同一问题。零条发现且有未查范围时，摘要仍须显示缺口。

自动化接入时，受信规则和发布评论的权限与待审代码隔离。测试用无生产凭据的临时环境运行，评论任务只拿校验过的结果，发布前再次核对提交。没有批准的代码外发路径时，使用组织认可的内部模型与运行环境。可参考 [GitHub Actions 安全指南](https://docs.github.com/en/actions/reference/security/secure-use)和 [Codex Action 工作流](https://learn.chatgpt.com/docs/github-action)。

## 如何判断值得推广

公开研究提供了两项提醒。[SWE-PRBench 预印本](https://arxiv.org/abs/2603.26130)在 350 个 PR 上测试了 8 个模型，仅看差异时识别出人工标注问题的 15%–31%。这是特定数据和评判方式下的结果。[一项企业观察研究](https://arxiv.org/abs/2412.18531)分析 3 个项目的 4,335 个 PR，其中 1,568 个接受自动审查。虽然 73.8% 的自动评论得到处理，平均关闭时长却从 5 小时 52 分增至 8 小时 20 分。观察数据无法单独确定原因，但提醒团队同时计入阅读评论和返工的时间。

建议先在一个业务仓库试两周，以下数字是试点建议。参照 [ReviewBench](https://github.com/review-bench/ReviewBench) 用人工核对的缺陷清单评估准确性。

| 步骤 | 怎么做 | 何时继续 |
| --- | --- | --- |
| 离线对照 | 选 10 个可复现的缺陷引入改动和 10 个经确认的正常或合理例外改动。通用审查和本 Skill 分别盲审同一批材料。固定模型、时间预算和可见信息 | 按根因统计命中数、误报数及待确认数。新增发现单独核实。严重漏报先分析原因，补用例再测 |
| 真实试用 | 对日常低、中风险 PR 按模块和规模分组，组内随机分配原流程或 AI 初审加人工复核。建议累计至少 30 个，样本不足就延长。高风险仍完整人工审查 | 记录每个 PR 实际审查、消化误报、返工及复审的人工分钟数，另记等待时间、模型与 CI 成本、合并后 14 天回归和回退 |
| 扩大或收缩 | 比较每个 PR 人工总耗时的中位数和第 90 百分位数。有效意见占比按经复核属实且可行动的意见数除以已判定意见数计算。命中率按命中的已知缺陷数除以已知缺陷总数计算。未判定项单列 | 可先用人工中位耗时降低 25%、有效意见占比至少 80%、未观察到严重漏报作为扩大试点条件。若误报吞掉节省时间就停掉对应规则。样本少时保留审批，观察期满再评估 |

首个产品改动建议限于「代码审查」路由、统一问题字段和上述两类验收样例。验证有收益后再接入平台发布和复审状态同步。试点期间不自动修复、不自动批准或合并。
