# 今日打瓦 · Dawa Roster

> 每天一问"今天打不打瓦"的报名页。手机打开、选一下、完事。

一个跑在单台小服务器上的**零依赖**网页应用：Python 标准库 + SQLite + 单文件前端，没有 npm、没有构建、没有框架。

---

## 为什么做这个

微信群统计"今晚谁打瓦"很麻烦：要挨个 @、要数人头、要记谁带了朋友、要等回复、还要手动汇总。

这个页面把这些全接过来：

- 每人点两下就报完（来 / 鸽）
- 自动统计人数、时段、段位
- 房间码全群共享
- 手机上就是个"翻页海报"，不是表单

---

## 功能

### 报名

- **身份记忆**：第一次选人，之后自动记住；右上角胶囊随时换人
- **来 / 鸽**：两个巨大的按钮，点完自动翻页
- **带人**：可选带 0–9 人，战况里会算进总人数
- **段位**：26 级（未定级 / 黑铁 1-3 … 神话 1-3 / 源能战魂），带官方图标
- **时段**：任意起止时间，可加多段（最多 5 段）
- **备注**：一句话
- **随时可改**：没有截止锁定，改了就存

### 战况

- 大字显示 `报名数 / 总人数`，额外的带人用 `+N` 标注
- 头像行：彩色=来、灰度=鸽、虚影=未选
- **时段热力**：12:00→次日 02:00 的逐小时柱状图，标出最热时段
- **段位分布**：按人数排序的段位徽章
- **全员到齐特效**：5 人全来时，数字变金色流光 + 头像镀金 + 统计卡扫光 + 撒花（每天一次）

### 房间码

- 传图（自动压缩到 6MB 以内）或手动输入
- 文字码带解码动画，一键复制
- 图片可删除，删图不影响文字码

### 其他

- **当天 0 点自动翻篇**：数据按日期分区，不用手动清
- **18:00 汇总推送**（可选）：Bark / Server酱
- **WebGL 流体背景**：跟着幕变化色调，无 WebGL 时自动降级为 CSS 渐变
- **全站无弹窗提示**：所有反馈靠状态变化表达

---

## 快速开始

```bash
git clone git@github.com:shaoshao66/ValToday.git
cd dawa

# 1. 配置
cp .env.example .env
#   编辑 .env，至少改掉 ADMIN_TOKEN

# 2. （可选）配置成员
cp members.example.json members.json
#   编辑成员名单

# 3. 启动
python3 app.py
#   默认监听 127.0.0.1:8099
```

打开 <http://127.0.0.1:8099/> 即可。

段位图标已内置（26 个，712 KB）。想跟随新赛季更新，运行 tasks 目录下的 fetch_ranks.py。

> 不需要 `pip install`。只要 Python 3.8+。

---

## 配置

### `.env`

```ini
# 管理后台口令，访问 /admin?token=xxx
ADMIN_TOKEN=change-me

# Bark 推送（iOS），留空则不推送
BARK_KEY=

# Server酱 推送，留空则不推送
SCKEY=

# 路径前缀。部署在域名根目录留空；部署在 /dawa 子路径填 /dawa
PREFIX=
```

### `members.json`

```json
["好运连连", "怪兽", "哈哈哈哈", "乐乐", "11"]
```

可选。不提供则使用代码里的默认名单。

### 头像

把图片放进 `avatars/`，**文件名 = 成员名**：

```
avatars/
  好运连连.jpg
  怪兽.png
  11.webp
```

支持 png / jpg / jpeg / webp。建议正方形，页面会圆形裁切。
没图的成员自动回退到名字首字。

头像 URL 自动带文件 mtime，**换图不用清缓存**。

---

## 部署

### systemd

```bash
sudo cp deploy/dawa.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dawa
```

### Caddy 反代

```caddyfile
wenqiang.tech {
    reverse_proxy 127.0.0.1:8099
}
```

完整示例见 `deploy/Caddyfile.example`。

### 18:00 汇总推送（可选）

```bash
sudo cp deploy/dawa-notify.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dawa-notify.timer
```

---

## 目录结构

