#!/usr/bin/env python3
# Voix off du format « 3 faits surprenants » (FORMAT-3-FAITS.md) : toute la vidéo en UN SEUL appel ElevenLabs, ton vif
# (vitesse 1,1), puis découpe hors ligne en autant de plans que de paragraphes (teasers, « bouge pas », phrases des
# anecdotes, relances, fin), avec l'instant de chaque mot. Réutilise la découpe de voix.py.
#
#   python3 -I voix3.py <travail> [--vitesse 1.1] [--voix ID] [--modele eleven_v4]
#   python3 -I voix3.py <travail> --durees      (gratuit : réapplique les durées minimales et réécrit durees.json)
#
# Lit <travail>/voix.txt (un paragraphe par plan, balises d'intention permises) et <travail>/plans.json :
#   {"plans": [{"n": 1, "type": "teaser", "min": 3.0}, …]}  — un objet par paragraphe, dans l'ordre ; "min" (facultatif) =
#   durée minimale du plan en secondes : la voix est complétée de silence jusqu'à elle (teasers 3 s, « bouge pas » 2 s…).
# Écrit comme voix.py : voix/requete.json, brut.json, complet.mp3, pN.mp3, pN.json, MOTS.md, et <travail>/durees.json.
#
# UN SEUL APPEL PAR VIDÉO : si voix/brut.json existe, aucun appel, découpe seule ; si requete.json existe sans brut.json,
# refus (la voix est peut-être facturée). Si ElevenLabs refuse le réglage de vitesse (HTTP 4xx : rien n'est rendu ni
# facturé), un seul nouvel envoi sans ce réglage. Pas de --refaire ici : une reprise se demande à l'utilisateur.
# Identifiants : secret réseau sur api.elevenlabs.io, ajouté par le proxy : ne jamais chercher à lire ni afficher la clé.
import json, math, os, re, subprocess, sys, time, urllib.error, urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import voix as V   # noqa: E402

VITESSE = 1.1


def paragraphes(chemin):
    txt = open(chemin, encoding='utf-8').read().strip()
    return [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*\n', txt) if p.strip()]


def appeler(texte, voix, modele, d, vitesse):
    req_f = os.path.join(d, 'requete.json')
    corps = {'text': texte, 'model_id': modele}
    if vitesse:
        corps['voice_settings'] = {'speed': vitesse}
    json.dump({'texte': texte, 'voix': voix, 'modele': modele, 'vitesse': vitesse, 'caracteres': len(texte),
               'envoi': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())},
              open(req_f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    req = urllib.request.Request(V.URL.format(voix=voix), data=json.dumps(corps).encode(),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    for essai in range(4):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode(errors='replace')
            if e.code in (429, 503) and essai < 3:
                time.sleep(15 * 2 ** essai); continue
            if 400 <= e.code < 500:
                os.remove(req_f)
                if vitesse:
                    print(f'NOTE : réglage de vitesse refusé (HTTP {e.code} : {msg}) ; rien rendu ni facturé, envoi sans ce réglage.')
                    return appeler(texte, voix, modele, d, None)
                sys.exit(f'ElevenLabs a refusé la demande (HTTP {e.code}) : {msg}\nAucune voix rendue.')
            sys.exit(f'ÉCHEC ElevenLabs HTTP {e.code} : {msg}\n⛔ Ne relance pas : la voix est peut-être facturée.')
        except OSError as e:
            sys.exit(f'ÉCHEC réseau pendant l’appel ({e!r}) : la voix est peut-être facturée.\n⛔ Ne relance pas.')
    os.remove(req_f)
    sys.exit('ElevenLabs refuse encore après 3 attentes (429/503) : aucune voix rendue.')


def duree_mp3(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f],
                                capture_output=True, text=True, check=True).stdout)


def minimums(travail, nb):
    pl = json.load(open(os.path.join(travail, 'plans.json'), encoding='utf-8'))['plans']
    if len(pl) != nb:
        sys.exit(f'plans.json décrit {len(pl)} plans pour {nb} paragraphes dans voix.txt.')
    d = os.path.join(travail, 'voix')
    for p in pl:
        mn = p.get('min')
        if not mn: continue
        f = os.path.join(d, f'p{p["n"]}.mp3')
        if duree_mp3(f) < mn - 0.02:
            tmp = f + '.tmp.mp3'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-af', f'apad=whole_dur={mn}', '-b:a', '192k', tmp], check=True)
            os.replace(tmp, f)
    V.NP = nb
    V.ecrire_mots(d)


def main():
    a = sys.argv[1:]
    if not a:
        print(open(__file__, encoding='utf-8').read().split('import json')[0]); return
    travail = os.path.abspath(a[0])
    opt = dict(zip(a[1::2], a[2::2])) if '--durees' not in a else {}
    voix, modele = opt.get('--voix', V.VOIX), opt.get('--modele', V.MODELE)
    vitesse = float(opt.get('--vitesse', VITESSE))
    ps = paragraphes(os.path.join(travail, 'voix.txt'))
    V.NP = len(ps)
    d = os.path.join(travail, 'voix'); os.makedirs(d, exist_ok=True)
    if '--durees' in a:
        minimums(travail, len(ps)); return
    brut_f, req_f = os.path.join(d, 'brut.json'), os.path.join(d, 'requete.json')
    texte = '\n\n'.join(ps)
    if os.path.exists(brut_f):
        envoye = json.load(open(req_f, encoding='utf-8'))['texte']
        if envoye != texte:
            print('NOTE : voix.txt a changé depuis l’appel ; découpe sur le texte envoyé.')
            ps = envoye.split('\n\n'); V.NP = len(ps)
        print('Voix déjà rendue : découpe seule, aucun appel.')
    else:
        if os.path.exists(req_f):
            sys.exit('Un appel est déjà parti (voix/requete.json) sans réponse : la voix est peut-être facturée. ⛔ Ne relance pas.')
        minimums_ok = os.path.exists(os.path.join(travail, 'plans.json'))
        if not minimums_ok: sys.exit('plans.json manquant.')
        print(f'Un seul appel ElevenLabs : {len(texte)} caractères ({modele}, vitesse {vitesse})')
        brut = appeler(texte, voix, modele, d, vitesse)
        open(brut_f, 'wb').write(brut)
    r = json.load(open(brut_f, encoding='utf-8'))
    V.decouper(d, ps, r, voix, modele)
    minimums(travail, len(ps))


if __name__ == '__main__':
    main()
