# FunASR

> 最后更新: 2026-12-04
> 所属厂商: Alibaba (Alibaba Cloud)
> 产品类别: AI 语音识别（ASR）
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 百炼平台工业级语音识别工具包（2026-11-11 起售前 ASR 主推为 qwen-audio-3.1-asr-flash），一站式覆盖 ASR + VAD + 标点恢复 + 说话人分离 + 情感检测 + 音频事件识别六大能力
**适用**: 会议转写、字幕生成、通话分析、客服质检、直播字幕、语音助手、舆情分析
**不适用**: 仅需基础语音转文字且预算极低的场景（可用 Qwen3-ASR 过渡）
**竞品**: OpenAI Whisper、Google Speech-to-Text、AssemblyAI、Deepgram
**常搭配**: Qwen-Audio-TTS（语音合成，CosyVoice 已退役）、百炼平台（MaaS）、Qwen 系列（LLM）
<!-- SUMMARY_END -->

## 产品原理解析

### 一句话定位

阿里 FunAudioLLM 团队研发的**工业级语音识别工具包**，开源 16K+ Stars，百炼平台 ASR 产品线（2026-11-11 起售前主推为 qwen-audio-3.1-asr-flash），一次调用完成语音识别、语音检测、标点恢复、说话人分离、情感检测、音频事件识别六大能力。

### 底层原理（通俗版）

FunASR 是一套完整的语音理解流水线：原始音频输入 → VAD 切分语音段 → ASR 转写为文字 → 标点恢复 → 说话人标注 → 情感/事件识别。旗舰模型 Fun-ASR-Nano 采用 LLM-ASR 架构（MoE，30B 参数），处理速度达 170x 实时，vLLM 加速可达 340x。

