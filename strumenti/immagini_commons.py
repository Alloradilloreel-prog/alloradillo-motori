"""Cerca su Wikimedia Commons e scarica le prime immagini SOLO di pubblico dominio o CC0, con autore, licenza e pagina. 29/12/2026.
Uso: python immagini_commons.py CARTELLA "ricerca 1 | ricerca 2" [quante]
Dal 02/01/2027, per quando la ricerca di Commons è intasata: «File:Nome.jpg» prende quel file; «pagina:en:Titolo:parole» prende le immagini
di quella voce di Wikipedia il cui nome contiene una delle parole, separate da virgole («.» = tutte). Con questi due modi vale qualsiasi larghezza."""
import json, os, re, sys, time, urllib.parse, urllib.request
UA = {"User-Agent": "Alloradillo/1.0 (https://www.alloradillo.com; redazione)"}
def api(host="commons.wikimedia.org", **k):
    u = f"https://{host}/w/api.php?" + urllib.parse.urlencode({"format": "json", "action": "query", **k})
    for giro in range(6):  # 429 o «Search is too busy»: si aspetta e si riprova
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
            if "error" not in r: return r
            print("attesa:", r["error"].get("code"))
        except Exception as e: print("attesa:", str(e)[:60])
        time.sleep(8 + 6 * giro)
    return {}
INFO = dict(prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=2400)
fuori, ricerche, n = sys.argv[1], [q.strip() for q in sys.argv[2].split("|") if q.strip()], int(sys.argv[3]) if len(sys.argv) > 3 else 4
os.makedirs(fuori, exist_ok=True); elenco = []
for k, q in enumerate(ricerche):
    esatto = q.startswith(("File:", "pagina:"))
    if q.startswith("File:"): r = api(titles=q, **INFO)
    elif q.startswith("pagina:"):
        _, lingua, titolo, parole = q.split(":", 3)
        nomi = [x["title"] for p in api(host=f"{lingua}.wikipedia.org", titles=titolo, prop="images", imlimit=500).get("query", {}).get("pages", {}).values() for x in p.get("images", [])]
        print("nella voce:", " ; ".join(nomi))
        nomi = ["File:" + x.split(":", 1)[1] for x in nomi if re.search(parole.replace(",", "|"), x, re.I) and re.search(r"(jpe?g|png|tiff?)$", x, re.I)][:40]
        r = api(titles="|".join(nomi), **INFO) if nomi else {}
    else: r = api(generator="search", gsrsearch=q + " filetype:bitmap", gsrnamespace=6, gsrlimit=30, **INFO)
    presi = 0; print(q, len(r.get("query", {}).get("pages", {})), "trovate")
    for p in sorted(r.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):

        if "imageinfo" not in p: print("non esiste", p.get("title")); continue
        i = p["imageinfo"][0]; m = i.get("extmetadata", {}); lic = m.get("LicenseShortName", {}).get("value", "")
        if not re.search(r"public domain|cc0|no restrictions", lic, re.I) or (i["width"] < 900 and not esatto): print("scartata", p["title"][:90], lic, i["width"]); continue
        f = f"{k + 1}_{presi + 1}.jpg"
        for u in (i.get("thumburl"), i["url"], i.get("thumburl")):  # Commons a volte risponde 429: si aspetta e si riprova
            try: open(os.path.join(fuori, f), "wb").write(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()); break
            except Exception as e: print("no", p["title"], str(e)[:80]); time.sleep(12)
        else: continue
        elenco.append({"file": f, "ricerca": q, "titolo": p["title"], "licenza": lic, "autore": re.sub(r"<[^>]+>", "", m.get("Artist", {}).get("value", ""))[:120], "data": re.sub(r"<[^>]+>", "", m.get("DateTimeOriginal", {}).get("value", ""))[:60], "pagina": i["descriptionurl"], "misure": [i["width"], i["height"]]})
        presi += 1; time.sleep(1.5)
        if presi >= n: break
json.dump(elenco, open(os.path.join(fuori, "elenco.json"), "w"), ensure_ascii=False, indent=1); print("ricerche:", ricerche); print(len(elenco), "immagini")
