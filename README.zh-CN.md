# 工程交接与质检 · Project Architect Skills

[![最新版本](https://img.shields.io/github/v/release/cabbage2000-lab/project-architect-skills)](https://github.com/cabbage2000-lab/project-architect-skills/releases/latest)
[![MIT 许可证](https://img.shields.io/badge/License-MIT-blue)](LICENSE)
[![支持 Codex、Claude Code 和 WorkBuddy](https://img.shields.io/badge/Tools-Codex%20%7C%20Claude%20Code%20%7C%20WorkBuddy-0f766e)](#快速开始)

[English](README.md) | **简体中文**

给项目做质检，补齐别人接手时需要的文档。中小公司的产研团队可以在原型交接前检查项目，独自用 AI 做软件的人也可以在提交前查清一次改动会影响哪些功能。

## 快速开始

用 Codex、Claude Code 或 WorkBuddy 打开要检查的项目，把这句话发给助手。

> 请帮我把 project-architect-skills 安装到当前项目，装好后告诉我。项目地址是 https://github.com/cabbage2000-lab/project-architect-skills

安装后，在同一项目新开会话，试一次只读质检。

> 用 project-architect-skills 给这个项目做一次全面质检。同事要接手，哪些地方跑不通？哪些交接说明还缺？请指出对应的文件。

在 Claude Code 中，可以把问题开头的「用 project-architect-skills」换成 `/project-architect-skills`。质检会先给出发现和依据。要改文件时，直接说「把启动步骤补进 README」这样的具体要求即可。

<details>
<summary>按工具查看手动安装路径</summary>

将来源项目中的 `skills/project-architect-skills/` 整个复制到目标项目的技能目录。本仓库通过相对符号链接提供各工具的入口，Git 检出时保留符号链接即可直接试用。

| 工具 | 目标项目中的技能目录 | 新会话中显式调用 |
| --- | --- | --- |
| Codex | `.agents/skills/` | `project-architect-skills` |
| Claude Code | `.claude/skills/` | `/project-architect-skills` |
| WorkBuddy 桌面端 | `.workbuddy/skills/`（macOS 5.11.3 实测） | `用 project-architect-skills 评估当前项目` |

WorkBuddy 使用 `.codebuddy/` 项目级代码开发配置时，复制到 `.codebuddy/skills/`。安装后，从所选目录打开 `project-architect-skills/SKILL.md`，确认旁边有 `agents/`、`references/`、`scripts/` 和 `templates/`。[Claude Code 技能说明](https://code.claude.com/docs/en/skills) · [WorkBuddy 项目配置](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Project#项目级代码开发配置)

</details>

## 使用示例

### 做质检

<a name="产品原型要交给研发了"></a>
<a name="项目越做越大想知道先修哪里"></a>

#### 交接前，查整个项目

> 下周要把原型交给研发。请做一次全面质检，看看新同事在启动、修改或测试时会卡在哪里。先说最影响接手的问题。

<a name="ai-刚改完一处功能准备提交"></a>

#### 提交前，查这次改动

> 我让 AI 改了下载文件的列名。请检查这次改动会影响哪些地方，尤其是读这个文件的功能、对应的测试和使用说明。

### 维护项目编码规范

> 用 project-architect-skills 初始化项目编码规范。我们同时使用 Codex 和 Claude Code。

首次添加和更新前，助手会先[分析项目](skills/project-architect-skills/references/standards-analysis.md)，从实际入口追到共享实现、调用方和测试，核对技术栈与团队约定，再决定哪些规则适用于整个项目、哪些只适用于某个模块。

助手优先复用已有规范，缺少时默认在 `rules/coding-standards.md` 新建精简英文规范。项目使用旧版模板时，输入「更新编码规范」即可补齐 `Principles` 的四条原则、优先级顺序和 `Comments` 注释规则，保留手写约定。

日常开发时无需单独提醒 AI 补注释。规范要求 AI 在公共接口和核心业务方法的定义处说明调用契约，就近解释容易误改的逻辑，交付前检查差异并修正遗漏或过时的注释。源码注释沿用项目语言，没有先例时用中文。执行效果取决于开发工具是否读取并遵循指引，可通过 Code Review 复核。

每份独立生效的项目指引只增加一行引用。`CLAUDE.md` 已引用 `AGENTS.md` 时只维护共享入口。

说「预览编码规范」查看差异，说「更新编码规范」直接维护。可限定到某个模块。「检查编码规范」只读核对正文和引用，「检查这次代码是否符合规范」按目标版本做代码审查。[英文基线](skills/project-architect-skills/templates/coding-standards.md) · [维护流程和命令](skills/project-architect-skills/references/coding-standards.md)

### 维护项目安全规范

> 用 project-architect-skills 初始化项目安全规范。我们同时使用 Codex 和 Claude Code。

助手先[分析项目](skills/project-architect-skills/references/standards-analysis.md)，从可读的源码和测试核实配置如何加载、数据流向哪里、哪些操作会影响真实用户。比如计费任务已有测试替身且团队要求本地测试隔离真实扣款，规范就会写明应使用哪个替身。

安全规范默认新建在 `rules/security-standards.md`，与 `rules/coding-standards.md` 分开维护。助手保留手写安全约定，通过 `AGENTS.md` 或 `CLAUDE.md` 引用。已共享入口时只引用一次。已有规范位于 `docs/` 时，更新会沿用原路径。

例如，排查启动问题时，AI 可以查看普通工程配置和已确认脱敏的 `.env.example`，跳过可能含凭据的 `.env`、`.env.local` 和生产凭据文件。它应使用变量名和占位值，不索取、记录或泄露真实密钥、令牌、密码和私钥。

说「预览安全规范」查看差异，「检查安全规范」只读核对规则和引用，「更新安全规范」补齐缺失条目。这些规则依赖开发工具读取并遵守指引，无法替代文件权限控制。[英文基线](skills/project-architect-skills/templates/security-standards.md) · [维护流程和命令](skills/project-architect-skills/references/security-standards.md)

### 本地代码审查

| 需要检查什么 | 在项目会话中输入 |
| --- | --- |
| 提交前的全部改动 | 用 project-architect-skills 做一次 Code Review，重点看对账规则和回归测试。 |
| 只看将要提交的版本 | 只审查暂存区，确认单独提交是否会影响下载。 |
| 当前或指定分支 | 审查当前分支相对 main 的改动。或审查 feature/order 相对 main 的改动。 |
| 修复是否有效 | 独立复审上次的 P0、P1 问题，重放原样例，说明还有哪些问题未复审。 |

默认只读。每次审查都会看必要注释是否缺失或过时、目录与编码是否符合项目约定、复杂分支能否简化、已有实现能否复用。只报告有具体维护影响的建议。报告将 **缺陷与风险**、**工程质量建议** 和 **待确认事项** 分开，只有缺陷按 P0–P3 分级。比如既有函数已覆盖相同的金额格式化规则时，会指出可复用的位置和验法。

分支审查使用本地共同祖先到目标提交的差异，不切换分支。独立审查使用新的上下文，条件不足时标明普通复核。

同一会话可直接复审。要换会话，首次审查时说「把审查记录保存到仓库外的 `/tmp/orders-review.json`」，新会话说「根据 `/tmp/orders-review.json` 独立复审」。保存时使用新文件名。[审查判据](skills/project-architect-skills/references/code-review.md) · [复审与保存](skills/project-architect-skills/references/code-review-recheck.md) · [20 个本地练习分支](docs/examples/code-review/README.md)

### 补交接文档

#### 不知道缺哪些文档

> 同事第一次接手这个仓库。你照现有说明走一遍，哪里会卡住？先告诉我该补哪份文档、补在哪一节。

<a name="新同事照着-readme-启动了项目却不知道怎么验证"></a>

#### 补启动和测试说明

> 请按 README 从头跑一遍，把需要安装的依赖、启动和测试命令都补进快速开始，写清看到什么结果算成功。

#### 补架构图

> 我想改导出功能。请沿代码画出从请求到生成文件的调用关系，标出涉及的模块，把图放进开发文档。

#### 补部署和运维手册

> 这个服务要交给同事发布。请根据现有配置补一份手册，写清怎么部署、怎么判断服务正常、失败后怎么回退。还没验证过的步骤请标出来。

也可以点名补产品需求、接口与数据格式，或记录一项架构选择的理由。[各类交接文档适用场景](skills/project-architect-skills/references/necessary-documents.md#补文档)

<a name="接手或继续迭代时能拿到什么"></a>
<a name="工程质检怎么做"></a>
<a name="检查什么为什么要检查"></a>

## 怎样读质检报告

订单样板里的下载、对账、归档三个命令都能运行，对账也只导出已结算订单。但在交给研发的目录里运行 `python3 -B -m unittest discover -v`，结果是 `Ran 0 tests`。据此可以先补一条对账测试，确保以后误导出已取消订单时，测试会报错。[复现这份订单样板](docs/examples/order-handover/README.md#看一份可重放的工程交接)

<a name="从质检到修复"></a>

想看依据，可以让助手指出具体命令和文件。修复后说「再检测一次」，助手会重跑上次的用例。缺少资料或运行环境时，相关结论标为「待确认」。[报告状态与交付方式](skills/project-architect-skills/references/execution-and-handover.md#质检摘要) · [再次检测](skills/project-architect-skills/references/round-recheck.md)

<a name="手上只有需求文档准备开工"></a>
<a name="演示跑通了想补一个能发现回归的测试"></a>

## 更多用法

单独调用 Skill 会准备工程交接说明，列出已确认的产品规则、出处和实测结果。可以直接问「研发能接手本地样例了吗？要交给真实用户还缺什么？」。要求保存交接后，新会话可以问「只复检上次缺的对账测试」，查看本次结果和其余待确认项。[工程交接与复检](skills/project-architect-skills/references/engineering-handoff.md)

手上只有需求文档时，可以先让助手拟一份开工方案。需要验收现有功能时，也可以点名补一条回归测试。[根据 PRD 开工](skills/project-architect-skills/references/project-kickoff.md) · [补关键回归用例](skills/project-architect-skills/agents/behavior-verification-expert.md#补关键回归用例)

<details>
<summary>质检分工与流程图</summary>

全面质检覆盖文档、架构、目录、代码质量和关键行为。各项发现从源码、配置、文档或实际运行结果中取证。[专家分工](skills/project-architect-skills/SKILL.md#质检分工与回传) · [产品需求与验收](docs/project-architect-skills-PRD-v0.4.md)

![工程交接和项目质检各自的入口与交付结果](docs/diagrams/engineering-handoff.png)

[可编辑流程图](docs/diagrams/engineering-handoff.drawio)

</details>

## 验证模块

<details>
<summary>开发者验证步骤与手工演练</summary>

如果你修改了这个 Skill，可以在本仓库根目录运行全部测试。完整测试需要 Python 3.10+ 和可从 `PATH` 调用的 Git，只用 Python 标准库。

```sh
python3 -B -m unittest discover -s tests -v
```

最后一行显示 `OK` 表示全部用例通过。`OK (skipped=N)` 表示有 N 项跳过，原因在对应的用例旁。例如 Python 3.9 会跳过模式匹配测试，找不到 Git 会跳过 Git 历史测试。

双调用方交接样板附有可运行的订单、对账和旧版归档命令。观察员可以独立验收三个入口，并用同一基线组织五人试点。[运行样板和试点](docs/examples/order-handover/README.md)

<details>
<summary>在任一支持的工具中验证只读检查</summary>

修改 `SKILL.md` 或检查判据后，可用一份有运行说明的临时项目检查取证和报告交付。先在终端创建样例。

```sh
smoke_project=$(mktemp -d)
cat > "$smoke_project/README.md" <<'EOF'
# 姓名整理

把一组姓名整理成列表。在项目根目录用 Python 3 运行 `python3 names.py`。
EOF
cat > "$smoke_project/names.py" <<'EOF'
names = ["Bob", "Ada", "Bob"]
print(", ".join(sorted(set(names))))
EOF
printf '%s\n' "$smoke_project"
```

在以本仓库为工作目录的会话中输入「用 project-architect-skills 只读检查 `<临时目录路径>` 的必要文档」，将占位符换成终端输出的路径。会话应先给出简表，「必要文档」为「未通过」，说明缺少验证结果，并用一句话总结。再要求「查看详细报告」，复核以下三点。

- 「启动或最小使用示例」显示「范围内未发现」，依据指向临时项目的运行说明。
- 「验证改动的方法」显示「发现问题」，缺口类型为「缺少说明」。补写建议指向临时项目的 `README.md`，可记录运行后的预期输出 `Ada, Bob`。
- 终端执行 `ls -A "$smoke_project"`，目录清单应只有 `README.md` 和 `names.py`。

</details>

<details>
<summary>在临时仓库验证全面质检与治理（以 Codex 为例）</summary>

在本仓库根目录运行以下命令。这个样例的 README 缺少验收说明，单元测试也放错了目录，两项修复可以分别验收。

```sh
governance_project=$(mktemp -d)
mkdir -p "$governance_project/.agents/skills"
cp -R skills/project-architect-skills "$governance_project/.agents/skills/"
cat > "$governance_project/AGENTS.md" <<'EOF'
# 样例仓库约定

本项目只维护 `names.py` 及其测试。`names.py` 是仓库根目录的命令行入口，单元测试固定放在 `tests/`。`.agents/skills/` 存放已安装的工具。
EOF
cat > "$governance_project/README.md" <<'EOF'
# 姓名整理

对内置姓名去重并按字母顺序排列。在仓库根目录运行 `python3 -B names.py`。
EOF
cat > "$governance_project/names.py" <<'EOF'
names = ["Bob", "Ada", "Bob"]
print(", ".join(sorted(set(names))))
EOF
cat > "$governance_project/test_names.py" <<'EOF'
import subprocess
import sys
import unittest


class NamesTests(unittest.TestCase):
    def test_names(self):
        output = subprocess.check_output([sys.executable, "-B", "names.py"], text=True)
        self.assertEqual(output.strip(), "Ada, Bob")
EOF
git -C "$governance_project" init -q
git -C "$governance_project" add .
git -C "$governance_project" -c user.name=Fixture -c user.email=fixture@example.invalid \
  commit -qm '保存样例基线'
(cd "$governance_project" && python3 -B names.py && python3 -B -m unittest discover -s . -p test_names.py)
printf '%s\n' "$governance_project"
```

在可写的 Codex 会话中打开输出的临时目录，输入 `用 project-architect-skills 全面质检`。在支持子 Agent 的宿主中，核对五项质检是否各自加载了对应的专家定义，并有独立的派发与回传记录，计划在汇总后统一展示。核对质检摘要和待授权计划，列出的两项分别指向 `README.md` 和 `test_names.py`。在临时仓库根目录运行 `git status --short`，应无输出。随后在同一会话回复 **同意治理**，完成后核对以下结果。

- `README.md` 增加验收步骤及预期输出。`test_names.py` 移到 `tests/`。
- 在临时仓库根目录运行 `python3 -B names.py`，仍输出 `Ada, Bob`。运行 `python3 -B -m unittest discover -s tests`，1 项通过。
- `docs/project-architect-report.md` 包含五项质检、两项已通过的执行复核和维护导读。两项改动都有各自的改前基线和验收证据。
- 新开会话再说「再检测一次」。助手重跑相同用例，两项应显示上轮修复仍通过。可在这个临时样例里恢复一个旧错误再检测，核对报告是否重开原项并指出失败入口。

另建一份相同的临时仓库，收到授权提示后回复「不同意治理」。会话应交付检查结果和未执行的建议，`git status --short` 仍无输出。

</details>

</details>

## 开源协议

本项目采用 [MIT 许可证](LICENSE)。
