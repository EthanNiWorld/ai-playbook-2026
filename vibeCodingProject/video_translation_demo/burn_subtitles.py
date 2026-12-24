"""
通用视频字幕烧录工具（PIL 渲染字幕 PNG + ffmpeg overlay）

不依赖 ffmpeg 的 drawtext/subtitles 滤镜（本机 homebrew ffmpeg 未编入
libfreetype/libass），overlay 是基础滤镜，任何 ffmpeg 构建均可用。

输入：视频 + 字幕 JSON [{start, end, en, zh?}]（秒，zh 可选作为第二行）
输出：烧录中英双语字幕后的 mp4（音轨 copy，不重编码音频）

字体：英文 Helvetica / 中文 Hiragino Sans GB（macOS 实测可用；
     PingFang.ttc 在 PIL 下会 OSError，勿用）。

用法：
  .venv/bin/python burn_subtitles.py <视频> <字幕JSON> <输出mp4>
"""
import os
import sys
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

EN_FONT = "/System/Library/Fonts/Helvetica.ttc"
ZH_FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def probe_video(video_path: str):
    r = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries",
         "format=duration:stream=width,height", "-of", "json", video_path],
        capture_output=True, text=True, check=True,
    )
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s.get("width"))
    return v["width"], v["height"], float(d["format"]["duration"])


def _has_cjk(s: str) -> bool:
    return any('\u4e00' <= c <= '\u9fff' for c in s)


def render_segment(seg, W, H, path, en_size=36, zh_size=28, background=False):
    """渲染整帧透明字幕 PNG。默认无底条（透明背景），文字靠描边保证可读性；
    background=True 时才画半透明圆角底条。主行含中文时自动切换中文字体。"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    en = seg["en"].strip()
    zh = (seg.get("zh") or "").strip()
    main_is_cjk = _has_cjk(en)
    en_font = ImageFont.truetype(ZH_FONT if main_is_cjk else EN_FONT, en_size)

    # 英文过长时按宽度折行（保持简单：单行放不下的按空格断两行）
    def _wrap(text, font, max_w):
        if d.textlength(text, font=font) <= max_w:
            return [text]
        if main_is_cjk and " " not in text:  # 中文无空格：按字符折行
            lines, cur = [], ""
            for ch in text:
                if d.textlength(cur + ch, font=font) <= max_w:
                    cur += ch
                else:
                    lines.append(cur)
                    cur = ch
            if cur:
                lines.append(cur)
            return lines
        words, lines, cur = text.split(), [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if d.textlength(trial, font=font) <= max_w:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    en_lines = _wrap(en, en_font, int(W * 0.86))
    zh_font = ImageFont.truetype(ZH_FONT, zh_size) if zh else None

    pad, gap, line_gap = 18, 10, 6
    en_h = en_size + 8
    zh_h = zh_size + 6 if zh else 0
    text_h = len(en_lines) * en_h + (len(en_lines) - 1) * line_gap + (gap + zh_h if zh else 0)
    bottom_margin = int(H * 0.09)  # 抬高字幕，避开播放器悬浮进度条/控件遮挡区（约底部 60-100px）
    y0 = H - bottom_margin - text_h  # 文本块顶部（无底条时即文字排版基准）

    if background:
        bar_w = int(W * 0.9)
        bar_h = text_h + pad * 2
        d.rounded_rectangle([(W - bar_w) // 2, y0 - pad, (W + bar_w) // 2, y0 + text_h + pad],
                            radius=14, fill=(0, 0, 0, 140))

    # 商用字幕样式：白字 + 柔化阴影（无硬底条、无粗描边，避免小尺寸下整行糊成暗带）
    # 1) 文字画到独立透明层（白字 + 1px 细描边）
    text_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    ty = y0
    for line in en_lines:
        lw = td.textlength(line, font=en_font)
        td.text(((W - lw) / 2, ty), line, font=en_font,
                fill=(255, 255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 200))
        ty += en_h + line_gap
    if zh:
        ty += gap - line_gap
        lw = td.textlength(zh, font=zh_font)
        td.text(((W - lw) / 2, ty), zh, font=zh_font,
                fill=(235, 235, 235, 255), stroke_width=1, stroke_fill=(0, 0, 0, 200))

    # 2) 阴影层：取文字 alpha → 降至 55% → 染黑 → 高斯模糊 radius 4
    alpha_ch = text_layer.split()[3].point(lambda v: int(v * 0.55))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    black = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    shadow.paste(black, (0, 0), alpha_ch)
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))

    # 3) 合成：阴影在下、文字在上；若启用了底条则底条垫最底
    img = Image.alpha_composite(shadow, text_layer) if not background else Image.alpha_composite(
        Image.alpha_composite(img, shadow), text_layer)
    img.save(path)


def burn(video_path, segments, output_path):
    W, H, dur = probe_video(video_path)
    work = tempfile.mkdtemp(prefix="subs_")
    cmd = ["ffmpeg", "-i", video_path]
    filters = []
    last = "0:v"
    for i, seg in enumerate(segments):
        png = os.path.join(work, f"seg_{i}.png")
        render_segment(seg, W, H, png, en_size=int(H * 0.05), zh_size=int(H * 0.039))
        cmd += ["-loop", "1", "-i", png]
        start, end = float(seg["start"]), float(seg["end"])
        out = f"v{i}"
        filters.append(
            f"[{last}][{i+1}:v]overlay=0:0:enable='between(t,{start:.2f},{end:.2f})'[{out}]"
        )
        last = out
    cmd += [
        "-filter_complex", ";".join(filters),
        "-map", f"[{last}]", "-map", "0:a?",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        "-c:a", "copy", "-t", f"{dur:.2f}", "-y", output_path,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg 失败: {r.stderr[-500:]}")
    print(f"输出: {output_path} ({os.path.getsize(output_path)} bytes)")


def main():
    video, seg_json, output = sys.argv[1], sys.argv[2], sys.argv[3]
    segments = json.loads(Path(seg_json).read_text())
    burn(video, segments, output)


if __name__ == "__main__":
    main()
