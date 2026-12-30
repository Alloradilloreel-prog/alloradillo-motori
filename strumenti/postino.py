"""POSTINO dei motori pubblici (13/12/2026).
Ogni 30 minuti guarda nel repo PRIVATO agenti-gemini se ci sono lavori nuovi per i workflow che prima partivano
su richiesta delle fabbriche (push o avvio a mano) e li esegue qui, dove i minuti sono gratis.

Due modi di chiedere un lavoro:
  1. FILE OSSERVATI (come prima, nessun cambio per le fabbriche):
       sentinella/coerenza_immagini/richiesta.json  -> coerenza immagini (campi modo, ids, forza, max, file, grafica)
       rubriche/motore/coda/**                       -> motore «coda»
  2. COMANDI: un file JSON in motori_comandi/NOME/ (NOME = pagine_autore | coerenza_immagini | motore | richieste),
     con gli stessi campi degli input del workflow. Il postino lo esegue e lo cancella; l'esito va in motori_comandi/esiti/.

«Nuovo» = sha dell'ultimo commit su quel percorso diverso da registri_motori/segnalibri.json (nel privato).
Al primo giro il segnalibro viene solo impostato (nessun lavoro). Nessun lavoro nuovo = giro di pochi secondi.

Uso:  python postino.py controlla [--secco]      (solo API: scrive /tmp/lavori.json e lavori=N in GITHUB_OUTPUT)
      python postino.py esegui CARTELLA_REPO     (esegue /tmp/lavori.json dentro la copia del privato, poi segnalibri)
Nel registro pubblico solo numeri: i dettagli vanno nel registro salvato nel privato (salva_registro.py).
"""
import base64, datetime, json, os, re, subprocess, sys, urllib.error, urllib.request

PRIV = "Alloradilloreel-prog/agenti-gemini"
# DUE CORSIE (22/12/2026, Andrea 18:11): «veloce» = pubblicazioni e correzioni di articoli, mai in coda dietro ai lavori lunghi;
# «lenta» = tutto il resto. Ognuna ha i suoi segnalibri, così non si pestano i piedi.
VELOCE = os.environ.get("CORSIA") == "veloce"
SEGNALIBRI = "registri_motori/segnalibri_veloci.json" if VELOCE else "registri_motori/segnalibri.json"
OSSERVATI = {"coerenza_immagini": "sentinella/coerenza_immagini/richiesta.json", "motore": "rubriche/motore/coda"}
if VELOCE:  # bozze corrette: prima lo facevano i workflow «push» del privato, fermi per i minuti finiti
    OSSERVATI = {"attualita": "attualita/bozze", "rubriche": "rubriche/bozze"}
COMANDI = ["richieste", "attualita", "rubriche"] if VELOCE else ["pagine_autore", "coerenza_immagini", "motore", "controllo_testi", "posta_redazione", "rinfresco"]
MARCA = "[postino]"


