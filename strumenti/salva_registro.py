"""Salva il registro completo di un giro nel repo PRIVATO agenti-gemini (registri_motori/AAAA-MM/...),
così nel registro pubblico di GitHub Actions resta solo l'esito. Uso: python salva_registro.py NOME FILE_REGISTRO"""
import base64, datetime, json, os, sys, urllib.request
nome, file = sys.argv[1], sys.argv[2]
ora = datetime.datetime.utcnow().strftime("%Y-%m-%d_%H%M%S")
percorso = f"registri_motori/{ora[:7]}/{ora}_{nome}.txt"
corpo = {"message": f"[auto] registro motori {nome} {ora}",
         "content": base64.b64encode(open(file, "rb").read()[-900000:]).decode()}
req = urllib.request.Request(
    f"https://api.github.com/repos/Alloradilloreel-prog/agenti-gemini/contents/{percorso}",
    data=json.dumps(corpo).encode(), method="PUT",
    headers={"Authorization": "Bearer " + os.environ["AGENTI_TOKEN"], "Accept": "application/vnd.github+json"})
urllib.request.urlopen(req, timeout=60)
print("registro salvato nel repo privato:", percorso)
