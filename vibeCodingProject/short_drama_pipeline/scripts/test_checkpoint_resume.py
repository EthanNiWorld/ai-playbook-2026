"""断点续传（checkpoint）单元测试：全程 mock，不调用任何真实模型。

覆盖三个场景（对应 2026-11-20 前端截图里的「网络重试耗尽」故障）：
1. 首跑在质量验收步抛 RuntimeError → checkpoint 应已保存分镜+图片，未保存 qa
2. 断点续跑 → 分镜/图像不重生成，验收重新执行并成功，最终标记 finished
3. 视频任务提交后再断（编辑提交时抛错）→ 续跑时已提交 task_id 不重复提交
   （image2video 调用次数不增长），仅重新提交编辑任务

运行：.venv/bin/python -u scripts/test_checkpoint_resume.py
"""
import json
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
import pipeline as pl  # noqa: E402

BOARD = {
    "title": "测试短剧",
    "logline": "测试用一句话剧情",
    "poster_prompt": "竖版海报",
    "character_ref_prompt": "主角标准像提示词",
    "scenes": [{
        "id": 1, "desc": "场景一", "dialogue": "台词",
        "shots": [
            {"shot_id": 1, "framing": "全景", "image_prompt": "镜头一首帧",
             "video_prompt": "镜头一运镜", "duration": 8},
            {"shot_id": 2, "framing": "特写", "image_prompt": "镜头二首帧",
             "video_prompt": "镜头二运镜", "duration": 8},
        ],
        "edit_instruction": "背景替换为雨夜街头",
    }],
}

# 口型路由变体：镜头2 标记 needs_lipsync（单 take + 跳过生成式编辑）
BOARD_LIPSYNC = json.loads(json.dumps(BOARD))
BOARD_LIPSYNC["scenes"][0]["shots"][1]["needs_lipsync"] = True

# 客户图库模式分镜：shots 带 seq 指向客户图（图先决）
BOARD_CUSTOM = json.loads(json.dumps(BOARD))
for s in BOARD_CUSTOM["scenes"][0]["shots"]:
    s["seq"] = s["shot_id"]

# 多角色变体：场景带 speaker（voice_map 路由验证用）
BOARD_MULTI = json.loads(json.dumps(BOARD_LIPSYNC))
BOARD_MULTI["scenes"][0]["speaker"] = "马老师"

# 预置分镜（--storyboard）：两场多角色分镜，scene_prompt 指名图1/图2 的小孩与图3 的男子
PRESET_BOARD = {
    "title": "预置短剧",
    "logline": "预置分镜测试",
    "poster_prompt": "竖版海报",
    "character_ref_prompt": "主角标准像提示词",
    "scenes": [
        {"id": sid, "desc": f"场景{sid}", "speaker": "", "dialogue": "", "voice_mood": "",
         "shots": [{"shot_id": 1, "seq": seq, "framing": "全景", "image_prompt": "镜头首帧",
                    "video_prompt": "镜头运镜", "duration": 8, "needs_lipsync": False}],
         "edit_instruction": "统一调色",
         "scene_prompt": ("图1与图2中的小女孩、小男孩和图3中的黑衣男子在湖边切磋"
                          if sid == 1 else "图2中的小男孩和图3中的黑衣男子在湖面上推手"),
         "scene_duration": 8}
        for sid, seq in ((1, 1), (2, 3))
    ],
}
# 场2 只传第 1、2 张参考图（ref_seqs）：提示词里的图号按本场传入顺序编号，不得再提图3
PRESET_BOARD["scenes"][1]["ref_seqs"] = [1, 2]
PRESET_BOARD["scenes"][1]["scene_prompt"] = "图1中的小女孩和图2中的小男孩在湖面上推手"


