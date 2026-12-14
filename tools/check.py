#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《仓库观察记录.md》规程第 8 条自检脚本。

用法:
    python tools/check.py [记录文件路径]

执行规程第 8 条的 8 项结构自检:
  1. 主表行数 == 项目速查段数(文末模板不计)
  2. 每条速查含 亮点/注意/评价 且不超字数上限(200/200/40)
  3. 编号连续、无重复、无跳号
  4. 主表与速查均按分类表顺序分组、组内按录入日期升序,两者顺序一致
  5. 分类全部取自标签表;日期均为 YYYY-MM-DD
  6. 待处理队列每项写明缺什么
  7. 条目数基线(24):超出给出警告,收录前须先压缩
  8. 速查首行元信息格式:分类 · 协议 · ⭐ · 日期(版本),不得混入定位句

退出码:0=全部通过;1=存在错误(不通过不交接);2=文件不存在。
只读,不修改任何文件。
"""
import re
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "仓库观察记录.md"

RE_MAIN = re.compile(
    r"^\| (\d{3}) \| (\d{4}-\d{2}-\d{2}) \| ◆ ([^|\s]+) \| ([^|]+?) \|"
    r" (https://github\.com/[\w.-]+/[\w.-]+) \| ([^|]*?) \|"
    r" (https://\S+) \| (\d{4}-\d{2}-\d{2})(?: \| ([^|]*?) \|(?: ([^|]*?) \|)?)?$"
)
RE_SPEED_HEAD = re.compile(r"^### (\d{3}) ◆ ([^|\s]+) *$")
RE_META = re.compile(r"^[^·]+ · [^·]+ · [^·]+ · \d{4}-\d{2}-\d{2}（[^）]*）$")
RE_HL = re.compile(r"^- \*\*亮点\*\*：(.*)$")
RE_NOTE = re.compile(r"^- \*\*注意\*\*：(.*)$")
RE_EVAL = re.compile(r"^评价：(.*)$")
RE_SEP = re.compile(r"^\|[\s:\-|]*\|?\s*$")
RE_HANDOVER = re.compile(r"^\| (R\d+(?:[–-]R?\d+)?) \|")

LIMITS = {"intro": 80, "hl": 200, "note": 200, "eval": 40, "note_col": 120, "site": 200}
BASELINE = 24


def section(lines, title):
    """返回 (章节标题行下标, 章节结束下标);找不到返回 (None, None)。"""
    start = None
    for i, ln in enumerate(lines):
        if ln.strip() == title:
            start = i
            break
    if start is None:
        return None, None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    return start, end


def labels_of(lines, start, end):
    labels = []
    for ln in lines[start + 1 : end]:
        m = re.match(r"^\|\s*([^|]+?)\s*\|", ln)
        if not m:
            continue
        t = m.group(1).strip()
        if t in ("", "标签") or set(t) <= set("-—– "):
            continue
        labels.append(t)
    return labels


def label_index(labels, category):
    cat = category.strip()
    for i, lab in enumerate(labels):
        if cat == lab or cat.startswith(lab + "（") or cat.startswith(lab + "("):
            return i
    return -1


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    if not path.exists():
        print(f"[错误] 找不到记录文件: {path}")
        return 2
    lines = path.read_text(encoding="utf-8").splitlines()
    errors, warns = [], []

    secs = {}
    for title in ("## 观察列表", "## 分类标签", "## 项目速查",
                  "## ⏳ 待处理队列", "## 📋 交接与变更记录"):
        s, e = section(lines, title)
        if s is None:
            errors.append(f"缺少章节「{title}」")
        else:
            secs[title] = (s, e)
    if errors:
        for x in errors:
            print("错误:", x)
        return 1

    labels = labels_of(lines, *secs["## 分类标签"])
    if not labels:
        errors.append("「分类标签」表未解析到任何标签")

    # ---------- 主表 ----------
    main_rows = []
    for ln in lines[secs["## 观察列表"][0] + 1 : secs["## 观察列表"][1]]:
        if not ln.strip() or RE_SEP.match(ln) or ln.lstrip("| ").startswith("#"):
            continue
        m = RE_MAIN.match(ln)
        if not m:
            errors.append(f"[主表] 字段数/格式不符: {ln.strip()[:70]}…")
            continue
        num, d1, repo, cat, url, intro, atom, d2, note_col, site_col = m.groups()
        main_rows.append({
            "num": num, "date": d1, "repo": repo, "cat": cat.strip(),
            "url": url, "intro": intro.strip(), "atom": atom, "pushed": d2,
            "note_col": (note_col or "").strip(),
            "site_col": (site_col or "").strip(),
        })
        if len(main_rows[-1]["note_col"]) > LIMITS["note_col"]:
            errors.append(f"[主表 {num}] 备注超 {LIMITS['note_col']} 字(现 {len(main_rows[-1]['note_col'])})")
        if len(main_rows[-1]["site_col"]) > LIMITS["site"]:
            errors.append(f"[主表 {num}] 相关网站超 {LIMITS['site']} 字(现 {len(main_rows[-1]['site_col'])})")
        if len(intro.strip()) > LIMITS["intro"]:
            errors.append(f"[主表 {num}] 简介超 {LIMITS['intro']} 字(现 {len(intro.strip())})")
        if atom.rstrip("/") != url.rstrip("/") + "/releases.atom":
            errors.append(f"[主表 {num}] 订阅地址与仓库地址不匹配")
        if label_index(labels, cat) < 0:
            errors.append(f"[主表 {num}] 分类「{cat.strip()}」不在标签表内")

    # ---------- 速查 ----------
    speed_blocks = []
    cur = None
    for ln in lines[secs["## 项目速查"][0] + 1 : secs["## ⏳ 待处理队列"][0]]:
        m = RE_SPEED_HEAD.match(ln)
        if m:
            cur = {"num": m.group(1), "repo": m.group(2), "meta": None,
                   "hl": None, "note": None, "eval": None, "extra": [], "pending": None}
            speed_blocks.append(cur)
            continue
        if cur is None or not ln.strip():
            continue
        t = ln.strip()
        if cur["meta"] is None:
            cur["meta"] = t
        elif RE_HL.match(t):
            cur["hl"] = RE_HL.match(t).group(1)
        elif RE_NOTE.match(t):
            cur["note"] = RE_NOTE.match(t).group(1)
        elif RE_EVAL.match(t):
            cur["eval"] = RE_EVAL.match(t).group(1)
        elif t.startswith("> ⚠️"):
            cur["pending"] = t
        else:
            cur["extra"].append(t)

    for b in speed_blocks:
        n = b["num"]
        if b["meta"] is None or not RE_META.match(b["meta"]):
            errors.append(f"[速查 {n}] 元信息行格式应为「分类 · 协议 · ⭐x / Issue y · 日期（版本）」: {b['meta']!r}")
        elif "。" in b["meta"]:
            errors.append(f"[速查 {n}] 元信息疑似混入定位句")
        if not b["hl"]:
            errors.append(f"[速查 {n}] 缺「亮点」")
        elif len(b["hl"]) > LIMITS["hl"]:
            errors.append(f"[速查 {n}] 亮点超 {LIMITS['hl']} 字(现 {len(b['hl'])})")
        if not b["note"]:
            errors.append(f"[速查 {n}] 缺「注意」")
        elif len(b["note"]) > LIMITS["note"]:
            errors.append(f"[速查 {n}] 注意超 {LIMITS['note']} 字(现 {len(b['note'])})")
        if b["eval"] is None:
            errors.append(f"[速查 {n}] 缺「评价」")
        elif len(b["eval"]) > LIMITS["eval"]:
            errors.append(f"[速查 {n}] 评价超 {LIMITS['eval']} 字(现 {len(b['eval'])})")
        for x in b["extra"]:
            errors.append(f"[速查 {n}] 速查含规程外内容行: {x[:40]}…")
        if b.get("pending"):
            warns.append(f"[速查 {n}] 含「⚠️ 待核实」标记,应在待处理队列登记")

    # ---------- 配对与顺序 ----------
    if len(main_rows) != len(speed_blocks):
        errors.append(f"[第1条] 主表 {len(main_rows)} 行 != 速查 {len(speed_blocks)} 段")
    nums = [int(r["num"]) for r in main_rows]
    if nums and nums != list(range(1, len(nums) + 1)):
        errors.append(f"[第3条] 主表编号不连续/有重复: {nums}")
    if [r["num"] for r in main_rows] != [b["num"] for b in speed_blocks]:
        errors.append("[第4条] 主表与速查编号顺序不一致")
    elif [r["repo"] for r in main_rows] != [b["repo"] for b in speed_blocks]:
        mism = next((f"{r['num']}:{r['repo']} vs {b['repo']}"
                     for r, b in zip(main_rows, speed_blocks) if r["repo"] != b["repo"]), "")
        errors.append(f"[第4条] 主表与速查仓库名不一致(首个: {mism})")

    prev_lab, prev_lab_name, prev_date = -1, "", ""
    for r in main_rows:
        li = label_index(labels, r["cat"])
        if li < prev_lab:
            errors.append(f"[第4条] 主表未按分类表顺序分组: {r['num']}「{r['cat']}」出现在「{prev_lab_name}」组之后")
            prev_lab = li  # 避免连环报错
        elif li == prev_lab and prev_date and r["date"] < prev_date:
            errors.append(f"[第4条] 组内日期未升序: {r['num']} {r['date']} < 上一条 {prev_date}")
        if li >= 0 and li != prev_lab:
            prev_lab, prev_lab_name = li, r["cat"]
        prev_date = r["date"]

    # ---------- 待处理队列 ----------
    qrows = 0
    for ln in lines[secs["## ⏳ 待处理队列"][0] + 1 : secs["## 📋 交接与变更记录"][0]]:
        t = ln.strip()
        if not t.startswith("|") or RE_SEP.match(t):
            continue
        cells = [c.strip() for c in t.strip("|").split("|")]
        if len(cells) < 8:
            errors.append(f"[队列] 列数不足 8: {t[:60]}…")
            continue
        if all(c in ("—", "（暂无）", "") for c in cells):
            continue
        qrows += 1
        if not cells[5]:
            errors.append(f"[队列] 候选「{cells[1]}」未写明缺什么")

    # ---------- 交接记录表完整性 ----------
    prev_r, hrows = None, 0
    hs, he = secs["## 📋 交接与变更记录"]
    for i in range(hs + 1, he):
        t = lines[i].strip()
        is_row = RE_HANDOVER.match(t)
        if is_row:
            if prev_r is not None and i - prev_r > 1:
                errors.append(f"[交接] 第 {prev_r + 2} 行处交接表断裂(存在空行)")
            hrows += 1
            prev_r = i
            cells = [c.strip() for c in t.strip("|").split("|")]
            if len(cells) < 6:
                errors.append(f"[交接] 列数不足 6: {t[:50]}…")
            elif not cells[3] or not cells[-1]:
                errors.append(f"[交接] 轮次 {cells[0]} 的「本轮变更/下一步」为空")
    if hrows == 0:
        errors.append("[交接] 交接与变更记录为空")

    # ---------- 基线 ----------
    if len(main_rows) > BASELINE:
        warns.append(f"[第7条] 条目数 {len(main_rows)} 超基线 {BASELINE},下次收录前须先压缩旧条目措辞(风险点不动)")

    size = path.stat().st_size
    print(f"记录文件: {path.name}  {size} B  条目 {len(main_rows)}  队列 {qrows}  交接 {hrows} 行")
    for w in warns:
        print("警告:", w)
    if errors:
        print(f"\n自检未通过: {len(errors)} 处错误")
        for x in errors:
            print("  -", x)
        return 1
    print("\nOK:规程第 8 条 8 项自检全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
