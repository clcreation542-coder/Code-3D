#!/usr/bin/env python3
"""Refait designs-hd/index.json (KZ_DECOR_HD). À lancer depuis la racine du dépôt,
à chaque ajout ou remplacement VÉRIFIÉ d'un décor HD.

⚠️ Si un décor léger (designs/) a changé, refaire d'abord son HD : relancer ce script
sans le refaire associerait le nouveau décor à l'ancien HD. Le script refuse donc de
changer l'empreinte « leger » d'un décor dont le HD n'a pas bougé (option --forcer)."""
import hashlib, json, os, sys
from PIL import Image

sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
cible = 'designs-hd/index.json'
avant = json.load(open(cible)) if os.path.exists(cible) else {}
idx, refus = {}, []
for d in json.load(open('designs.json')):
    if d.get('model_url'):
        continue                                    # verres à vin, flûtes
    # KZ_TAILLES : décors propres à une taille (12/18…), en plus du décor du 25/33
    T = [t for t in (d.get('tailles') or {}).values() if t]
    urls = [d.get('design_url')] + [t.get('design_url') for t in T] + [(t.get('epure') or {}).get('design_url') for t in T]   # KZ_DECOR v2 : « Épuré » propre au 50/60
    for f in [(u or '').split('/designs/')[-1] for u in urls]:
        n = os.path.splitext(f)[0]
        hd, leger = f'designs-hd/{n}.webp', 'designs/' + f
        if not (n and os.path.exists(hd) and os.path.exists(leger)):
            continue
        if Image.open(hd).size != ((3029, 2493) if '-50-60' in n else (2800, 1615)):
            refus.append(n + ' (taille)'); continue
        e = {'leger': sha(leger), 'hd': sha(hd)}
        a = avant.get(n)
        if a and a['hd'] == e['hd'] and a['leger'] != e['leger'] and '--forcer' not in sys.argv:
            refus.append(n + ' (décor modifié, HD périmé)'); continue
        idx[n] = e
json.dump(idx, open(cible, 'w'), indent=0, sort_keys=True)
print(len(idx), 'décors HD indexés ;', len(refus), 'refusés', refus)
