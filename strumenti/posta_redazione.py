"""LETTORE DELLA CASELLA redazione@alloradillo.com (15/12/2026, ordine di Andrea 10:09 e 10:19).
Legge via IMAP Hostinger i messaggi NUOVI (UID dopo l'ultimo visto), senza segnarli come letti (BODY.PEEK),
e li salva nel repo PRIVATO agenti-gemini per la Regia:
  posta/redazione/arrivi/AAAA-MM.json   un elemento per messaggio (da, oggetto, data, estratto, tipo, azione)
  posta/redazione/stato.json            segnalibro (uidvalidity, ultimo_uid, ultimo giro)
  newsletter/contatti/non_contattare.json  richieste privacy ESEGUITE SUBITO (cancellazione/opposizione/disiscrizione)
Tipi: privacy | dati | rimbalzo | nostro | altro | proposta (29/12/2026: articolo mandato da /scrivi-per-alloradillo/, testo intero in «testo»). «privacy» = l'indirizzo va subito in non_contattare (nel dubbio si
mette: non scrivere a qualcuno è sempre il lato sicuro); «dati» = altra richiesta sui dati (accesso, rettifica,
domande privacy): nessun blocco, la Regia la tratta al giro stesso con Andrea; la Regia al giro toglie l'indirizzo dalle righe di Invii
non ancora inviate e porta tutto il resto ad Andrea nel punto del mattino.

Uso:  python posta_redazione.py CARTELLA_REPO_PRIVATO [--secco]
  --secco = si collega, legge e classifica, ma NON scrive nulla nel repo e non sposta il segnalibro.
Segreto: REDAZIONE_SMTP_PASSWORD (password per app Hostinger della casella, vale per SMTP e IMAP).
Il registro di GitHub è PUBBLICO: qui si stampano solo numeri, mai indirizzi, oggetti o testi.
"""
import datetime, email, email.header, email.utils, imaplib, json, os, re, sys

HOST, PORTA = "imap.hostinger.com", 993
UTENTE = "redazione@alloradillo.com"
NOSTRI = {"redazione@alloradillo.com", "newsletter@alloradillo.com"}
MAX_PER_GIRO = 200

PAROLE_PRIVACY = [
    r"cancell", r"rimuov", r"elimin", r"togliet", r"toglier", r"non (mi |ci )?(contatt|scriv)", r"disiscri", r"annull\w* (la |l.)?(mia )?iscrizion",
    r"opposizion", r"mi oppongo", r"ci opponiamo",
    r"unsubscribe", r"remove (me|us|my)", r"stop (sending|emailing)", r"do not (contact|email|write)", r"delete (my|our)",
    r"d[ée]sinscri", r"supprim", r"ne plus (recevoir|nous)", r"darse de baja", r"\bbaja\b", r"borrar", r"abmelden", r"l[öo]schen",
]
RX_PRIVACY = re.compile("|".join(PAROLE_PRIVACY), re.I)
# altre richieste sui dati (accesso, rettifica, domande privacy): NON si blocca l'indirizzo, va alla Regia subito
RX_DATI = re.compile(r"\bgdpr\b|dati personali|\bprivacy\b|garante|accesso ai (miei|nostri) dati|rettific|art\.? ?1[5-9]|art\.? ?2[01]|"
                     r"personal data|données personnelles|datos personales|datenschutz", re.I)
RX_PROPOSTA = re.compile(r"scriv\w* (per|x) (alloradillo|allora ?dillo|voi|noi)", re.I)
RX_SOLO_NO = re.compile(r"^\W*(no|stop|basta|non)\W*$", re.I)
RX_CITATO = re.compile(r"(\n-{2,}\s*original|\nil giorno .{0,120}ha scritto|\non .{0,160}wrote:|\nle .{0,120}a [ée]crit|\nel .{0,120}escribi[óo]|\nam .{0,120}schrieb|\nda: |\nfrom: |\nde : )", re.I)


def dec(v):
    if not v:
        return ""
    out = []
    for parte, cod in email.header.decode_header(v):
        if isinstance(parte, bytes):
            try:
                out.append(parte.decode(cod or "utf-8", "replace"))
            except LookupError:
                out.append(parte.decode("utf-8", "replace"))
        else:
            out.append(parte)
    return "".join(out).strip()


def testo_di(msg):
    piano, html = "", ""
    for p in msg.walk():
        if p.get_content_maintype() == "multipart" or p.get("Content-Disposition", "").lower().startswith("attachment"):
            continue
        try:
            t = p.get_payload(decode=True)
            t = t.decode(p.get_content_charset() or "utf-8", "replace") if t else ""
        except Exception:
            t = ""
        if p.get_content_type() == "text/plain" and not piano:
            piano = t
        elif p.get_content_type() == "text/html" and not html:
            html = t
    if not piano and html:
        piano = re.sub(r"<(script|style).*?</\1>", " ", html, flags=re.S | re.I)
        piano = re.sub(r"<br\s*/?>|</p>|</div>", "\n", piano, flags=re.I)
        piano = re.sub(r"<[^>]+>", " ", piano)
    return piano.replace("\r", "")


