---
name: "fangyu-media-workbench"
description: "自媒体创作工作台：从热点、对标、选题、文案、拍摄到发布复盘的完整流水线，可一键抓取抖音真实账号与作品、五维拆解、爆款复刻与看画面拆解。当用户要管理自媒体 IP/账号、记录热点与对标、抓取真实数据、给选题打分、写稿体检、自动拆镜、用提词器拍摄、登记发布、回填数据并逐条诊断爆款或扑片，或用 AI 批量补数据时使用。业务数据只存本机浏览器；抓取由本地抓取助手完成；AI 模型全部由用户自定义配置，凭据只保存在本机。"
---

# 房语AI自媒体创作者工作台

一套零依赖的单文件工作台：业务数据只存在本机浏览器；抓取抖音真实数据由本地「抓取助手」完成；**文字 / 图片 / 视频三类 AI 模型全部由用户自定义**（OpenAI 兼容接口，默认示例为 DeepSeek 网关）。无需在线账号授权、无需本地代理。安装与配置见 [install.md](install.md)。

## 组成

```text
fangyu-media-workbench/
├── SKILL.md                          本说明
├── manifest.json                     名称、版本与中文简介
├── install.md                        安装、启动与模型配置说明
├── workbench/
│   ├── 房语AI创作工作台.html         主工作台（双击即用，无需服务器）
│   ├── 启动抓取助手.bat              双击一次：注册协议 + 后台启动本地抓取助手
│   ├── 一键抓取助手_使用说明.txt     抓取助手完整说明
│   └── 助手/                         抓取助手运行脚本（服务、抓取、协议 vbs 等）
├── scripts/
│   ├── authorize.py                  模型配置向导（写入 ~/.fangyuai/config.json）
│   ├── fangyu_client.py              通用模型命令行客户端（chat / image / test / show）
│   ├── config_store.py               私有配置存储
│   └── cli.py                        脚本公共工具
├── references/
│   ├── 新手上手说明.txt              面向新手的完整使用说明
│   └── api-workflows.md              自定义模型接口与调用流程
└── 上架信息/
    ├── 00_上架信息一览.txt           5 个上架字段汇总
    └── 1_技能名称.txt ~ 5_详情介绍.txt
```

## 启动流程

1. 双击 `workbench/房语AI创作工作台.html` 打开工作台（无需本地服务器）。手动录入、脚本编辑、拆镜与提词器可直接使用。
2. 首次使用点顶栏「⚙ 模型配置」，填写文字 / 图片 / 视频三类模型的 **接口地址 Base URL + API Key + 模型名**，保存即可用。默认是 DeepSeek 网关示例；网关下挂 Claude / Codex 或其他模型时，只改模型名即可。可直接点「测试文字模型 / 测试图片模型」验证连通。
3. （抓真实数据前才需要）双击一次 `workbench/启动抓取助手.bat`：它会注册 `fangyuhelper://` 协议、自动探测本机 Python 并后台启动抓取助手（`127.0.0.1:18766`，无窗口常驻），缺 playwright 会自动补装 Python 库（不下载浏览器）。之后网页会自动检测助手并在需要时拉起。首次扫码登录抖音一次即可长期抓取。

## 模型配置与调用

- 网页内 AI 功能：顶栏「⚙ 模型配置」。三类模型各自独立：
  - **文字模型**：对话、写稿、五维拆解、改写、去AI感、智能补数据、图谱检索。默认 `https://api.deepseek.com/v1` + `deepseek-chat`。
  - **图片模型**：封面 / 配图生成（OpenAI `images/generations` 兼容）。
  - **视频 / 视觉模型**：看画面拆解（读取视频画面做多模态分析）。
  - 凭据只保存在本机浏览器 localStorage，不写文件、不进日志。
- 脚本内调用（智能体场景）：运行 `python scripts/authorize.py` 交互式填写配置（与网页共用同一份 `~/.fangyuai/config.json`），`python scripts/authorize.py --show` 查看、`--reset` 清空。
- 调用示例：`echo '{"message":"帮我写个标题","system":"你是短视频顾问"}' | python scripts/fangyu_client.py chat`；连通测试 `python scripts/fangyu_client.py test all`。
- 接口约定与 OpenAI 完全一致，见 [references/api-workflows.md](references/api-workflows.md)。

## 安全边界

- 模型 API Key 只存本机：网页存浏览器 localStorage；脚本存 `~/.fangyuai/config.json`（私有权限）。不进工作台业务数据、不进日志或 URL，也不随备份 JSON 导出。
- 抓取助手只监听 `127.0.0.1:18766`；抓取走用户自己扫码登录的专用浏览器，助手不保存密码。
- 业务数据只存浏览器 localStorage，换浏览器或清缓存会丢失，请在设置页导出 JSON 备份。

## 排障

- 网页提示 AI 调用失败：点顶栏「⚙ 模型配置」，确认接口地址、密钥、模型名填写正确，并点「测试文字模型」验证；404 表示接口地址或模型名不对，401/403 表示密钥无效。
- 网页提示连不上助手：确认双击过启动 bat；若 Windows 弹「打开 fangyuhelper?」确认框点允许（可勾选总是允许）。
- 扫码/抓取时弹出黑色 python 窗口：重新双击一次 `workbench/启动抓取助手.bat`，会自动停旧服务并以新代码重启。
- 复制按钮在受限环境失败时会弹手动复制框，文本已全选，按 Ctrl+C 即可。

## 上架信息

`上架信息/` 目录含技能名称、标题、类别、简介、详情介绍 5 个字段及一览汇总，可直接整段复制填写到上架表单。
