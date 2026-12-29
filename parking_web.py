"""停車場網頁版：執行 python parking_web.py，瀏覽器會自動開啟"""
import math
import re
import webbrowser
from datetime import datetime, timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

CAPACITY, FREE_MINUTES, RATE, PORT = 10, 30, 30, 8000
parked = {}      # 車牌 -> 入場時間
history = []     # 出場紀錄
revenue = 0
offset = 0       # 展示用：快轉的分鐘數
message = ""     # 顯示在畫面上的訊息


def now():
    return datetime.now() + timedelta(minutes=offset)


def fmt(time):
    return time.strftime("%m/%d %H:%M")


def read_plate(text):
    """整理並檢查車牌格式，錯誤時回傳 None"""
    plate = text.strip().upper()
    return plate if re.fullmatch(r"[A-Z0-9]{2,4}-[A-Z0-9]{2,4}", plate) else None


def in_lot(plate):
    return plate in parked


def enter(plate):
    if in_lot(plate):
        return f"阻擋：{plate} 已在場內，不可重複入場"
    if len(parked) >= CAPACITY:
        return "阻擋：車位已滿"
    parked[plate] = now()
    return f"{plate} 入場成功，時間 {fmt(parked[plate])}"


def calculate_fee(minutes):
    """30 分鐘內免費；超過後每小時 30 元，未滿一小時以一小時計"""
    return 0 if minutes <= FREE_MINUTES else math.ceil(minutes / 60) * RATE


def leave(plate):
    global revenue
    if not in_lot(plate):
        return f"阻擋：{plate} 不在場內，無法出場"
    start, end = parked.pop(plate), now()
    minutes = int((end - start).total_seconds() // 60)
    fee = calculate_fee(minutes)
    revenue += fee
    history.append(f"{plate}　{fmt(start)} 至 {fmt(end)}，停 {minutes} 分鐘，{fee} 元")
    return f"{plate} 出場成功，停 {minutes} 分鐘，收費 {fee} 元"


def items(rows, empty):
    return "".join(f"<li>{escape(r)}</li>" for r in rows or [empty])


def render_page():
    cars = [f"{p}　入場 {fmt(t)}" for p, t in parked.items()]
    return f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>停車場車牌管理系統</title>
<style>
body{{font:16px/1.6 system-ui,sans-serif;max-width:34rem;margin:auto;padding:1rem;background:#e8ecf0;color:#17212b}}
header{{background:#14549c;color:#fff;border-radius:12px;padding:0 1rem}}
input{{width:100%;box-sizing:border-box;font:700 2rem monospace;text-align:center;border:4px solid #17212b;border-radius:10px;padding:.5rem}}
button{{font-size:1rem;padding:.7rem 1.5rem;margin:.5rem .5rem 0 0;border:0;border-radius:8px;background:#14549c;color:#fff}}
</style>
<header><h1>停車場系統</h1><p>剩餘車位：{CAPACITY - len(parked)}</p></header>
<form method="post">
<p><input name="plate" placeholder="ABC-1234" autofocus></p>
<button name="action" value="enter">入場</button>
<button name="action" value="leave">出場</button>
<button name="action" value="forward">時間快轉 90 分鐘</button>
</form>
<p><b>{escape(message)}</b></p>
<h2>在場車輛</h2><ul>{items(cars, "目前沒有車輛")}</ul>
<h2>出場紀錄（營收 {revenue} 元）</h2><ul>{items(history, "還沒有紀錄")}</ul>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = render_page().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        global message, offset
        length = int(self.headers.get("Content-Length", 0))
        form = parse_qs(self.rfile.read(length).decode("utf-8"))
        action = form.get("action", [""])[0]
        if action == "forward":
            offset += 90
            message = "時間已快轉 90 分鐘"
        else:
            plate = read_plate(form.get("plate", [""])[0])
            if plate is None:
                message = "車牌格式錯誤，請輸入如 ABC-1234"
            elif action == "leave":
                message = leave(plate)
            else:
                message = enter(plate)
        self.send_response(303)          # 導回首頁，重新整理才不會重送
        self.send_header("Location", "/")
        self.end_headers()


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    print(f"已啟動 http://127.0.0.1:{PORT} （按 Ctrl+C 結束）")
    webbrowser.open(f"http://127.0.0.1:{PORT}")
    server.serve_forever()
