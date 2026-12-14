#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""存量刷新辅助:经 GitHub API 批量拉取《仓库观察记录.md》全部条目的最新数据。

只读:不修改记录文件,只输出「建议改动清单」,由 AI 按规程写入。
与规程第 4 条一致:数字一律以 API 为准,不凭记忆写。

用法:
    python tools/refresh.py [记录文件路径] [--no-releases] [--json 输出.json]

可选环境变量 GITHUB_TOKEN:提升 API 速率限制
(未认证 60 次/小时;25 条约需 50 次请求,紧张时可加 --no-releases)。
仅用标准库。
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "仓库观察记录.md"
API = "https://api.github.com"

# 主表正则与 tools/check.py 保持一致:兼容「备注/相关网站」两列(第9/10列)。
# 组序号:1=编号 2=录入日期 3=仓库名 4=分类 5=仓库地址 6=简介 7=订阅地址
#         8=上次更新时间(pushed_at) 9=备注 10=相关网站
RE_MAIN = re.compile(
    r"^\| (\d{3}) \| (\d{4}-\d{2}-\d{2}) \| ◆ ([^|\s]+) \| ([^|]+?) \|"
    r" (https://github\.com/[\w.-]+/[\w.-]+) \| ([^|]*?) \|"
    r" (https://\S+) \| (\d{4}-\d{2}-\d{2})(?: \| ([^|]*?) \|(?: ([^|]*?) \|)?)?$"
)
RE_SPEED_HEAD = re.compile(r"^### (\d{3}) ◆ ")
RE_META_STAR = re.compile(r"⭐\s*([\d,]+)\s*/\s*Issue\s*([\d,]+)")
RE_META_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})（([^）]*)）")


def api_get(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "sj-observe-refresh",
    })
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if tok:
        req.add_header("Authorization", "Bearer " + tok)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    s = e = None
    for i, ln in enumerate(lines):
        if ln.strip() == "## 观察列表":
            s = i
        elif ln.strip() == "## 项目速查" and s is not None:
            e = i
            break
    if s is None or e is None:
        sys.exit("错误:记录文件缺少「观察列表/项目速查」章节")
    RE_ROW = re.compile(r"^\| \d{3} \|")  # 主表任意数据行(含格式已漂移的行)
    data_lines = [ln for ln in lines[s + 1 : e] if RE_ROW.match(ln)]
    rows = []
    unparsed = []
    for ln in data_lines:
        m = RE_MAIN.match(ln)
        if m:
            rows.append({"num": m.group(1), "repo": m.group(3), "pushed": m.group(8)})
        else:
            unparsed.append(ln.strip()[:70])
    # 护栏:正则与表格结构必须完全一致,拒绝"部分行漏解析仍静默跑"的带病状态。
    # (R19/R20 加列后旧正则 0/25 匹配却静默成功,每日检查空转,故此护栏是硬要求。)
    if not rows or unparsed:
        detail = "\n  ".join(unparsed[:5])
        sys.exit(f"错误:主表 {len(data_lines)} 行中解析成功 {len(rows)} 行,"
                 f"漏解析 {len(unparsed)} 行 —— 正则与表格结构不符(可能新增/改动了列),"
                 f"拒绝静默空转。请检查 RE_MAIN。\n  漏解析样例:\n  {detail}")
    metas = {}
    cur = None
    for ln in lines[e:]:
        m = RE_SPEED_HEAD.match(ln)
        if m:
            cur = m.group(1)
            metas[cur] = None
        elif cur and metas.get(cur) is None and ln.strip():
            metas[cur] = ln.strip()
    for r in rows:
        meta = metas.get(r["num"]) or ""
        ms = RE_META_STAR.search(meta)
        md = RE_META_DATE.search(meta)
        r["stars"] = ms.group(1) if ms else ""
        r["issues"] = ms.group(2).replace(",", "") if ms else ""
        r["version"] = md.group(2) if md else ""
    return rows


