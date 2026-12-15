# My Personal Blog · 我的个人博客

Gary（敬云超）的个人学习日志，记录学习、技术探索与校园生活。

这个 Django 项目把一篇笔记分成核心观点、目录和正文。读者可以先了解结论，再跳到感兴趣的小节。作者在编辑器里用 Markdown 记录推导、代码和图片，并在保存前预览排版。

## 功能与访问权限

| 身份 | 可以进行的操作 |
| --- | --- |
| 访客 | 浏览首页、About 和所有已保存的文章 |
| 登录用户 | 新增文章、预览 Markdown、编辑自己的文章 |
| 管理员 | 通过 Django Admin 管理账号、文章和标签。前台编辑仍按作者身份校验 |

账号由管理员创建。**文章保存后立即公开**，首页按创建时间倒序排列。未填写核心观点时，首页会从正文提取纯文本摘要。文章分为技术探索、学习笔记、校园生活三类，可以关联多个标签。

## 技术栈

| 层次 | 实现 |
| --- | --- |
| 运行环境 | Python 3.12、Django 5.2、SQLite |
| 页面 | Django Templates、原生 CSS 和 JavaScript |
| 正文 | Python-Markdown、PyMdown Extensions、Pygments、nh3 |
| 图片与公式 | Pillow 校验封面，MathJax 4.1.3 排版公式 |

Python 包的版本约束见 [requirements.txt](requirements.txt)。公式页和含公式的预览会按需从 jsDelivr 加载 MathJax。浏览器需要能够访问该 CDN。页面字体来自本机。

## Windows 本地安装

以下命令在 PowerShell 中执行。先确认 `python --version` 显示 Python 3.12，并安装 Git。使用已安装的 Python 3.12 解释器创建项目环境，无需激活脚本。

### 1. 获取代码

已有本地项目时，从项目根目录（包含 `manage.py`）直接进入第 2 步。公开仓库可以直接克隆；若仓库设置为私有，则需要获授权的 GitHub 账号。

```powershell
git clone https://github.com/yunchaoJing/my-personal-blog.git
Set-Location .\my-personal-blog
```

### 2. 安装依赖

已有项目虚拟环境时跳过创建步骤。

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

### 3. 配置当前 PowerShell 会话

[Blog/settings.py](Blog/settings.py) 通过系统环境变量读取配置。[.env.example](.env.example) 仅列出变量和示例值，复制成 `.env` 后仍需将变量设置到启动服务的进程环境中。

```powershell
$env:DJANGO_DEBUG = "1"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,[::1]"
$env:DJANGO_SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

- `DJANGO_DEBUG` 取 `1` 开启本地调试，默认开启。调试模式下开发服务器提供本地上传文件。
- `DJANGO_ALLOWED_HOSTS` 是以英文逗号分隔的主机名或 IP 地址，逗号两侧不加空格。
- `DJANGO_SECRET_KEY` 用于 Django 签名。以上命令在本次会话中生成随机值。要跨会话保留登录状态，请通过本机的安全配置复用同一个密钥。关闭调试时必须提供密钥。调试模式的默认开发值只用于本机开发。

### 4. 初始化数据库和管理员

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
```

按提示设置管理员凭据。已有管理员时可跳过最后一条命令。全新数据库中没有预置账号和文章，首页显示空状态。

### 5. 启动开发服务器

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

