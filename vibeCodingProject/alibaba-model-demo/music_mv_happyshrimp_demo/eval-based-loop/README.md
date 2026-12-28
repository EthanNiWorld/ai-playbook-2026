# MV Eval-Based Loop

把真实生成过的案例沉淀为**可离线回放的证据库**。案例清单记录输入范围、原产物、历史指标、当前已知缺陷和验收边界；回放器只读取本地文件，不调用任何音乐、文本或视频生成 API。

## 原则

- 不移动、不复制大媒体，使用相对路径引用 `output/` 或早期南京案例原目录，保留旧脚本和断点恢复兼容性。
- 不把历史问题清洗成全绿：技术通过、视觉待复核、真实失败分别记录。
- `pass` 只表示当前 case 声明的验收范围通过，不代表音色、听感或视觉已经人工认可。
- `needs_review` 表示技术证据可回放，但存在已知视觉缺陷、人工复核要求或素材授权事项。
- `fail` 表示文件缺失、媒体不可读或明确检查项未通过。

## 当前真实案例

| Case | 范围 | 预期回放结论 |
|---|---|---|
| `nanjing_regeneration` | 南京歌曲 v1 加唱/咬字问题 → v2 重生成 → 两段 MV | `pass`（历史验收范围） |
| `seaside_test` | 海边歌曲、ASR 与三段分镜，未出视频 | `pass` |
| `christmas_nanjing` | 圣诞长段文生完整 MV | `needs_review`：重复构图、招牌虚化、外币 |
| `christmas_real_image` | 第一段拆成 3 个短镜并用实景首帧重做 | `needs_review`：视觉与素材授权仍须复核 |
| `new_year_guihua_rap` | 元旦说唱《桂花同载酒》，87.03 秒 | `pass`（歌曲结构范围） |
| `new_year_no_problem_rap` | 元旦欢快洒脱说唱《问题不大》，87.03 秒 | `pass`（歌曲结构范围） |
| `new_year_no_problem_mv` | 《问题不大》带歌词完整MV，含制作人署名 | `pass`（视觉、歌词、音轨与交付状态） |
| `new_year_no_problem_youth_mv` | 年轻主角、四段长镜、南京酒吧高潮版 | `pass`（视觉、歌词、音轨与交付状态） |
| `new_year_no_problem_happy_opening_mv` | 双照片6秒欢快开场，接入既有四段版 | `pass`（本地编辑、完整血缘与交付状态） |
| `new_year_no_problem_fresh_cast_mv` | 2男2女人物参考、45+36秒长段Recipe版 | `pass`（人物专项QA、完整血缘与交付状态） |

项目 `tests/` 另有 49 个无网络单元测试，覆盖模型能力伸缩、任务恢复、缓存、音乐与视觉 QA、PIL 字幕事件和真实 FFmpeg 合成；它们与这里的真实 API 案例互补，不相互替代。

## 运行

在项目根目录执行：

```bash
# 回放全部案例，生成 reports/latest.json
.venv/bin/python eval-based-loop/run_eval.py

# 只回放一个案例
.venv/bin/python eval-based-loop/run_eval.py --case new_year_guihua_rap

# 严格模式：needs_review 也返回非零退出码
.venv/bin/python eval-based-loop/run_eval.py --strict
```

默认情况下，存在 `needs_review` 不阻断命令，存在 `fail` 才返回 1。报告中的 `checks` 是本次根据实际文件重新计算的结果，`observed` 保存音频、ASR、分镜和成片技术观测值。

## 新案例如何进入闭环

1. 在 `cases/` 新建 `<case_id>.json`，沿用 `mv-eval-case/v1`。
2. `run_dir` 使用项目根相对路径；早期跨项目证据可放在工作区内，但不允许绝对路径或逃逸工作区。
3. `artifacts` 只引用真实存在的文件，`expect` 只写该案例实际应验收的指标；复用旧歌曲的新 MV 用 `based_on_case` 和 `assembly_report.json` 校验源音轨、拼接、干净母版、后期与最终文件血缘，不复制媒体。
4. 历史失败放在 `historical_defects`；当前仍存在的缺陷放在 `known_defects`；需要人工或授权复核时设置 `manual_review_required=true`。
5. 先跑离线回放，再决定是否进行付费重生成。不要用新一轮模型输出覆盖旧证据。

## 后续可扩展

- 增加新旧报告的同 case 对比，而不只比较汇总分数。
- 将视觉 QA 的逐镜缺陷纳入回归，避免仅依赖 ffprobe 技术指标。
- 记录每次模型能力档案版本，观察同一案例随模型增强是否减少分镜和返修。
