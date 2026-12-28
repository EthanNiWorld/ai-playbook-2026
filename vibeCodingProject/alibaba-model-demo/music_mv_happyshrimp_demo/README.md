# Music MV Demo（能力自适应流水线）

给一个主题，自动产出一条 **90 秒以内、1080P / 24fps、带原唱音轨的叙事 MV**。默认模型为 qwen4-max、HappyShrimp 2.0、qwen-audio ASR 与 happywan-prime。

```
主题 → 创意与音乐总监：锁定歌词
     ├─ 音乐链：出歌 → 有序 ASR / 结构质检
     └─ 视觉链：视觉圣经与连续性约束（并行）
                  ↓
       模型能力档案 → 执行计划 → 锁定时间窗口与分镜
                  ↓
       并发视频任务 → 逐镜技术/VLM 质检 → 缺陷镜头局部修复
                  ↓
              ffmpeg 合成 → 成片验收
```

核心原则是 **模型弱时由工作流补偿，模型强时减少补偿**：当前 happywan-prime 按已验证的 45 秒原生多镜头能力调度，90 秒歌曲默认拆成 2 个生成单元；未来模型声明更长可靠时长后可自动收缩为整段。角色、产物契约和独立质检保持稳定，不通过增加 Agent 数量制造“扩展性”。

## 环境

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt   # requests / python-dotenv / pypinyin / Pillow
# 另需本机 ffmpeg、ffprobe
```

凭证读仓库根 `.env`（脚本向上自动查找，不硬编码路径）：

- `DASHSCOPE_API_KEY_CN_TEST`：北京业务空间 Key
- `DASHSCOPE_API_KEY_CN_URL`：同 workspace 端点（`{WorkspaceId}.cn-beijing.maas.aliyuncs.com/...`）

Key 与端点必须同地域配对；脚本只打印脱敏 host，不回显密钥与签名 URL。

## 用法

```bash
# 默认 quality：1080P、视觉 QA、每个缺陷镜头最多自动修复一次（产生视频费用）
python pipeline.py --theme "南京，游子带孩回乡" --name nanjing

# 快速草稿：720P、不做 VLM 评审；产物始终标记需要人工复核
python pipeline.py --theme "海边小城" --name seaside --profile draft

# 只到音乐 + ASR 质检
python pipeline.py --theme "海边小城" --name seaside --stop-after song

# 只到视觉圣经与锁定分镜，不产出视频费用
python pipeline.py --theme "海边小城" --name seaside --stop-after director

# 接入已声明同构 API 能力的新模型
python pipeline.py --theme "海边小城" --name future \
  --video-model future-video-model --music-model future-music-model \
  --capabilities-file /path/to/capabilities.json