def main():
    args = sys.argv[1:]
    no_releases = "--no-releases" in args
    json_out = None
    if "--json" in args:
        i = args.index("--json")
        if i + 1 >= len(args):
            sys.exit("错误:--json 需要输出文件路径")
        json_out = args[i + 1]
        args = args[:i] + args[i + 2 :]
    pos = [a for a in args if not a.startswith("--")]
    path = Path(pos[0]) if pos else DEFAULT

    rows = parse(path)
    need = len(rows) * (1 if no_releases else 2)
    print(f"共 {len(rows)} 条;预计 API 请求约 {need} 次(未认证限额 60/小时,不够就加 --no-releases 或设 GITHUB_TOKEN)\n")
    results, changes = [], 0
    for r in rows:
        owner, repo = r["repo"].split("/", 1)
        entry = {"num": r["num"], "repo": r["repo"], "actions": []}
        try:
            data = api_get(f"{API}/repos/{owner}/{repo}")
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                print(f"== {r['num']} ◆ {r['repo']}\n   ✚ 404:仓库不存在或已转私有,需人工核查\n")
                entry["actions"].append("404 需人工核查")
                results.append(entry)
                changes += 1
                continue
            if ex.code == 403:
                print("API 速率受限(403)。可设 GITHUB_TOKEN 后重试;以下为已完成部分。")
                break
            raise
        stars = data.get("stargazers_count", 0)
        issues = data.get("open_issues_count", 0)
        pushed = (data.get("pushed_at") or "")[:10]
        full = data.get("full_name") or r["repo"]
        archived = bool(data.get("archived"))
        lic = (data.get("license") or {}).get("spdx_id") or "无"
        acts = entry["actions"]
        line = []
        if fmt_stars := f"{stars:,}":
            if fmt_stars != r["stars"]:
                line.append(f"⭐ {r['stars'] or '?'} → {fmt_stars}")
        if str(issues) != r["issues"]:
            line.append(f"Issue {r['issues'] or '?'} → {issues}")
        if pushed != r["pushed"]:
            line.append(f"pushed {r['pushed']} → {pushed}")
        if full.lower() != r["repo"].lower():
            acts.append(f"仓库改名:{r['repo']} → {full}(以 API full_name 为准,主表与速查同步改,并在「注意」注明)")
        if archived:
            acts.append("官方已归档,status 应记 archived")
        ver = ""
        if not no_releases:
            try:
                rel = api_get(f"{API}/repos/{owner}/{repo}/releases/latest")
                ver = rel.get("tag_name") or ""
            except urllib.error.HTTPError as ex:
                if ex.code == 404:
                    ver = "无 Release"
                elif ex.code == 403:
                    print("API 速率受限(403),跳过后续 Release 查询。")
                    no_releases = True
                else:
                    raise
        if ver and r["version"] and ver != r["version"] and ver != "无 Release":
            acts.append(f"版本 {r['version']} → {ver}")
        if pushed and pushed != r["pushed"]:
            acts.append(f"主表「上次更新时间」→ {pushed}")
        if pushed:
            try:
                age = (date.today() - date.fromisoformat(pushed)).days
                if age > 180 and not archived:
                    acts.append(f"超过 180 天未推送(现 {age} 天),按规程应标 stale")
            except ValueError:
                pass
        print(f"== {r['num']} ◆ {r['repo']}   license={lic}  archived={archived}")
        if line:
            print("   " + "   ".join(line))
        for a in acts:
            print("   建议:" + a)
            changes += 1
        entry["api"] = {"stars": stars, "issues": issues, "pushed": pushed,
                        "full_name": full, "archived": archived,
                        "license": lic, "latest": ver}
        results.append(entry)
    print(f"\n汇总:已查 {len(results)} 条,共 {changes} 处建议改动。"
          "请复核后按规程写入记录文件(本脚本不改文件)。")
    if json_out:
        Path(json_out).write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
        print(f"明细已写入 {json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
