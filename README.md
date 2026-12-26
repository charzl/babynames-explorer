# Baby Names Explorer

在本地浏览美国宝宝名字的流行趋势和热门榜，数据来自
[美国社保局（SSA）](https://www.ssa.gov/OACT/babynames/index.html)。
数据存储在 SQLite 中，图表由 matplotlib 绘制。年份从 1880 年开始，
截止年份取决于下载的数据版本，启动后会显示在页面顶部。

## 环境要求

- macOS 或 Linux；Windows 请在 WSL 中执行以下命令。
- Python **3.10 或更新版本**，包含 `venv`、`pip` 和 SQLite 支持。
- `git`（下载项目使用）、`curl`（下载数据使用）。
- 首次安装需要联网。请预留约 500 MB 磁盘空间，用于虚拟环境、数据和数据库；构建时还需要临时空间。

macOS 使用 Homebrew 安装所需工具：

```bash
brew install python git curl
```

Ubuntu / Debian：

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl
```

SQLite 通过 Python 标准库使用，不需要单独安装数据库服务；也不需要 Node.js。

## 一键 Setup

```bash
git clone https://github.com/charzl/babynames-explorer.git
cd babynames-explorer
./setup.sh
```

如果项目已经下载好了，直接在项目目录运行 `./setup.sh`。
也可以使用 `bash setup.sh`，不需要先激活虚拟环境。
原来的 `./build.sh` 保留为兼容入口，参数和行为与 `./setup.sh` 相同。

脚本会依次执行：

1. 创建本项目独立的 Python 虚拟环境 `.venv/`。
2. 安装 `requirements.txt` 中的依赖（matplotlib 及其依赖包）。
3. 下载 SSA 数据到 `raw/names.zip`；如果文件已存在则复用。
4. 构建并校验 SQLite 数据库，导入中文名字说明、关系和标签，保留已有背景资料、标签和在线缓存；成功后替换 `babynames.db`，打印记录数和年份范围。

脚本可以重复执行。依赖安装在项目的 `.venv/` 中；构建失败时已有数据库会保留。
脚本完成后不会自动启动应用。

如需指定 Python 版本，可以在第一次运行时设置 `PYTHON`：

```bash
PYTHON=python3.12 ./setup.sh
```

已有 `.venv/` 会继续使用原来的解释器。需要切换版本时，先将 `.venv/` 改名备份，再重新运行脚本。

## 启动应用

在项目目录运行：

```bash
.venv/bin/python app.py
```

应用会尝试自动打开浏览器，也可以手动访问 **http://127.0.0.1:8765/**。
服务仅监听本机地址；在终端按 `Ctrl+C` 停止。
macOS 完成 setup 后也可以双击 `start.command` 启动。

如果默认端口被占用，可以指定另一个端口：

```bash
.venv/bin/python app.py 8766
```

此时访问 http://127.0.0.1:8766/。

## 数据来源和更新

脚本优先下载 [SSA 官方 ZIP](https://www.ssa.gov/oact/babynames/names.zip)，
使用已验证可用的浏览器格式 `User-Agent` 请求头，不需要安装浏览器。
本机实测默认 `curl` 请求返回 Akamai 的 HTTP 403 `Access Denied`；
仅更换为实际浏览器的完整 `User-Agent` 后，同一地址可返回 HTTP 200，且无需登录或 Cookie。
泛用的 `Mozilla/5.0` 和部分旧版浏览器标识仍会被拒绝，所以并非随便添加一个请求头就能解决。
具体触发的服务器规则未公开，不能据此断定是 IP 或地区被封锁。
如果后续下载或 ZIP 校验仍失败，脚本会自动尝试
[GitHub 数据镜像](https://github.com/askbloom/popular-baby-name-ranking-trends/tree/main/raw/year)。
2026-12-26 验证的官方数据覆盖 **1880–2025** 年，备用镜像覆盖 **1880–2024** 年。
实际下载来源和时间记录在 `raw/SOURCE.txt`，以脚本输出和页面上的年份范围为准。
镜像下载约 100 MB，脚本只从中整理原始年度数据，不会运行镜像中的代码。

重新下载数据并重建数据库：

```bash
./setup.sh --refresh-data
```

更新前请停止正在运行的应用，完成后重新启动，以加载新的年份范围。
如果 SSA 的访问策略变化，可以通过 `SSA_USER_AGENT` 指定新的浏览器标识：

```bash
SSA_USER_AGENT='你的浏览器的完整 User-Agent' ./setup.sh --refresh-data
```

如果两个下载源都无法访问，也可以自行取得 SSA 格式的 `names.zip`，
放到项目的 `raw/names.zip`，再运行 `./setup.sh`。
ZIP 根目录应包含 `yob1880.txt`、`yob1881.txt` 等年度文件，每行格式为 `name,sex,count`。

## 名字档案：离线说明与在线补充

启动后点击导航中的 **名字档案**，或者从名字趋势和年度热门榜点击具体名字。
例如：http://127.0.0.1:8765/?mode=profile&name=Liam&sex=M 。

- **来源与含义**：原始语言、词根、传播路径和中文释义。同一拼写可以有多条来源；词源有争议时会明确标注。
- **全称、昵称与变体**：明确写出“是什么名字的简称／昵称”，把可能的全称、昵称、拼写变体／同源形式和男女对应名分组显示，支持双向浏览。
- **类似的名字**：推荐共享同一全称的其他昵称，并单独提供基于 SSA 的拼写相近名字；两种推荐会说明各自依据。
- **历史与文化典故**：神话、文学角色、历史人物和名字使用背景，每条附资料出处。
- **历史热度**：从 SSA 数据实时计算人数峰值、占比峰值、最佳排名、并列年份、累计人数和最新年度记录，并展示趋势图。
- **在线词源**：点击“联网补充资料”查询英文 Wiktionary 的人名词源与释义，存入 SQLite。重新打开页面直接读取缓存，不会自动联网；需要更新时点击“刷新在线资料”。

所有 SSA 名字都可以查询档案和热度，但背景资料的覆盖范围不同。
首批随项目提供 **24 个名字**的简短中文说明，包含 Emma、Olivia、Liam、Charlie、Athena 等，
依据 [Behind the Name](https://www.behindthename.com/) 的对应条目独立整理，具体出处保存在资料文件中。
其他名字显示“中文背景资料尚未收录”，可以继续联网补充。英文词典没有条目时也会如实提示，不编造解释。

在线功能不需要 API Key，使用系统 `curl` 调用 [MediaWiki Parse API](https://www.mediawiki.org/wiki/API:Parsing_wikitext)。
仅发送当前查询的名字；有连接和响应超时、下载大小限制，以及短期失败缓存。
在线原文单独标注为未经人工核对的社区词典资料，不自动翻译，也不会覆盖本地中文说明。
缓存保留原始词条链接、版本号、获取时间和贡献者署名，摘录遵循
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。网络失败或刷新未找到时，之前成功取得的内容仍然保留。

热度仅代表美国 SSA 已公布的记录。占比分母为同一性别当年的已公布总人数；
页面和趋势图以百分数（%）显示出生占比，通常保留两位小数；低于 0.01% 的占比保留四位小数。
例如，原来的 `11,384.5／百万` 显示为 `1.14%`，峰值年份不变。
“人数最多”不一定是“占比最高”的年份。SSA 从 1880 年开始统计，低于 5 次的记录不公开，
因此首次记录年份不代表名字诞生年份，缺失记录也不等于实际出生人数为零。

### 简称、全称和类似名字

档案开头会直接显示简称关系，例如“Liam 可以是 William 的简称／昵称”。
同一个简称可以对应多个全称，例如 Alex 可对应 Alexander、Alexandra，Theo 可对应 Theodore、Theobald。
这些是已收录的使用关系，不要求一个人的实际全称一定如此；简称也可以独立登记为正式名字。

“全称、昵称与相关名字”分别显示：

- 可能的全称／简称来源，例如 Liam → William、Bill → William。
- 可用的昵称／简称，例如 William → Bill、Billy、Liam、Will、Willie、Willy。
- 拼写变体与同源形式，例如 Sophia ↔ Sofia、Elizabeth ↔ Elisabeth。
- 对应的女性名或男性名，例如 Theodore ↔ Theodora。

关系在 SQLite 的 `name_relations` 表中有方向地保存，页面会自动反向展示并合并重复证据。
因此即便 Bill 还没有独立中文说明，仍能从 William 的资料查到它的简称来源。
每个关系保留资料出处和适用说明，不会把“同源形式”自动解释成“简称”。

“类似的名字”提供两类建议：

1. **共享全称**：例如 Liam 与 Bill、Will 都可对应 William。每条建议同时引用两边的关系资料；不会把 Bill 误称为 Liam 的全称。
2. **拼写相近**：从 SSA 数据中检索相同开头、长度接近、当前性别下累计至少有 100 次公开记录的名字，结合字母相似度和使用人数推荐，最多 6 个。它们仅是拼写建议，不代表同源或读音相近，也不是人工核实的词源关系。

所有推荐均可离线使用，点击名字可继续查看档案。

### 标签选名

点击导航中的 **标签选名**，或点击名字档案中的任意标签，即可筛选同类名字：
http://127.0.0.1:8765/?mode=tags 。

首批为 24 个中文档案配置了 **16 类标签、65 条关联**，可组合使用：

- 文化背景：宗教、圣经、希腊神话、罗马神话、文学典故、王室传统、自然意象。
- 词源／语言形式：日耳曼语源、希腊语源、希伯来语源、拉丁语源、爱尔兰语形式、法语形式、英语形式。
- 名字形式及研究状态：简称／昵称、词源有争议。

支持同时满足全部标签、满足任一标签、排除指定标签，以及名字片段和性别筛选；结果支持分页。
例如“圣经＋希伯来语源”能找到 Noah 和 Elizabeth；“希腊神话＋自然意象”能找到 Iris 和 Daphne。
“宗教”是较宽的背景分类，“圣经”则要求名字本身见于圣经人物；两者可以同时标注。
宗教含义并不等同于圣经来源，例如 Theodore 的“神的礼物”不使它自动成为圣经人物名。

每个标签关联都保留资料来源和说明，在档案的“标签依据”中可查看。
标签可以并存，并不推断使用者的信仰，也不声称分类已经穷尽全部背景。
**未标注不等于没有某种背景**：筛选只针对已标注的名字，不会把尚未整理的名字当作“无宗教背景”。
在线词源缓存不会仅凭一个关键词就自动改变人工整理的标签。

### SQLite 分表

| 表 | 内容 |
| --- | --- |
| `names` / `totals` | SSA 年度出生记录与统计分母 |
| `name_profiles` | 名字与本地中文简介 |
| `name_origins` | 一对多的语言、词根、含义和确定程度 |
| `name_relations` | 有方向的简称、昵称、变体和男女对应名关系 |
| `name_stories` | 历史、文学、神话、使用背景 |
| `name_sources` / `name_profile_sources` | 资料来源、链接、核对日期及关联 |
| `name_online_cache` | 在线原文摘录、版本、获取时间、查询状态 |
| `name_catalog_imports` | 已导入资料文件的摘要，避免重复导入 |
| `name_tags` | 标签 ID、中文名称、分类和定义 |
| `name_profile_tags` | 名字与标签的多对多关系，以及标注依据和来源 |

表结构定义在 `profile_schema.sql`。旧数据库在应用启动时会自动添加这些表，SSA 原始记录不变。
运行 `./setup.sh` 或 `./setup.sh --refresh-data` 重建数据库时，会复制并保留本地说明、标签和在线缓存。

### 扩充中文资料

随项目提交的资料文件为 `catalog/names.json`。可以按其中格式增加名字、来源、典故和关系，再执行：

```bash
.venv/bin/python profiles.py
```

也可以导入另一个相同结构的 JSON 文件：

```bash
.venv/bin/python profiles.py --catalog /path/to/my_names.json
```

每条来源使用稳定 `id`，`origins`、`relations`、`stories` 中的 `source` 指向该 ID。
`certainty` 可为 `supported` 或 `uncertain`；关系类型和典故类型见表结构中的约束。
未改变的文件不会重复导入；资料文件变化时，仅替换其中包含名字的中文背景内容，保留其他名字及在线缓存。
可以先备份 `babynames.db`，再做批量资料修订。

资料文件顶层的 `tags` 定义可用标签，每个名字记录中的 `tags` 指定关联。例如在 Noah 的记录中设置：

```json
"tags": [
  {"tag": "religion", "source": "btn-noah-1", "notes": "圣经人物背景"},
  {"tag": "biblical", "source": "btn-noah-1", "notes": "见于旧约"},
  {"tag": "hebrew", "source": "btn-noah-1", "notes": "希伯来语词源"}
]
```

标签 ID 需要存在于顶层定义，`source` 需要指向已有来源。宗教与圣经是独立标签，需要时同时添加。
提供 `tags` 字段会替换该名字的标签；设为 `[]` 可清空。不提供此字段则保留原标签，兼容旧版资料文件。
修改后同样运行 `.venv/bin/python profiles.py` 导入；也可以通过自定义 JSON 扩充标签和已标注名字。

## 常见问题

- **提示 Python 版本过低或找不到 Python**：安装 Python 3.10+，或使用 `PYTHON=/path/to/python3 ./setup.sh`。
- **提示缺少 venv / ensurepip**：Ubuntu / Debian 安装 `python3-venv`、`python3-pip` 后重试。
- **pip 安装失败**：确认网络可访问 PyPI，再运行 `./setup.sh`。
- **下载中断、数据 ZIP 损坏或数据库缺失**：运行 `./setup.sh --refresh-data`；已有的数据库只有在新数据库构建并通过校验后才会被替换。
- **首次打开较慢**：matplotlib 第一次运行需要生成字体缓存，请稍等。
- **在线词源未找到或连接失败**：离线资料和热度仍可查看，稍后重试；部分名字或拼写在英文 Wiktionary 中尚未收录。

## 页面功能

- **名字趋势**：输入一个或多个名字（逗号分隔，最多 8 个），按性别、出生人数、出生占比（%）或排名查看趋势。
- **年度热门榜**：查看某一年或某个年份区间内累计最热门的前 N 个名字。
- **名字档案**：查询含义、来源、简称、典故和历史热度，按需联网补充并缓存。
- **标签选名**：按多个背景标签组合筛选或排除名字，再进入档案查看详情。

## 项目文件

- `setup.sh`：一键创建虚拟环境、安装依赖、下载数据并初始化完整数据库（包含名字档案、关系和标签）。
- `build.sh`：兼容旧命令，转发参数到 `setup.sh`。
- `requirements.txt`：Python 第三方依赖。
- `build_db.py`：将 SSA ZIP 数据导入 SQLite。
- `names.py`：数据查询与图表生成。
- `profiles.py` / `profile_schema.sql`：名字资料表、初始化、JSON 导入和资料保留。
- `name_relations.py`：全称／简称的双向展示、证据合并和共享全称的关系推导。
- `catalog/names.json`：带出处的首批中文名字背景资料。
- `name_lookup.py`：在线词源查询、原文解析与缓存。
- `profile_ui.py`：名字档案页面。
- `tag_ui.py`：多标签筛选与名字列表。
- `app.py`：本地 Web 服务，使用 Python 标准库 `http.server`。
- `start.command`：macOS 启动入口（需先执行 setup）。

`.venv/`、`raw/`、`babynames.db` 等本地生成文件已被 Git 忽略，无需提交。

## 验证

```bash
.venv/bin/python -m unittest discover -s tests -v
```

测试使用临时数据库和模拟在线响应，覆盖峰值与并列排名、全称／简称方向与证据、类似名字推荐、在线缓存、失败保留、重建保留、多标签筛选与分页、未标注状态和 HTTP 查询流程，不需要联网。
