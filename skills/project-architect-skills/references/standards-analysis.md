# 通用规范与项目规范

## 维护通用规范

初始化、更新、预览或检查[编码规范](coding-standards.md)和[安全规范](security-standards.md)时，**不扫描项目上下文**。无论项目是否已有代码，都只核对工具指引、导入链与规范文件。不要盘点目录、读源码、查依赖或运行项目命令。两份通用规范均不接收 `analysis` 或 `conventions`。

1. 在目标仓库根用标准输入传入 UTF-8 JSON。默认 `{}`，可用 `scope` 指定已有模块目录，用 `tools` 指定 `codex`、`claude` 或两者组成的数组。未指定时按现有指引选择工具，没有指引时默认 Codex。`standards` 可指定本次主规范相对 `scope` 的路径。
2. 优先复用已引用的规范或已有的 `docs/` 文件，新建默认用 `rules/`。两类通用规范共用一份 [custom-standards.md](../templates/custom-standards.md)，新建时只写标题，已有内容原样保留。每份独立指引对每个文件只引用一次。已有 `@AGENTS.md` 或同时初始化两个工具时复用共享入口。
3. `--preview --json` 查看差异。用户要求写入时，把返回的 `versions` 加入同一输入，执行 `--write --json`。复读正文和引用，去掉写前版本再执行 `--check`。退出码 0 表示无差异，1 表示待更新，2 表示输入或文件冲突。遇到人工修改、版本或引用冲突时保留原文。两类都要维护时逐份重新预览。脚本不可用时遵守同样的读写范围。

## 询问是否扫描

完成本轮通用规范写入和复核后，用宿主的提问能力向用户展示一次 `scan_question`。若宿主不支持选择题，直接在会话中询问。

> 是否扫描项目上下文，将项目特有的约定写入 custom-standards.md？

提供「暂不扫描」和「扫描并生成」两个选项。已明确选择时不重复问。拒绝、未答复或仅要求预览和检查时，到此结束。初始化通用规范不代表同意扫描。

## 生成项目规范

仅在用户明确同意或主动要求扫描后，主 Agent 在获准范围内按[安全读取边界](security-standards.md#只读核对)核对代表性入口、调用方、测试和团队约定。只写有依据、通用规范尚未覆盖且会改变开发决策的约束。每条用一句英文祈使句，保留适用范围，省略示例和分析。没有可确认的补充项就保留原文件，不凑条数。

用 [custom_standards.py](../scripts/custom_standards.py) 单独预览、写入并复核项目规范。沿用相同的 `scope` 和 `tools`，不要沿用通用规范的 `standards` 或 `versions`。下例假设已确认计费测试必须使用项目内的替身。

```sh
python3 -B "$SKILL/scripts/custom_standards.py" --preview --json <<'JSON'
{
  "scan_confirmed": true,
  "analysis": {
    "sources": ["worker.py", "test_worker.py"],
    "flow": "计费任务通过注入的客户端扣款，测试使用 FakeBilling。",
    "decision": "本地测试必须隔离真实扣款。"
  },
  "conventions": ["Use FakeBilling when testing the worker locally."]
}
JSON
```

- 仅在用户授权后设置 `scan_confirmed`。主 Agent 填写 `analysis`，来源须为范围内核对过的非敏感项目文件，排除指引、规范和符号链接。脚本只校验来源路径和字段，分析不写入规范。
- `conventions` 是本次完整的自动生成规则。更新前检查原有条目，保留仍有效或无法确认失效的规则。只有确认旧条目全部失效时才传 `[]`。手写内容保留，自动生成段被人工修改时停止覆盖。
