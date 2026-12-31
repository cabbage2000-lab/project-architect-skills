# Project Architect Skills

[![Latest release](https://img.shields.io/github/v/release/cabbage2000-lab/project-architect-skills)](https://github.com/cabbage2000-lab/project-architect-skills/releases/latest)
[![MIT License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)
[![Supports Codex, Claude Code, and WorkBuddy](https://img.shields.io/badge/Tools-Codex%20%7C%20Claude%20Code%20%7C%20WorkBuddy-0f766e)](#quick-start)

**English** | [简体中文](README.zh-CN.md)

Check a project’s engineering quality and fill gaps in its handoff documentation. Product and engineering teams at small and midsize companies can review a prototype before handoff, and people building software on their own with AI can check what a change affects before committing it.

## Quick start

Open the project in Codex, Claude Code, or WorkBuddy and ask your assistant to install the skill.

> Install the project-architect-skills skill from https://github.com/cabbage2000-lab/project-architect-skills in the current project.

Start a new conversation in the same project and try a read-only check.

> Use project-architect-skills to run a full project quality check before my teammate takes over. What fails to run? Which handoff instructions are missing? Point me to the files.

In Claude Code, start the same request with `/project-architect-skills`. A check reports findings and their evidence. To edit a file, ask for the change directly, such as “Add the missing startup steps to the README.”

<details>
<summary>Project-level installation paths</summary>

Copy the entire `skills/project-architect-skills/` folder from this repository into the appropriate directory in the target project. This repository uses relative symlinks so you can also try it directly in a checkout that preserves them.

| Tool | Directory in the target project | How to invoke the skill |
| --- | --- | --- |
| Codex | `.agents/skills/` | `project-architect-skills` |
| Claude Code | `.claude/skills/` | `/project-architect-skills` |
| WorkBuddy Desktop | `.workbuddy/skills/` (tested on macOS with WorkBuddy 5.11.3) | `Use project-architect-skills to assess this project.` |

For a WorkBuddy project using `.codebuddy/` configuration, copy the skill into `.codebuddy/skills/`. In the chosen directory, `project-architect-skills/SKILL.md` should sit alongside the `agents/`, `references/`, `scripts/`, and `templates/` directories. [Claude Code skills](https://code.claude.com/docs/en/skills) · [WorkBuddy project configuration](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Project#项目级代码开发配置)

</details>

## Usage examples

### Check a project or a change

<a name="hand-a-working-prototype-to-engineering"></a>
<a name="decide-what-to-fix-in-a-growing-project"></a>

#### Before handing a prototype to engineering

> Engineering takes over this prototype next week. Run a full project check. Where would a new maintainer get stuck starting, changing, or testing it? Put the biggest obstacles first.

<a name="check-an-ai-generated-change-before-committing"></a>

#### Before committing a change

> I asked AI to rename a column in a downloadable file. Check what this change affects, especially features that read the file, their tests, and the usage instructions.

### Maintain coding standards

> Use project-architect-skills to initialize coding standards for this project. We use both Codex and Claude Code.

Before creating or updating rules, the assistant [studies the project](skills/project-architect-skills/references/standards-analysis.md). It traces a real entry point through shared code, callers, and tests, checks the stack and team agreements, and distinguishes project-wide rules from module-specific ones.

The assistant reuses your existing guide or creates `rules/coding-standards.md`. If you use an older template, ask to update the standards. The update restores all four principles, the full priority order, and the `Comments` rules while preserving handwritten conventions.

You can then ask for a feature without a separate request for comments. The guide tells the coding assistant to document public APIs and core business functions, explain constraints near the affected code, and fix missing or stale comments before finishing. Source comments follow the project's language and default to Chinese when there is no precedent. This depends on the assistant reading and following the guide. A code review can catch omissions.

Each independent instruction file gets one reference. If `CLAUDE.md` already imports `AGENTS.md`, only the shared entry needs a reference.

Ask to preview the diff, update the standards, or limit the update to one module. Checking the standards is read-only. Asking whether a change follows them starts a review against the corresponding version of the guide. [English baseline](skills/project-architect-skills/templates/coding-standards.md) · [Workflow and commands](skills/project-architect-skills/references/coding-standards.md)

### Maintain security standards

> Use project-architect-skills to initialize security standards for this project. We use both Codex and Claude Code.

The assistant first [studies the project](skills/project-architect-skills/references/standards-analysis.md), using safe source files and tests to trace configuration loading, data flows, and operations that affect real users. For example, if the team requires local tests to avoid real charges, the rules can name the billing test double that the project already uses.

New projects use `rules/security-standards.md` and `rules/coding-standards.md` by default. If either guide already exists in `docs/`, the assistant updates it in place. It preserves handwritten security rules and adds one reference per independent instruction file. If `CLAUDE.md` imports `AGENTS.md`, only the shared file needs a reference.

When troubleshooting startup, for example, the assistant can read ordinary project configuration and a confirmed sanitized `.env.example`. It skips files that may contain credentials, such as `.env`, `.env.local`, and production credential files. It uses variable names and placeholders and must never request, record, or disclose real API keys, tokens, passwords, or private keys.

Ask to preview the diff, check the rules and references without writing, or update the security standards to restore missing rules. These instructions depend on the assistant following them. They cannot enforce file permissions. [English baseline](skills/project-architect-skills/templates/security-standards.md) · [Workflow and commands](skills/project-architect-skills/references/security-standards.md)

### Local code review

| Scope | Example request |
| --- | --- |
| All uncommitted changes | Use project-architect-skills for a pre-commit code review. Focus on reconciliation rules and regression tests. |
| Index only | Review only staged changes. Will this commit break downloads? |
| Current or named branch | Review the current branch against main. Or review feature/order against main. |
| Fixes | Independently re-review the previous P0 and P1 findings. Replay the original cases and list anything left unchecked. |

Reviews are read-only by default. They check for missing or stale explanations, deviations from project layout and coding conventions, complex branches and opportunities to reuse existing code. The report separates **defects and risks**, **engineering suggestions** and **open questions**. Only defects receive P0–P3 priorities. Suggestions identify the maintenance cost, supporting evidence and a concrete improvement.

Branch reviews compare the local merge base with the target commit without switching branches. The skill reports when a fresh review context is unavailable.

For a follow-up in the same chat, ask for a re-review. To resume in a new chat, ask the reviewer to save the record to a new file outside the repository, such as `/tmp/orders-review.json`. Then ask for an independent re-review using that file. [Review criteria](skills/project-architect-skills/references/code-review.md) · [Re-review and saved records](skills/project-architect-skills/references/code-review-recheck.md) · [20 local practice branches](docs/examples/code-review/README.md)

### Fill gaps in handoff documentation

#### Find out which documents are missing

> Follow the instructions as if you were taking over this repository. Where do you get stuck? Tell me which document and section to update first.

<a name="help-a-teammate-follow-the-readme"></a>

#### Add startup and test instructions

> Try the README from scratch, then fill in the quick start. What do I install first? Which commands start the project and run its tests? What should I see when they work?

#### Add an architecture diagram

> I need to change the export feature. Trace the code from the request to the file it produces, draw the calls between modules, and put the diagram in the developer guide.

#### Write a deployment and operations guide

> A teammate will handle releases for this service. Use the existing configuration to document how to deploy it, check that it is healthy, and roll back a failed release. Mark any steps you could not verify.

You can also ask for product requirements, an API or data format description, or the reasoning behind an architecture decision. [When to add each type of handoff document](skills/project-architect-skills/references/necessary-documents.md#补文档)

<a name="what-you-get-when-taking-over-or-returning-to-a-project"></a>
<a name="how-it-works"></a>

## Reading the report

In the order sample, the download, reconciliation, and archive commands all run. Reconciliation correctly exports only settled orders. Yet running `python3 -B -m unittest discover -v` in the directory handed to engineering reports `Ran 0 tests`. A good first fix is a test that fails if a cancelled order appears in the reconciliation export. [Reproduce the order sample](docs/examples/order-handover/README.md#看一份可重放的工程交接)

Ask “Which command or file shows the problem?” to see the evidence. Ask “Check again” to replay the previous cases. If a finding depends on unavailable material or a missing runtime, the report marks it as pending confirmation. [Report statuses and delivery](skills/project-architect-skills/references/execution-and-handover.md#质检摘要) · [Repeat checks](skills/project-architect-skills/references/round-recheck.md)

<a name="start-a-project-from-a-requirements-document"></a>
<a name="turn-a-successful-demo-into-a-regression-test"></a>

## More uses

Calling the skill without arguments prepares an engineering handoff with confirmed product rules, their sources, and observed behavior. Ask “Can engineering take over the local demo? What would block distribution to real users?” After saving the handoff, a new session can recheck one finding, such as the missing reconciliation test, and show which questions remain open. [Engineering handoff and follow-up checks](skills/project-architect-skills/references/engineering-handoff.md)

If you only have a requirements document, ask for a project kickoff plan. If a feature already works, you can ask for a regression test that will catch a change in its behavior. [Start from a PRD](skills/project-architect-skills/references/project-kickoff.md) · [Add a regression test](skills/project-architect-skills/agents/behavior-verification-expert.md#补关键回归用例)

<details>
<summary>What a full check covers</summary>

A full check covers documentation, architecture, repository layout, code quality, and key behavior. Reviewers use the source, configuration, documents, and observed results as evidence. [Reviewer responsibilities](skills/project-architect-skills/SKILL.md#质检分工与回传) · [Product requirements](docs/project-architect-skills-PRD-v0.4.md)

![Engineering handoff and project review workflows](docs/diagrams/engineering-handoff.png)

[Editable diagram](docs/diagrams/engineering-handoff.drawio)

</details>

## Testing

<details>
<summary>Developer checks and manual walkthroughs</summary>

Run the test suite from the root of this repository. The complete suite requires Python 3.10 or later and Git on your `PATH`. The Python code uses the standard library.

```sh
python3 -B -m unittest discover -s tests -v
```

The final line is `OK` when all tests pass. If it reads `OK (skipped=N)`, check the reasons next to the skipped cases. For example, Python 3.9 skips the pattern-matching test, and the Git history tests require Git.

The [order handover exercise](docs/examples/order-handover/README.md) includes two CSV consumers, a historical archive, and an observer check for the five-person pilot.

<details>
<summary>Try a read-only documentation check</summary>

Create a temporary project with a working usage example.

```sh
smoke_project=$(mktemp -d)
cat > "$smoke_project/README.md" <<'EOF'
# Name list

Run `python3 names.py` from the project root to print the sorted names.
EOF
cat > "$smoke_project/names.py" <<'EOF'
names = ["Bob", "Ada", "Bob"]
print(", ".join(sorted(set(names))))
EOF
printf '%s\n' "$smoke_project"
```

From a conversation opened in **this** repository, ask “Use project-architect-skills to check the handover documentation in `<temporary project path>`. Keep the check read-only.” Substitute the path printed above. The initial response should contain a compact table marking documentation as failed because expected verification output is missing, followed by one sentence. Then ask for the detailed report and verify the following.

- The usage check should cite the working example and report `范围内未发现` (no issue found in scope).
- The verification check should report `发现问题` (issue found). The README tells readers how to run the program but does not tell them what output to expect. The suggested addition should identify `Ada, Bob` as the expected result.
- Run `ls -A "$smoke_project"`. The directory should still contain only `README.md` and `names.py`.

</details>

<details>
<summary>Try the repair workflow in a temporary Codex project</summary>

From this repository's root, create a project with two independently verifiable issues. Its README lacks acceptance instructions and its test file sits outside the directory specified in its own project guidelines.

```sh
governance_project=$(mktemp -d)
mkdir -p "$governance_project/.agents/skills"
cp -R skills/project-architect-skills "$governance_project/.agents/skills/"
cat > "$governance_project/AGENTS.md" <<'EOF'
# Project conventions

This project maintains names.py and its tests. Run names.py from the project root.
Unit tests belong in tests/. Installed skills live in .agents/skills/.
EOF
cat > "$governance_project/README.md" <<'EOF'
# Name list

Run `python3 -B names.py` from the project root to print the unique names in alphabetical order.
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
  commit -qm 'Save fixture baseline'
(cd "$governance_project" && python3 -B names.py && python3 -B -m unittest discover -s . -p test_names.py)
printf '%s\n' "$governance_project"
```

Open the printed path in a writable Codex session and enter `Use project-architect-skills to run a full project quality check`. When the host supports subagents, check that all five reviewers load their definitions and return findings before the plan appears. The plan should identify `README.md` and `test_names.py`. At this point, `git status --short` in the temporary project should produce no output.

Approve the two repairs in the same conversation. Verify each result in the temporary project.

- `README.md` includes a verification command and its expected result. The test has moved to `tests/`.
- `python3 -B names.py` still prints `Ada, Bob`. Running `python3 -B -m unittest discover -s tests` runs and passes one test.
- `docs/project-architect-report.md` covers the five assessments, the baseline and verification result for each repair, and guidance for the next maintainer.
- Run the check again in a fresh conversation. Both repairs should pass the replay. Restore one of the original mistakes in the temporary sample and run it once more to see the original item reopen.

To check the decline path, create a fresh fixture and decline the proposed repairs. The session should deliver the findings and recommendations, and `git status --short` should still produce no output.

</details>

</details>

## License

Released under the [MIT License](LICENSE).