```
.
├── app.py               # 全部后端（HTTP + 路由 + SQLite）
├── page.html            # 全部前端（HTML + CSS + JS 单文件）
├── notify.py            # 18:00 汇总推送
├── members.json         # 成员名单（可选）
├── tools/
│   └── fetch_ranks.py   # 下载段位图标
├── deploy/
│   ├── dawa.service
│   ├── dawa-notify.service
│   ├── dawa-notify.timer
│   └── Caddyfile.example
├── avatars/             # 头像（不放仓库）
├── uploads/             # 房间码截图（不放仓库）
├── ranks/               # 段位图标（已内置 26 个）
└── dawa.db              # SQLite（不放仓库）
```

---

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/today` | 今日全部数据（成员、已填、未填、房间码、头像） |
| GET | `/api/room` | 房间码 |
| POST | `/api/submit` | 提交报名 |
| POST | `/api/room` | 更新房间码 / 传图 / 删图 |
| GET | `/admin?token=` | 纯文本后台 |
| GET | `/healthz` | 健康检查（数据库连通性） |
| GET | `/robots.txt` | 禁止搜索引擎收录 |
| GET | `/favicon.ico` | 站点图标（另有 `/favicon.png`、`/apple-touch-icon.png`） |

所有 GET 路由同时支持 `HEAD`：返回相同的状态码 / 响应头，不返回 body。

### POST /api/submit

```json
{
  "who": "怪兽",
  "playing": 1,
  "extras": 2,
  "rank": "超凡2",
  "slots": ["20:00-23:00", "13:00-15:30"],
  "note": "带两个朋友"
}
```

- `playing`：`1` 来 / `0` 鸽
- `slots`：任意 `HH:MM-HH:MM`，最多 5 段，非法格式会被丢弃
- `rank`：`未定级` / `源能战魂` / `{大段}{1-3}`

### POST /api/room

```json
{ "who": "怪兽", "code": "AB12" }
{ "who": "怪兽", "image": "data:image/jpeg;base64,..." }
{ "who": "怪兽", "clear_image": true }
```

只更新传入的字段，互不覆盖。

---

## 数据模型

```sql
CREATE TABLE entries (
  day TEXT, who TEXT, playing INTEGER, extras INTEGER,
  rank TEXT, note TEXT, slots TEXT, updated_at TEXT,
  PRIMARY KEY (day, who)
);

CREATE TABLE room (
  day TEXT PRIMARY KEY, code TEXT, image TEXT,
  by TEXT, updated_at TEXT
);

-- 后台统计，前端暂不展示
CREATE TABLE stats_daily (
  day TEXT PRIMARY KEY, yes INTEGER, no INTEGER, missing INTEGER,
  people INTEGER, members INTEGER, updated_at TEXT
);

CREATE TABLE stats_member (
  day TEXT, who TEXT, playing INTEGER, extras INTEGER, rank TEXT,
  slots TEXT, first_at TEXT, last_at TEXT, changes INTEGER,
  PRIMARY KEY (day, who)
);
```

- `slots` 存逗号分隔的时段字符串（如 `20:00-23:00,00:00-02:00`）
- 按 `day` 分区，跨天自动隔离
- `stats_daily` / `stats_member` 从开启统计后开始记录，不回溯历史；每次 `/api/submit` 与 `entries` 同事务写入

---

## 设计说明

**为什么是翻页而不是滚动列表？**
场景少、每个场景只做一件事、手机上拇指够得着。用 `scroll-snap` 实现真实的页面吸附，不是 JS 模拟的假翻页。

**为什么背景是 WebGL？**
静态渐变太死。一个 4 层 fbm 噪声的域扭曲着色器，颜色随当前幕插值，让翻页有"场景转移"的感觉。检测到性能不足会自动降分辨率，无 WebGL 则退回 CSS 渐变。

**为什么所有提示都静默？**
报名的核心诉求是"快"。每次点都弹"已保存"是噪音，状态本身（按钮变色、数字跳动）已经够了。

---

## 已知限制

- 单进程，适合几个人到几十人的小群
- 没有登录体系，身份靠浏览器 localStorage 记忆，换设备要重选
- 没有并发冲突处理（同一人两个设备同时改，后写的覆盖）

---

## 致谢

- 段位图标来自 [valorant-api.com](https://valorant-api.com)，版权归 Riot Games 所有
- 段位中文名取自国服官方译名

---

## License

MIT
