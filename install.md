# 房语AI自媒体创作者工作台 · 安装与使用

## 一、打开工作台（无需安装依赖）

直接双击 `workbench/房语AI创作工作台.html`，用浏览器打开即可。这是一个单文件工作台：
所有业务数据（IP、选题、稿件、对标、作品、发布记录等）只保存在当前浏览器 localStorage。

## 二、配置 AI 模型（使用 AI 功能前必做）

1. 点顶栏「⚙ 模型配置」。
2. 按三类分别填写 **接口地址 Base URL / API Key / 模型名**：
   - 文字模型（写稿、拆解、改写、补数据必填）：默认示例 `https://api.deepseek.com/v1` + `deepseek-chat`。
   - 图片模型（封面/配图）：按需填，OpenAI `images/generations` 兼容。
   - 视频/视觉模型（看画面拆解）：按需填。
3. 点「测试文字模型 / 测试图片模型」确认连通，再点「保存配置」。

说明：默认给出的是 DeepSeek 网关示例。若你的网关下挂 Claude、Codex 或其他模型，
Base URL 填网关地址，只把「模型名」改成网关暴露的别名即可，无需改其它地方。
密钥只存本机浏览器，不写文件、不进日志、不随备份导出。

命令行方式（可选，给智能体/脚本用）：

```bash
python scripts/authorize.py            # 交互式填写三类模型
python scripts/authorize.py --show     # 查看（密钥打码）
python scripts/authorize.py --reset    # 清空
echo '{"message":"你好"}' | python scripts/fangyu_client.py chat
python scripts/fangyu_client.py test all
```

配置写入 `~/.fangyuai/config.json`（私有权限），与网页端共用同一套字段。

## 三、启动抓取助手（抓抖音真实数据才需要）

1. 确认本机已安装 Python 3（勾过 "Add Python to PATH"）。
2. 双击一次 `workbench/启动抓取助手.bat`：脚本会注册 `fangyuhelper://` 协议、
   自动在后台启动抓取助手（`127.0.0.1:18766`，无窗口常驻），缺 playwright 会自动补装。
3. 回到工作台首页，点「抓取真实数据」，首次按提示用弹出的浏览器扫码登录抖音一次；
   之后换主题即可一键抓取真实账号与作品（封面/原声/点赞评论都真实），免费。
4. 抓取助手开关与排障见 `workbench/一键抓取助手_使用说明.txt`。

## 四、数据与备份

- 业务数据只存当前浏览器 localStorage，换浏览器或清缓存会丢失。
- 请在「设置」页点「导出备份 JSON」定期备份；换设备用「从备份恢复」导入。
- 备份只包含业务数据，不含任何 API 密钥。

## 五、与旧版的区别

- 品牌为房语AI；不含任何在线平台账号授权与付费接口。
- AI 模型改为完全自定义（OpenAI 兼容），不再依赖任何在线账号。
- 抓取只走本地免费助手；看画面拆解不再把视频上传到第三方。

## 六、常见问题

- AI 调用失败：点「模型配置」→「测试文字模型」，按 HTTP 码排查（404=地址/模型名错，401/403=密钥错）。
- 连不上抓取助手：重双击一次启动 bat；Windows 弹「打开 fangyuhelper?」点允许。
- 弹出黑色 python 窗口：重双击启动 bat，会自动以新代码重启。
