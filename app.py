#!/usr/bin/env python3
"""今日打瓦 · 报名页。零依赖（stdlib），SQLite 存储。"""
import base64, json, os, re, sqlite3, sys, time, urllib.parse, urllib.request
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(ROOT, "dawa.db")
def env(k, d=""):
    try:
        for line in open(os.path.join(ROOT, ".env")):
            if line.strip().startswith(k + "="):
                return line.strip().split("=", 1)[1]
    except Exception:
        return d

PREFIX = (env("PREFIX", "") or "").strip()
if PREFIX and not PREFIX.startswith("/"):
    PREFIX = "/" + PREFIX
if PREFIX.endswith("/"):
    PREFIX = PREFIX.rstrip("/")

def load_members():
    fp = os.path.join(ROOT, "members.json")
    if os.path.isfile(fp):
        try:
            data = json.load(open(fp, encoding="utf-8"))
            if isinstance(data, list):
                names = [str(x).strip() for x in data if str(x).strip()]
                if names:
                    return names
        except Exception:
            pass
    return ["好运连连", "怪兽", "哈哈哈哈", "乐乐", "11"]

MEMBERS = load_members()
UPLOAD_DIR = os.path.join(ROOT, "uploads")
AVATAR_DIR = os.path.join(ROOT, "avatars")
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
CTYPE = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
SLOT_RE = re.compile(r"^\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}$")
MAX_BODY = 6 * 1024 * 1024
MIME_EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
MAJORS = ["黑铁", "青铜", "白银", "黄金", "铂金", "钻石", "超凡", "神话"]
RADIANT = "源能战魂"
UNRANKED = "未定级"
RANKS = [UNRANKED, RADIANT] + [m + str(i) for m in MAJORS for i in (1, 2, 3)]
SLOTS = ["14-18", "18-20", "20-22", "22-24", "0点后"]
MAX_EXTRA = 9

def env(k, d=""):
    try:
        for line in open(os.path.join(ROOT, ".env")):
            if line.strip().startswith(k + "="):
                return line.strip().split("=", 1)[1]
    except FileNotFoundError:
        pass
    return os.environ.get(k, d)

TOKEN = env("ADMIN_TOKEN", "dawa-" + str(int(time.time())))

