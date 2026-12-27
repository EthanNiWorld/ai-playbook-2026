#!/usr/bin/env python3
"""knowledge-verifier 本地可计算维度批量预检。

用法（在仓库根目录执行；只读，不写任何文件）：
    python3 .qoder/agents/verify_local_precheck.py          # 摘要 + 关注项
    python3 .qoder/agents/verify_local_precheck.py --all    # 追加全量文件表

产出：文档清单与计数、retired 跳过数、头部「最后更新」与 mtime 漂移、
⚠️ 待补充/待验证计数、Changelog 条数、已废弃内容行数占比、
benchmark/型号状态关键词命中、内部文件与锚点断链、旧汇总章节回写候选、
老模型段落候选、index 双向差集、门面实测计数（镜像 find 口径）、跨文档高频百分比数值候选。

Agent 应据此只对关注项 `Read` 原文确认，不得为本地维度逐篇 `Read` 全部文档。
阈值仅为预筛提示，最终判定以 Agent 阅读原文为准。
"""

from __future__ import annotations

import datetime as dt
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
SCAN_DIRS = ("alibaba-ai-hub", "knowledge")
FACADE = ("README.md", "index.md")
SKIP_PARTS = {"archive", ".venv", "__pycache__", "node_modules", ".git", "output"}

DATE_RE = re.compile(r"(?:最后更新|更新时间)[^\d\n]{0,12}(20\d\d)[-/年](\d{1,2})[-/月](\d{1,2})")
LINK_RE = re.compile(r"\]\(([^)\s]+)(?:\s+[^)]*)?\)")
PENDING_RE = re.compile(r"⚠️\s*待(?:补充|验证|核实)")
BENCH_RE = re.compile(r"(Terminal-Bench|SWE-?Bench|Intelligence Index|MMLU|Arena|benchmark|基准)", re.I)
STALE_RE = re.compile(r"(已被.{0,12}取代|历史模型|已弃用|已下线|已退役|不再引用|已停用)")
CHANGELOG_RE = re.compile(r"^\|\s*20\d\d-\d{2}-\d{2}\s*\|", re.M)
PCT_RE = re.compile(r"(?<![\d.])(\d{1,3}\.\d{1,2})\s?%")
HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)\s*#*\s*$")
FORBIDDEN_SECTION_RE = re.compile(r"^##[ \t]+平台接入与生命周期[ \t]*$", re.M)
SUMMARY_RE = re.compile(r"^\s*<summary>(.*?)</summary>\s*$")
LEGACY_MODEL_RE = re.compile(r"历史|存量|上代|上一代|已被.{0,16}(?:取代|接任)|已退役|deprecated", re.I)
MODEL_DATE_RE = re.compile(r"(20\d\d)[-./年](\d{1,2})[-./月](\d{1,2})")
CONTEXT_RE = re.compile(r"上下文|context window", re.I)

TODAY = dt.date.today()


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def in_skip(p: Path) -> bool:
    return any(part in SKIP_PARTS for part in p.relative_to(ROOT).parts)


def iter_docs(mirror_find: bool = False):
    """扫描文档。mirror_find=True 时不排除 SKIP_PARTS，用于镜像 find 计数口径。"""
    for d in SCAN_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.md")):
            if p.name.startswith("_"):
                continue
            if not mirror_find and in_skip(p):
                continue
            yield p


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def legacy_model_candidates(p: Path, text: str) -> list[dict]:
    """从历史/存量标题提取满 120 天候选；只供人工复核，不作删除判据。"""
    lines = text.splitlines()
    candidates = []
    changelog_start = next(
        (i for i, line in enumerate(lines) if re.match(r"^ {0,3}##[ \t]+Changelog[ \t]*$", line)),
        len(lines),
    )
    for start, line in enumerate(lines):
        if start >= changelog_start:
            break
        heading = HEADING_RE.match(line)
        summary = SUMMARY_RE.match(line)
        if heading:
            title = heading.group(1)
            level = len(re.match(r"^ {0,3}(#{1,6})", line).group(1))
        elif summary:
            title = summary.group(1)
            level = None
        else:
            continue
        if not LEGACY_MODEL_RE.search(title) or re.search(r"历史(?:早期)?记录|变更记录", title):
            continue

        end = len(lines)
        for pos in range(start + 1, len(lines)):
            if level is not None:
                next_heading = HEADING_RE.match(lines[pos])
                if next_heading:
                    next_level = len(re.match(r"^ {0,3}(#{1,6})", lines[pos]).group(1))
                    if next_level <= level:
                        end = pos
                        break
            elif lines[pos].strip() == "</details>":
                end = pos
                break

        block = lines[start:end]
        date_match = MODEL_DATE_RE.search("\n".join(block[:8]))
        if not date_match:
            continue
        try:
            ref_date = dt.date(*(int(value) for value in date_match.groups()))
        except ValueError:
            continue
        age_days = (TODAY - ref_date).days
        if age_days < 120 or len(block) < 8:
            continue
        candidates.append({
            "path": rel(p),
            "title": title,
            "date": ref_date,
            "age": age_days,
            "lines": len(block),
            "bench_lines": sum(1 for ln in block if BENCH_RE.search(ln)),
            "context_lines": sum(1 for ln in block if CONTEXT_RE.search(ln)),
        })
    return candidates


