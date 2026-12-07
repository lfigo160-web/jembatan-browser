#!/usr/bin/env python3
"""
Jembatan Browser Luis — Patchright/Playwright + Chrome DevTools Protocol (CDP).

Skrip ini TIDAK membuka jendela headless baru. Ia menempel (attach) ke browser
Chrome yang SUDAH berjalan dan SUDAH login — memakai profil asli, cookie asli,
dan IP asli perangkat itu. Karena itu Cloudflare melihat browser manusia biasa,
bukan browser otomasi dari pusat data.

Cara kerja:
  1. Chrome harus berjalan dengan remote debugging aktif (port 9222).
     - Di HP Android: Chrome tidak membuka port TCP sendiri. Jalurnya lewat adb:
       aktifkan "Wireless debugging" di Opsi Developer, lalu dari Termux:
         adb forward tcp:9222 localabstract:chrome_devtools_remote
       Setelah itu Chrome HP bisa dihubungi di http://localhost:9222.
     - Di PC/laptop: jalankan Chrome dengan flag:
         chrome --remote-debugging-port=9222
  2. Jalankan skrip ini di perangkat YANG SAMA dengan browsernya
     (di Termux HP, atau di PC itu). Skrip dari mesin lain tidak bisa
     menjangkau localhost HP kamu.
  3. Perintah dijalankan dari file tugas JSON (lihat contoh-tugas.json),
     hasilnya ditulis ke file hasil JSON + screenshot.

Perintah:
  python3 bridge.py ping [--cdp http://localhost:9222]
      Cek sambungan + daftar tab yang terbuka.
  python3 bridge.py tabs [--cdp ...]
      Daftar tab saja.
  python3 bridge.py run --task tugas.json [--out hasil.json] [--cdp ...]
      Jalankan langkah-langkah dari file tugas.

Keamanan (baca!):
  - CDP = kendali PENUH atas browser: baca semua tab, klik, ketik, baca halaman
    yang sedang login. Jalankan jembatan ini hanya saat kamu butuh, dan matikan
    setelah selesai: `adb forward --remove tcp:9222` + matikan Wireless debugging.
  - Jangan pernah membuka port 9222 ke internet. Selalu localhost saja.
  - Skrip ini TIDAK mengambil/mengirim cookie ke mana pun. Jangan kirim file
    hasil yang berisi data login ke siapa pun.
  - Kalau muncul Turnstile/CAPTCHA, skrip TIDAK memecahkannya sendiri.
    Pakai langkah "manual": skrip berhenti dan menunggu kamu menyelesaikannya
    dengan tangan, lalu lanjut saat kamu tekan Enter.
"""

import argparse
import json
import sys
import time

try:
    from patchright.sync_api import sync_playwright
    ENGINE = "patchright"
except ImportError:  # pragma: no cover - fallback bila patchright tidak ada
    from playwright.sync_api import sync_playwright
    ENGINE = "playwright"

DEFAULT_CDP = "http://localhost:9222"


def connect(cdp_url):
    """Sambung ke browser yang sudah berjalan lewat CDP. Kembalikan (playwright, browser)."""
    pw = sync_playwright().start()
    try:
        browser = pw.chromium.connect_over_cdp(cdp_url, timeout=15000)
    except Exception as e:
        pw.stop()
        raise RuntimeError(
            "Tidak bisa tersambung ke %s.\n"
            "Pastikan Chrome berjalan + debugging aktif:\n"
            "  HP Android (Termux): adb forward tcp:9222 localabstract:chrome_devtools_remote\n"
            "  PC: jalankan Chrome dengan --remote-debugging-port=9222\n"
            "Detail error: %s" % (cdp_url, e)
        )
    return pw, browser


def pick_page(browser, tab=None):
    """Pilih tab kerja: nomor tab, atau sebagian URL/judul, atau tab terakhir."""
    contexts = browser.contexts
    if not contexts:
        raise RuntimeError("Browser tidak punya context. Buka dulu satu tab di Chrome.")
    ctx = contexts[0]
    pages = [p for p in ctx.pages if not p.url.startswith("chrome://") and p.url != "about:blank" or True]
    if not pages:
        return ctx.new_page()
    if tab is None:
        # tab terakhir yang dibuka biasanya yang sedang dipakai
        return pages[-1]
    if isinstance(tab, int):
        return pages[tab]
    needle = str(tab).lower()
    for p in pages:
        if needle in (p.url or "").lower() or needle in (p.title() or "").lower():
            return p
    return pages[-1]


def list_tabs(browser):
    out = []
    for ci, ctx in enumerate(browser.contexts):
        for pi, p in enumerate(ctx.pages):
            try:
                title = p.title()
            except Exception:
                title = ""
            out.append({"context": ci, "tab": pi, "title": title, "url": p.url})
    return out


