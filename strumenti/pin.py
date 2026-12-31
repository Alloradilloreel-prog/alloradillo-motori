#!/usr/bin/env python3
"""Schede verticali per Pinterest (1000x1500). Gratis, senza IA.
1) prende gli articoli «Parola: significato e origine» dal sito e ne fa una scheda da dizionario;
2) disegna anche le schede scritte in social/pin/coda.json;
3) scrive social/pin/feed.json e CONSEGNA schede e immagini al sito (snippet WPCode 22600), che le passa a Pinterest.
   Il sito non puo' leggere GitHub (Altervista risponde 403), per questo la consegna parte da qui.
Uso: python3 strumenti/pin.py            Prova senza rete: python3 strumenti/pin.py --solo-coda"""
import base64, datetime as dt, hashlib, html, json, os, re, sys, time, urllib.error, urllib.request
from pathlib import Path
B = Path(__file__).resolve().parent.parent / 'social/pin'
RAW = 'https://raw.githubusercontent.com/Alloradilloreel-prog/alloradillo-motori/main/social/pin/img/'
API = 'https://www.alloradillo.com/wp-json/wp/v2/posts?search=significato%20e%20origine&per_page=100&orderby=date&_fields=id,title,link,content,date'
COLORI = [('#24392C', '#FBF7EE', '#BFE0C6'), ('#F4ECDC', '#24392C', '#B3240F'), ('#BFE0C6', '#1D3024', '#8E1C0B'), ('#8E1C0B', '#FBF1E4', '#F3C9A8')]
def e(s): return html.escape(re.sub(r"'", '’', s), quote=False)
def maiu(s): return s[:1].upper() + s[1:]
def punto(s): return s.rstrip(' .;') + '.'
def parole(vecchie):
    r = urllib.request.Request(API, headers={'User-Agent': 'AlloradilloMotori/1.0'})
    out = []
    for p in json.load(urllib.request.urlopen(r, timeout=60)):
        t = html.unescape(p['title']['rendered'])
        m = re.match(r"^([^:]{2,24}): significato e origine", t)
        b = re.search(r'In breve(.*?)</(?:blockquote|div)>', p['content']['rendered'], re.S)
        if not m or not b: continue
        x = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', b[1]))).strip()
        f = re.search(r'Significato:\s*(.+?)\s*Origine:\s*(.+?)\s*In italiano dal:\s*(.+)$', x)
        if not f or len(f[1]) > 190 or len(f[2]) > 230 or len(f[3]) > 90: 
            print('saltata (testo mancante o lungo):', m[1]); continue
        w = m[1].strip(); i = 'parola-%d' % p['id']
        out.append({'id': i, 'tipo': 'parola', 'sezione': 'parole', 'articolo': p['id'], 'link': p['link'],
                    'titolo': f'{w}: significato e origine della parola',
                    'descrizione': f'{w}: {punto(f[1])} Origine: {punto(f[2])} In italiano dal: {punto(f[3])} Etimologia e storia della parola su Alloradillo.',
                    'grande': w.lower(), 'sig': punto(maiu(f[1])), 'ori': punto(maiu(f[2])), 'da': f[3].rstrip(' .'), 'dal': vecchie.get(i)})
    # una nuova al giorno: le date si danno una volta sola e poi non cambiano
    prese = {x['dal'] for x in out if x['dal']}
    g = dt.date.today() + dt.timedelta(days=1)
    for x in out:
        if x['dal']: continue
        while g.isoformat() in prese: g += dt.timedelta(days=1)
        x['dal'] = g.isoformat(); prese.add(x['dal'])
    return out
