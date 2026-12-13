# WORKFLOW — AI 操作手册

> **本文件是本仓库的维护规则。任何 AI(或人)在本仓库新增、修改内容前,必须先完整读完本文件并严格遵循。**

## 一、仓库定位

- 收录库主通过各种渠道发现的 GitHub 项目,由 AI 制作并持续维护项目笔记。
- 一个项目 = 一个 Markdown 文件,存放在 `projects/<分类>/` 下。
- 分工:库主负责「发现」和正文中的「对我的价值」一节;其余(信息抓取、成文、索引、提交)全部由 AI 完成。

## 二、目录与命名规范

- 分类目录:`projects/` 下现有 `ai`(AI / 大模型)、`devtools`(开发工具)、`learning`(学习资源)、`fun`(趣味项目)。
- 新增分类:小写英文单词、含义清晰;同类项目预期 ≥5 个才值得单开。新增时必须同步更新 README.md 里的目录结构图。
- 项目文件名:小写、连字符分隔,一眼能认出项目,如 `fastapi.md`、`silicon-cloud.md`。
- `_inbox/` 草稿命名:`YYYY-MM-DD-<短名>.md`,处理完成后删除。

## 三、front-matter 字段规范

正式文档必须以 YAML front-matter 开头:

| 字段 | 必填 | 说明 |
|---|---|---|
| name | 是 | 项目对外名称,如 `FastAPI` |
| url | 是 | GitHub 仓库地址 `https://github.com/{owner}/{repo}` |
| category | 是 | 所在分类目录名 |
| tags | 是 | 小写标签数组,2~6 个 |
| lang | 否 | 主要编程语言 |
| stars | 是 | 入库或最近检查时的 star 数(纯数字) |
| discovered_from | 否 | 从哪里发现(知乎 / B站 / 朋友推荐…) |
| added | 是 | 入库日期 `YYYY-MM-DD` |
| last_checked | 是 | 最近核实日期,初始等于 added |
| status | 是 | `active`(活跃)/ `stale`(约半年无更新)/ `archived`(官方归档) |

## 四、入库流程(清空 _inbox)

对 AI 说「把 inbox 清一下」即可触发:

1. 逐份读取 `_inbox/` 草稿中的 `url` 与 `why`。
2. **只通过 GitHub API 抓取信息,禁止抓取 github.com 网页**(本机网络实测对网页抓取不稳定,`api.github.com` 可用):
   - `GET https://api.github.com/repos/{owner}/{repo}` → stars、语言、描述、archived、pushed_at
   - `GET https://api.github.com/repos/{owner}/{repo}/readme`(请求头 `Accept: application/vnd.github.raw+json`)→ README 原文
3. 按 `_templates/project.md` 生成正式文档:「一句话 / 解决什么问题 / 核心亮点」必须依据 README 原文提炼,不编造、不夸大;「对我的价值」先写入草稿的 why,注明待库主改写。
4. 文档存入对应分类目录;分类拿不准时选最接近的,并在 INDEX 备注一行说明。
5. 更新 `INDEX.md`,每个项目一行,追加在表头之后(保持入库时间倒序)。
6. 删除已处理的 inbox 草稿。
7. 提交并推送:commit message `add: <项目名>`。

## 五、月度检查流程(更新存量)

对 AI 说「跑一遍存量检查」即可触发:

1. 对 INDEX 中每个项目调用 `GET https://api.github.com/repos/{owner}/{repo}`。
2. 只允许修改:front-matter 的 `stars`、`status`、`last_checked`,以及「更新记录」追加一行(如 `- 2027-01-05 检查:已归档`)。
3. **禁止**:重写「一句话 / 解决什么问题 / 核心亮点」;改动「对我的价值」;删除任何历史记录。
4. 状态判定:`archived=true` → archived;`pushed_at` 距今 > 180 天 → stale;否则 active。
5. 全部完成后统一提交:`check: YYYY-MM 存量检查`,并向库主汇报总数、各状态数量与变化清单。

## 六、提交规范

- commit message 前缀:`add:` 新收录 / `update:` 单项目修订 / `check:` 月度检查 / `meta:` 结构或规则调整。
- 行文风格:多列表、少形容词;站内链接用相对路径;文档语言为中文。

## 七、不收录原则

- 与库主关注方向无关的纯推广 / 广告项目。
- 已长期弃坑且无参考价值的项目。
- 收录标准拿不准时,先按正常流程入库并在「对我的价值」标注「待库主确认」,由库主定夺。