def analyze(p: Path) -> dict:
    text = read(p)
    lines = text.splitlines()
    m = DATE_RE.search(text[:4000])
    hdr = None
    if m:
        try:
            hdr = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            hdr = None
    mtime = dt.date.fromtimestamp(p.stat().st_mtime)
    stale_lines = sum(1 for ln in lines if STALE_RE.search(ln))
    return {
        "path": rel(p),
        "abs": p.resolve(),
        "retired": "retired" in p.name.lower(),
        "hdr": hdr,
        "mtime": mtime,
        "pending": len(PENDING_RE.findall(text)),
        "changelog": len(CHANGELOG_RE.findall(text)),
        "stale_ratio": (stale_lines / len(lines)) if lines else 0.0,
        "bench": bool(BENCH_RE.search(text)),
        "legacy_section": bool(FORBIDDEN_SECTION_RE.search(text)),
        "legacy_models": legacy_model_candidates(p, text),
        "lines": len(lines),
        "pcts": set(PCT_RE.findall(text)),
    }


def split_target(target: str) -> tuple[str, str]:
    path, sep, anchor = target.partition("#")
    return unquote(path), unquote(anchor) if sep else ""


def github_slug(title: str) -> str:
    title = re.sub(r"!?\[([^]]*)\]\([^)]*\)", r"\1", title)
    title = re.sub(r"<[^>]+>", "", title)
    return "".join(
        ch for ch in title.strip().lower() if ch.isalnum() or ch in " _-"
    ).replace(" ", "-")


