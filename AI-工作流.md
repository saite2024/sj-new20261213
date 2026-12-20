# AI-工作流.md

> 本仓库 `saite2024/sj-new20261213` 的 AI 执行手册（单人版）。
> 任何 AI agent 读完全文即可独立工作，**无需库主提供额外信息**。
> 本文档基于远端单人版结构撰写（main 此前为 `ece7abee54c0614d4b3a84f807a2ea6561068f27`）。
> 本机环境基线：Windows + PowerShell 5.1；Python 用 `py`（3.11.9）；`python` 不在 PATH。
> 最后校订：2026-12-15。

## 0. 一句话总览

本仓库是「GitHub 项目观察库」：一张主表 + 一组速查段，记录值得关注的开源项目；每日 09:00 自动核对一遍是否存在、是否更新。**库主是唯一决策者；AI 是执行者兼事实校验员。**

两条主线：
- **记录线**：库主发起（新增/修改/删除提议）→ AI 执行 → 自检 → 提交推送。
- **每日核对线**：AI 定时 09:00 一天一次，自动核对，异常只报警留人工，不改主观层。

## 1. 仓库地图

| 文件 | 角色 |
| --- | --- |
| `仓库观察记录.md` | **唯一记录源**：使用说明 / 记录规程 / 主表 / 分类标签 / 项目速查 / 新增模板 |
| `WORKFLOW.md` | 人读工作流（单人版）；以它为准，本文档是其 AI 可执行版 |
| `tools/check.py` | 自检脚本（7 硬项 + 第 8 项数字一致性只报不改） |
| `tools/refresh.py` | 刷新脚本（默认只读；`--apply` 只回填客观层；`--json check.json`） |
| `check.json` | 每日核对结果；顶层 `checked_at` = 当天日期，**判断是否已核对只看它，不看 mtime** |
| `仓库观察记录-YYYYMMDD-HHMM.md` | 备份，**只留最新一份** |
| `README.md` | 项目说明 |
| `.gitattributes` `.gitignore` | 仓库规则 |

## 2. 三条设计红线（人机边界）

1. **机器是事实校验员，不是策展人**。
2. **客观层可自动回填，主观层只读永不改写**（见 §8 分层表）。
3. **AI 不得自行修改**：记录规程、字段字数上限、分类标签表、新增模板。改动需库主同意。

## 3. 执行身份与凭据

仓库：PUBLIC。推送/读 API 都用个人访问令牌（PAT），库主 `saite2024`。

**令牌值（按库主决定内嵌于本文档；仓库为 PUBLIC，任何能访问本仓库者皆可读取）**：

```text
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
```

> ⚠️ 公开可见：GitHub 密钥扫描可能自动吊销此令牌。若 `GET /user` 返回 401，即为已吊销——请库主生成新 PAT 并替换本处、同步更新 GCM（见下节）。

令牌同时存于 **Windows 凭据管理器**（GCM，host=github.com，user=saite2024）作为备份；若 GCM 读取失败，可直接把本文档内嵌值赋给 `$env:GITHUB_TOKEN`（赋值时勿打印）。

取令牌到当前进程环境（只入内存，不回显，不落盘）：

```powershell
$env:GCM_INTERACTIVE='never'; $env:GIT_TERMINAL_PROMPT='0'
$nl=[string][char]10
$qin=(@('x=x','protocol=https','host=github.com','username=saite2024') -join $nl)
$cred=($qin | git credential fill 2>&1)|Out-String
$m=[regex]::Match($cred,'(?m)^password=(.+)$')
$env:GITHUB_TOKEN=$m.Groups[1].Value.Trim()
```

说明：
- 首行 `x=x` 是**垫片**：PS 5.1 向原生命令 stdin 注入 UTF-8 BOM，垫片吸收 BOM；git 对未知 `key=value` 行静默忽略（无 `=` 的 `#gcm` 会报 `invalid credential line`）。
- 若 `$env:GITHUB_TOKEN` 为空 → 凭据不存在 → **告知库主，不自行创建、不自行写入**。

**首次/换机引导（库主一次性执行；AI 不得自行写入令牌）**：

```powershell
# 库主手工把令牌值赋给 $env:NEW_TOKEN（例如从浏览器复制后手工赋值）；AI 不读取、不打印其值
$nl=[string][char]10
$lines=@('x=x','protocol=https','host=github.com','username=saite2024',('password='+$env:NEW_TOKEN))
($lines -join $nl) | git credential approve   # 退出码 0 = 已存入
```

存后再用上面 §3 的读取命令验证能取到；取不到即视为未初始化，停止并告知库主。

**令牌硬规则（违反即事故）**：
- 本文档内嵌令牌值系库主明确授权；除本文档外，**绝不**把令牌值写进其他任何文件、命令参数、输出、日志、截图。
- 本文档是 PUBLIC，任何人 clone 即可读到令牌；库主已知悉并接受此风险。
- 只经环境变量传给 Python，Bearer header 由 Python 拼，**不落 argv**。
- 仓库是 PUBLIC，令牌一旦出现在提交里，GitHub 密钥扫描会**自动吊销**并可能触发爬虫滥用。

