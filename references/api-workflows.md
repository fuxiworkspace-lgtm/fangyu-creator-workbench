# 房语AI 自定义模型接口与调用流程

工作台不内置任何厂商账号或密钥。文字、图片、视频三类模型全部由用户在
顶栏「⚙ 模型配置」自定义，统一采用 **OpenAI 兼容协议**。配置项存本机
浏览器 localStorage；命令行侧共用 `~/.fangyuai/config.json`。

## 一、配置项

| 配置项 | 说明 | 默认示例 |
| --- | --- | --- |
| textBase / textKey / textModel | 文字模型接口地址、密钥、模型名 | `https://api.deepseek.com/v1` / `deepseek-chat` |
| imageBase / imageKey / imageModel | 图片模型 | `https://api.openai.com/v1` / `gpt-image-1` |
| videoBase / videoKey / videoModel | 视频/多模态模型 | `https://api.openai.com/v1` / `gpt-4o` |
| visionModel | 看画面拆解用的视觉模型 | `gpt-4o` |

接口地址填到域名或 `/v1` 均可：工作台自动补 `/v1` 与对应路径。
若用 DeepSeek 网关下挂 Claude / Codex，Base URL 填网关地址，只把模型名改成网关暴露的别名。

## 二、文字对话

`POST {textBase}/chat/completions`，请求头 `Authorization: Bearer {textKey}`：

```json
{
  "model": "deepseek-chat",
  "messages": [
    {"role": "system", "content": "你是短视频拆解专家"},
    {"role": "user", "content": "帮我拆解这条爆款"}
  ],
  "temperature": 0.7,
  "stream": false
}
```

响应取 `choices[0].message.content`，用量取 `usage.total_tokens`。工作台的
写稿、拆解、改写、去AI感、智能补数据、图谱检索全部走此接口。

命令行等价调用：

```bash
echo '{"message":"帮我写个标题","system":"你是短视频顾问"}' | python scripts/fangyu_client.py chat
```

## 三、图片生成

`POST {imageBase}/images/generations`：

```json
{"model":"gpt-image-1","prompt":"一条 AI 科技短视频封面","n":1,"size":"1024x1024","response_format":"url"}
```

取 `data[0].url`；若返回 `b64_json`，工作台自动拼成 `data:image/png;base64,...`。

```bash
echo '{"prompt":"AI 科技封面","size":"1024x1024"}' | python scripts/fangyu_client.py image
```

## 四、视频 / 看画面拆解

- 有口播文案时：走文字模型做五维拆解（第二章接口）。
- 纯画面视频：本地抓取助手把视频下载为本地文件并转成 `data:video/mp4;base64,...`，
  作为多模态消息发给 `visionModel` 做画面理解；**不上传任何第三方服务器**。
  视频超过 18MB 会提示改用「推断拆解」，避免 base64 撑爆请求体。

## 五、连通测试

网页端点「测试文字模型 / 测试图片模型」，或命令行：

```bash
python scripts/fangyu_client.py test all
```

返回 HTTP 200 即连通。404 = 接口地址或模型名错误；401/403 = 密钥无效；429 = 频率过高。

## 六、安全约定

- 密钥只存在本机，不写日志、不进 URL、不随工作台备份 JSON 导出。
- 命令行配置由 `config_store.py` 以 0o600 私有权限原子写入 `~/.fangyuai/config.json`。
- 智能体场景中，API Key 由环境变量或用户提供的配置注入，禁止打印到对话输出。