def heading_anchors(text: str) -> set[str]:
    anchors = set()
    counts = defaultdict(int)
    in_fence = False
    for line in text.splitlines():
        if re.match(r"^ {0,3}(```|~~~)", line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if not match:
            continue
        base = github_slug(match.group(1))
        if not base:
            continue
        duplicate = counts[base]
        counts[base] += 1
        anchors.add(base if duplicate == 0 else f"{base}-{duplicate}")
    return anchors


def link_check(files) -> tuple[int, list[tuple[str, str]], list[tuple[str, str]]]:
    total = 0
    broken = []
    broken_anchors = []
    anchor_cache = {}
    for p in files:
        for target in LINK_RE.findall(read(p)):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path, anchor = split_target(target)
            if not path:
                if not anchor:
                    continue
                target_file = p
            else:
                if not path.lower().endswith(".md"):
                    continue
                target_file = p.parent / path
                if not target_file.exists() and (ROOT / path).exists():
                    target_file = ROOT / path
            total += 1
            if not target_file.exists():
                broken.append((rel(p), target))
                continue
            if anchor:
                resolved = target_file.resolve()
                if resolved not in anchor_cache:
                    anchor_cache[resolved] = heading_anchors(read(resolved))
                if anchor not in anchor_cache[resolved]:
                    broken_anchors.append((rel(p), target))
    return total, broken, broken_anchors


def facade_counts() -> dict:
    """镜像 `find alibaba-ai-hub knowledge -name "*.md" ! -name "_*"` 口径（含 retired）。"""
    allmd = list(iter_docs(mirror_find=True))
    counts = {"total": len(allmd)}
    for d in SCAN_DIRS:
        counts[d] = sum(1 for p in allmd if p.relative_to(ROOT).parts[0] == d)
    notes = ROOT / "knowledge" / "ai-general-notes"
    counts["knowledge/ai-general-notes"] = sum(1 for p in allmd if notes in p.parents)
    vendors = {}
    for p in allmd:
        parts = p.relative_to(ROOT).parts
        if parts[0] == "knowledge" and len(parts) > 2:
            vendors[parts[1]] = vendors.get(parts[1], 0) + 1
    counts["vendors"] = dict(sorted(vendors.items()))
    return counts


def main() -> int:
    show_all = "--all" in sys.argv
    rows = [analyze(p) for p in iter_docs()]
    active = [r for r in rows if not r["retired"]]
    retired_n = len(rows) - len(active)

    # 断链：门面 + 在扫文档（retired 文档内部链接不纳入，避免历史快照噪声）
    link_files = [ROOT / f for f in FACADE if (ROOT / f).exists()] + [r["abs"] for r in active]
    link_total, broken, broken_anchors = link_check(link_files)

    # index 双向差集
    index_links = set()
    if (ROOT / "index.md").exists():
        for t in LINK_RE.findall(read(ROOT / "index.md")):
            if t.startswith(("http://", "https://", "mailto:")):
                continue
            path, _ = split_target(t)
            if path.lower().endswith(".md"):
                index_links.add((ROOT / path).resolve())
    readme_links = set()
    if (ROOT / "README.md").exists():
        for t in LINK_RE.findall(read(ROOT / "README.md")):
            if t.startswith(("http://", "https://", "mailto:")):
                continue
            path, _ = split_target(t)
            if path.lower().endswith(".md"):
                readme_links.add((ROOT / path).resolve())
    scanned = {r["abs"] for r in active}
    missing_in_index = sorted(rel(p) for p in scanned - index_links)
    missing_also_not_in_readme = sorted(rel(p) for p in scanned - index_links - readme_links)
    dangling_index = sorted(rel(p) for p in index_links if not p.exists())

    # 跨文档高频百分比数值候选（维度 5 跨文档重复预筛）
    value_files = defaultdict(set)
    for r in active:
        for v in r["pcts"]:
            value_files[v].add(r["path"])
    cands = sorted(
        ((len(v), k, sorted(v)) for k, v in value_files.items() if len(v) >= 3),
        reverse=True,
    )[:12]

    # 时效性分桶（头部日期优先，缺失时用 mtime）
    def age(r) -> int:
        return (TODAY - (r["hdr"] or r["mtime"])).days

    stale30 = [r for r in active if age(r) > 30]
    stale60 = [r for r in active if age(r) > 60]
    no_hdr = [r for r in active if r["hdr"] is None]
    drift = [r for r in active if r["hdr"] and r["hdr"] != r["mtime"]]
    zombie = [r for r in active if age(r) > 90 and r["pending"] >= 3]
    cl_bloat = [r for r in active if r["changelog"] > 10]
    stale_heavy = [r for r in active if r["stale_ratio"] > 0.30]
    legacy_sections = [r for r in active if r["legacy_section"]]
    legacy_models = [candidate for r in active for candidate in r["legacy_models"]]

    out = []
    w = out.append
    w(f"# 本地预检（{TODAY.isoformat()}）")
    w(f"范围: {' + '.join(d + '/' for d in SCAN_DIRS)} | 门面: {' / '.join(FACADE)}")
    w(f"在扫文档 {len(active)} 篇 | retired 跳过 {retired_n} 篇 | "
      f"含 benchmark/型号状态关键词 {sum(1 for r in active if r['bench'])} 篇 | "
      f"含 ⚠️ 待补充/待验证 {sum(1 for r in active if r['pending'])} 篇")
    fc = facade_counts()
    skipped_dir_n = fc["total"] - len(rows)
    w(f"计数口径：镜像 find（含 retired、排除 _* 模板）{fc['total']} 篇 = 在扫 {len(rows)} + "
      f"跳过目录（.venv / output 等）{skipped_dir_n} 篇")
    w("")
    w("## 关注项（只对这些 Read 原文确认）")
    w(f"- [无头部日期] {len(no_hdr)} 篇")
    for r in no_hdr:
        w(f"    {r['path']}（mtime {r['mtime']}）")
    w(f"- [头部日期≠mtime] {len(drift)} 篇")
    for r in drift:
        w(f"    {r['path']} 头部 {r['hdr']} / mtime {r['mtime']}")
    w(f"- [超 30 天未更新·需复核] {len(stale30)} 篇；其中超 60 天·过期风险 {len(stale60)} 篇")
    for r in sorted(stale60, key=age, reverse=True):
        w(f"    {r['path']}（{age(r)} 天）")
    w(f"- [僵尸候选: >90 天 + ≥3 待补充] {len(zombie)} 篇")
    for r in zombie:
        w(f"    {r['path']}（{age(r)} 天，⚠️×{r['pending']}）")
    w(f"- [旧汇总章节回写候选] {len(legacy_sections)} 篇")
    for r in legacy_sections:
        w(f"    {r['path']}")
    w(f"- [老模型段落候选: 历史/存量 + 参考日期满 120 天] {len(legacy_models)} 段")
    for candidate in sorted(legacy_models, key=lambda item: item["age"], reverse=True):
        w(f"    {candidate['path']}｜{candidate['title']}｜参考 {candidate['date']}（{candidate['age']} 天）｜"
          f"{candidate['lines']} 行｜benchmark 行 {candidate['bench_lines']}｜上下文行 {candidate['context_lines']}")
    w(f"- [Changelog >10 条] {len(cl_bloat)} 篇")
    for r in cl_bloat:
        w(f"    {r['path']}（{r['changelog']} 条）")
    w(f"- [已废弃内容行数占比 >30%] {len(stale_heavy)} 篇")
    for r in stale_heavy:
        w(f"    {r['path']}（{r['stale_ratio']:.0%}）")
    w("")
    w("## 内部链接")
    w(f"链接 {link_total} 条 | 文件断链 {len(broken)} 条 | 锚点断链 {len(broken_anchors)} 条")
    for src, tgt in broken:
        w(f"    文件: {src} -> {tgt}")
    for src, tgt in broken_anchors:
        w(f"    锚点: {src} -> {tgt}")
    w("")
    w("## index 双向差集")
    w(f"在扫文档未入 index.md: {len(missing_in_index)} 篇"
      f"（其中 README 也未引用: {len(missing_also_not_in_readme)} 篇）")
    w("    （原始测试结果、子目录 README 等可能为有意不入索引，须 Read 确认后再判定）")
    for p in missing_also_not_in_readme:
        w(f"    未入索引: {p}")
    w(f"index.md 指向不存在文件: {len(dangling_index)} 条")
    for p in dangling_index:
        w(f"    死链: {p}")
    w("")
    w("## 门面实测计数（与 README 声明值比对；含 retired，排除 _* 模板）")
    w(f"总篇数 {fc['total']} | " + " | ".join(f"{d} {fc[d]}" for d in SCAN_DIRS))
    w(f"knowledge/ai-general-notes {fc['knowledge/ai-general-notes']} | "
      f"knowledge 下厂商目录 {len(fc['vendors'])} 个")
    w("    " + ", ".join(f"{k}:{v}" for k, v in fc["vendors"].items()))
    w("")
    w("## 跨文档高频百分比数值候选（预筛，≥3 篇）")
    if cands:
        for n, val, files in cands:
            w(f"    {val}% ×{n} 篇: {', '.join(files[:4])}" + (" ..." if len(files) > 4 else ""))
    else:
        w("    无")
    w("")
    w("## 全量文件表")
    if show_all:
        w("路径 | 头部日期 | mtime | 天数 | ⚠️ | CL | 废弃% | bench")
        for r in sorted(active, key=lambda x: x["path"]):
            w(f"{r['path']} | {r['hdr'] or '-'} | {r['mtime']} | {age(r)} | "
              f"{r['pending']} | {r['changelog']} | {r['stale_ratio']:.0%} | "
              f"{'Y' if r['bench'] else '-'}")
    else:
        w("（加 --all 展开）")

    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