def do_step(page, step, out_dir):
    """Jalankan satu langkah. Kembalikan dict hasil."""
    action = step.get("action")
    timeout = int(step.get("timeout", 30000))
    try:
        if action == "goto":
            page.goto(step["url"], wait_until=step.get("wait_until", "domcontentloaded"),
                      timeout=timeout)
            return {"ok": True, "url": page.url, "title": page.title()}
        if action == "wait":
            page.wait_for_timeout(int(step.get("ms", 3000)))
            return {"ok": True}
        if action == "wait_selector":
            page.wait_for_selector(step["selector"], timeout=timeout)
            return {"ok": True, "selector": step["selector"]}
        if action == "click":
            page.click(step["selector"], timeout=timeout)
            return {"ok": True, "selector": step["selector"]}
        if action == "fill":
            page.fill(step["selector"], step.get("text", ""), timeout=timeout)
            return {"ok": True, "selector": step["selector"]}
        if action == "press":
            page.keyboard.press(step["key"])
            return {"ok": True, "key": step["key"]}
        if action == "eval":
            value = page.evaluate(step["js"])
            return {"ok": True, "value": value}
        if action == "text":
            sel = step.get("selector", "body")
            txt = page.inner_text(sel, timeout=timeout)
            maxlen = int(step.get("max", 5000))
            return {"ok": True, "selector": sel, "text": txt[:maxlen]}
        if action == "title":
            return {"ok": True, "title": page.title()}
        if action == "url":
            return {"ok": True, "url": page.url}
        if action == "screenshot":
            import os
            path = step.get("path", "layar.png")
            if out_dir and not os.path.isabs(path):
                path = os.path.join(out_dir, path)
            page.screenshot(path=path, full_page=bool(step.get("full_page", False)))
            return {"ok": True, "path": path}
        if action == "new_tab":
            ctx = page.context
            p2 = ctx.new_page()
            if step.get("url"):
                p2.goto(step["url"], wait_until="domcontentloaded", timeout=timeout)
            return {"ok": True, "url": p2.url, "note": "tab baru jadi tab kerja berikutnya"}
        if action == "manual":
            print("\n[JEDA MANUAL] %s" % step.get("message", "Selesaikan langkah ini di browser, lalu tekan Enter di sini."))
            print("Tekan Enter kalau sudah selesai...")
            input()
            return {"ok": True, "url": page.url, "title": page.title()}
        return {"ok": False, "error": "aksi tidak dikenal: %r" % action}
    except Exception as e:
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}


def cmd_ping(cdp_url):
    pw, browser = connect(cdp_url)
    try:
        version = browser.version
        tabs = list_tabs(browser)
        print("Mesin: %s | Versi browser: %s" % (ENGINE, version))
        print("Tab terbuka: %d" % len(tabs))
        for t in tabs:
            print("  [%d] %s — %s" % (t["tab"], t["title"][:80], t["url"][:120]))
        return {"ok": True, "engine": ENGINE, "version": version, "tabs": tabs}
    finally:
        browser.close()
        pw.stop()


def cmd_run(task_path, out_path, cdp_url):
    with open(task_path, "r", encoding="utf-8") as f:
        task = json.load(f)
    cdp_url = task.get("cdp", cdp_url)
    out_dir = task.get("out_dir", "")
    import os
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    pw, browser = connect(cdp_url)
    results = {"ok": True, "engine": ENGINE, "cdp": cdp_url, "steps": []}
    try:
        page = pick_page(browser, task.get("tab"))
        results["tab_awal"] = {"url": page.url, "title": page.title()}
        print("Tab kerja: %s — %s" % (page.title()[:80], page.url[:120]))
        for i, step in enumerate(task.get("steps", [])):
            print("Langkah %d: %s ..." % (i + 1, step.get("action")))
            r = do_step(page, step, out_dir)
            r["langkah"] = i + 1
            r["aksi"] = step.get("action")
            results["steps"].append(r)
            print("  -> %s" % ("OK" if r.get("ok") else "GAGAL: %s" % r.get("error")))
            if not r.get("ok") and not step.get("optional"):
                results["ok"] = False
                print("Berhenti karena langkah wajib gagal.")
                break
            # new_tab mengganti tab kerja
            if step.get("action") == "new_tab" and r.get("ok"):
                page = browser.contexts[0].pages[-1]
            time.sleep(float(step.get("jeda_setelah", 0) or 0))
        results["tab_akhir"] = {"url": page.url, "title": page.title()}
    finally:
        browser.close()
        pw.stop()
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("Hasil ditulis ke: %s" % out_path)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description="Jembatan CDP: kendalikan Chrome asli lewat port 9222.")
    ap.add_argument("perintah", choices=["ping", "tabs", "run"], help="ping=cek sambungan, tabs=daftar tab, run=jalankan file tugas")
    ap.add_argument("--cdp", default=DEFAULT_CDP, help="alamat CDP, default http://localhost:9222")
    ap.add_argument("--task", help="file tugas JSON (untuk run)")
    ap.add_argument("--out", default="hasil.json", help="file hasil JSON (untuk run)")
    args = ap.parse_args(argv)

    print("Jembatan Browser — mesin %s — CDP %s" % (ENGINE, args.cdp))
    if args.perintah == "ping":
        cmd_ping(args.cdp)
    elif args.perintah == "tabs":
        pw, browser = connect(args.cdp)
        try:
            for t in list_tabs(browser):
                print("[%d] %s — %s" % (t["tab"], t["title"][:80], t["url"][:120]))
        finally:
            browser.close()
            pw.stop()
    elif args.perintah == "run":
        if not args.task:
            print("run butuh --task tugas.json")
            return 2
        res = cmd_run(args.task, args.out, args.cdp)
        return 0 if res.get("ok") else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