```

产物在 `output/<name>/`：

| 文件 | 内容 |
|---|---|
| `lyrics.json` / `visual_bible.json` | 锁定歌词与全片视觉连续性约束，均带请求指纹 |
| `song_v1.mp3 / .wav / _meta.json` | 歌曲、相对产物路径与逐句时间戳，不含签名 URL |
| `asr_verify_v1.json` | 有序 ASR、歌词漂移、缺失/重复演唱与结构覆盖情况 |
| `execution_plan.json` | 模型能力快照、编排模式、分辨率和锁定时间窗口 |
| `shots.json` / `shots_manifest.json` | 兼容旧脚本的数组分镜，以及带指纹的恢复清单 |
| `shot_01.mp4… / shot_01_task.json` | 分段视频与任务状态；任务提交即记录 ID |
| `shot_01_qa.json…` | 技术检查、VLM 评审、缺陷与局部修复意见 |
| `timings.json` | 各阶段真实耗时与成功/失败状态 |
| `final.mp4` / `report.json` | 成片、`overall_pass`、人工复核状态与完整汇总 |

## 质检口径

### 音乐

- **原始锁定歌词是唯一基准**，接口返回歌词单独检查漂移，禁止用生成后的歌词给自己验收。
- 全曲先做有序、消耗式对齐，再逐行取字符与无调拼音匹配率的较大值；同一 ASR 片段不能被多行重复利用。
- 数字读音展开、平翘舌和前后鼻音归一，00后↔零零后、1701↔一七零一这类差异仍可放行。
- 同时检查时间戳中的缺失/额外演唱、全曲结构匹配和异常长度差；平均行匹配 ≥0.90 且无 <0.70 行才可通过。

### 视觉与整片

- 本地检查时长、可解码性、分辨率、帧率、黑帧与冻结帧；VLM 独审首/中/尾抽帧，检查分镜匹配、地域物件、文字和明显重复构图。
- VLM schema 或 `pass` 与缺陷列表矛盾时，评审视为无效；评审不可用只标记人工复核，不自动重烧视频。
- `quality` 档仅对明确缺陷做一次单镜修复。修复预算耗尽后仍可输出 best-effort 成片，但 `overall_pass=false`、状态为 `needs_human_review`。
- 剧情招牌必须清晰可读；负面词只拦字幕、水印、logo 和乱码。零容错文字仍应后期 PIL 叠加，不依赖生成模型拼写。

### 音画对齐

- 使用 **ffprobe 读取真实音频时长**，不依赖可能缺失的 usage 字段；分镜时长和切点由规划器锁定，不由 LLM 自由填写。
- 当前 happywan-prime 单段上限与优先调度时长均为 45 秒；人工分镜可覆盖自动窗口，但每段仍受模型能力约束，歌词内切点会写入 warnings。
- 视频关闭自动配乐，统一分辨率和 24fps 后贴原唱 WAV；最终再次校验成片时长与技术规格。

## 随模型能力扩展

`capabilities.py` 只保存已实测的可靠能力，不保存厂商宣传口径。新模型通过 JSON 档案接入；**新模型必须完整声明字段，已知模型的局部覆盖才允许省略**。以下 ID 仅为虚构示例，不代表已发布模型：

```json
{
  "schema_version": 1,
  "video_models": {
    "future-video-model": {
      "api_format": "happywan_async_v1",
      "min_shot_seconds": 8,
      "max_shot_seconds": 120,
      "preferred_shot_seconds": 90,
      "native_multi_shot": true,
      "supports_first_frame": true,
      "supports_reference_image": true,
      "supports_negative_prompt": true,
      "supports_prompt_extend": true,
      "supports_audio": true,
      "supports_watermark": true
    }
  },
  "music_models": {
    "future-music-model": {
      "max_song_seconds": 120,
      "supported_section_tags": ["[Intro]", "[Verse]", "[Chorus]", "[Outro]"],
      "supports_reference_audio": true
    }
  }
}
```

同一 `happywan_async_v1` 接口族可直接复用客户端；不同 API 形态需要新增适配器，能力档案不会假装消除协议差异。首帧与参考图仍是两种互斥路由。

## 成本参考（北京节点）

- 音乐：文生 **¥0.2 / 首**（不传参考音频；ASR 重试每版另计一首）；
- 视频：happywan-prime 1080P 输出 **$0.28 / 秒**，90 秒约 **$25**（`draft` 为 720P，约 $12.6）；输出审核失败不计费；缺陷镜头自动修复会另计生成秒数；
- 文本与评审：填词、视觉圣经、导演和逐镜 VLM 评审另计 token；局部修复会增加文本与视频调用。

## 断点与重跑

- 歌词、视觉圣经、分镜、音乐请求、视频请求均绑定有效请求指纹；修改主题、Prompt、负面词、模型能力或 QA 规则会正确使相关缓存失效。
- 任务提交即记录 ID。本地轮询超时保存为 `POLL_TIMEOUT`，重跑先续查原任务，不再次 POST；只有服务端终态失败才允许重新创建。
- 下载先写 `.part` 再原子替换。完整缓存还需通过媒体探测；损坏文件续查原任务重新下载，而不是新建付费任务。
- QA 缓存绑定视频 SHA-256、请求指纹、VLM 模型和评审规则版本；临时评审不可用不会永久粘住。
- 旧版没有请求指纹的任务文件不会自动重提，避免升级后重复计费；需换新输出目录或手工迁移。旧 `shots.json` 数组格式与 `real_image.py` 直接调用保持兼容。
- 同名输出目录不支持多进程并发写入；要重做作品请使用新 `--name`，不要边跑边删文件。
- 音乐编辑实测会自由改写他段且更贵，局部瑕疵优先整首重生成。

## 离线验证

```bash
python -m unittest discover -s tests -v
```

当前 49 个测试覆盖 45 秒长段与未来模型伸缩、人工窗口和歌词切点提醒、未知模型拒绝、歌词吸附回退、近音放行、漏唱/加唱/重复段、超时续查、原子下载、缓存零 LLM 调用、VLM 带图重审、ASR 与拼接血缘、执行历史保留、制作人署名归一化，以及 720P 真实 FFmpeg 字幕与音轨验收。测试使用桩与假端点，不访问真实生成服务。

历史版本曾完成 seaside/christmas 主题的真实端到端出片；能力自适应改造后已完成《问题不大》真实全链路 MV，包含 10 个短生成单元、逐镜 QA、逐句歌词和制作人署名。年轻角色酒吧版进一步复用同一音轨，以人工指定的 4 个 21–22 秒长生成单元完成新片，老版产物保持独立；这只是人工剪辑选择，不再作为模型默认时长档。单案例成功不代表所有主题的收益结论，仍需同题对照评估耗时与质量。

## 通用 MV Recipe Agent（推荐入口）

`mv_agent.py` 将自然语言或人工 JSON 统一编译为 `mv-recipe/v1`。LLM 只负责创意与 Recipe，不写 Python、不调用任意算子；确定性引擎负责校验、付费任务、转场、字幕、QA 与血缘。新主题、新照片或既有视频改版只需要换需求、Recipe 或素材声明。

| 通用算子 | 用途 | 必要字段 |
|---|---|---|
| `generated_video` | 调用当前视频模型生成缺失画面 | `prompt`、整数 `duration`，可选 `reference_assets`、`expected_people` |
| `image_motion` | 照片明亮背景、轻微推近 | `asset`、`duration`，可选 `effect.zoom_max` |
| `video_clip` | 裁剪既有视频 | `asset`、`source_start`、`duration` |

每个拼接点独立声明 `cut` 或 `fade`。素材文件只通过逻辑 ID 引用，报告只保存 ID 与 SHA-256，不保存原始文件名或本地路径。

```bash
# 1. LLM 只生成计划，不创建视频任务
.venv/bin/python mv_agent.py \
  --run-dir output/my_mv --source-dir output/my_song \
  --assets /path/to/assets.json --producer "费可 Ethan" \
  --request "用提供的素材做欢快开场，缺少的画面用模型补齐，少切镜" \
  --stop-after plan