def db():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS entries(
        day TEXT, who TEXT, playing INTEGER, extras INTEGER, rank TEXT,
        note TEXT, slots TEXT, updated_at TEXT, PRIMARY KEY(day, who))""")
    cols = [r[1] for r in c.execute("PRAGMA table_info(entries)")]
    if "slots" not in cols:
        c.execute("ALTER TABLE entries ADD COLUMN slots TEXT DEFAULT ''")
    c.execute("""CREATE TABLE IF NOT EXISTS room(
        day TEXT PRIMARY KEY, code TEXT, image TEXT, by TEXT, updated_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS stats_daily(
        day TEXT PRIMARY KEY, yes INTEGER, no INTEGER, missing INTEGER,
        people INTEGER, members INTEGER, updated_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS stats_member(
        day TEXT, who TEXT, playing INTEGER, extras INTEGER, rank TEXT,
        slots TEXT, first_at TEXT, last_at TEXT, changes INTEGER,
        PRIMARY KEY(day, who))""")
    return c

def avatars():
    out = {}
    if os.path.isdir(AVATAR_DIR):
        for fn in sorted(os.listdir(AVATAR_DIR)):
            base, ext = os.path.splitext(fn)
            if ext.lower() in IMG_EXT and base in MEMBERS:
                try:
                    st = int(os.path.getmtime(os.path.join(AVATAR_DIR, fn)))
                except OSError:
                    st = 0
                out[base] = "/dawa/avatars/" + urllib.parse.quote(fn) + ("?m=%d" % st if st else "")
    return out

def today():
    return date.today().isoformat()

def upsert(payload):
    who = (payload.get("who") or "").strip()
    if who not in MEMBERS:
        raise ValueError("未知成员")
    playing = 1 if payload.get("playing") in (1, "1", True, "打", "true") else 0
    try:
        extras = max(0, min(MAX_EXTRA, int(payload.get("extras") or 0)))
    except Exception:
        extras = 0
    rank = payload.get("rank") or ""
    if rank not in RANKS:
        rank = ""
    slots = payload.get("slots") or []
    if not isinstance(slots, list):
        slots = []
    clean = []
    for item in slots[:6]:
        t = str(item).strip()[:24]
        if SLOT_RE.match(t):
            clean.append(re.sub(r"\s+", "", t))
    slots = clean
    note = (payload.get("note") or "")[:40]
    day = today()
    now = datetime.now().isoformat(timespec="seconds")
    c = db()
    c.execute(
        "INSERT INTO entries(day,who,playing,extras,rank,note,slots,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(day,who) DO UPDATE SET "
        "playing=excluded.playing, extras=excluded.extras, rank=excluded.rank, "
        "note=excluded.note, slots=excluded.slots, updated_at=excluded.updated_at",
        (day, who, playing, extras, rank, note, ",".join(slots), now))
    c.execute(
        "INSERT INTO stats_member(day,who,playing,extras,rank,slots,first_at,last_at,changes) "
        "VALUES(?,?,?,?,?,?,?,?,1) ON CONFLICT(day,who) DO UPDATE SET "
        "playing=excluded.playing, extras=excluded.extras, rank=excluded.rank, "
        "slots=excluded.slots, last_at=excluded.last_at, changes=stats_member.changes+1",
        (day, who, playing, extras, rank, ",".join(slots), now, now))
    rows = c.execute("SELECT playing,extras FROM entries WHERE day=?", (day,)).fetchall()
    yes = sum(1 for p, _ in rows if p == 1)
    no = sum(1 for p, _ in rows if p == 0)
    people = sum(1 + (x or 0) for p, x in rows if p == 1)
    c.execute(
        "INSERT INTO stats_daily(day,yes,no,missing,people,members,updated_at) VALUES(?,?,?,?,?,?,?) "
        "ON CONFLICT(day) DO UPDATE SET yes=excluded.yes, no=excluded.no, missing=excluded.missing, "
        "people=excluded.people, members=excluded.members, updated_at=excluded.updated_at",
        (day, yes, no, max(0, len(MEMBERS) - len(rows)), people, len(MEMBERS), now))
    c.commit(); c.close()
    return {"who": who, "playing": playing, "extras": extras, "rank": rank,
            "note": note, "slots": slots}

def get_room(day=None):
    day = day or today()
    c = db()
    r = c.execute("SELECT code,image,by,updated_at FROM room WHERE day=?", (day,)).fetchone()
    c.close()
    if not r:
        return None
    return {"code": r[0] or "", "image": ("/dawa/uploads/" + r[1]) if r[1] else "",
            "by": r[2] or "", "updated_at": r[3] or ""}

def set_room(code, image, who):
    c = db()
    c.execute("INSERT INTO room(day,code,image,by,updated_at) VALUES(?,?,?,?,?) "
              "ON CONFLICT(day) DO UPDATE SET code=excluded.code, image=excluded.image, "
              "by=excluded.by, updated_at=excluded.updated_at",
              (today(), code[:40], image or "", who[:20],
               datetime.now().isoformat(timespec="seconds")))
    c.commit(); c.close()

def save_image(dataurl):
    """data:image/png;base64,xxx -> 文件名；不合法抛 ValueError"""
    if not dataurl or not dataurl.startswith("data:"):
        raise ValueError("图片格式不对")
    try:
        head, b64 = dataurl.split(",", 1)
        mime = head[5:].split(";")[0].lower()
    except Exception:
        raise ValueError("图片格式不对")
    if mime not in MIME_EXT:
        raise ValueError("只支持 png / jpg / webp")
    raw = base64.b64decode(b64)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("图片太大（限 4MB）")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    name = "%s%s" % (datetime.now().strftime("%Y%m%d%H%M%S"), MIME_EXT[mime])
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(raw)
    return name

def summary(day=None):
    day = day or today()
    c = db()
    rows = c.execute("SELECT who,playing,extras,rank,note,slots,updated_at FROM entries WHERE day=?",
                     (day,)).fetchall()
    c.close()
    got = {}
    for r in rows:
        got[r[0]] = {"who": r[0], "playing": r[1], "extras": r[2], "rank": r[3],
                     "note": r[4], "slots": [s for s in (r[5] or "").split(",") if s],
                     "updated_at": r[6]}
    return {
        "day": day,
        "members": MEMBERS,
        "done": [got[m] for m in MEMBERS if m in got],
        "missing": [m for m in MEMBERS if m not in got],
        "total_people": sum(1 + v["extras"] for v in got.values() if v["playing"] == 1),
        "room": get_room(day),
        "avatars": avatars(),
    }

def push(title, body):
    bark, sckey = env("BARK_KEY"), env("SCKEY")
    ok = []
    if bark:
        try:
            urllib.request.urlopen("https://api.day.app/%s/%s/%s?group=%s" % (
                bark, urllib.parse.quote(title), urllib.parse.quote(body),
                urllib.parse.quote("打瓦")), timeout=8).read()
            ok.append("bark")
        except Exception as e:
            ok.append("bark:%s" % e)
    if sckey:
        try:
            urllib.request.urlopen("https://sctapi.ftqq.com/%s.send" % sckey,
                data=urllib.parse.urlencode({"title": title, "desp": body}).encode(),
                timeout=8).read()
            ok.append("sct")
        except Exception as e:
            ok.append("sct:%s" % e)
    return ok

def _load_page():
    p = os.path.join(ROOT, "page.html")
    return open(p, encoding="utf-8").read() if os.path.exists(p) else "<h1>missing page.html</h1>"

class H(BaseHTTPRequestHandler):
    server_version = "dawa/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, ctype, body, cache="no-store, no-cache, must-revalidate"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", cache)
        if "no-store" in cache:
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        self.end_headers()
        if not getattr(self, "_head", False):
            self.wfile.write(b)

    def _json(self, obj, code=200):
        self._send(code, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False))

    def _path(self):
        p = urllib.parse.urlparse(self.path).path
        # 同时兼容「配置的前缀」和「历史前缀 /dawa」
        for pre in (PREFIX, "/dawa"):
            if pre and (p == pre or p.startswith(pre + "/")):
                p = p[len(pre):] or "/"
                break
        return p

    def do_HEAD(self):
        self._head = True
        try:
            self.do_GET()
        finally:
            self._head = False

    def do_GET(self):
        raw = urllib.parse.urlparse(self.path).path
        if raw in (PREFIX, "/dawa") and raw:
            self.send_response(301)
            self.send_header("Location", PREFIX + "/")
            self.end_headers()
            return
        p = self._path()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if p in ("/", "/index.html"):
            return self._send(200, "text/html; charset=utf-8", _load_page())
        if p.startswith("/ranks/"):
            name = p[len("/ranks/"):]
            if "/" in name or ".." in name or not name.endswith(".png"):
                return self._send(404, "text/plain", "not found")
            fp = os.path.join(ROOT, "ranks", name)
            if not os.path.isfile(fp):
                return self._send(404, "text/plain", "not found")
            with open(fp, "rb") as f:
                return self._send(200, "image/png", f.read(), "public, max-age=86400")
        if p.startswith("/avatars/"):
            name = urllib.parse.unquote(p[len("/avatars/"):])
            ext = os.path.splitext(name)[1].lower()
            if "/" in name or ".." in name or ext not in CTYPE:
                return self._send(404, "text/plain", "not found")
            fp = os.path.join(AVATAR_DIR, name)
            if not os.path.isfile(fp):
                return self._send(404, "text/plain", "not found")
            with open(fp, "rb") as f:
                return self._send(200, CTYPE[ext], f.read(), "public, max-age=86400")
        if p.startswith("/uploads/"):
            name = p[len("/uploads/"):]
            if not name or "/" in name or ".." in name or name.startswith("."):
                return self._send(404, "text/plain", "not found")
            ext = os.path.splitext(name)[1].lower()
            ctype = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                     ".webp": "image/webp"}.get(ext)
            if not ctype:
                return self._send(404, "text/plain", "not found")
            fp = os.path.join(UPLOAD_DIR, name)
            if not os.path.isfile(fp):
                return self._send(404, "text/plain", "not found")
            with open(fp, "rb") as f:
                return self._send(200, ctype, f.read(), "public, max-age=86400")
        if p in ("/favicon.ico", "/favicon.png"):
            fp = os.path.join(ROOT, "favicon.png")
            if os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return self._send(200, "image/png", f.read(), "public, max-age=86400")
            return self._send(404, "text/plain", "not found")
        if p in ("/apple-touch-icon.png", "/apple-touch-icon-precomposed.png"):
            fp = os.path.join(ROOT, "apple-touch-icon.png")
            if os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return self._send(200, "image/png", f.read(), "public, max-age=86400")
            return self._send(404, "text/plain", "not found")
        if p == "/robots.txt":
            return self._send(200, "text/plain; charset=utf-8",
                              "User-agent: *\nDisallow: /\n", "public, max-age=3600")
        if p in ("/healthz", "/health"):
            try:
                c = db()
                c.execute("SELECT 1").fetchone()
                c.close()
                return self._json({"ok": True, "db": "ok", "day": today()})
            except Exception:
                return self._json({"ok": False, "db": "error"}, 503)
        if p == "/api/room":
            return self._json({"room": get_room(q.get("day", [None])[0])})
        if p == "/api/today":
            return self._json(summary(q.get("day", [None])[0]))
        if p == "/admin":
            if q.get("token", [""])[0] != TOKEN:
                return self._send(403, "text/plain; charset=utf-8", "forbidden")
            d = summary(q.get("day", [None])[0])
            lines = ["%-6s %-8s %-4s %-4s %-14s %s" % ("时间", "成员", "打?", "带人", "段位", "时段")]
            for x in d["done"]:
                lines.append("%-6s %-8s %-4s %-4s %-14s %s" % (
                    x["updated_at"][11:16], x["who"],
                    "来" if x["playing"] else "不来", x["extras"], x["rank"],
                    "、".join(x["slots"])))
            lines.append("")
            lines.append("预计人数：%d" % d["total_people"])
            lines.append("未选择：%s" % "、".join(d["missing"]))
            return self._send(200, "text/plain; charset=utf-8", "\n".join(lines))
        return self._send(404, "text/plain; charset=utf-8", "not found")

    def do_POST(self):
        if self._path() == "/api/room":
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._json({"ok": False, "error": "图片太大"}, 413)
            try:
                payload = json.loads(self.rfile.read(n).decode() or "{}")
            except Exception:
                return self._json({"ok": False, "error": "bad json"}, 400)
            who = (payload.get("who") or "").strip()
            if who not in MEMBERS:
                return self._json({"ok": False, "error": "先选一下你是谁"}, 400)
            cur = get_room() or {}
            cur_file = (cur.get("image") or "").rsplit("/", 1)[-1]
            # 只更新「传了的那个字段」，另一个保留
            code = (payload["code"] or "").strip() if "code" in payload else (cur.get("code") or "")
            clearing = bool(payload.get("clear_image"))
            img = "" if clearing else cur_file
            try:
                if not clearing and payload.get("image"):
                    img = save_image(payload["image"])
            except ValueError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            if not clearing and not img and not code:
                return self._json({"ok": False, "error": "填个房间码或传张图"}, 400)
            set_room(code, img, who)
            if clearing and cur_file:
                # 写库成功后再删文件，避免库指向已删除的文件
                try:
                    os.remove(os.path.join(UPLOAD_DIR, cur_file))
                except OSError:
                    pass
            try:
                push("房间码更新", (code + " " if code else "") + "by " + who)
            except Exception:
                pass
            return self._json({"ok": True, "room": get_room()})
        if self._path() != "/api/submit":
            return self._send(404, "text/plain", "not found")
        n = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(n).decode() or "{}")
        except Exception:
            return self._json({"ok": False, "error": "bad json"}, 400)
        try:
            rec = upsert(payload)
        except ValueError as e:
            return self._json({"ok": False, "error": str(e)}, 400)
        try:
            bits = ["来" if rec["playing"] else "不来"]
            if rec["extras"]:
                bits.append("带%d人" % rec["extras"])
            if rec["rank"]:
                bits.append(rec["rank"])
            if rec["slots"]:
                bits.append("｜".join(rec["slots"]))
            push("打瓦报名 " + rec["who"], " · ".join(bits))
        except Exception:
            pass
        return self._json({"ok": True, "record": rec})

def main():
    port = int(env("PORT", "8099"))
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print("dawa listening on 127.0.0.1:%d%s" % (port, PREFIX), flush=True)
    srv.serve_forever()

if __name__ == "__main__":
    main()
