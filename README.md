# 房语AI自媒体创作者工作台

单文件自媒体创作流水线工作台。房语AI 品牌版，所有 AI 能力采用**自定义模型配置**（OpenAI 兼容），不含任何在线账号授权或付费接口。业务数据只存本机浏览器。

## 快速开始（3 步）

1. **打开**：双击 `workbench/房语AI创作工作台.html`（无需服务器、无需装依赖）。
2. **配模型**：顶栏点「⚙ 模型配置」，填三类模型的接口地址 / API Key / 模型名，点「测试文字模型」验证，再保存。
   - 文字模型（必填）：默认示例 `https://api.deepseek.com/v1` + `deepseek-chat`
   - 图片模型、视频/视觉模型：按需填
   - DeepSeek 网关下挂 Claude / Codex 时，只改模型名即可
3. **抓数据（可选）**：双击 `workbench/启动抓取助手.bat` 一次，首页点「抓取真实数据」，首次扫码登录抖音。

## 三类模型配置

| 类型 | 用途 | 协议 |
| --- | --- | --- |
| 文字模型 | 写稿、五维拆解、改写、去AI感、智能补数据、AI 助手 | `POST /chat/completions` |
| 图片模型 | 封面 / 配图生成 | `POST /images/generations` |
| 视频/视觉模型 | 看画面拆解（视频画面多模态理解） | `POST /chat/completions` 多模态 |

凭据只存本机浏览器 localStorage，不写文件、不进日志、不随备份导出。

## 命令行（可选，给智能体/脚本）

```bash
python scripts/authorize.py                             # 交互式配置模型（写入 ~/.fangyuai/config.json）
python scripts/authorize.py --show                      # 查看配置（密钥打码）
echo '{"message":"写个标题"}' | python scripts/fangyu_client.py chat   # 文字模型调用
echo '{"prompt":"封面"}' | python scripts/fangyu_client.py image       # 图片模型调用
python scripts/fangyu_client.py test all                # 连通测试
```

## 目录说明

- `workbench/房语AI创作工作台.html` — 主工作台（核心交付物）
- `workbench/启动抓取助手.bat` + `workbench/助手/` — 本地抖音抓取助手（免费）
- `scripts/` — 模型配置向导与命令行客户端
- `references/` — 接口说明、新手上手
- `install.md` — 完整安装配置说明
- `上架信息/` — 技能上架字段
- `workbench/assets/` — 房语AI logo 原图（工作台 logo 已内嵌为 SVG）

## 安全与隐私

- 业务数据只存浏览器 localStorage，请到「设置」页定期导出备份 JSON（不含密钥）。
- 抓取走本地助手 + 用户自己扫码登录的浏览器，不保存密码。
- 看画面拆解在本地把视频转 data URL 交给你的模型，不上传任何第三方。

## 已验证

- Python 全部通过 `py_compile`；内联 JS 通过 `node --check`。
- 核心 API 逻辑（配置读写、端点拼接、OpenAI 消息格式、多模态附件、对话调用、未配置提示）单测通过。
- 命令行 chat / image / test 端到端跑通（假模型服务验证）。
- 全项目已清除原品牌标识与旧在线接口字样，无残留。

## 关于房语 Aing

**技术、商业与资本交叉路口的实践者与观察者。**

投资人｜AI 自媒体｜AI 运营｜创业者

长期关注 AI 产品、技能、个人的 auto 实践、Vibe Coding 和智能体工作流，分享经验、增长与商业化。

我曾沿着互联网、区块链走到今天的 AI。现在，我正在把对行业、企业和真实业务的理解，转化为可以落地的 AI 产品。

### 正在进行：数字员工平台

这是我所在公司的产品，面向工程中小企业，致力于让企业拥有真正能交付的数字员工。

它把行业知识、企业经验、岗位流程和企业资料带进同一个工作空间，为投标、财务、知识管理、预算和营销等岗位匹配专业的 AI 同事。

从找项目、做标书、整理企业资料，到任务确认、过程复核和成果交付，数字员工不只是回答问题，而是参与具体工作，帮助企业把经验变成可复用、可协作、可交付的结果。

这也是我从观察 AI 趋势走向产品落地的一次实践：

- 让 AI 懂行业；
- 让企业经验能够被调用；
- 让每一次协作都留下真正可用的成果。

在运营和 AI 的交界处，找到自己的路。

欢迎一起探索 AI 产品、创业机会与好的 Idea。

### 联系我

微信扫码添加好友：

<img src="assets/wechat-qr.jpg" alt="房语 Aing 微信二维码" width="240">
