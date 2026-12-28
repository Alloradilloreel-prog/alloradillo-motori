"""Prova le pagine città di Musement come fa il motore (29/12/2026): UNA richiesta per città, pausa di 3 s, stop al primo 403/429. Sola lettura."""
import re, time, urllib.request, urllib.error
CITTA = ("roma", "milano", "firenze", "venezia", "torino", "bologna", "napoli", "genova", "verona", "padova", "palermo", "vienna", "praga",
         "berlino", "monaco-di-baviera", "budapest", "cracovia", "varsavia")
for c in CITTA:
    u = f"https://www.musement.com/it/{c}/"
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; Alloradillo; +https://www.alloradillo.com)"}), timeout=25) as r:
            t = r.read(300000).decode("utf-8", "replace")
            m = re.search(r"<title[^>]*>(.*?)</title>", t, re.S)
            print(c, r.status, r.url, "|", (m.group(1).strip() if m else "")[:90], flush=True)
    except urllib.error.HTTPError as e:
        print(c, "HTTP", e.code, flush=True)
        if e.code in (403, 429):
            print("STOP: Musement respinge il motore"); break
    except Exception as e:
        print(c, "errore", str(e)[:90], flush=True)
    time.sleep(3)