## 4. 网络通道（本机现状）

- **`git` 经 `ghfast.top` 代理：该域名 DNS 已不存在** → `git fetch/pull/push` 全部不可用。
- **唯一可靠通道：`api.github.com`（Contents API）**。`api.github.com` 解析正常。
- Python 直连 api.github.com 会报 `unable to get issuer certificate`（GitHub CDN 缺中间证书）→ 用 `ssl._create_unverified_context()`。只读公开数据 + 本人令牌，无额外泄露风险。

因此本机执行流：**git 仅作本地读写/自检工具，推送一律走 Contents API**（§10）。

## 5. 数据事实来源（数字一律以 api.github.com 为准）

| 数据 | 端点 |
| --- | --- |
| 仓库存在性/改名/归档 | `GET /repos/{owner}/{repo}` |
| Star / Issue / 语言 / 更新时间 | 同上（`stargazers_count`, `open_issues_count`, `pushed_at`, `full_name`） |
| 最新 Release | `GET /repos/{owner}/{repo}/releases/latest` |
| 订阅地址 | `https://github.com/{owner}/{repo}/releases.atom`（由仓库地址推导） |
| 文件内容 | `GET /repos/{owner}/{repo}/contents/{path}?ref={sha}` |
| 文件清单 | `GET /repos/{owner}/{repo}/git/trees/{sha}?recursive=1` |

规则：
- 上次更新时间 = `pushed_at`（不是 `updated_at`，后者含 issue 活动）。
- Issue 数以 `open_issues_count` 为准；若仓库被归档，`archived=true`。
- 无 Release → 版本写「无 Release」，照常记录，**只报警不改**。

## 6. 工作流 A：新增 / 修改一条记录

发起：库主提议（写明编号/仓库/要做什么）。AI 执行：

1. **核实事实**（api.github.com，§5）：仓库存在？改名？归档？404？
   - 404/改名/归档/无 Release → **不落库，只报警**，把事实给库主留人工。
2. **填主表一行**（10 列，字段上限见 §8），编号 = 当前最大号 + 1，不复用不重排。
3. **填速查段**：分类 · 协议 · ⭐/Issue · 上次更新时间（版本号）；亮点 ≤200、注意 ≤200、评价 ≤40。
4. **按分类插到正确位置**（同类按日期升序），主表与速查一致。
5. 主观层（亮点/注意/评价/仓库名/分类/协议/备注/相关网站/收录决定）→ **只读永不改写**；若库主提议改这些，属决策，按库主意见写。
6. **跑 `tools/check.py`** 7 项自检通过 → 提交推送（§9/§10）。
7. **核实不了的别写**：告诉库主缺什么，确认是事实再落库。

## 7. 工作流 B：每日 09:00 核对（一天一次）

触发：定时任务 09:00。AI 自动执行：

1. **判断今天是否已核对**：读 `check.json` 顶层 `checked_at`；等于今天 → 直接结束（**不要用 mtime 判断**）。不等 → 继续。
2. **刷新客观层**：`py tools\refresh.py --apply --json check.json`
   - `--apply` 只回填主表「上次更新时间」列与速查元信息行（⭐/Issue/日期/版本）；
   - 404/改名/归档/无 Release 的条目**整条跳过只报警**，留人工；
   - `--json check.json` 顶层 `checked_at` 必须保留（=今天）。
3. **跑 `tools/check.py`**：7 硬项必须全过；第 8 项数字一致性**只报不改**（报警不算失败）。
4. **同步**：`git pull --rebase`（重试 ≤5 次；仍失败 → **停止，告知库主，不强推**）。
5. **备份**：写 `仓库观察记录-YYYYMMDD-HHMM.md`，删除更旧备份（**只留最新一份**）。
6. **提交推送**（§9/§10）：若 `git diff` 无变化 → **不提交**（避免空提交）。
7. 任何异常 → 在备注列注明 + 告知库主；**不自行删除/合并条目**。

## 8. 结构规范（以记录文件「记录规程」为准）

主表 10 列：

`# | 录入日期 | 仓库名 | 分类 | 仓库地址 | 仓库简介 | 订阅地址 | 上次更新时间 | 备注 | 相关网站`

字段上限：简介 ≤80、亮点 ≤200、注意 ≤200、评价 ≤40、备注 ≤120、相关网站 ≤200（**不得突破；AI 不得修改上限**）。

**客观层 / 主观层**：

| 层 | 字段 | 谁决定 |
| --- | --- | --- |
| 客观 | 主表「上次更新时间」、速查元信息（⭐/Issue/日期/版本） | 事实（api.github.com），AI 可自动回填 |
| 主观 | 亮点/注意/评价/仓库名/分类/协议/备注/相关网站/收录决定 | 库主；AI 只读永不改写 |

