import html, json, os, re, threading, time, urllib.request, webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "history.json")
URL = "https://dfloadout.gg/cho-dau-gia?category=5"
status = {"ok": None, "error": "", "checked": ""}
lock = threading.Lock()

def load():
    try:
        with open(DB, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def parse(page):
    out = {}
    for card in re.split(r'<li class="[^"]*au-card', page)[1:]:
        i = re.search(r'href="/cho-dau-gia/(\d+)"', card)
        n = re.search(r'class="au-name">([^<]*)<', card)
        p = re.search(r'class="au-price">(?:<i[^>]*></i>)?<b>([\d.,]+)</b>', card)
        if i and n and p:
            out[i[1]] = (html.unescape(n[1]).strip(), int(re.sub(r"\D", "", p[1])))
    return out

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ammo-advisor/1.0 (ca nhan)", "Accept-Language": "vi"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def update():
    first = fetch(URL)
    items = parse(first)
    last = max([int(x) for x in re.findall(r'[?;]page=(\d+)"', first)] or [1])
    for n in range(2, min(last, 10) + 1):
        time.sleep(2)
        items.update(parse(fetch(f"{URL}&page={n}")))
    if not items:
        raise ValueError("Không đọc được giá, có thể dfloadout.gg đã đổi giao diện")
    hour = datetime.now().strftime("%Y-%m-%dT%H:00")
    with lock:
        db = load()
        for key, (name, price) in items.items():
            row = db.setdefault(key, {"name": name, "points": {}})
            row["points"][hour] = price
        with open(DB + ".tmp", "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False)
        os.replace(DB + ".tmp", DB)

def loop():
    while True:
        try:
            update()
            status.update(ok=True, error="")
        except Exception as e:
            status.update(ok=False, error=str(e))
        status["checked"] = datetime.now().strftime("%H:%M %d/%m")
        print(status)
        time.sleep(1800)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/data":
            with lock:
                body, kind = json.dumps({"status": status, "items": load()}).encode(), "application/json"
        elif self.path == "/":
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                body, kind = f.read(), "text/html; charset=utf-8"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    threading.Thread(target=loop, daemon=True).start()
    webbrowser.open("http://127.0.0.1:8765")
    server.serve_forever()
