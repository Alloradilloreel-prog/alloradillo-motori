"""Cerca su Wikimedia Commons e scarica le prime immagini SOLO di pubblico dominio o CC0, con autore, licenza e pagina. 29/12/2026.
Uso: python immagini_commons.py CARTELLA "ricerca 1 | ricerca 2" [quante]"""
import json, os, re, sys, time, urllib.parse, urllib.request
UA = {"User-Agent": "Alloradillo/1.0 (https://www.alloradillo.com; redazione)"}
def api(**k):
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({"format": "json", "action": "query", **k})
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
fuori, ricerche, n = sys.argv[1], [q.strip() for q in sys.argv[2].split("|") if q.strip()], int(sys.argv[3]) if len(sys.argv) > 3 else 4
os.makedirs(fuori, exist_ok=True); elenco = []
for k, q in enumerate(ricerche):
    r = api(generator="search", gsrsearch=q + " filetype:bitmap", gsrnamespace=6, gsrlimit=30, prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=2400)
    presi = 0; print(q, len(r.get("query", {}).get("pages", {})), "trovate")
    for p in sorted(r.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        i = p["imageinfo"][0]; m = i.get("extmetadata", {}); lic = m.get("LicenseShortName", {}).get("value", "")
        if not re.search(r"public domain|cc0|no restrictions", lic, re.I) or i["width"] < 900: continue
        f = f"{k + 1}_{presi + 1}.jpg"
        for u in (i.get("thumburl"), i["url"], i.get("thumburl")):  # Commons a volte risponde 429: si aspetta e si riprova
            try: open(os.path.join(fuori, f), "wb").write(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()); break
            except Exception as e: print("no", p["title"], str(e)[:80]); time.sleep(12)
        else: continue
        elenco.append({"file": f, "ricerca": q, "titolo": p["title"], "licenza": lic, "autore": re.sub(r"<[^>]+>", "", m.get("Artist", {}).get("value", ""))[:120], "data": re.sub(r"<[^>]+>", "", m.get("DateTimeOriginal", {}).get("value", ""))[:60], "pagina": i["descriptionurl"], "misure": [i["width"], i["height"]]})
        presi += 1; time.sleep(1.5)
        if presi >= n: break
json.dump(elenco, open(os.path.join(fuori, "elenco.json"), "w"), ensure_ascii=False, indent=1); print("ricerche:", ricerche); print(len(elenco), "immagini")
