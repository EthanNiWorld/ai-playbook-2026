# HappyOyster 1.5 Adventure Web SDK 最小 Demo

体验模型：`happyoyster-1.5-adventure`（阿里云百炼 · 国际站新加坡节点 `ap-southeast-1`）。
Web SDK：`@happy-oyster/js-sdk@0.3.0`。

## 链路结构

```
浏览器 (src/main.ts + Web SDK)
   │  1. 调本地 BFF 创建世界 / 轮询 ready / 申请凭证
   ▼
server.py (FastAPI，保管主 Key，读仓库根 .env)
   │  2. POST /api/v2/apps/happyoyster-1.5-adventure/openapi/v1/...（主 Key）
   │     + POST {origin}/api/v1/tokens?expire_in_seconds=1800（签发临时 token）
   ▼
HappyOyster Open Platform（新加坡 workspace 专属域名）
   ▲
   │  3. new HappyOysterEngine({ APIHost: 裸host, model, token }) → createTravel({ ticket, videoElement }) → start()
   └── 浏览器通过 Web SDK 直连（RTC 视频流 + DataChannel 操控 + OpenAPI 文本指令）
```

浏览器只拿**一次性 ticket** 和 **1800s 临时 token**，主 API Key 不离开本地后端。

## 前置条件

- Node.js 20+ 与 npm
- 仓库根目录 `.env` 已配置：
  - `DASHSCOPE_API_KEY_INTL_SG_TEST`（本 Demo 指定使用的新加坡测试 Key）
  - `DASHSCOPE_API_KEY_INTL_SG_TEST_URL`（与该 Key 配对的 workspace 专属域名，形如 `https://<WorkspaceId>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`，代码自动提取裸 host）
- Python 依赖：`fastapi`、`uvicorn`、`httpx`、`python-dotenv`（见 `requirements.txt`）；可直接复用兄弟目录的 venv：`../cosyvoice_demo/.venv/bin/python server.py`（该 venv 已装齐两组依赖），也可用 `python3.14 -m venv .venv` 自建后 `pip install -r requirements.txt`

## 启动（单端口，推荐）

在本目录（`vibeCodingProject/alibaba-model-demo/happyoyster_web_demo/`）执行：

```bash
# 1. 安装前端依赖并构建静态产物到 dist/
npm install
npm run build

# 2. 启动后端（自动读取仓库根 .env 中的 DASHSCOPE_API_KEY_INTL_SG_TEST）
python server.py
```

打开浏览器访问：<http://127.0.0.1:8765>

## 开发模式（改前端热更新）

终端 1 启动后端：`python server.py`（默认 `127.0.0.1:8765`）
终端 2 启动 Vite：`npm run dev`（默认 `127.0.0.1:5173`，自动把 `/api/*` 代理到 8765）
浏览器访问：<http://127.0.0.1:5173>

## 玩法说明

1. **快速进房**：页面左下「已有世界」会自动列出该 workspace 已有的 1.5 Adventure 世界，状态为 `ready` 的可直接点「进入」，无需重新建世界。
2. **新建世界**：选一个预设场景（或自己写 Prompt、粘贴首帧图 URL / 上传本地图片——本地上传会自动居中裁剪为 16:9 以满足宽高比 1.5–2.0 限制），点击「创建世界并进入体验」。一般 20~40 秒构建完成自动进房。
3. **实时操控（`sendCommand`）**：`W A S D` 移动、方向键转视角、`Space` 跳跃、`J` 攻击、`K` 蹲下、`Shift` 冲刺；也支持鼠标/触屏按住页面上的虚拟按键。松开后会显式发送 `None` 复位。
4. **自由文本指令（`sendInstruct`，1.5 新特性）**：底部输入框回车发送，最快约 1 秒画面响应，例如「镜头转向雪山」「主角开始奔跑」。
5. **声音**：浏览器自动播放策略限制，`<video>` 默认静音开播，进房后可点右上角「开启声音」。

## 费用提示（新加坡 International USD 列表价）

- 世界创建：$0.0077 / 次（每次点「创建世界」计一次，复用已有世界不再收）
- 世界体验：480P $0.0308 / 秒；720P $0.0462 / 秒（仅按进房实际输出视频时长计费，点「结束体验」即停止）
- 并发限制：同一账号并发会话超限返回 `429004`，结束旧会话后重试。
