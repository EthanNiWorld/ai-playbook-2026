# Music MV Demo（qwen4-max + HappyShrimp + happywan-prime）

给一个主题，自动产出一条 **90 秒以内、1080P / 24fps、带原唱音轨的叙事 MV**。

```
主题 → qwen4-max 填词 → HappyShrimp 2.0 出歌 → qwen-audio ASR 质检
     → qwen4-max 导演分镜 → happywan-prime 分段出片 → ffmpeg 拼接贴音轨 → final.mp4
```

## 环境

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt   # requests / python-dotenv / pypinyin
# 另需本机 ffmpeg、ffprobe
```

凭证读仓库根 `.env`（脚本向上自动查找，不硬编码路径）：

- `DASHSCOPE_API_KEY_CN_TEST`：北京业务空间 Key
- `DASHSCOPE_API_KEY_CN_URL`：同 workspace 端点（`{WorkspaceId}.cn-beijing.maas.aliyuncs.com/...`）

Key 与端点必须同地域配对；脚本只打印脱敏 host，不回显密钥与签名 URL。

## 用法

```bash
# 全流程（产生视频费用，见下）
python pipeline.py --theme "南京，游子带孩回乡" --name nanjing

# 只到音乐 + ASR 质检（约 ¥0.2 + 少量文本 token）
python pipeline.py --theme "海边小城" --name seaside --stop-after song

# 只到导演分镜，先看 shots.json 再决定出不出片
python pipeline.py --theme "海边小城" --name seaside --stop-after director
```

产物在 `output/<name>/`：

| 文件 | 内容 |
|---|---|
| `lyrics.json` | qwen4-max 填词（title / style_prompt / lyrics） |
| `song_v1.mp3 / .wav / _meta.json` | 歌曲与逐句时间戳 `timed_lyrics`（不含签名 URL） |
| `asr_verify_v1.json` | ASR 质检逐行结果与判定口径 |
| `shots.json` | 导演分镜（起止秒 + 秒级镜头 prompt） |
| `shot_01.mp4… / shot_01_task.json` | 分段视频与任务 ID（断点续跑用） |
| `final.mp4` / `report.json` | 成片与汇总 |

## 质检口径（ASR）

- 每行取 **字符匹配率** 与 **无调拼音匹配率** 的较大值：数字按读音展开（00后↔零零后、1701↔一七零一），平翘舌、前后鼻音合并；结果带 `via: char / pinyin` 标记，近音听写差异不误判为改词。
- 通过线：**平均 ≥0.90 且无 <0.70 的行**；未通过自动带修正意见重生成 1 次，仍不过则停下交人工，不反复烧钱。
- 该口径抓的是**漏句 / 加唱 / 改词**，不逐字审判唱歌 ASR 的同音差异。

## 防画面乱码（分层而非一刀切）

剧情需要的招牌（如「南京大排档」）是叙事的一部分，不能简单禁掉，策略是：

1. 导演默认避免可读文字；**若剧情确需招牌/店名，全片只允许一处、短（≤4 汉字或 1 英文单词）、大且清晰**，其余场景仍禁文字，拿不准就远景/背影/虚化；
2. 视频 `negative_prompt` 只拦字幕、水印、logo、乱码小字（garbled / random letters / blurry small text），不误伤剧情招牌；
3. `watermark=False` + `prompt_extend=False`（防自动扩写冲淡指令）；**真正需要准确呈现的文字（店名、字幕）一律后期 PIL 叠加**，不依赖生成模型拼写。

## 音画对齐

- 导演输入含 `timed_lyrics`，分镜切点要求落在间奏 / 段落边界，单段 ≤45s（happywan-prime 上限）且 ≥8s（低档位会被平台截成 2s）；
- 视频关闭自动配乐，拼接时统一 1920×1080 / 24fps 后贴原唱 WAV；
- 总长偏差 >0.5s 时视频微变速对齐（±3% 以内），`-shortest` 收尾。

## 成本参考（北京节点）

- 音乐：文生 **¥0.2 / 首**（不传参考音频；ASR 重试每版另计一首）；
- 视频：happywan-prime 1080P 输出 **$0.28 / 秒**，90 秒约 **$25**（720P 约 $12.6，改 `config.VIDEO_RESOLUTION` 即可）；输出审核失败不计费；
- 文本：qwen4-max 填词 + 导演各一次，成本可忽略。

## 断点与重跑

- 视频 `shot_XX_task.json` 记录 task_id，重跑自动续查，不重复创建计费任务；
- 要重做某一镜头：删除对应 `shot_XX.mp4` 与 `shot_XX_task.json` 再跑，其他镜头复用；
- 音乐编辑（传原曲改局部）实测会自由改写他段且更贵，**局部瑕疵优先整首重生成**，不要用编辑通道反复试。

## 已验证

`output/seaside_test/`：主题「雨后的海边小城，孩子第一次看见海」——填词《第一次看见海》，歌曲 89.99s，ASR 21/21 行通过（平均 0.9941），导演产出 3 段分镜（24.56 / 41.76 / 23.67 秒）。
