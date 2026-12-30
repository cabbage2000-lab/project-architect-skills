# 源码注释

## 确定范围与交付

- **检查注释**保持只读。优先使用用户提供的片段、文件、函数或提交范围。未指定范围时，沿当前维护入口或本次改动核对。每条发现写明位置、维护者可能误解的地方、实际依据和拟改文字。只列会影响理解或维护的发现。
- **补写或清理注释**沿同一范围取证。粘贴代码或明确要求返回代码时，交付带注释的完整目标代码，保留原有布局。用户明确要求编辑仓库文件时，专家拟稿，主 Agent 写入。仅要求预览时，在会话展示拟稿。结合当前任务仍无法定位目标时，再请用户指定。
- **全面质检**只在已读源码中记录有实际维护影响的注释问题。将注释发现作为代码质量章节的补充，沿用已有治理计划纳入候选。五类方法异味仍按各自证据判定。

## 编码时同步维护

项目采纳 [Comments](../templates/coding-standards.md#comments) 后，开发智能体在本次改动中同步维护注释，无需用户单独要求。检查和审查时先确认目标版本适用的项目约定，未采纳模板的项目按自身约定和实际维护影响判断。

- **公共接口和核心业务方法**在定义处说明用途与调用契约。按实际情况写清输入限制、副作用或失败条件。例如订单导出的 `write_orders` 应说明下载和对账选择的订单不同，筛选由调用方负责。
- **容易误改的逻辑**就近解释复杂算法的关键假设、业务例外、兼容边界或执行顺序。并发、事务、重试和错误处理只写有依据的原因及必须保持的条件。
- **交付前**对照本次差异和受影响的原注释，补齐遗漏、修正失真、删除已失效的说明。已有准确说明可保留，简单私有方法和普通循环不用逐行解释。无需另交注释报告。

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

1. 沿用目标项目已有注释的语言、术语和书写样式。没有语言约定或先例时默认用中文。结合调用方、测试或契约核实规则。理由尚无证据时在交付中标为「待确认」，只把能核实的事实写进源码。
2. 补写时在最接近相关规则的位置解释原因或适用边界。清理时可删掉逐行复述，依据实际行为修正过时注释。若歧义来自命名或职责混杂，指出所在位置，并把对应代码调整作为单独建议。
3. 仅补写或清理注释时，确认差异仅涉及预期注释，且原有语句、缩进、顺序和换行样式一致。保留编译、类型检查和工具指令。项目用文档字符串生成文档或在运行时读取它时，核对这些消费者，确认本次改动符合用户范围。若有相关测试或工具检查，按受影响的路径验证并记录结果。