class FakeLLM:
    model = "qwen4-max"

    def __init__(self, *a, **k):
        self.calls = Counter()
        self.fail_at = None  # "review" / None

    @staticmethod
    def _encode_image(path, max_side=1024, quality=85):
        # mock：返回假 data URI（真实现走 PIL 降采样 base64）
        return "ZmFrZS1pbWc=", "image/jpeg"

    def generate_storyboard(self, theme, num_scenes):
        self.calls["storyboard"] += 1
        return json.loads(json.dumps(BOARD))

    def generate_storyboard_with_images(self, theme, image_paths, num_scenes=None):
        self.calls["storyboard_with_images"] += 1
        # mock：seq 已在 BOARD_CUSTOM 内预置，直接返回
        return json.loads(json.dumps(BOARD_CUSTOM))

    def review_image(self, local, desc, dialogue):
        self.calls["review"] += 1
        if self.fail_at == "review":
            raise RuntimeError("qwen4-max 网络重试耗尽")
        return {"pass": True, "score": 9, "issues": [], "summary": "符合分镜"}

    def pick_take(self, take_paths, shot_desc):
        self.calls["pick_take"] += 1
        return 0, "mock 挑 take1"


class FakeBailian:
    def __init__(self, *a, **k):
        self.calls = Counter()
        self.fail_at = None  # "video_edit" / None
        self.oneshots = []  # scene_oneshot 每次提交的 prompt 与参考图数

    def text2image(self, prompt, models, size=None):
        self.calls["text2image"] += 1
        return f"https://example/img/{self.calls['text2image']}.png", models[0]

    def download(self, url, path):
        self.calls["download"] += 1
        Path(path).write_bytes(b"fake-bytes")

    def image2video(self, prompt, url, models, resolution, duration):
        self.calls["image2video"] += 1
        return f"task-video-{self.calls['image2video']}", models[0]

    def ref2video(self, prompt, ref_urls, models, resolution, duration):
        self.calls["ref2video"] += 1
        return f"task-ref-{self.calls['ref2video']}", models[0]

    def lipsync2video(self, prompt, image_url, audio_url, models, resolution, duration):
        self.calls["lipsync2video"] += 1
        return f"task-lipsync-{self.calls['lipsync2video']}", models[0]

    def video_edit(self, prompt, video_url, models, resolution):
        self.calls["video_edit"] += 1
        if self.fail_at == "video_edit":
            raise RuntimeError("wan2.7-videoedit 网络重试耗尽")
        return f"task-edit-{self.calls['video_edit']}", models[0]

    def scene_oneshot(self, prompt, ref_image_urls, model_candidates, resolution="720P",
                      duration=10, ratio="3:4", audio=True, return_last_frame=True,
                      ref_audio_urls=None, first_frame_url=None):
        self.calls["scene_oneshot"] += 1
        tid = f"task-oneshot-{self.calls['scene_oneshot']}"
        self.oneshots.append({"prompt": prompt, "refs": len(ref_image_urls or []),
                             "first_frame": first_frame_url, "task": tid})
        return tid, model_candidates[0]


class FakeIMS:
    def __init__(self, real=False):
        self.real = real
        self.calls = Counter()

    def submit_subtitle_erase(self, *a):
        self.calls["erase"] += 1
        return f"ims-erase-{self.calls['erase']}"

    def submit_produce_job(self, *a):
        self.calls["produce"] += 1
        return f"ims-produce-{self.calls['produce']}"


class FakeTaskManager:
    def __init__(self, gen, ims, target_qps=10):
        self.tasks = []
        self.stats = {"queries": 0, "throttled": 0}

    def add_bailian_task(self, task_id, kind, label):
        rec = SimpleNamespace(task_id=task_id, kind=kind, label=label,
                              status="PENDING", info={})
        self.tasks.append(rec)
        return rec

    def add_ims_task(self, job_id, kind, label):
        rec = SimpleNamespace(task_id=job_id, kind=kind, label=label,
                              status="PENDING", info={})
        self.tasks.append(rec)
        return rec

    def poll_until_done(self, workers=8, max_wait=1200, log_every=30):
        for t in self.tasks:
            t.status = "SUCCEEDED"
            t.info = {"output": {"task_status": "SUCCEEDED",
                                 "video_url": f"https://example/{t.task_id}.mp4",
                                 "last_frame_url": f"https://example/{t.task_id}.jpg"}}
        return {t.label: (t.status, t.info) for t in self.tasks}