CSS = ''.join("@font-face{font-family:F;font-weight:%s;font-style:%s;src:url(font/fraunces-%s-%s-%s.woff2);unicode-range:%s}" % (w, s, k, w, s, u)
  for w in (400, 600) for s in ('normal', 'italic') for k, u in (('latin', 'U+0000-00FF,U+2000-206F,U+2190-21FF'), ('latin-ext', 'U+0100-02FF,U+1E00-1EFF'))) + """
*{box-sizing:border-box;margin:0}body{width:1000px;height:1500px;font-family:F,Georgia,serif;overflow:hidden}
.c{width:1000px;height:1500px;padding:104px 84px 196px;display:flex;flex-direction:column;position:relative}
.p{position:absolute;left:84px;right:84px;bottom:74px;display:flex;align-items:center;gap:22px;font-size:33px}.p img{width:78px;height:78px;border-radius:50%}
.k{font-style:italic;font-size:38px}.f{flex:1;min-height:0;overflow:hidden;display:flex;flex-direction:column}
.w{font-weight:600;line-height:1;letter-spacing:-.02em;margin:26px 0 0;white-space:nowrap}hr{border:0;height:5px;width:120px;margin:.95em 0}
.t{line-height:1.3}.t+.k{margin-top:.95em}.l{display:flex;gap:26px;align-items:baseline;padding:.43em 0;border-top:2px solid;line-height:1.18}
.l b{flex:none;font-weight:600}.v{line-height:1.5;padding-left:1.1em;text-indent:-1.1em}"""
def corpo(p, acc):
    if p['tipo'] == 'parola':
        return f"<div class=k style='color:{acc}'>Da dove viene la parola</div><div class='w' id=w style='font-size:210px'>{e(p['grande'])}</div><div class=f id=f style='font-size:56px'><hr style='background:{acc}'><div class=t>{e(p['sig'])}</div><div class=k style='font-size:.72em;color:{acc}'>Origine</div><div class=t>{e(p['ori'])}</div><div class=k style='font-size:.72em;color:{acc}'>Prima volta in italiano</div><div class=t>{e(p['da'])}</div></div>"
    if p['tipo'] == 'frase':
        return f"<div class=f id=f style='font-size:66px;justify-content:center'><div class=t style='font-style:italic;font-size:.95em'>{e(p['sopra'])}</div><div style='font-weight:600;font-size:2.35em;line-height:1.02;letter-spacing:-.02em;margin:.4em 0 0'>{e(p['grande'])}</div><hr style='background:{acc}'><div class=t style='font-size:.8em'>{e(p['sotto'])}</div></div>"
    if p['tipo'] == 'poesia':
        return f"<div class=f id=f style='font-size:66px'>" + ''.join(f"<div style='white-space:nowrap;line-height:1.5;min-height:{1.5 if v else .7}em'>{e(v)}</div>" for v in p['versi']) + f"<hr style='background:{acc}'><div style='font-weight:600;font-size:.95em'>{e(p['autore'])}</div><div class=k style='font-size:.7em;margin-top:.2em'>{e(p['opera'])}</div></div>"
    return f"<div style='font-weight:600;font-size:98px;line-height:1.04;letter-spacing:-.02em;margin-bottom:46px'>{e(p['grande'])}</div><div class=f id=f style='font-size:52px'>" + ''.join(f"<div class=l style='border-color:{acc}66'><b style='color:{acc};min-width:{max(4.0, round(.54 * max(len(z) for z, _ in p['righe']), 1)) if len(p['righe'][0][0]) > 3 else 1}em'>{e(a)}</b><span>{e(b)}</span></div>" for a, b in p['righe']) + '</div>'
