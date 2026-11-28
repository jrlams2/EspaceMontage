#!/usr/bin/env python3
"""Génère une voix off ElevenLabs + son minutage (pour caler sous-titres et images, sans Whisper).
La clé est lue dans .env (ELEVENLABS_API_KEY=...), jamais affichée.
  voix.py --voix                         liste tes voix (nom, id)
  voix.py texte.txt --voix-id ID         génère texte.mp3 + texte.timing.json + texte.srt
Options : --modele eleven_multilingual_v2 | eleven_v3   --stabilite 0.45  --vitesse 1.0"""
import argparse, base64, json, os, pathlib, re, sys, urllib.request
R = pathlib.Path(__file__).resolve().parent.parent
def cle():
    for l in (R / '.env').read_text().splitlines() if (R / '.env').exists() else []:
        if l.startswith('ELEVENLABS_API_KEY='): return l.split('=', 1)[1].strip().strip('"\'')
    return os.environ.get('ELEVENLABS_API_KEY') or sys.exit("Clé absente : ajoute ELEVENLABS_API_KEY=... dans .env à la racine du projet.")
def api(chemin, corps=None):
    r = urllib.request.Request('https://api.elevenlabs.io/v1/' + chemin, data=json.dumps(corps).encode() if corps else None,
        headers={'xi-api-key': cle(), 'Content-Type': 'application/json', 'User-Agent': 'espace-montage'})
    try: return json.load(urllib.request.urlopen(r, timeout=300))
    except urllib.error.HTTPError as e: sys.exit(f"ElevenLabs {e.code} : {e.read().decode()[:300]}")
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('texte', nargs='?'); p.add_argument('--voix', action='store_true'); p.add_argument('--voix-id')
p.add_argument('--modele', default='eleven_multilingual_v2'); p.add_argument('--stabilite', type=float, default=.45); p.add_argument('--vitesse', type=float, default=1.0)
a = p.parse_args()
if a.voix:
    for v in api('voices')['voices']: print(f"{v['voice_id']}  {v['name']}  {v.get('labels', {})}")
    try:
        r = urllib.request.Request('https://api.elevenlabs.io/v1/user/subscription', headers={'xi-api-key': cle(), 'User-Agent': 'espace-montage'})
        u = json.load(urllib.request.urlopen(r, timeout=60)); print(f"\nCaractères utilisés : {u['character_count']} / {u['character_limit']}")
    except urllib.error.HTTPError: print("\n(quota non lisible : la clé n'a pas la permission « User → lecture »)")
    sys.exit()
if not (a.texte and a.voix_id): p.error('texte et --voix-id requis (voir --voix)')
f = pathlib.Path(a.texte); txt = f.read_text(encoding='utf-8').strip()
print(f"{len(txt)} caractères vont être débités.")
d = api(f'text-to-speech/{a.voix_id}/with-timestamps?output_format=mp3_44100_192', {'text': txt, 'model_id': a.modele,
      'voice_settings': {'stability': a.stabilite, 'similarity_boost': .8, 'speed': a.vitesse}})
f.with_suffix('.mp3').write_bytes(base64.b64decode(d['audio_base64']))
al = d['alignment']; f.with_suffix('.timing.json').write_text(json.dumps(al, ensure_ascii=False))
# mots -> cartons de sous-titres (coupés à la ponctuation ou ~6 mots)
ch, t0, t1 = al['characters'], al['character_start_times_seconds'], al['character_end_times_seconds']
mots, cur, s = [], '', None
for c, a0, a1 in zip(ch, t0, t1):
    if c.isspace():
        if cur: mots.append((cur, s, e)); cur = ''
        continue
    if not cur: s = a0
    cur += c; e = a1
if cur: mots.append((cur, s, e))
ts = lambda x: f"{int(x//3600):02}:{int(x//60%60):02}:{int(x%60):02},{int(x%1*1000):03}"
cartons, g = [], []
for m in mots:
    g.append(m)
    if len(g) >= 6 or re.search(r'[.?!:;,…]$', m[0]): cartons.append(g); g = []
if g: cartons.append(g)
f.with_suffix('.srt').write_text(''.join(f"{i}\n{ts(c[0][1])} --> {ts(c[-1][2])}\n{' '.join(w for w,_,_ in c)}\n\n" for i, c in enumerate(cartons, 1)), encoding='utf-8')
print(f.with_suffix('.mp3'), f"{t1[-1]:.1f} s")