class Fakes:
    """一次注入到 pipeline 模块的 fake 集合，跨阶段保留调用计数。"""

    def __init__(self):
        self.llm = FakeLLM()
        self.gen = FakeBailian()
        self.ims = FakeIMS()

    def enter(self):
        patchers = [
            mock.patch.object(pl, "Qwen4MaxClient", lambda *a, **k: self.llm),
            mock.patch.object(pl, "BailianAsyncClient", lambda *a, **k: self.gen),
            mock.patch.object(pl, "IMSClient", lambda *a, **k: self.ims),
            mock.patch.object(pl, "TaskManager", lambda *a, **k: FakeTaskManager(*a, **k)),
            # 8.5 配音步含真实 TTS 调用，mock 环境置空避免扣费与外呼
            mock.patch.object(pl.ShortDramaPipeline, "_dub_final_cut",
                              lambda self, native_audio=False: None),
            # 口型音轨前置含真实 TTS + OSS 上传，mock 直接返回假 oss:// URL
            mock.patch.object(pl.ShortDramaPipeline, "_prep_driving_audio",
                              lambda self, sc, shot: "oss://fake/voice.mp3"),
            # 口型 take 下载后会尝试导入 make_dubbed_final（含真实凭证检查）
            # 并跑 ffmpeg 裁剪，mock 环境直接置空
            mock.patch.object(pl.ShortDramaPipeline, "_trim_lipsync_tail",
                              lambda self, *a, **k: None),
        ]
        for p in patchers:
            p.start()
        self._patchers = patchers

    def exit(self):
        for p in self._patchers:
            p.stop()


def load_ckpt(run_dir):
    with open(os.path.join(run_dir, "checkpoint.json")) as f:
        return json.load(f)