论文：[Fun-ASR Technical Report](https://arxiv.org/html/2509.12508v3)（arxiv:2509.12508）

### 百炼平台模型矩阵

| 模型 ID | API 接入 | 场景 | 状态 |
|---------|----------|------|------|
| **fun-asr** | HTTP 异步 | 录音文件识别（批量转写，≤12h/2GB） | 系列主力 |
| **fun-asr-flash-2026-06-15** | HTTP 同步 | ≤5 分钟音频，流式/非流式返回 | 轻量快速 |
| **fun-asr-realtime** | WebSocket | 实时流式识别（边说边出字） | 实时 |
| fun-asr-mtl | HTTP 异步 | 多语言增强版 | 在售 |

> **Qwen3-ASR**（qwen3-asr-flash-filetrans / qwen3-asr-flash-realtime）仍可在百炼调用（旧版）；2026-11-11 起售前 ASR 主推为 qwen-audio-3.1-asr-flash（详见 qwen-audio-asr.md），FunASR 系列仍在售。另有 qwen-audio-3.1-captioner（2026-11-23 上架北京，音频全要素转写与分离），详见同一文档。

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 录音文件识别 | 单文件 ≤12 小时、≤2GB | 超大文件需拆分 |
| fun-asr-flash | ≤5 分钟音频 | 超长音频请用 fun-asr 异步版 |
| 上下文增强 | 仅 fun-asr-flash-2026-06-15 支持 | 其他模型不支持上下文增强 |

## 六大核心能力

| 能力 | 说明 | 典型场景 |
|------|------|----------|
| **语音识别（ASR）** | 端到端 ASR，50+ 语言，中文 7 大方言 + 26 种口音，自动语种检测 | 会议转写、字幕生成 |
| **语音检测（VAD）** | 毫秒级语音活动检测，自适应静音阈值 | 直播字幕、语音助手 |
| **标点恢复** | 自动添加标点 + 逆文本正则化（ITN） | 有声阅读、内容制作 |
| **说话人分离** | 自动识别"谁说了什么"，标注说话人 ID | 多人会议、客服质检 |
| **情感检测** | 识别开心/悲伤/愤怒/中性等情绪 | 客服质检、舆情分析 |
| **音频事件识别** | 检测背景音乐、掌声、笑声、哭声等 | 完整音频场景理解 |

## 语言覆盖

- **Fun-ASR-Nano（旗舰）**：31 语种，中文含 7 大方言 + 26 种地域口音
- **fun-asr 系列**：50+ 语言，中文含粤语、四川话等多种方言
- 支持自动语种检测与智能非人声过滤

## 定价

| 模型 | 服务区域 | 单价 |
|------|----------|------|
| fun-asr（录音文件识别） | 国际（新加坡） | $0.000035/秒 |
| fun-asr-realtime（实时识别） | 国际（新加坡） | $0.00009/秒 |
| fun-asr | 国内（华北2-北京） | $0.000032/秒 |
| fun-asr-flash | 国内（华北2-北京） | $0.00003/秒 |
| fun-asr-realtime | 国内（华北2-北京） | $0.000047/秒 |

## 适用边界分析

### ✅ 适用场景

| 场景 | 说明 | 典型客户/案例 |
|------|------|--------------|
| 会议批量转写 | 录音文件异步转写 + 说话人分离 | 企业办公、远程会议 |
| 实时字幕/直播转写 | WebSocket 流式识别，边说边出字 | 直播、在线教育 |
| 客服质检 | 情感检测 + 说话人分离 + 热词定制 | 呼叫中心、售后服务 |
| 多语言内容处理 | 50+ 语言 + 自动语种检测 | 跨境电商、全球化产品 |
| 私有化部署 | 开源 + OpenAI 兼容 API | 数据敏感型企业 |

### ❌ 不适用场景

| 场景 | 不适用原因 | 替代方案 |
|------|-----------|----------|
| 仅需基础转文字、成本敏感 | FunASR 六大能力过剩 | Qwen3-ASR（可过渡） |
| 超低延迟实时对话（<100ms） | WebSocket 仍有网络延迟 | 端侧 ASR 引擎 |

### ⚠️ 常见误解

| 误解 | 事实 |
|------|------|
| FunASR 只能做语音转文字 | 六大能力一次调用：ASR + VAD + 标点 + 说话人 + 情感 + 音频事件 |
| FunASR = Qwen3-ASR | 两者是独立模型系列，FunASR 来自 FunAudioLLM 团队 |

### 🕳️ 踩坑记录

| 日期 | 问题 | 场景 |
|------|------|------|
| 2026-07-04 | ASR 识别出原文中不存在的内容 | CosyVoice TTS 合成的长文本音频 → fun-asr 转写，原文为“深夜”但识别结果为“凌晨3点”。TTS 合成音频的声学特征与真人录音存在差异，ASR 语言模型在遇到模糊音节时会根据概率分布“补全”。TTS→ASR 链路中需对识别结果做二次校验 | 

## 关键配置与最佳实践

- **录音文件识别**：HTTP 异步任务，适合大文件批量转写
- **实时识别**：WebSocket 流式协议，适合直播/客服等实时场景
- **OpenAI 兼容 API**：标准 `/v1/audio/transcriptions` 接口，LangChain、AutoGen、Dify、Coze 等框架零改动对接
- **热词定制**：通过预设词表提升专有名词识别准确率
- **SDK 支持**：DashScope SDK（Java/Python）

### FunASR 生态三大模型选型

| 模型 | 定位 | 特点 |
|------|------|------|
| **Fun-ASR-Nano** | 旗舰全能型 | LLM-ASR，31 语种，170x RTF，MoE 30B |
| **Paraformer** | 中文专精 | 非自回归端到端，120x RTF，热词/时间戳 |
| **SenseVoice** | 多语言 + 情感 | 7.81% CER，多语言 + 情感检测一体化 |

## 竞品快速对照

| 维度 | FunASR (fun-asr) | OpenAI Whisper | Google STT |
|------|------------------|----------------|------------|
| 说话人分离 | ✅ | ❌ | 有限 |
| 情感检测 | ✅ | ❌ | ❌ |
| 方言覆盖 | 7 大方言 + 26 种口音 | 有限 | 有限 |
| 处理速度 | 170x RTF | [⚠️ 待补充] | [⚠️ 待补充] |
| 开源 | ✅ GitHub 16K+ Stars | ✅ GitHub | ❌ |
| OpenAI 兼容 API | ✅ | ✅（原生） | ❌ |

## 参考资料

- 百炼非实时语音识别：https://help.aliyun.com/zh/model-studio/non-realtime-speech-recognition-user-guide
- 百炼实时语音识别：https://help.aliyun.com/zh/model-studio/real-time-speech-recognition-user-guide
- 百炼模型定价：https://www.alibabacloud.com/help/zh/model-studio/model-pricing
- FunASR 官网：https://www.funasr.com/
- GitHub 开源仓库：https://github.com/modelscope/FunASR
- Fun-ASR 论文：https://arxiv.org/html/2509.12508v3

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-04 | 校验修复：常搭配由已退役的 CosyVoice 改为 Qwen-Audio-TTS；头部「最后更新」对齐实际修改；补记 captioner 上架 |
| 2026-11-11 | 补记：主推口径更新——售前 ASR 主推由 qwen-audio-3.0-asr-flash 移交 qwen-audio-3.1-asr-flash（正文已于当日改写，当时未记日志） |
| 2026-09-20 | 移除定价表「免费额度」列（用户规范：材料不再考虑免费额度）；主推口径更新：2026-09-18 起售前 ASR 主推移交 qwen-audio-3.0-asr-flash |
| 2026-09-02 | 校验修复（knowledge-verifier 2026-09-02 报告）：fun-asr-realtime 国内（北京）单价 $0.000085 → $0.000047（按国际站定价页 China (Beijing) 口径修正；新加坡 $0.00009 核实一致不变） |
| 2026-07-04 | 适用边界分析新增「踩坑记录」：TTS→ASR 链路中的 ASR 幻觉问题 |
| 2026-07-03 | 初始创建：基于 inbox/ai-knowledge-by-qoder-ai-native-agent-20260703.md 提炼 |
