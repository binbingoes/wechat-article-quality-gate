# WeChat Article Quality Gate

一套面向微信公众号文章的审查、改写、排版与发布前质量门禁 Skill。

它不会把所有任务都当成“准备发布”：写稿、审稿、发布前检查和实际发布分别处理；只有取得真实脚本输出、手机预览证据和平台回执后，才会声称相应检查或发布已经完成。

## 安装

前置条件：Node.js 22.20 或更高版本。

```bash
npx skills add binbingoes/wechat-article-quality-gate
```

安装后，在支持 Agent Skills 的 AI 工具中直接提出需求，例如：

```text
请用 wechat-article-quality-gate 审查并优化这篇公众号文章。
```

## 四种任务模式

- `WRITE`：从素材起草或改写文章，不输出虚假的发布结论。
- `REVIEW`：检查事实、编辑残留、结构、语气、排版和移动端可读性。
- `PREFLIGHT`：结合静态审计和真实手机预览，给出发布前结论。
- `PUBLISH`：在登录、素材、媒体卡片与平台状态均可验证时执行发布流程。

## 核心能力

- 区分事实、目标、要求和推测，阻断错误数字与编辑过程痕迹。
- 根据文章内容选择叙事风格，同时保持统一的移动端审美底线。
- 检查标题层级、段落长度、重点密度、媒体真实性和链接可用性。
- 提供证据检查点与三级失败回退，不伪造脚本、预览、上传或发布结果。
- 内置六类红灯反例，降低过度扩写、机械编号和“AI 味”表达。

## 静态审计

在本仓库中可直接运行：

```bash
python3 skills/wechat-article-quality-gate/scripts/audit_article.py article.md --json
```

静态审计只能检查文本和结构，不能代替人工事实核对、真实链接检查和手机端预览。

## 评测

本 Skill 使用 Darwin Skill 进行了三轮完整对照评测：

- 初始得分：54.1 / 100
- 优化后得分：84.0 / 100
- 提升：+29.9
- 三轮改进：任务模式分流、证据检查点与失败回退、红灯反例黑名单

评测样本与每轮结果见 [`test-prompts.json`](skills/wechat-article-quality-gate/test-prompts.json) 和 [`results.tsv`](skills/wechat-article-quality-gate/results.tsv)。

## 目录

```text
skills/wechat-article-quality-gate/
├── SKILL.md
├── agents/openai.yaml
├── references/
├── scripts/audit_article.py
├── test-prompts.json
└── results.tsv
```

## 许可证

[MIT](LICENSE)
