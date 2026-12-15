#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《仓库观察记录.md》规程「自检」条实现(单人版)。

用法:
    python tools/check.py [记录文件路径]

执行 7 项结构自检 + 第 8 项数字一致性提醒:
  1. 主表行数 == 项目速查段数(文末模板不计)
  2. 每条速查含 亮点/注意/评价 且不超字数上限(200/200/40)
  3. 编号连续、无重复、无跳号
  4. 主表与速查均按分类表顺序分组、组内按录入日期升序,两者顺序一致
  5. 分类全部取自标签表;日期均为 YYYY-MM-DD
  6. 速查首行元信息格式合规,段内不得混入定位句/规程外内容
  7. 条目数基线(24):超出给出警告,收录前须先压缩
  8. [只报不改]注意/评价栏引用的 ⭐/Issue/k Star/百万星 若与元信息行不符,
     给出「需人工核对」警告——不自动改主观层,由库主决定怎么改。

退出码:0=自检通过(可带第8项提醒);1=存在错误;2=文件不存在。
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
    for title in ("## 观察列表", "## 分类标签", "## 项目速查"):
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
    speed_end = section(lines, "## 新增一条记录（模板）")[0]
    if speed_end is None:
        speed_end = len(lines)
    for ln in lines[secs["## 项目速查"][0] + 1 : speed_end]:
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

    # ---------- 第8项:主观层数字引用一致性(只报不改) ----------
    # 机器是事实校验员,不是策展人:这里只提醒,绝不改写亮点/注意/评价。
    for b in speed_blocks:
        n = b["num"]
        meta = b["meta"] or ""
        ms = re.search(r"⭐([\d,]+)", meta)
        mi = re.search(r"Issue ([\d,]+)", meta)
        subjective = " ".join(x for x in (b["note"], b["eval"]) if x)
        if ms:
            star = ms.group(1).replace(",", "")
            for s in re.findall(r"⭐\s*([\d,]+)", subjective):
                if s.replace(",", "") != star:
                    warns.append(f"[速查 {n}] 注意/评价写⭐{s}但元信息是⭐{ms.group(1)},需人工核对(机器不改主观层)")
            k = re.search(r"([\d.]+)\s*k\s*Star", subjective, re.I)
            if k and abs(float(k.group(1)) - int(star) / 1000) > 1:
                warns.append(f"[速查 {n}] 注意/评价写{k.group(1)}k Star但元信息是⭐{ms.group(1)},需人工核对")
            if "百万星" in subjective and int(star) < 200000:
                warns.append(f"[速查 {n}] 注意/评价写「百万星」但元信息是⭐{ms.group(1)},需人工核对")
        if mi:
            issue = mi.group(1).replace(",", "")
            for s in re.findall(r"(?:Open Issues|Issue)\s*([\d,]+)\s*条", subjective):
                if s.replace(",", "") != issue:
                    warns.append(f"[速查 {n}] 注意/评价写Issue {s}条但元信息是Issue {mi.group(1)},需人工核对")

    # ---------- 基线 ----------
    if len(main_rows) > BASELINE:
        warns.append(f"[第7条] 条目数 {len(main_rows)} 超基线 {BASELINE},下次收录前须先压缩旧条目措辞(风险点不动)")

    size = path.stat().st_size
    print(f"记录文件: {path.name}  {size} B  条目 {len(main_rows)}")
    for w in warns:
        print("警告:", w)
    if errors:
        print(f"\n自检未通过: {len(errors)} 处错误")
        for x in errors:
            print("  -", x)
        return 1
    print("\nOK:7 项自检全部通过(第8项数字一致性为人工核对提醒,不计入通过判定)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