def gh(percorso, metodo="GET", corpo=None):
    h = {"Authorization": "Bearer " + os.environ["AGENTI_TOKEN"], "Accept": "application/vnd.github+json",
         "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "postino-motori"}
    b = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request("https://api.github.com/" + percorso, data=b, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            x = r.read()
            return json.loads(x) if x else {}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def leggi_segnalibri():
    f = gh(f"repos/{PRIV}/contents/{SEGNALIBRI}")
    if not f:
        return {}, None
    return json.loads(base64.b64decode(f["content"]).decode()), f["sha"]


def scrivi_segnalibri(dati, sha_file):
    corpo = {"message": f"[auto] {MARCA} segnalibri", "content": base64.b64encode(
        json.dumps(dati, ensure_ascii=False, indent=1).encode()).decode()}
    if sha_file:
        corpo["sha"] = sha_file
    gh(f"repos/{PRIV}/contents/{SEGNALIBRI}", "PUT", corpo)


def commits(percorso, n=1):
    return gh(f"repos/{PRIV}/commits?path={percorso}&per_page={n}") or []


def controlla(secco):
    segn, sha_file = leggi_segnalibri()
    lavori, cambiati = [], False
    for nome, perc in OSSERVATI.items():
        c = commits(perc)
        if not c:
            continue
        ultimo = c[0]["sha"]
        if nome not in segn:
            segn[nome] = ultimo  # primo giro: solo segnalibro
            cambiati = True
            print(f"segnalibro iniziale: {nome}")
        elif segn[nome] != ultimo:
            lavori.append({"nome": nome, "tipo": "osservato", "percorso": perc, "sha": ultimo})
    for nome in COMANDI:
        elenco = gh(f"repos/{PRIV}/contents/motori_comandi/{nome}") or []
        for f in sorted((x for x in elenco if isinstance(x, dict) and x.get("name", "").endswith(".json")), key=lambda x: x["name"]):
            lavori.append({"nome": nome, "tipo": "comando", "file": f["path"]})
    if cambiati and not secco:
        scrivi_segnalibri(segn, sha_file)
    json.dump(lavori, open("/tmp/lavori.json", "w"), ensure_ascii=False, indent=1)
    print(f"lavori nuovi: {len(lavori)}" + (" (a secco: niente viene eseguito)" if secco else ""))
    for l in lavori:  # solo nomi dei lavori, nessun contenuto
        print(" -", l["nome"], l["tipo"])
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as o:
        o.write(f"lavori={0 if secco else len(lavori)}\n")


# ---------------------------------------------------------------- esecuzione (nella copia del repo privato)
def campo(d, k, predef=""):
    v = d.get(k, predef)
    return "" if v is None else str(v)


def solo(v, ammessi):
    if v not in ammessi:
        raise ValueError(f"valore non ammesso: {v!r}")
    return v


def lista_id(v):
    v = str(v or "").replace(" ", "")
    if v and not re.fullmatch(r"[0-9,]+", v):
        raise ValueError("ids non validi")
    return v


def comando_per(l, dati):
    """Ritorna (argomenti, ambiente extra, cartelle da salvare) – gli stessi comandi dei workflow privati."""
    n = l["nome"]
    if n == "coerenza_immagini":
        if l["tipo"] == "osservato":  # come il ramo «push» di coerenza_immagini.yml
            return (["python", "regole_comuni/coerenza_immagini.py", "--modo", solo(campo(dati, "modo", "ripara"), {"controllo", "ripara"}),
                     "--ids", lista_id(campo(dati, "ids")), "--max", str(int(campo(dati, "max", "20") or 20)),
                     "--file", campo(dati, "file"), "--grafica", lista_id(campo(dati, "grafica"))],
                    {"FORZA": lista_id(campo(dati, "forza"))}, ["sentinella/coerenza_immagini"])
        arg = ["python", "regole_comuni/coerenza_immagini.py", "--modo", solo(campo(dati, "modo", "controllo"), {"controllo", "ripara"}),
               "--ids", lista_id(campo(dati, "ids")), "--categoria", lista_id(campo(dati, "categoria")),
               "--max", str(int(campo(dati, "max", "40") or 40)), "--file", campo(dati, "file"), "--grafica", lista_id(campo(dati, "grafica"))]
        if campo(dati, "segnaposto", "0") == "1":
            arg.append("--segnaposto")
        return arg, {"FORZA": lista_id(campo(dati, "forza"))}, ["sentinella/coerenza_immagini"]
    if n == "motore":
        modo = "coda" if l["tipo"] == "osservato" else solo(campo(dati, "modo", "esplora"), {"esplora", "prova", "coda", "coda_secco"})
        return (["python", "rubriche/motore/motore.py", modo], {"PAROLA": campo(dati, "parola"), "GIORNO": campo(dati, "giorno")},
                ["rubriche/motore/prove", "rubriche/motore/coda"] if modo in ("prova", "coda") else [])
    if n == "pagine_autore":
        return (["python", "rubriche/fabbrica_autori/autori.py", solo(campo(dati, "modo", "scansione"), {"scansione", "immagini", "bozza"})],
                {}, ["rubriche/fabbrica_autori"])
    if n == "richieste":
        modo = solo(campo(dati, "modo", "controlla"), {"controlla", "bozza", "programma", "plugin", "link", "tipi", "scarica", "sposta", "foto", "uscite"})
        rid = campo(dati, "id")
        if rid and not re.fullmatch(r"[A-Za-z0-9_\-]+", rid):
            raise ValueError("id non valido")
        if modo == "sposta":  # 22/12/2026: anticipa o sposta articoli programmati
            return ["python", "-u", "rubriche/fabbrica_contenuti/sposta_date.py", rid], {}, ["rubriche/fabbrica_contenuti/richieste"]
        if modo in ("foto", "uscite"):  # 22/12/2026: foto candidate da Commons (Claude le guarda) e conto delle uscite, gratis
            return ["python", "-u", "rubriche/fabbrica_contenuti/%s.py" % {"foto": "cerca_foto", "uscite": "conta_uscite"}[modo]] + ([rid] if rid else []), {}, ["rubriche/fabbrica_contenuti/richieste"]
        if modo in ("plugin", "link", "tipi", "scarica"):
            return ["python", "-u", "rubriche/fabbrica_contenuti/anteprima_sito.py", modo] + ([rid] if rid else []), {}, ["rubriche/fabbrica_contenuti/richieste"]
        return ["python", "-u", "rubriche/fabbrica_contenuti/pubblica_richiesta.py", rid, modo], {}, ["rubriche/fabbrica_contenuti/richieste"]
    if n == "attualita":  # 14/12/2026: correzioni di «Ecco perché» (attualita/bozze/*.json con stato aggiorna/approvato/ritira)
        solo(campo(dati, "modo", "applica") if l["tipo"] == "comando" else "applica", {"applica"})
        return ["python", "-u", "attualita/attualita.py", "applica"], {}, []
    if n == "rubriche":  # 22/12/2026: correzioni in rubriche/bozze/*.json (fase «applica» di rubriche.py)
        return ["python", "-u", "rubriche/rubriche.py", "applica"], {}, []
    if n == "controllo_testi":  # 14/12/2026 (caso Munch): controllo articoli usciti, regola ARTICOLO_MODELLO.md
        arg = ["python", "-u", "regole_comuni/controllo_testi_sito.py"]
        ids = lista_id(campo(dati, "ids"))
        if ids:
            arg.append("--ids=" + ids)
        n_art = str(int(campo(dati, "n", "20") or 20))
        arg.append("--n=" + str(min(int(n_art), 100)))
        if campo(dati, "solo_articoli", "1") == "1":
            arg.append("--solo-articoli")
        return arg, {"GITHUB_TOKEN": os.environ.get("AGENTI_TOKEN", ""), "GITHUB_REPOSITORY": "Alloradilloreel-prog/agenti-gemini"}, []
    if n == "posta_redazione":  # 15/12/2026: lettura casella redazione@ (strumenti/posta_redazione.py), {"secco": true} = prova
        arg = ["python", "-u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "posta_redazione.py"), os.getcwd()]
        if str(dati.get("secco", "")).lower() in ("1", "true", "si", "sì"):
            arg.append("--secco")
        return arg, {}, ["posta/redazione", "newsletter/contatti/non_contattare.json"]
    if n == "rinfresco":  # 15/12/2026: coda del Rinfresco senza minuti privati (rubriche/rinfresco_coda/, rubriche/rinfresco_coda.py)
        arg = ["python", "-u", "rubriche/rinfresco_coda.py"]
        if str(dati.get("secco", "")).lower() in ("1", "true", "si", "sì"):
            arg.append("--secco")
        return arg, {}, ["rubriche/rinfresco_coda", "sentinella/guardia_foto"]
    raise ValueError("lavoro sconosciuto")


def git(*a, check=True):
    r = subprocess.run(["git", *a], capture_output=True, text=True)
    print("git", a[0], r.returncode, (r.stdout + r.stderr)[-400:])
    if check and r.returncode:
        raise RuntimeError("git " + a[0])
    return r


def esegui(cartella):
    os.chdir(cartella)
    lavori = json.load(open("/tmp/lavori.json"))
    git("config", "user.name", "postino-motori")
    git("config", "user.email", "postino@users.noreply.github.com")
    fatti, errori = [], 0
    ora = datetime.datetime.utcnow().strftime("%Y-%m-%d_%H%M%S")
    for l in lavori:
        print(f"\n===== {l['nome']} ({l['tipo']}) {l.get('file') or l.get('percorso')}")
        try:
            if l["tipo"] == "osservato":
                dati = json.load(open(OSSERVATI["coerenza_immagini"])) if l["nome"] == "coerenza_immagini" else {}
            else:
                dati = json.load(open(l["file"]))
            arg, extra, cartelle = comando_per(l, dati)
            env = dict(os.environ, **extra)
            env["GITHUB_TOKEN"] = os.environ["AGENTI_TOKEN"]
            env["GITHUB_REPOSITORY"] = PRIV
            r = subprocess.run(arg, env=env)
            esito = r.returncode
            if l["nome"] == "rinfresco" and os.environ.get("FB_TOKEN"):  # 30/12/2026: foto cambiata su un articolo già pubblico
                subprocess.run(["python", "-u", "regole_comuni/guardia_foto.py", "--facebook"], env=env)
        except Exception as e:
            print("ERRORE prima dell'avvio:", e)
            esito, cartelle = 99, []
        if esito:
            errori += 1
        print(f"----- esito {l['nome']}: {esito}")
        for c in cartelle:
            git("add", "-A", c, check=False)
        if l["tipo"] == "comando":
            os.makedirs("motori_comandi/esiti", exist_ok=True)
            base = os.path.basename(l["file"])
            json.dump({"comando": l["file"], "esito": esito, "quando_utc": ora, "registro": f"registri_motori/{ora[:7]}/ (postino)"},
                      open(f"motori_comandi/esiti/{ora}_{l['nome']}_{base}", "w"), ensure_ascii=False, indent=1)
            git("add", "motori_comandi/esiti", check=False)
            if os.path.exists(l["file"]):
                git("rm", "-q", l["file"], check=False)
        fatti.append(l)
    if git("diff", "--cached", "--quiet", check=False).returncode:
        git("commit", "-q", "-m", f"[auto] {MARCA} lavori eseguiti: " + ", ".join(sorted({l['nome'] for l in fatti}))[:200])
        for _ in range(3):
            if git("pull", "--rebase", "-X", "theirs", "--autostash", "-q", check=False).returncode == 0 and git("push", "-q", check=False).returncode == 0:
                break
    # segnalibri: il lavoro è fatto fino allo sha visto al controllo; i commit successivi del postino stesso non contano
    segn, sha_file = leggi_segnalibri()
    for l in fatti:
        if l["tipo"] != "osservato":
            continue
        dopo = []
        for c in commits(l["percorso"], 10):  # dal più nuovo
            if c["sha"] == l["sha"]:
                break
            dopo.append(c)
        if dopo and all(MARCA in c["commit"]["message"] for c in dopo):
            segn[l["nome"]] = dopo[0]["sha"]  # dopo il lavoro solo commit del postino: si riparte da lì
        else:
            segn[l["nome"]] = l["sha"]  # nessun commit dopo, oppure qualcun altro ha scritto: lo prende il prossimo giro
    segn["ultimo_giro_utc"] = ora
    scrivi_segnalibri(segn, sha_file)
    print(f"\nFINE postino: {len(fatti)} lavori, {errori} con errore")
    return 1 if errori else 0


if __name__ == "__main__":
    if sys.argv[1] == "controlla":
        controlla("--secco" in sys.argv)
    else:
        sys.exit(esegui(sys.argv[2]))
