# 编码规范

用户要求初始化或更新代码规范时，用 [coding_standards.py](../scripts/coding_standards.py) 维护 [英文通用规则](../templates/coding-standards.md)，默认写入 `rules/coding-standards.md`。不扫描项目上下文。另建或复用 `rules/custom-standards.md`，按[共同流程](standards-analysis.md)维护引用、复核并询问是否扫描。

## 只读核对

只核对目标指引、导入链、规范正文和相对路径。检查、拟稿或预览时不写文件。检查代码是否符合规范走[本地代码审查](code-review.md)，使用目标版本的指引和规范。

## 维护与验证

在目标仓库根运行，`$SKILL` 指向本 Skill 根目录。示例为两个工具预览差异。

```sh
echo '{"tools":["codex","claude"]}' | python3 -B "$SKILL/scripts/coding_standards.py" --preview --json
```

- 新建使用通用模板。仅在用户明确要求精简可选项时，通过 `omit` 传入模板条目首行数组，去掉 `- `。仅 `Code Design` 和 `Changes and Verification` 可省略条目。
- 更新模板规范时，核对 `Principles` 四条原则和完整优先级顺序，补齐 `Comments`，精简原样保留的旧版注释规则。保留手写条款及旧项目约定。没有 `# Coding Standards` 或 `## Principles` 的手写规范保留原结构。
- 注释随代码更新，交付前复查差异。源码注释沿用项目语言，没有先例时用中文。维护规范本身不修改源码。[注释要求](code-comments.md#编码时同步维护)