def main():
    tmp = tempfile.mkdtemp(prefix="sdp_ckpt_test_")
    config.OUTPUT_DIR = tmp  # 隔离：不污染真实 output/
    # RUNS_DIR 在 config 导入时已按原 OUTPUT_DIR 拼好，只改 OUTPUT_DIR 隔离不了
    # run 目录（mock 假数据会落进真实 output/runs），须一并指向临时目录
    config.RUNS_DIR = os.path.join(tmp, "runs")
    # 本单测场景 1-7 断言的是 legacy 逐镜头流程；one-shot 由场景 8 单独验证
    config.ONESHOT_MODE = False
    fakes = Fakes()
    fakes.enter()
    failures = []

    def check(name, cond, detail=""):
        flag = "✅" if cond else "❌"
        print(f"  {flag} {name}" + (f"（{detail}）" if detail and not cond else ""))
        if not cond:
            failures.append(name)

    try:
        # ---- 场景 1：首跑在质量验收步网络失败 ----
        print("\n[场景1] 首跑：质量验收步抛「网络重试耗尽」")
        fakes.llm.fail_at = "review"
        try:
            pl.ShortDramaPipeline(theme="测试短剧", num_scenes=1).run()
            check("首跑应抛出异常", False)
        except RuntimeError as e:
            check("首跑抛出 RuntimeError", "网络重试耗尽" in str(e), str(e))

        run_dir = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ckpt = load_ckpt(run_dir)
        check("分镜已存入 checkpoint", ckpt.get("storyboard", {}).get("title") == "测试短剧")
        check("图片产物已存入 checkpoint（镜头粒度）", "images" in ckpt and len(ckpt["images"]["stills"]) == 2)
        check("角色锚定图已存 checkpoint", bool(ckpt["images"].get("char_ref_url")))
        check("验收结果未保存（失败在先）", "qa_results" not in ckpt)
        check("poster.png 已落盘", (run_dir / "poster.png").is_file())
        check("charref_generated.png 已落盘", (run_dir / "charref_generated.png").is_file())
        check("shot1 首帧已落盘", (run_dir / "scene_1_shot1_still.png").is_file())
        check("shot2 首帧已落盘", (run_dir / "scene_1_shot2_still.png").is_file())
        check("未标记 finished", not ckpt.get("finished"))

        # ---- 场景 2：断点续跑，网络恢复 ----
        print("\n[场景2] 续跑：跳过分镜/图像，重做验收并跑完")
        fakes.llm.fail_at = None
        sb_before, img_before = fakes.llm.calls["storyboard"], fakes.gen.calls["text2image"]
        review_before = fakes.llm.calls["review"]  # 含场景 1 失败那一次
        report = pl.ShortDramaPipeline(resume_dir=str(run_dir)).run()
        check("复用同一 run 目录", report["run_dir"] == str(run_dir))
        check("分镜未重新生成", fakes.llm.calls["storyboard"] == sb_before)
        check("图像未重新生成", fakes.gen.calls["text2image"] == img_before)
        check("验收重新执行（镜头粒度 2 次）", fakes.llm.calls["review"] == review_before + 2)
        ckpt2 = load_ckpt(run_dir)
        check("验收结果已保存", ckpt2.get("qa_results", [{}])[0].get("pass") is True)
        # 双 take：2 镜头 × 2 take = 4 个任务；角色锚定走 ref2video
        check("视频任务已提交并存 task_id（双 take）", len(ckpt2.get("video_tasks", [])) == 4)
        check("挑优已执行（2 镜头各一次）", fakes.llm.calls["pick_take"] >= 2)
        check("IMS 任务已保存", len(ckpt2.get("ims_jobs", [])) == 2)
        check("成片已下载", (run_dir / "scene_1_edited.mp4").is_file())
        # 场景 2 内已跑完 → finished 应为 True
        check("已标记 finished", ckpt2.get("finished") is True)

        # ---- 场景 3：视频任务提交后再断，续跑不重复提交 ----
        print("\n[场景3] 编辑提交时断网 → 续跑复用已提交的 video task_id")
        # 重新制造一个未完成 run：新的首跑，视频任务落盘后让 video_edit 抛错
        # （run 目录命名带递增序号，连续新建不会同名碰撞）
        fakes.gen.fail_at = "video_edit"
        fakes.llm.fail_at = None
        fakes.gen.calls["ref2video"] = 0  # 计数归零便于断言
        try:
            pl.ShortDramaPipeline(theme="测试短剧", num_scenes=1).run()
            check("场景3首跑应抛出异常", False)
        except RuntimeError as e:
            check("场景3首跑抛出 RuntimeError", "videoedit" in str(e), str(e))
        run3 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ckpt3 = load_ckpt(run3)
        check("video task 已存 checkpoint（2镜头×2take=4）", len(ckpt3.get("video_tasks", [])) == 4)
        check("edit task 未存（失败在先）", not ckpt3.get("edit_tasks"))
        i2v_after_fail, edit_after_fail = (
            fakes.gen.calls["ref2video"], fakes.gen.calls["video_edit"])

        fakes.gen.fail_at = None
        report3 = pl.ShortDramaPipeline(resume_dir=str(run3)).run()
        check("续跑后 ref2video 未重复调用",
              fakes.gen.calls["ref2video"] == i2v_after_fail,
              f"实际调用 {fakes.gen.calls['ref2video']} 次（失败时已提交 {i2v_after_fail} 次）")
        check("续跑后 video_edit 重新提交 1 次",
              fakes.gen.calls["video_edit"] == edit_after_fail + 1)
        check("场景3 成片已下载", (run3 / "scene_1_edited.mp4").is_file())
        ckpt4 = load_ckpt(run3)
        check("场景3 已标记 finished", ckpt4.get("finished") is True)
        check("已完成的 run 不再可续跑",
              (load_ckpt(run_dir).get("finished") is True
               and load_ckpt(run3).get("finished") is True))

        # ---- 场景 4：口型镜头路由（单 take + 跳过生成式编辑） ----
        print("\n[场景4] needs_lipsync 镜头：wan2.7-i2v 单 take，场景跳过 videoedit")
        orig_board = FakeLLM.generate_storyboard
        FakeLLM.generate_storyboard = lambda self, theme, num_scenes: json.loads(json.dumps(BOARD_LIPSYNC))
        try:
            pl.ShortDramaPipeline(theme="测试短剧", num_scenes=1).run()
        finally:
            FakeLLM.generate_storyboard = orig_board
        run4 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ckpt5 = load_ckpt(run4)
        vt = ckpt5.get("video_tasks", [])
        check("口型镜头走 lipsync2video（1 次）", fakes.gen.calls["lipsync2video"] >= 1)
        check("口型镜头单 take（总任务 2+1=3）", len(vt) == 3,
              f"实际 {len(vt)}")
        check("checkpoint 带 lipsync 标记",
              any(t.get("lipsync") and t.get("shot_id") == 2 for t in vt))
        check("口型任务带台词指纹（dialogue_hash）",
              all(t.get("dialogue_hash") for t in vt if t.get("lipsync")))
        check("含口型镜头的场景跳过生成式编辑", not ckpt5.get("edit_tasks"))
        check("口型场景成片已产出（原片直拷）", (run4 / "scene_1_edited.mp4").is_file())
        check("场景4 已标记 finished", ckpt5.get("finished") is True)

        # ---- 场景 5：客户图库模式（图先决，跳过 AI 生图） ----
        print("\n[场景5] 客户图库：看图写分镜 + 客户图直作首帧，无 text2image")
        fake_imgs = []
        for i in range(2):
            p = os.path.join(tmp, f"client_{i + 1}.png")
            with open(p, "wb") as f:
                f.write(b"fake-img")
            fake_imgs.append(p)
        ti_before = fakes.gen.calls["text2image"]
        pl.ShortDramaPipeline(theme="测试短剧", num_scenes=None,
                              custom_images=fake_imgs).run()
        run5 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ckpt6 = load_ckpt(run5)
        check("看图写分镜已调用", fakes.llm.calls["storyboard_with_images"] >= 1)
        check("AI 生图被跳过", fakes.gen.calls["text2image"] == ti_before)
        check("客户图已归档进 run 目录",
              (run5 / "custom_01.png").is_file() and (run5 / "custom_02.png").is_file())
        check("checkpoint 记录 custom 模式与图路径",
              ckpt6.get("custom_images") and ckpt6["images"].get("custom") is True
              and len(ckpt6["images"]["stills"]) == 2)
        check("镜头首帧指向客户图",
              ckpt6["images"]["stills"][0]["local"] == "custom_01.png"
              and ckpt6["images"]["stills"][1]["local"] == "custom_02.png")
        check("视频任务正常提交（首帧 data URI）", len(ckpt6.get("video_tasks", [])) == 4)
        check("客户图库成片已产出", (run5 / "scene_1_edited.mp4").is_file())
        check("场景5 已标记 finished", ckpt6.get("finished") is True)

        # ---- 场景 6：多角色音色路由（voice_map + speaker） ----
        print("\n[场景6] 多角色：speaker=马老师 → voice_map 路由对应克隆音色")
        orig_board2 = FakeLLM.generate_storyboard
        FakeLLM.generate_storyboard = lambda self, theme, num_scenes: json.loads(json.dumps(BOARD_MULTI))
        try:
            pl.ShortDramaPipeline(
                theme="测试短剧", num_scenes=1,
                custom_voice={"马老师": "voice-malaoshi-fake", "于总": "voice-yuzong-fake"},
            ).run()
        finally:
            FakeLLM.generate_storyboard = orig_board2
        run6 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ckpt7 = load_ckpt(run6)
        check("多角色 voice_map 已落 checkpoint",
              isinstance(ckpt7.get("custom_voice"), dict)
              and ckpt7["custom_voice"].get("马老师") == "voice-malaoshi-fake")
        check("分镜 speaker 已记录",
              ckpt7["storyboard"]["scenes"][0].get("speaker") == "马老师")
        # FakeBailian 不感知音色，验证点在路由无异常走完全流程
        check("多角色模式成片已产出", (run6 / "scene_1_edited.mp4").is_file())
        check("场景6 已标记 finished", ckpt7.get("finished") is True)

        # ---- 场景 7：口型镜头改词后续跑 → 旧任务作废重新提交 ----
        print("\n[场景7] 改台词后续跑：旧口型任务作废重新提交（dialogue_hash 失效）")
        orig_board3 = FakeLLM.generate_storyboard
        FakeLLM.generate_storyboard = lambda self, theme, num_scenes: json.loads(json.dumps(BOARD_LIPSYNC))
        try:
            pl.ShortDramaPipeline(theme="测试短剧", num_scenes=1).run()
        finally:
            FakeLLM.generate_storyboard = orig_board3
        run7 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ck8 = load_ckpt(run7)
        ls_calls_before = fakes.gen.calls["lipsync2video"]
        vt_before = [t for t in ck8.get("video_tasks", []) if t.get("lipsync")]
        check("改词前口型任务已存（单 take）", len(vt_before) == 1,
              f"实际 {len(vt_before)}")
        # 模拟打磨模式人工改台词：storyboard.json 与 checkpoint 同步改
        ck8["storyboard"]["scenes"][0]["dialogue"] = "改词后的全新台词"
        with open(os.path.join(run7, "storyboard.json"), "w") as f:
            json.dump(ck8["storyboard"], f, ensure_ascii=False)
        with open(os.path.join(run7, "checkpoint.json"), "w") as f:
            json.dump(ck8, f, ensure_ascii=False)
        ls_non_before = fakes.gen.calls["ref2video"]
        pl.ShortDramaPipeline(resume_dir=str(run7)).run()
        ck9 = load_ckpt(run7)
        vt_after = [t for t in ck9.get("video_tasks", [])
                    if t.get("lipsync") and t.get("scene_id") == 1]
        check("改词后口型任务重新提交 1 次",
              fakes.gen.calls["lipsync2video"] == ls_calls_before + 1)
        check("非口型镜头不受改词影响（ref2video 未重提）",
              fakes.gen.calls["ref2video"] == ls_non_before)
        check("旧口型任务记录已替换（不残留旧 task_id）",
              len(vt_after) == 1 and vt_after[0]["task_id"] != vt_before[0]["task_id"])
        check("新任务带新台词指纹",
              vt_after[0].get("dialogue_hash") not in (None, vt_before[0].get("dialogue_hash")))

        # ---- 场景 8：整场一镜（one-shot）冒烟 ----
        print("\n[场景8] 整场一镜：每场 1 任务、多参考 + 原生音频，无 take 挑优/无编辑步")
        import types
        fake_qa = types.ModuleType("qa_dubbing")  # 拦住真实 ASR 请求，避免 mock 环境外呼
        fake_qa.asr = lambda p: "台词"
        fake_qa.similarity = lambda a, b: 1.0
        sys.modules["qa_dubbing"] = fake_qa
        config.ONESHOT_MODE = True
        ti_before8 = fakes.gen.calls["text2image"]
        pick_before8 = fakes.llm.calls["pick_take"]
        try:
            report8 = pl.ShortDramaPipeline(theme="测试短剧", num_scenes=1).run()
        finally:
            config.ONESHOT_MODE = False
            sys.modules.pop("qa_dubbing", None)
        run8 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ck10 = load_ckpt(run8)
        check("one-shot 报告标记 mode=oneshot", report8.get("mode") == "oneshot")
        check("图像只生成 2 张（海报 + 角色锚定）",
              fakes.gen.calls["text2image"] == ti_before8 + 2,
              f"实际新增 {fakes.gen.calls['text2image'] - ti_before8} 次")
        check("每场景 1 个视频任务", len(ck10.get("video_tasks", [])) == 1,
              f"实际 {len(ck10.get('video_tasks', []))}")
        check("任务记录带 prompt_hash 与 oneshot 标记",
              all(t.get("prompt_hash") and t.get("oneshot") for t in ck10["video_tasks"]))
        check("单 take 不走挑优", fakes.llm.calls["pick_take"] == pick_before8)
        check("无生成式编辑任务", not ck10.get("edit_tasks"))
        check("one-shot 成片已产出", (run8 / "scene_1_edited.mp4").is_file())
        check("one-shot 已标记 finished", ck10.get("finished") is True)
        check("报告含各步耗时", isinstance(report8.get("timings"), dict)
              and "video_poll" in report8["timings"])
        single_ref_prompt = fakes.gen.oneshots[-1]["prompt"]

        # ---- 场景 9：预置分镜（--storyboard）+ 多参考图的人物一致约束 ----
        print("\n[场景9] 预置分镜：跳过 qwen4-max 分镜，多参考图时不再写死「与图1一致」")
        preset_path = os.path.join(tmp, "preset_board.json")
        with open(preset_path, "w") as f:
            json.dump(PRESET_BOARD, f, ensure_ascii=False)
        fake_imgs3 = []
        for i in range(3):
            p = os.path.join(tmp, "client3_{0}.png".format(i + 1))
            with open(p, "wb") as f:
                f.write(b"fake-img")
            fake_imgs3.append(p)
        config.ONESHOT_MODE = True
        sb_before9 = (fakes.llm.calls["storyboard"], fakes.llm.calls["storyboard_with_images"])
        n_runs_before9 = len(list(Path(config.RUNS_DIR).glob("run_*")))
        # 图号拦截：分镜引用图3 却只传 2 张图，调用模型前报错且不新建 run 目录
        try:
            pl.ShortDramaPipeline(custom_images=fake_imgs3[:2], storyboard=preset_path)
            check("图号超出参考图数应报错", False)
        except ValueError as e:
            check("图号超出参考图数时在调用模型前拦截", "图3" in str(e), str(e))
        check("拦截后未新建 run 目录",
              len(list(Path(config.RUNS_DIR).glob("run_*"))) == n_runs_before9)
        # ref_seqs 越界同样在调用模型前拦截
        bad_board = json.loads(json.dumps(PRESET_BOARD))
        bad_board["scenes"][0]["ref_seqs"] = [1, 9]
        with open(os.path.join(tmp, "bad_board.json"), "w") as f:
            json.dump(bad_board, f, ensure_ascii=False)
        try:
            pl.ShortDramaPipeline(custom_images=fake_imgs3,
                                  storyboard=os.path.join(tmp, "bad_board.json"))
            check("ref_seqs 越界应报错", False)
        except ValueError as e:
            check("ref_seqs 越界时在调用模型前拦截", "图9" in str(e), str(e))
        check("ref_seqs 越界拦截后未新建 run 目录",
              len(list(Path(config.RUNS_DIR).glob("run_*"))) == n_runs_before9)
        try:
            report9 = pl.ShortDramaPipeline(custom_images=fake_imgs3,
                                            storyboard=preset_path).run()
        finally:
            config.ONESHOT_MODE = False
        run9 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
        ck11 = load_ckpt(run9)
        check("未调用 qwen4-max 分镜（自动/看图两条路径均未走）",
              (fakes.llm.calls["storyboard"], fakes.llm.calls["storyboard_with_images"]) == sb_before9)
        check("报告 models_used 不含 qwen4-max", "qwen4-max" not in report9.get("models_used", []),
              str(report9.get("models_used")))
        with open(os.path.join(run9, "storyboard.json")) as f:
            sb9 = json.load(f)
        check("分镜取自预置文件", sb9["title"] == "预置短剧" and len(sb9["scenes"]) == 2)
        check("checkpoint 记录预置分镜与场数",
              ck11.get("storyboard", {}).get("title") == "预置短剧" and ck11.get("num_scenes") == 2)
        check("3 张客户图按传入顺序归档",
              all((run9 / f"custom_0{i}.png").is_file() for i in range(1, 4)))
        check("每场 1 个视频任务（共 2 个）", len(ck11.get("video_tasks", [])) == 2,
              f"实际 {len(ck11.get('video_tasks', []))}")
        shots9 = fakes.gen.oneshots[-2:]
        check("未指定 ref_seqs 的场景提交全部 3 张参考图", shots9[0]["refs"] == 3,
              str(shots9[0]["refs"]))
        check("指定 ref_seqs 的场景只提交 2 张参考图", shots9[1]["refs"] == 2,
              str(shots9[1]["refs"]))
        check("多参考图时人物约束按本场参考图数编号",
              "图1至图3" in shots9[0]["prompt"] and "图1至图2" in shots9[1]["prompt"]
              and "与图1保持一致" not in shots9[0]["prompt"])
        check("单参考图（场景8）仍约束与图1一致", "与图1保持一致" in single_ref_prompt)
        check("预置的 scene_prompt 原样喂给视频模型",
              all(PRESET_BOARD["scenes"][i]["scene_prompt"] in shots9[i]["prompt"] for i in range(2)))
        check("场景9 已标记 finished", ck11.get("finished") is True)

        # ---- 场景 10：场间接续（上一场尾帧作下一场首帧，逐场串行） ----
        print("\n[场景10] 场间接续：尾帧作下一场首帧，接续的场景不再传参考图")
        config.ONESHOT_MODE, config.ONESHOT_CHAIN = True, True
        try:
            board10 = json.loads(json.dumps(PRESET_BOARD))
            chain_text = "首帧中的小女孩和小男孩继续在江面上推手过招"
            for sc in board10["scenes"][1:]:
                sc["chain_prompt"] = chain_text
            path10 = os.path.join(tmp, "chain_board.json")
            with open(path10, "w") as f:
                json.dump(board10, f, ensure_ascii=False)
            report10 = pl.ShortDramaPipeline(custom_images=fake_imgs3, storyboard=path10).run()
            run10 = sorted(Path(config.RUNS_DIR).glob("run_*"))[-1]
            ck10 = load_ckpt(run10)
            shots10 = fakes.gen.oneshots[-2:]
            check("首场仍传全部参考图、无首帧",
                  shots10[0]["refs"] == 3 and shots10[0]["first_frame"] is None)
            check("下一场以首场尾帧为首帧且不传参考图",
                  shots10[1]["first_frame"] == f"https://example/{shots10[0]['task']}.jpg"
                  and shots10[1]["refs"] == 0, str(shots10[1]))
            check("接续场景用 chain_prompt 且人物以首帧为准",
                  chain_text in shots10[1]["prompt"] and "和视频首帧保持一致" in shots10[1]["prompt"]
                  and "图1至图3" not in shots10[1]["prompt"])
            tasks10 = sorted(ck10["video_tasks"], key=lambda t: t["scene_id"])
            check("checkpoint 记录接续标记与尾帧 URL（供续跑）",
                  tasks10[0]["chained"] is False and tasks10[1]["chained"] is True
                  and tasks10[0]["last_frame_url"].endswith(".jpg"), str(tasks10))
            check("场景10 已标记 finished", ck10.get("finished") is True)
            # 缺 chain_prompt / chain_prompt 引用图号：调用模型前拦截
            for bad_chain, want in (("", "缺少 chain_prompt"),
                                    ("图1中的小女孩继续推手", "不能引用图号")):
                bad_board = json.loads(json.dumps(board10))
                bad_board["scenes"][1]["chain_prompt"] = bad_chain
                with open(path10, "w") as f:
                    json.dump(bad_board, f, ensure_ascii=False)
                n_before = len(list(Path(config.RUNS_DIR).glob("run_*")))
                try:
                    pl.ShortDramaPipeline(custom_images=fake_imgs3, storyboard=path10)
                    check(f"chain_prompt={bad_chain!r} 应报错", False)
                except ValueError as e:
                    check(f"chain_prompt={bad_chain!r} 在调用模型前拦截", want in str(e), str(e))
                check("拦截后未新建 run 目录",
                      len(list(Path(config.RUNS_DIR).glob("run_*"))) == n_before)
        finally:
            config.ONESHOT_MODE, config.ONESHOT_CHAIN = False, False
    finally:
        fakes.exit()
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    if failures:
        print(f"❌ 失败 {len(failures)} 项: {failures}")
        sys.exit(1)
    print("✅ 全部断言通过（10 个场景：1-7 legacy 逐镜头流程，8 整场一镜，9 预置分镜与多参考图约束，10 场间接续）")


if __name__ == "__main__":
    main()