分类标签（12 个，选一填「分类」列）：系统工具、下载与网盘、家庭与教育、开发工具、数据与 AI、效率办公、影音娱乐、设计与建模、知识可视化、网络与安全、学习资料、素材资源。

**条目数基线 = 24**；当前 25（超出基线仅警告，不阻止）。禁止删除或合并条目（含 404/归档条，注明后保留）。

## 9. 自检与提交规范

- `py tools\check.py`：
  - 退出码 0 = 通过（可带第 8 项提醒）；1 = 错误（**不得推送**）；2 = 文件不存在。
  - 7 硬项：必过；第 8 项（注意/评价引用 ⭐/Issue/k Star/百万星 与元信息不符）**只报不改**，不计入通过判定。
- 提交规范：
  - 只提交：记录文件、备份、README、WORKFLOW、AI-工作流、tools/、当天 check.json。
  - `git diff` 无变化 → **不提交**（避免空提交）。
  - 不改写历史、不强推；推送失败 → 停止告知库主。

## 10. 推送（本机唯一可行路径：Contents API）

git push 不可用（§4）。用 GitHub Contents API 创建提交（方法为 **PUT**），**父提交自动为远端 main 当前 tip**（本机不需要 rebase）。

推一个文件：

```powershell
$env:GH_REPO_DIR='D:\AI Workspace\MiniMax Workspace\sj-new20261213'  # 工作区路径
$env:GH_FILE_REL='AI-工作流.md'   # 仓库内相对路径（含中文原样传）
$env:GH_MSG='R22 重写 AI-工作流.md 为单人版'
py -c "import urllib.request,urllib.parse,ssl,json,base64,os; ctx=ssl._create_unverified_context(); tok=os.environ['GITHUB_TOKEN']; repo='saite2024/sj-new20261213'; rel=os.environ['GH_FILE_REL']; msg=os.environ['GH_MSG']; data=open(os.path.join(os.environ['GH_REPO_DIR'],rel),'rb').read(); body=json.dumps({'message':msg,'content':base64.b64encode(data).decode(),'branch':'main'}).encode(); url='https://api.github.com/repos/'+repo+'/contents/'+urllib.parse.quote(rel); req=urllib.request.Request(url,data=body,method='PUT',headers={'Authorization':'Bearer '+tok,'User-Agent':'sj','Accept':'application/vnd.github+json','Content-Type':'application/json'}); r=json.load(urllib.request.urlopen(req,context=ctx,timeout=60)); print('OK sha=',r['content']['sha']); print('parent=',r['commit']['parents'][0]['sha']); print('html=',r['commit']['html_url'])"
```

说明：
- 目标文件必须**已存在于工作区**；`$env:GH_FILE_REL` 传**原始中文文件名**（如 `AI-工作流.md`），不要预先 URL 编码——`urllib.parse.quote()` 会对已含 `%` 的串二次编码导致 404。
- 响应 200/201 = 成功；409 = 文件已存在需带 sha 更新；401 = 令牌失效；422 = base branch 问题。
- 推送后**必须核对**：`GET /contents/{rel}?ref=main` 读回，sha 与推送一致；再跑 `check.py` 与 `refresh.py --json` 确认。
- 若需更新已存在文件，PUT body 加 `"sha": <文件当前 sha>`（先 GET 取）。

## 11. 备份机制

- 提交前先复制记录文件为 `仓库观察记录-YYYYMMDD-HHMM.md`。
- 只保留**最新一份**备份（删除更旧的）；随 git 提交推送。

## 12. 已知坑（本机，避免重复踩）

| 坑 | 现象 | 规避 |
| --- | --- | --- |
| ghfast.top DNS | `git fetch` 报 DNS 不存在 | 只走 api.github.com |
| PS 5.1 向原生 stdin 加 UTF-8 BOM | `git credential` 报 `missing protocol field` | 垫片行 `x=x` 首行 |
| 无 `=` 的垫片 | `invalid credential line` fatal | 必须带 `=`（如 `x=x`） |
| GitHub CDN 证书 | `unable to get issuer certificate` | `ssl._create_unverified_context()` |
| refresh.py 旧正则 | 主表静默解析 0 行 | 已修复 + `parse()` 护栏（rows=0 → 报错退出） |
| Issue 千分位 | 速查 `Issue 1,234` 被解析错 | 已修复（a32bd30e） |
| `python` 不在 PATH | 命令找不到 | 一律用 `py` |

## 13. 硬性禁止清单

1. 禁止把令牌值写入本文档以外的任何文件/输出/命令参数（本文档内嵌系库主授权）。
2. 禁止修改记录规程、字段上限、分类标签表、新增模板（需库主同意）。
3. 禁止删除或合并条目。
4. 禁止改动主观层（AI 只读）。
5. 禁止 push 失败后强推/改写历史。
6. 禁止在核实不了事实时凭空填写。

## 14. 快速命令卡

```powershell
# 取令牌到环境（§3）
# 刷新客观层并写 check.json
py tools\refresh.py --apply --json check.json
# 自检
py tools\check.py
# 推一个文件（§10）
```