浏览器打开 [首页](http://127.0.0.1:8000/)、[登录页](http://127.0.0.1:8000/accounts/login/) 或 [管理后台](http://127.0.0.1:8000/admin/)。按 Ctrl+C 停止当前服务。若 8000 已占用，可在命令和访问地址中换用同一空闲端口。

## 写作与阅读

1. 管理员在 `/admin/` 的用户管理页创建普通账号。作者通过 **Login（登录）** 登录。
2. 选择 **New Post（新建文章）**，填写标题、分类和 Markdown 正文。核心观点、标签和封面可选。标签用中英文逗号分隔，如 `Python, Django`。同名标签会复用。
3. 桌面端左侧编辑、右侧预览。停止输入约 300 毫秒后更新预览。手机端使用「编辑」和「预览」切换。Tab 插入四个空格，Shift+Tab 移出正文框。
4. 选择「保存文章」进入详情页。作者可以通过 **Edit Article（编辑文章）** 修改原文、替换或移除封面。修改后保留原作者和创建时间。
5. 使用 **Logout（退出登录）** 退出。访客仍可查看文章。

### Markdown 示例

正文支持 H1–H3、粗体、斜体、删除线、引用、有序和无序列表、链接、图片、表格、行内代码、围栏代码块及数学公式。以下片段可直接放入编辑器预览。

````markdown
## 平方和

令 $S_n$ 表示前 $n$ 个正整数的平方和。

$$
S_n = \sum_{k=1}^{n} k^2 = \frac{n(n+1)(2n+1)}{6}
$$

### 用 Python 验算

```python
def sum_squares(n):
    return sum(k ** 2 for k in range(1, n + 1))
```

| n | 平方和 |
| --- | --- |
| 2 | 5 |
| 3 | 14 |
````

- 目录至少需要两个 H2 或 H3 标题。H3 归入上一级 H2，中文和重复标题均可跳转。阅读时间根据中英文、代码和公式动态估算。
- 行内公式用 `$...$`，独立公式用 `$$...$$`，建议在独立公式前后保留空行。代码块首行附上语言名即可高亮。
- 正文用 `![图片说明](图片地址)` 引用可访问的图片。封面有独立上传控件。宽表格、代码和独立公式可以在各自区域内滚动。

## 项目结构与数据

```text
my-personal-blog/
├── Blog/                     Django 项目配置
│   ├── settings.py           数据库、认证、模板、静态资源及环境变量
│   ├── urls.py               登录、退出、Admin 和应用路由
│   ├── asgi.py
│   └── wsgi.py
├── blogs/
│   ├── models.py             BlogPost 和 Tag
│   ├── admin.py              后台列表、搜索和筛选
│   ├── forms.py              表单、标签和封面校验
│   ├── views.py              页面、权限检查和预览接口
│   ├── urls.py               文章与预览路由
│   ├── migrations/           数据库迁移文件
│   ├── services/
│   │   ├── markdown.py       渲染、清洗、目录和纯文本提取
│   │   └── reading_time.py   阅读时间估算
│   ├── templates/            博客和登录模板
│   ├── static/blogs/         CSS 和 JavaScript
│   ├── tests.py              模型、后台、阅读和渲染测试
│   └── test_editor.py        认证、编辑权限、上传和预览测试
├── manage.py
├── requirements.txt
├── .env.example
└── .gitignore
```

默认数据库位于项目根目录的 `db.sqlite3`。文章以 `owner` 外键关联账号，用多对多关系关联标签。`text` 保存原始 Markdown。封面文件位于 `media/blog_covers/`，数据库保存相对路径。备份时需要同时保留数据库和 `media/` 目录。

迁移文件随代码管理。本机数据库、上传文件、虚拟环境、测试浏览器缓存和日志由 Git 忽略。手工验收若要写入临时数据，请使用独立项目副本和全新的本地库。**只换端口仍会连接同一个默认数据库。**

## 测试

在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test blogs
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Django 测试运行器使用独立的测试数据库。覆盖模型、Admin、访客阅读、登录退出、作者权限、封面、Markdown 清洗、代码、目录、公式标记和阅读时间。浏览器中的公式排版和移动布局需要另行检查。

2026-12-15 在 Windows、Python 3.12.7 和 Django 5.2.20 下执行以上检查，48 项测试全部通过，系统检查 0 项问题，模型与迁移一致。

## 安全与权限

- 新增、编辑和预览需要登录。前台编辑时服务端核对文章作者，其他账号访问编辑页或提交修改会收到 HTTP 403。作者和创建时间由服务端设置。
- 修改操作使用带 CSRF 令牌的 POST 请求。预览接口 `/editor/preview/` 只渲染输入，保存文章需要单独提交表单。
- 详情页与预览复用同一个渲染服务。原始 HTML 作为文本处理，nh3 按允许列表清洗标签、属性和 URL 协议。MathJax 加载安全扩展。
- 前台封面接受 JPEG、PNG、WebP 和 GIF，最大 5 MB。服务端检查图片格式并生成存储文件名。
- 提交前检查 Git 差异，尤其是配置、示例和日志中的凭据。调试配置和 Django 开发服务器适用于本地运行。

## 后续改进方向

- 为分类和标签增加单独的浏览入口。
- 为长文章增加草稿保存与恢复。
- 在持续集成中运行 Django 系统检查、迁移检查和测试。