# 2. 人工确认或修改 agent_recipe.json 后执行
.venv/bin/python mv_agent.py \
  --run-dir output/my_mv --source-dir output/my_song \
  --assets /path/to/assets.json --producer "费可 Ethan" \
  --recipe output/my_mv/agent_recipe.json

# 3. 本地 image_motion / video_clip 段人工抽帧后批准
.venv/bin/python mv_agent.py --run-dir output/my_mv --approve-local \
  --reviewer "Ethan" --review-notes "人物、构图和转场已复核"
```

`generated_video` 仍受模型能力与 ASR 血缘硬约束；本地段先进入 `needs_human_review`，不能因文件生成成功自动变绿。`opening_from_images.py` 现在只是把旧 CLI 翻译成 Recipe 的兼容壳，不再包含独立媒体处理逻辑。

## 用已验收歌曲制作 MV

`mv_from_song.py` 直接复用已有 MP3，不重新填词或出歌；`postprocess.py` 用 PIL 精确叠加逐句歌词和制作人署名，保留干净母版与带字幕成片。人工分镜可用 `--shots-file` 锁定，其时间窗口不再被自动规划器反向凑齐。制作独立改版时用 `--source-dir` 引用旧歌曲目录、`--run-dir` 指向新目录，避免覆盖老镜头。制作人可只传姓名，程序统一生成「制作人：姓名」。

```bash
.venv/bin/python mv_from_song.py \
  --run-dir output/new_year_no_problem_rap \
  --theme-file output/new_year_no_problem_rap/mv_brief.txt \
  --capabilities-file output/new_year_no_problem_rap/mv_capabilities.json \
  --shots-file output/new_year_no_problem_rap/shots_final.json \
  --producer "费可 Ethan"
```

在上述命令末尾追加 `--finalize-only` 可只刷新 QA 与交付状态，追加 `--postprocess-only` 可只重做歌词署名；两种模式都不会进入视频任务创建逻辑，也不允许改变既有分镜。执行耗时写入 `timings.json` 的当前 run 与 history，不再被缓存续跑覆盖。

新生成的 ASR 报告绑定 MP3、歌词与时间戳指纹；旧未签名报告只能用于既有本地成片整理，不能放行新付费生成。`assembly_report.json` 记录源音频、全部镜头与干净母版哈希，局部后期会同时校验歌曲、镜头 QA、拼接输入输出和字幕输入输出血缘。

`delivery_report.json` 只有镜头、后期、歌词事件、音轨、完整血缘和可见性检查全部满足时才允许 `succeeded`；修改字幕或署名不需重新生成视频。

## 用两张照片制作欢快开场

`opening_from_images.py` 是旧照片开场 CLI 的 Recipe 兼容壳；实际照片运动、视频裁剪、独立转场和后期均由 `mv_agent.py` 执行。新需求应优先直接使用通用 Recipe，而不是新增场景脚本。

## 真实案例 Eval-Based Loop

真实生成案例统一收录在 [eval-based-loop/](eval-based-loop/README.md)：案例清单保留原媒体引用、历史指标、当前缺陷和验收边界，不复制大文件，也不把历史视觉问题清洗成全绿。当前共 10 个真实案例，最新离线回放为 8 个 `pass`、2 个 `needs_review`、0 个 `fail`。

```bash
.venv/bin/python eval-based-loop/run_eval.py
```

回放只读取既有产物并生成 `eval-based-loop/reports/latest.json`，不调用任何生成 API。