ADATTA = """()=>{const r=(e,ok,min)=>{let s=parseFloat(e.style.fontSize);while(!ok()&&s>min){s-=2;e.style.fontSize=s+'px'}return ok()};
const w=document.getElementById('w'),f=document.getElementById('f');let a=true;if(w)a=r(w,()=>w.scrollWidth<=w.clientWidth,70);
return a&&r(f,()=>f.scrollHeight<=f.clientHeight+1&&f.scrollWidth<=f.clientWidth+1,36)&&document.fonts.check('40px F')}"""
def disegna(pin):
    from playwright.sync_api import sync_playwright
    from PIL import Image
    ok = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(); g = b.new_page(viewport={'width': 1000, 'height': 1500})
        for n, p in enumerate(pin):
            f = B / 'img' / (p['id'] + '.jpg')
            if f.exists() and '--rifai' not in sys.argv: ok.append(p); continue
            bg, fg, acc = COLORI[(p['articolo'] if p['tipo'] == 'parola' else n) % 4]
            (B / '_t.html').write_text(f"<meta charset=utf8><style>{CSS}</style><div class=c style='background:{bg};color:{fg}'>{corpo(p, acc)}<div class=p><img src=font/labbra.jpg><span>alloradillo.com</span></div></div>", 'utf8')
            g.goto((B / '_t.html').as_uri()); g.evaluate('document.fonts.ready'); g.wait_for_timeout(150)
            if not g.evaluate(ADATTA): print('NON ENTRA, saltata:', p['id']); continue
            g.screenshot(path=str(B / '_t.png')); Image.open(B / '_t.png').convert('RGB').save(f, quality=90); ok.append(p)
        b.close()
    for x in ('_t.html', '_t.png'): (B / x).unlink(missing_ok=True)
    return ok
def consegna(pin):
    cred = base64.b64encode(f"{os.environ['WP_USER'].strip()}:{os.environ['WP_APP_PASSWORD'].strip()}".encode()).decode()
    ua = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 AlloradilloBot/1.0 (+https://www.alloradillo.com)'
    def chiama(dati=None, coda=''):
        corpo = dati if isinstance(dati, bytes) else json.dumps(dati).encode() if dati else None
        for attesa in (30, 120, 300, 0):
            r = urllib.request.Request('https://www.alloradillo.com/wp-json/alloradillo/v1/pin' + (coda or f'?v={int(time.time())}'), data=corpo, method='POST' if corpo else 'GET',
                headers={'Authorization': 'Basic ' + cred, 'Content-Type': 'image/jpeg' if isinstance(dati, bytes) else 'application/json', 'User-Agent': ua})
            try:
                x = json.load(urllib.request.urlopen(r, timeout=90)); time.sleep(2); return x
            except urllib.error.HTTPError as z:
                print('sito', z.code, 'riprovo fra', attesa, z.read()[:120])
                if not attesa or z.code not in (403, 429, 500, 502, 503, 508): raise
                time.sleep(attesa)
    sul_sito = dict(chiama()['foto'] or {}); n = 0
    for x in pin:
        b = (B / 'img' / (x['id'] + '.jpg')).read_bytes()
        if sul_sito.get(x['id']) != hashlib.md5(b).hexdigest():
            chiama(b, '?id=' + x['id']); n += 1
    r = chiama({'pin': pin}); foto = dict(r['foto'])
    assert r['schede'] == len(pin) and all(x['id'] in foto for x in pin), r
    print(f"consegnate {len(pin)} schede, {n} immagini nuove")
if __name__ == '__main__':
    fd = B / 'feed.json'; prima = {x['id']: x['dal'] for x in json.loads(fd.read_text('utf8'))['pin']} if fd.exists() else {}
    mano = json.loads((B / 'coda.json').read_text('utf8'))['pin']
    for x in mano: assert len(x['titolo']) <= 100 and len(x['descrizione']) <= 500, x['id']
    tutti = disegna(mano + ([] if '--solo-coda' in sys.argv else parole(prima)))
    assert len({x['id'] for x in tutti}) == len(tutti)
    pin = [{k: x[k][:500] if k == 'descrizione' else x[k] for k in ('id', 'sezione', 'dal', 'articolo', 'link', 'titolo', 'descrizione')} | {'immagine': RAW + x['id'] + '.jpg'} for x in tutti]
    pin.sort(key=lambda x: x['dal'], reverse=True)
    fd.write_text(json.dumps({'pin': pin}, ensure_ascii=False, indent=1), 'utf8'); print(len(pin), 'schede nel feed')
    if os.environ.get('WP_USER'): consegna(pin)