def solo_nuovo(testo):
    """Toglie la parte citata (la nostra email sotto la risposta): le parole «privacy» del nostro piè di pagina non contano."""
    righe = [r for r in testo.split("\n") if not r.lstrip().startswith(">")]
    t = "\n".join(righe)
    m = RX_CITATO.search("\n" + t)
    if m:
        t = ("\n" + t)[:m.start()]
    return re.sub(r"[ \t]+", " ", t).strip()


def classifica(da, oggetto, nuovo):
    d = da.lower()
    if d in NOSTRI:
        return "nostro"
    if re.search(r"mailer-daemon|postmaster|mail delivery|undeliver|non recapitat|delivery status", d + " " + oggetto, re.I):
        return "rimbalzo"
    # avvisi automatici (Substack e simili): il loro «annulla iscrizione» non è una richiesta di una persona (28/12/2026)
    if re.match(r"(no-?reply|do-?not-?reply|notifications?)@", d):
        return "altro"
    # articolo proposto (29/12/2026): parole come «cancellare» dentro un articolo non sono una richiesta privacy; in un messaggio corto sì
    if RX_PROPOSTA.search(oggetto) and (len(nuovo) >= 400 or not (RX_PRIVACY.search(nuovo) or RX_SOLO_NO.match(nuovo[:40] or "x"))):
        return "proposta"
    if RX_SOLO_NO.match(oggetto.strip() or "x") or RX_PRIVACY.search(oggetto) or RX_PRIVACY.search(nuovo[:1500]) or RX_SOLO_NO.match(nuovo[:40] or "x"):
        return "privacy"
    if RX_DATI.search(oggetto) or RX_DATI.search(nuovo[:1500]):
        return "dati"
    return "altro"


def vendite(cartella):
    """30/12/2026: gli avvisi di vendita dei libri (eBay, Amazon) che Andrea inoltra li tratta vendite_mail.py nel repo privato.
    Qui si saltano: hanno i dati dell'acquirente e il loro «annulla iscrizione» sembrerebbe una richiesta privacy.
    Restituisce (funzione che li riconosce, indirizzi di casa che non vanno mai in non_contattare)."""
    try:
        import importlib.util
        sp = importlib.util.spec_from_file_location("vendite_mail", os.path.join(cartella, "rubriche/agente_usati/vendite_mail.py"))
        v = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(v)
        return v.e_vendita, set(v.CASELLE)
    except Exception as e:
        print(f"riconoscitore vendite non disponibile ({type(e).__name__})")
        return (lambda *a: False), set()


def carica(percorso, vuoto):
    try:
        return json.load(open(percorso))
    except (FileNotFoundError, ValueError):
        return vuoto


def salva(percorso, dati):
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    json.dump(dati, open(percorso, "w"), ensure_ascii=False, indent=1)


RX_LISTA = re.compile(r'\((?P<flag>[^)]*)\) (?:"[^"]*"|NIL) (?P<nome>.+)$')


def altre_cartelle(m, ora):
    """17/12/2026 (Regia, Andrea: «da 3 giorni non scrive nulla»): la INBOX era ferma al 15/12, ma il programma guardava
    SOLO la INBOX. Conta (sola lettura, nessun testo, nessun indirizzo) i messaggi degli ultimi 3 giorni nelle altre
    cartelle (Spam, Cestino, Archivio…), così si vede se la posta nuova finisce altrove."""
    out = {}
    try:
        _, righe = m.list()
        dal = (ora - datetime.timedelta(days=3)).strftime("%d-%b-%Y")
        for r in righe or []:
            g = RX_LISTA.match((r or b"").decode("utf-8", "replace") if isinstance(r, bytes) else str(r))
            if not g or "\\Noselect" in g.group("flag"):
                continue
            nome = g.group("nome").strip()
            if nome.strip('"').upper() == "INBOX":
                continue
            tipo, _ = m.select(nome if nome.startswith('"') else f'"{nome}"', readonly=True)
            if tipo != "OK":
                continue
            _, u = m.search(None, "SINCE", dal)
            n = len((u[0] or b"").split())
            out[nome.strip('"')] = n
            if n:
                print(f"ATTENZIONE: cartella {nome.strip(chr(34))}: {n} messaggi dal {dal} (non letti dal postino: guardare lì)")
        print("altre cartelle (messaggi ultimi 3 giorni): " + (", ".join(f"{k} {v}" for k, v in out.items()) or "nessuna"))
    except Exception as e:  # il controllo non deve mai fermare la lettura della INBOX
        print(f"altre cartelle: controllo non riuscito ({type(e).__name__})")
    return out


