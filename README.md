# 雪落邮园

北京邮电大学冬日雪花共创 H5。参与者无需登录或微信授权，可以用十种形态、七种预设色、自定义调色板和九种装饰创作雪花。提交成功后，作品会进入所有访客共享的动态雪景与展览。项目使用原生 HTML、CSS、JavaScript、SVG、Canvas、Flask 与 SQLite。

## 本地运行

需要 Python 3.11 或以上。从项目根目录运行以下命令。首次初始化会创建一个空库。

Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m scripts.init_db
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
```

Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m scripts.init_db
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
```

打开 [本地活动页](http://127.0.0.1:5000/)。如 PowerShell 限制执行激活脚本，将激活后的每条命令中的 `python` 替换为 `.\.venv\Scripts\python.exe` 即可。Flask 在开发模式下同时提供前端和 API。项目运行无需 Node.js 或 CDN。

## 目录与配置

| 位置 | 内容 |
| --- | --- |
| `frontend/` | 四个 Hash 路由页面、样式、雪花渲染与原创校园剪影 |
| `backend/` | Flask 应用、API、参数校验以及 SQLite 初始化脚本 |
| `data/` | 默认数据库目录，生产环境须仅允许后端用户读写 |
| `scripts/` | 初始化、管理、备份与独立压力测试 |
| `deploy/` 与 `.env.example` | Nginx、systemd、日志轮转和环境配置模板 |
| `tests/` | pytest API 与 Playwright 浏览器端到端测试 |

在 `frontend/js/config.js` 中调整活动文案、同源 API 路径、动态雪花数量、刷新间隔和功能开关。可选的本地明信片导出默认关闭，设置 `enablePostcard: true` 后可下载或长按保存图片。原创抽象校园剪影位于 `frontend/assets/campus.svg`，可替换为有使用授权的素材。历史作品使用版本 1 的确定性渲染算法。发布新版几何算法时，应保留旧版实现并为新版本扩展参数约束。

| 环境变量 | 默认值 | 含义 |
| --- | --- | --- |
| `APP_ENV` | `development` | 生产设为 `production`，由 Nginx 提供前端 |
| `DATABASE_PATH` | `data/snowflakes.db` | SQLite 文件，生产用独立目录下的绝对路径 |
| `MAX_CONTENT_LENGTH` | `4096` | Flask 请求体上限，生产 Nginx 同时限制为 4 KiB |
| `SQLITE_BUSY_TIMEOUT` | `5000` | SQLite 锁等待上限，单位为毫秒 |
| `LOG_LEVEL` | `INFO` | Flask 日志级别 |

## API

| 方法与地址 | 行为 |
| --- | --- |
| `POST /api/snowflakes` | JSON 提交。新作品返回 201，同 UUID 同参数返回 200 和原作品，同 UUID 不同参数返回 409 |
| `GET /api/snowflakes?mode=latest&limit=24` | 按作品 ID 倒序。后续请求传 `cursor=next_cursor`。最大 60 条 |
| `GET /api/snowflakes?mode=random&limit=24` | 随机返回公开作品，无游标。最大 60 条 |
| `GET /api/snowflakes/{id}` | 查询单片公开作品。不存在或已隐藏时返回 404 |
| `GET /api/stats` | `total_snowflakes` 为公开作品数 |
| `GET /api/health` | 查询数据库与数据表是否可用，失败返回 503 |

提交字段为 `submission_id`（UUID）、`shape`（0–9）、`color`（0–6）、`decoration`（0–8）、`rotation`（0–359）、`seed`（0–4294967295）和 `renderer_version`（1）。成功响应包含 `success: true` 与 `data`。失败响应包含 `success: false` 与 `error.code`、`error.message`。API 时间为 UTC，页面以北京时间显示。公开统计和最新列表允许客户端缓存 5 秒。随机、详情、健康及提交接口使用 `no-store`。网络失败时创作页保留参数和原 UUID，适用于已写入但客户端没有收到响应的情况。用户修改作品后会获得新的提交 UUID。

自定义调色时提交 `color: 0` 和 `custom_rgb`。`custom_rgb` 是 `0x000000` 到 `0xFFFFFF` 对应的 JSON 十进制整数。省略该字段或传入 `null` 时使用预设色。作品 API 和管理导出包含 `custom_rgb`。从旧版升级时运行原有的数据库初始化命令即可升级作品表，保留已有作品的编号、颜色与装饰。

## Linux 生产部署

建议从 2 核、2 GB 内存和 3–5 Mbps 公网带宽起步。以下命令以 Ubuntu 24.04、systemd 和域名 `snow.example.edu` 为例。使用 Ubuntu 22.04 时，请先安装 Python 3.11+，在创建虚拟环境时使用对应的 Python 可执行文件。以下路径与模板一致。

1. 将活动域名的 DNS 指向服务器，开放 TCP 80 和 443。为该域名准备有效的 HTTPS 证书。可以使用 ACME DNS 验证提前取得证书，或用服务器现有的证书签发流程。准备好完整证书链和私钥路径。
2. 从项目根目录复制应用并创建独立用户和数据目录。

   ```bash
   sudo apt update
   sudo apt install python3 python3-venv nginx curl logrotate
   sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin snowfall
   sudo install -d -m 0755 /opt/snowfall-bupt
   sudo cp -r backend frontend scripts deploy /opt/snowfall-bupt/
   sudo install -d -o snowfall -g snowfall -m 0750 /opt/snowfall-bupt/data
   sudo python3 -m venv /opt/snowfall-bupt/.venv
   sudo /opt/snowfall-bupt/.venv/bin/python -m pip install -r /opt/snowfall-bupt/backend/requirements.txt
   ```

3. 安装环境文件和 systemd 服务，启动后通过本机健康接口确认 SQLite 正常。每次启动前服务会幂等地初始化数据表。

   ```bash
   sudo install -m 0640 .env.example /etc/snowfall.env
   sudo install -m 0644 deploy/snowfall.service /etc/systemd/system/snowfall.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now snowfall
   curl --fail http://127.0.0.1:8000/api/health
   sudo journalctl -u snowfall -n 50
   ```

4. 复制 Nginx 配置，将两处 `server_name`、HTTP 跳转域名和证书路径换成实际值。模板通过 `/etc/nginx/conf.d/` 在 `http` 上下文加载。若已有同域名的配置，将路由合并到原有配置。日志轮转模板按日运行，默认保留 7 份。

   ```bash
   sudo install -m 0644 deploy/nginx.conf /etc/nginx/conf.d/snowfall.conf
   sudoedit /etc/nginx/conf.d/snowfall.conf
   sudo install -m 0644 deploy/logrotate.conf /etc/logrotate.d/snowfall
   sudo nginx -t
   sudo systemctl enable --now nginx
   sudo systemctl reload nginx
   curl --fail https://snow.example.edu/api/health
   ```

5. 验证 HTTP 跳转 HTTPS，通过实际域名浏览首页。用最终 HTTPS 首页地址制作展板二维码，使用 iOS 和 Android 微信扫码。提交一片验收作品，使用另一台设备打开作品墙确认能查看，再用 CLI 隐藏验收作品。域名备案和平台访问要求按实际部署地区和规则确认。

Nginx 直接提供前端，只将 `/api/` 转发至 `127.0.0.1:8000`。模板按来源 IP 分别限制读取（35 次/秒，突发 120）和提交（5 次/秒，突发 35）。压测时区分来自单个校园出口的访问与不同公网来源的访问。触发限流时返回 JSON 429。业务库不存储 IP、个人资料、图片或第三方追踪数据。访问日志只记录时间、方法、状态和耗时。Nginx 自身的错误日志可能包含连接诊断信息，部署模板对这类日志也应用同样的轮转周期。匿名提交的限流只能降低刷量影响。

## 管理与备份

从项目目录运行。管理命令使用 `DATABASE_PATH`，在生产运行时切换到服务账号并传入生产路径。导出文件应存放在非静态目录。

```bash
python -m scripts.manage count
python -m scripts.manage show 24
python -m scripts.manage hide 24 --yes
python -m scripts.manage restore 24 --yes
python -m scripts.manage export --format csv > snowfall.csv
python -m scripts.manage export --format json > snowfall.json
python -m scripts.backup /path/to/backups/snowfall-2026-12-07.db
```

生产示例

```bash
cd /opt/snowfall-bupt
sudo -u snowfall env DATABASE_PATH=/opt/snowfall-bupt/data/snowflakes.db \
  .venv/bin/python -m scripts.manage count
```

备份目录须存在并可由执行用户写入，目标文件须是新文件。脚本用 SQLite Backup API 生成一致性快照并执行 `quick_check`。如需还原，先停止服务并保全当前数据库及同名 WAL、SHM 文件，再将确认过的备份放到服务配置的路径，设置相同属主和权限后重启，并通过健康接口和作品统计验收。恢复时旧 WAL、SHM 文件须随原数据库一并移出。

## 自动化与真实设备验收

```bash
python -m pip install -r backend/requirements.txt -r tests/requirements.txt
python -m pytest -q tests/test_api.py tests/test_cli.py tests/test_database.py tests/test_validators.py
python -m playwright install chromium
python -m pytest -q tests/test_browser.py
```

使用本机已安装的 Edge 或 Chrome 时，设置环境变量 `BROWSER_CHANNEL` 为 `msedge` 或 `chrome`，可跳过下载测试浏览器。设置 `BROWSER_SCREENSHOTS=test-results` 可生成本地截图。测试均在临时数据库进行。浏览器测试覆盖 320、390、500 与 1440 CSS 像素、创作选项、丢失响应后的幂等重试、不同浏览器上下文共享作品、动态雪景、随机展览及本地定位。最终验收需使用实际发布域名，在 iOS 微信与 Safari、Android 微信与 Chrome、低性能设备及弱网环境验证二维码打开、30 秒核心交互、退后台恢复与错误重试。

## 压力测试

仅对明确授权的隔离环境执行。脚本只能在非生产环境向新建的独立数据库写入模拟数据。先生成 3000 片模拟雪花，再启动测试服务。以下为 Linux 示例，服务和压测命令分别在两个终端运行。

```bash
python -m scripts.load_test seed --db "$PWD/test-results/benchmark.db"
DATABASE_PATH="$PWD/test-results/benchmark.db" APP_ENV=production SQLITE_LOCK_TIMING=1 \
  gunicorn --workers 2 --threads 2 --bind 127.0.0.1:18000 --no-control-socket backend.app:app
```

```bash
for n in 50 100 200; do
  python -m scripts.load_test run --url http://127.0.0.1:18000 \
    --concurrency "$n" --requests 1000 --mode read
done
for mode in write mixed; do
  python -m scripts.load_test run --url http://127.0.0.1:18000 \
    --concurrency 100 --requests 1000 --mode "$mode" \
    --verify-db "$PWD/test-results/benchmark.db"
done
```

`--server-pid` 接收 Gunicorn 主进程 PID，可采样服务进程树的峰值 CPU 与合计 RSS。RSS 为各进程 RSS 的总和，共享页可能重复计入。SQLite 锁超时使用 `sqlite_busy_responses` 计数。隔离环境开启 `SQLITE_LOCK_TIMING=1` 后，压测会额外汇总成功写入时 SQLite 获取写锁的 P95。生产模板默认关闭此选项。整个请求的耗时还包含排队、校验、提交和返回响应。使用 `--verify-db` 可比对写入前后的记录数及 UUID 唯一性，验证期间应让测试脚本独占目标库。远程目标需要显式传入 `--authorized-target`。

### 2026-11-27 本地实测

在 WSL Linux 上使用 Python 3.12、Gunicorn 25.3（2 个 worker、每个 2 个线程）和隔离的 SQLite WAL 数据库。预置 3000 条记录，每组发出 1000 个请求。客户端直连本地 Gunicorn。Nginx 的限流和 HTTPS 另以本地 TLS 联调验证。

| 场景 | 并发 | 平均 ms | P95 ms | 成功率 | 写锁 P95 ms | 峰值 CPU¹ | 合计 RSS 峰值 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 读取 | 50 | 23.54 | 41.62 | 100% | — | 279.1% | 86.4 MiB |
| 读取 | 100 | 47.48 | 98.50 | 100% | — | 153.3% | 86.4 MiB |
| 读取 | 200 | 44.10 | 83.72 | 100% | — | 234.3% | 86.4 MiB |
| 混合读写 | 10 | 27.77 | 67.79 | 100% | 104.36 | 59.6% | 85.9 MiB |
| 集中写入 | 100 | 806.10 | 1567.60 | 100% | 53.57 | 39.8% | 86.1 MiB |
| 混合读写 | 100 | 259.29 | 413.47 | 100% | 179.18 | 59.6% | 86.3 MiB |

¹ 单逻辑核为 100%。全部场景均未收到 SQLite 锁超时响应，实际新增记录数和成功写入响应一致，UUID 无重复。100 并发集中写入超过 500 ms 目标，100 并发混合读写在另一次同配置运行中达到 820.15 ms。实际服务器、带宽、共享出口限流及公网延迟需在部署后复测。

# buptsnow
