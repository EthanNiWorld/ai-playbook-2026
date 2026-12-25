# alibaba-model-demo

阿里云百炼（Model Studio）模型能力的可运行 Demo 合集，每个子目录是一个独立工程，均从仓库根目录 `.env` 读取凭证，可单独启动。

| 目录 | 模型 | 形态 | 启动方式 | 说明 |
|------|------|------|----------|------|
| `cosyvoice_demo/` | Qwen-Audio 3.1 TTS（`qwen-audio-3.1-tts-plus`）+ Qwen-Audio 3.1 ASR（`qwen-audio-3.1-asr-flash` / `-filetrans`） | Gradio Web UI | `python app.py`（默认 `http://localhost:7860`） | 声音复刻 / 声音设计 / 语音合成 / 音色管理 / ASR 识别，本地音频经 OSS 中转 |
| `happyoyster_web_demo/` | HappyOyster 1.5 Adventure（`happyoyster-1.5-adventure`，新加坡节点） | FastAPI BFF + Vite/TS 前端 | `npm install && npm run build` 后 `python server.py`（默认 `http://127.0.0.1:8765`） | Web SDK 实时交互世界体验，主 Key 只留后端 |

各子项目的功能说明、环境变量清单与玩法细节见各自目录下的 `README.md`。