def main(cartella, secco):
    pw = os.environ.get("REDAZIONE_SMTP_PASSWORD", "")
    if not pw:
        print("ERRORE: manca il segreto REDAZIONE_SMTP_PASSWORD")
        return 2
    os.chdir(cartella)
    e_vendita, di_casa = vendite(".")
    saltati = 0
    f_stato = "posta/redazione/stato.json"
    stato = carica(f_stato, {})
    ora = datetime.datetime.now(datetime.timezone.utc)
    m = imaplib.IMAP4_SSL(HOST, PORTA, timeout=60)
    try:
        m.login(UTENTE, pw)
    except imaplib.IMAP4.error:
        print("ERRORE: accesso IMAP rifiutato (password per app scaduta o IMAP non attivo per la casella)")
        return 3
    tipo, dati = m.select("INBOX", readonly=True)  # sola lettura: nessun flag cambia
    if tipo != "OK":
        print("ERRORE: INBOX non apribile")
        return 4
    totale = int(dati[0])
    uidv = (m.response("UIDVALIDITY")[1] or [b"0"])[0].decode()
    ultimo = int(stato.get("ultimo_uid", 0)) if stato.get("uidvalidity") == uidv else 0
    primo_giro = "uidvalidity" not in stato
    _, u = m.uid("search", None, "UID %d:*" % (ultimo + 1))
    uids = [int(x) for x in (u[0] or b"").split() if int(x) > ultimo]
    print(f"casella: {totale} messaggi in arrivo; nuovi dopo il segnalibro: {len(uids)}" + (" (primo giro)" if primo_giro else ""))
    uids = uids[:MAX_PER_GIRO]
    nuovi, conta = [], {"privacy": 0, "dati": 0, "rimbalzo": 0, "nostro": 0, "altro": 0, "proposta": 0}
    for uid in uids:
        _, r = m.uid("fetch", str(uid), "(BODY.PEEK[])")
        grezzo = next((x[1] for x in r if isinstance(x, tuple)), None)
        if not grezzo:
            continue
        msg = email.message_from_bytes(grezzo)
        nome, da = email.utils.parseaddr(dec(msg.get("From")))
        _, rispondi = email.utils.parseaddr(dec(msg.get("Reply-To") or ""))
        oggetto = dec(msg.get("Subject"))
        if e_vendita(da, oggetto, testo_di(msg)):
            saltati += 1
            continue
        nuovo = solo_nuovo(testo_di(msg))
        t = classifica(da, oggetto, nuovo)
        conta[t] += 1
        try:
            quando = email.utils.parsedate_to_datetime(msg.get("Date")).isoformat()
        except Exception:
            quando = ""
        nuovi.append({"uid": uid, "data": quando, "da": da.lower(), "nome": nome, "rispondi_a": (rispondi or "").lower(),
                      "a": dec(msg.get("To"))[:200], "oggetto": oggetto[:300], "estratto": nuovo[:800], "tipo": t,
                      "azione": "", "gestito_regia": False})
        if t == "proposta":
            nuovi[-1].update({"testo": testo_di(msg).strip()[:40000], "message_id": dec(msg.get("Message-ID"))[:300],
                              "allegati": [dec(x.get_filename())[:150] for x in msg.walk() if x.get_filename()]})
    altre = altre_cartelle(m, ora)
    m.logout()
    print(f"avvisi di vendita lasciati al loro motore: {saltati}")
    print("classificati: " + ", ".join(f"{k} {v}" for k, v in conta.items()))
    if secco:
        print("A SECCO: nulla scritto, segnalibro fermo")
        return 0
    # richieste privacy: ESEGUITE SUBITO (indirizzo nella lista non contattare)
    f_nc = "newsletter/contatti/non_contattare.json"
    nc = carica(f_nc, {"nota": "Indirizzi da NON contattare mai più (richieste privacy, disiscrizioni). Si tiene solo l'indirizzo, "
                               "per rispettare la richiesta (privacy_contatti_enti.md). Lo legge ogni invio prima di partire.",
                       "indirizzi": []})
    presenti = {x["email"] for x in nc["indirizzi"]}
    aggiunti = 0
    for n in nuovi:
        if n["tipo"] != "privacy":
            continue
        for ind in {n["da"], n["rispondi_a"]} - {""} - NOSTRI - di_casa:
            if ind not in presenti:
                nc["indirizzi"].append({"email": ind, "dal": ora.strftime("%Y-%m-%d %H:%M UTC"), "motivo": "richiesta privacy via redazione@",
                                        "uid": n["uid"]})
                presenti.add(ind)
                aggiunti += 1
        n["azione"] = "messo in non_contattare (" + ora.strftime("%d/%m %H:%M UTC") + ")"
    if aggiunti:
        salva(f_nc, nc)
    for n in nuovi:
        f_mese = f"posta/redazione/arrivi/{ora.strftime('%Y-%m')}.json"
        el = carica(f_mese, [])
        if not any(x.get("uid") == n["uid"] and x.get("da") == n["da"] for x in el):
            el.append(n)
            salva(f_mese, el)
    stato.update({"uidvalidity": uidv, "ultimo_uid": max([ultimo] + uids), "ultimo_giro_utc": ora.strftime("%Y-%m-%d %H:%M"),
                  "messaggi_in_casella": totale, "ultimo_esito": conta, "non_contattare_aggiunti": aggiunti,
                  "altre_cartelle_ultimi_3_giorni": altre})
    salva(f_stato, stato)
    print(f"salvati {len(nuovi)} messaggi; indirizzi aggiunti a non_contattare: {aggiunti}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], "--secco" in sys.argv))
