"""Foto e prova dei pulsanti di una pagina pubblica di alloradillo.com (27/12/2026). Uso: PAGINA=https://www.alloradillo.com/... python3 foto_pagina.py"""
import json, os, sys, urllib.parse
from playwright.sync_api import sync_playwright

u = os.environ["PAGINA"].strip()
p = urllib.parse.urlparse(u)
if p.scheme != "https" or p.hostname not in ("www.alloradillo.com", "alloradillo.com"):
    sys.exit("Solo pagine di alloradillo.com")
# niente pubblicita' ne' statistiche: non si falsano visite e annunci
BLOCCA = ("googlesyndication", "doubleclick", "google-analytics", "googletagmanager", "adservice", "altervista.org/js", "amazon-adsystem",
          "criteo", "taboola", "outbrain", "adnxs", "rubicon", "pubmatic", "facebook.net")
os.makedirs("foto", exist_ok=True)
es = {"pagina": u}
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    for nome, w, h, tel in (("telefono", 390, 844, True), ("computer", 1280, 900, False)):
        c = b.new_context(viewport={"width": w, "height": h}, is_mobile=tel, has_touch=tel, locale="it-IT")
        c.route("**/*", lambda r: r.abort() if any(x in r.request.url for x in BLOCCA) else r.continue_())
        g = c.new_page(); err = []
        g.on("pageerror", lambda e: err.append(str(e)[:200]))
        r = g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000)
        d = {"stato": r.status, "titolo": g.title(), "errori_js": err}
        for t in ("Continua senza accettare", "Continue without accepting"):  # cookie: sempre il rifiuto
            try:
                g.get_by_text(t, exact=True).first.click(timeout=2500); d["cookie"] = "rifiutati"; g.wait_for_timeout(800); break
            except Exception:
                pass
        alt = g.evaluate("document.documentElement.scrollHeight")
        for y in range(0, alt, 700):
            g.evaluate(f"window.scrollTo(0,{y})"); g.wait_for_timeout(120)
        d["scorre_di_lato"] = g.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        d["immagini_rotte"] = g.evaluate("[...document.images].filter(i=>i.complete && !i.naturalWidth && i.src.startsWith('http')).map(i=>i.src).slice(0,20)")
        art = g.query_selector(".entry-content") or g.query_selector("article") or g.query_selector("body")
        bt = art.query_selector_all("button"); d["pulsanti"] = []
        for i, x in enumerate(bt[:8]):
            t = (x.inner_text() or "").strip()[:60]
            try:
                x.scroll_into_view_if_needed(timeout=4000); prima = x.evaluate("e=>e.outerHTML"); x.click(timeout=5000)
                g.wait_for_timeout(700); dopo = x.evaluate("e=>e.outerHTML")
                g.screenshot(path=f"foto/{nome}_pulsante{i+1}.png"); d["pulsanti"].append({"testo": t, "cliccato": True, "cambia_aspetto": prima != dopo})
            except Exception as e:
                d["pulsanti"].append({"testo": t, "cliccato": False, "perche": str(e)[:150]})
        g.evaluate("window.scrollTo(0,0)"); g.wait_for_timeout(500)
        g.screenshot(path=f"foto/{nome}_alto.png")
        alt = g.evaluate("document.documentElement.scrollHeight"); d["altezza"] = alt
        for n, y in enumerate(range(0, min(alt, 24000), 2400)):
            g.set_viewport_size({"width": w, "height": 2400}); g.evaluate(f"window.scrollTo(0,{y})"); g.wait_for_timeout(500)
            g.screenshot(path=f"foto/{nome}_{n:02d}.jpg", type="jpeg", quality=70)
        q = g.query_selector(".aam-asc")  # riquadro «Da ascoltare»: foto da vicino con quello che ha intorno
        if q:
            g.set_viewport_size({"width": w, "height": h}); q.evaluate("e=>e.scrollIntoView({block:'center'})"); g.wait_for_timeout(1500)
            g.screenshot(path=f"foto/{nome}_ascolto.png")
            d["ascolto"] = q.evaluate("e=>({testo:e.innerText,copertina:(i=>i?i.naturalWidth+'x'+i.naturalHeight:'nessuna')(e.querySelector('img')),link:e.querySelector('a').href})")
        es[nome] = d; c.close()
    b.close()
json.dump(es, open("foto/esito.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(es, ensure_ascii=False, indent=1))
