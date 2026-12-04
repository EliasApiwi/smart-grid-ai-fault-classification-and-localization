"""Serve web_control_center locally and capture a real 1440x900 screenshot with headless Chrome via Playwright."""
import http.server, socketserver, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "assets" / "web_control_center_screenshot.png"

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(self, *a): pass

socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("127.0.0.1", 0), H) as srv:
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html?auto=1&fault=AG&km=64.2")
        pg.wait_for_selector("text=FAULT 64.2 km")
        time.sleep(1.0)    # screenshot while pole A is open (dead time)
        pg.screenshot(path=str(OUT))
        b.close()
    srv.shutdown()
print("saved", OUT)
