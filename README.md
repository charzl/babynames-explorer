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

## 一键 Setup / Build

```bash
git clone https://github.com/charzl/babynames-explorer.git
cd babynames-explorer
./build.sh
```

如果项目已经下载好了，直接在项目目录运行 `./build.sh`。
也可以使用 `bash build.sh`，不需要先激活虚拟环境。

脚本会依次执行：

1. 创建本项目独立的 Python 虚拟环境 `.venv/`。
2. 安装 `requirements.txt` 中的依赖（matplotlib 及其依赖包）。
3. 下载 SSA 数据到 `raw/names.zip`；如果文件已存在则复用。
4. 构建并校验 SQLite 数据库，成功后替换 `babynames.db`，打印记录数和年份范围。

脚本可以重复执行。依赖安装在项目的 `.venv/` 中；构建失败时已有数据库会保留。
脚本完成后不会自动启动应用。

如需指定 Python 版本，可以在第一次运行时设置 `PYTHON`：

```bash
PYTHON=python3.12 ./build.sh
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
./build.sh --refresh-data
```

更新前请停止正在运行的应用，完成后重新启动，以加载新的年份范围。
如果 SSA 的访问策略变化，可以通过 `SSA_USER_AGENT` 指定新的浏览器标识：

```bash
SSA_USER_AGENT='你的浏览器的完整 User-Agent' ./build.sh --refresh-data
```

如果两个下载源都无法访问，也可以自行取得 SSA 格式的 `names.zip`，
放到项目的 `raw/names.zip`，再运行 `./build.sh`。
ZIP 根目录应包含 `yob1880.txt`、`yob1881.txt` 等年度文件，每行格式为 `name,sex,count`。

## 常见问题

- **提示 Python 版本过低或找不到 Python**：安装 Python 3.10+，或使用 `PYTHON=/path/to/python3 ./build.sh`。
- **提示缺少 venv / ensurepip**：Ubuntu / Debian 安装 `python3-venv`、`python3-pip` 后重试。
- **pip 安装失败**：确认网络可访问 PyPI，再运行 `./build.sh`。
- **下载中断、数据 ZIP 损坏或数据库缺失**：运行 `./build.sh --refresh-data`；已有的数据库只有在新数据库构建并通过校验后才会被替换。
- **首次打开较慢**：matplotlib 第一次运行需要生成字体缓存，请稍等。

## 页面功能

- **名字趋势**：输入一个或多个名字（逗号分隔，最多 8 个），按性别、出生人数、每百万新生儿占比或排名查看趋势。
- **年度热门榜**：查看某一年或某个年份区间内累计最热门的前 N 个名字。

## 项目文件

- `build.sh`：一键安装依赖、下载数据和构建数据库。
- `requirements.txt`：Python 第三方依赖。
- `build_db.py`：将 SSA ZIP 数据导入 SQLite。
- `names.py`：数据查询与图表生成。
- `app.py`：本地 Web 服务，使用 Python 标准库 `http.server`。
- `start.command`：macOS 启动入口（需先执行 setup）。

`.venv/`、`raw/`、`babynames.db` 等本地生成文件已被 Git 忽略，无需提交。
