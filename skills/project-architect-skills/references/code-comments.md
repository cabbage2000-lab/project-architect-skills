# 源码注释

## 确定范围与交付

- **检查注释**保持只读。优先使用用户提供的片段、文件、函数或提交范围。未指定范围时，沿当前维护入口或本次改动核对。每条发现写明位置、维护者可能误解的地方、实际依据和拟改文字。只列会影响理解或维护的发现。
- **补写或清理注释**沿同一范围取证。粘贴代码或明确要求返回代码时，交付带注释的完整目标代码，保留原有布局。用户明确要求编辑仓库文件时，专家拟稿，主 Agent 写入。仅要求预览时，在会话展示拟稿。结合当前任务仍无法定位目标时，再请用户指定。
- **全面质检**只在已读源码中记录有实际维护影响的注释问题。将注释发现作为代码质量章节的补充，沿用已有治理计划纳入候选。五类方法异味仍按各自证据判定。

## 注释提示词

为目标代码补写注释时，采用以下用户提供的提示词。

```text
You are tasked with adding comments to a piece of code to make it more understandable for AI systems or human developers. The code will be provided to you, and you should analyze it and add appropriate comments.
To add comments to this code, follow these steps:
1.Analyze the code to understand its structure and functionality.
2.Identify key components, functions, loops, conditionals, and any complex logic.
3.Add comments that explain:
- The purpose of functions or code blocks
- How complex algorithms or logic work
- Any assumptions or limitations in the code
- The meaning of important variables or data structures
- Any potential edge cases or error handling
When adding comments, follow these guidelines:
- Use clear and concise language
- Avoid stating the obvious (e.g., don't just restate what the code does)
- Focus on the "why" and "how" rather than just the "what"
- Use single-line comments for brief explanations
- Use multi-line comments for longer explanations or function/class descriptions
Your output should be the original code with your added comments. Make sure to preserve the original code's formatting and structure.
Remember, the goal is to make the code more understandable without changing its functionality. Your comments should provide insight into the code's purpose, logic, and any important considerations for future developers or AI systems working with this code.
```

## 取证与复核

1. 沿用目标项目已有注释的语言、术语和书写样式。结合实际调用、测试或契约，找出读者需要知道的业务例外、兼容约束、顺序依赖或错误处理。理由尚无证据时标为「待确认」，只把能核实的事实写进源码。
2. 补写时在最接近相关规则的位置解释原因或适用边界。清理时可删掉逐行复述，依据实际行为修正过时注释。若歧义来自命名或职责混杂，指出所在位置，并把对应代码调整作为单独建议。
3. 写入前后核对目标代码，确认差异仅涉及预期注释，且原有语句、缩进、顺序和换行样式一致。保留编译、类型检查和工具指令。项目用文档字符串生成文档或在运行时读取它时，核对这些消费者，确认本次改动符合用户范围。若有相关测试或工具检查，按受影响的路径验证并记录结果。
