#!/usr/bin/env python3
# Sous-titres animés, calés mot à mot sur la voix, incrustés dans la vidéo complète.
#   python3 -I soustitres.py <travail> <video_complete.mp4> <sortie.mp4> [--y 1500] [--x 500] [--y-plan 7:1390]   (--theme accepté et ignoré)
#     --y-plan N:Y[,N:Y…] : hauteur propre à un plan (ex. un objet clé posé sur le plancher, sous les sous-titres) ; les autres gardent --y
#     --questions <q.json> : {"N": "LIGNE 1\\NLIGNE 2", …} ou {"N": {"texte": …, "y": 640, "taille": 84, "de": 0.3, "a": 1.6}, …} (de / a : secondes depuis le début du plan) — format « 3 faits » (FORMAT-3-FAITS.md) : sur le plan N (un teaser), une grande
#       question fixe (110 px, 2 lignes au plus, y ≈ 420, bleu Clark contour blanc, pop de 0,15 s) remplace les sous-titres mot à mot
#   python3 -I soustitres.py <travail> <montage_sans_sous_titres.mp4> <sortie.mp4> --global <montage.json>   (montage Canva refait par
#     reconstruire.py : instants des mots de mots_whisper.py sur toute la vidéo ; script.txt en autant de paragraphes que voulu)
#
# Lit :
#   <travail>/voix/p1.json … p6.json   instants réels des mots dits (écrits par voix.py : [mot, début, fin], secondes du plan)
#   <travail>/script.txt               le texte À AFFICHER, un paragraphe par plan (chiffres en chiffres : « 1977 », « 681 ») ;
#                                      sans lui, voix.txt sans ses balises (les nombres restent alors en lettres)
#   <travail>/out/pN/pN_final.mp4      pour le début réel de chaque plan dans la vidéo complète (somme des durées)
# Le texte affiché est recalé sur la voix lettre à lettre (nombres en chiffres développés en mots pour la comparaison) :
# chaque mot apparaît quand il est prononcé, quelle que soit l'écriture du script.
# Rendu (style TikTok, tempo de la voix) :
#   - 1 à 3 mots à la fois (≤ 16 lettres), coupure à chaque ponctuation et à chaque pause ; un petit mot (« de », « la »)
#     reste avec le mot qui le suit ;
#   - chaque groupe entre avec un « pop » discret (94 % → 103 % → 100 % en 0,24 s) ;
#   - texte blanc (contour bleu nuit) ; dès que la voix passe sur un mot, il se remplit du dégradé bleu du logo Clark,
#     #13335D au début du groupe → #030A16 à la fin, lettre par lettre (contour blanc), et le reste jusqu'au groupe suivant ;
#   - le dernier groupe de chaque plan (la chute) est plus gros ;
#   - Inter Display Black (polices/), 70 px, casse du script (pas tout en capitales), lettres resserrées (92 %), ombre ; centré sur x = 500 (un peu à gauche du milieu, souhait de l'utilisateur), y = 1500 par défaut
#     (plancher de la scène, sous les pieds des marionnettes, au-dessus de la zone des boutons TikTok).
# Écrit aussi <sortie>.ass (le fichier de sous-titres) ; l'image est réencodée (crf 18), le son recopié tel quel ;
# puis verifier.sh sur la sortie (même durée que l'entrée, voix incluse) : son code de sortie est celui du script.
import difflib, json, os, re, shutil, subprocess, sys, tempfile, unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
BLANC, CONTOUR = '#FFFFFF', '#030A16'
BLEU_DEBUT, BLEU_FIN = '#13335D', '#030A16'   # dégradé du fond du logo Clark (souhait de l'utilisateur)


def degrade(k):
    a, b = BLEU_DEBUT.lstrip('#'), BLEU_FIN.lstrip('#')
    return '#' + ''.join(f'{round(int(a[i:i + 2], 16) * (1 - k) + int(b[i:i + 2], 16) * k):02X}' for i in (0, 2, 4))
TAILLE, TAILLE_CHUTE = 70, 78
Q_TAILLE, Q_Y = 110, 420     # grande question des teasers (--questions)
LARGEUR = 92                   # % : lettres un peu resserrées (le texte ne doit pas s'étaler)
MAX_MOTS, MAX_LETTRES, PAUSE = 3, 14, 0.35
PETITS = {'le', 'la', 'les', 'l', 'un', 'une', 'de', 'du', 'des', 'd', 'à', 'au', 'aux', 'en', 'et', 'ce', 'ces', 'ses', 'sa', 'son',
          'qu', 'que', 'dun', 'dune', 'lon', 'quon', 'cest', 'on', 'il', 'ne', 'n', 'pour', 'par', 'sur', 'pas', 'plus', 'va', 'a', 'est', 'c', 'leur', 'tout', 'se', 's'}

UNITES = 'zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize'.split()
DIZAINES = {2: 'vingt', 3: 'trente', 4: 'quarante', 5: 'cinquante', 6: 'soixante'}


def en_lettres(n):
    """Nombre entier (0 à 999 999) en toutes lettres, à la française (pour la comparaison avec la voix seulement)."""
    if n < 17: return UNITES[n]
    if n < 20: return 'dix-' + UNITES[n - 10]
    if n < 100:
        d, u = divmod(n, 10)
        if d in (7, 9): return ('soixante et onze' if n == 71 else ('soixante' if d == 7 else 'quatre-vingt') + '-' + en_lettres(10 + u))
        if d == 8: return 'quatre-vingt' + ('-' + UNITES[u] if u else 's')
        return DIZAINES[d] + ('' if not u else ' et un' if u == 1 else '-' + UNITES[u])
    if n < 1000:
        c, r = divmod(n, 100)
        return ('cent' if c == 1 else UNITES[c] + ' cent' + ('' if r else 's')) + (' ' + en_lettres(r) if r else '')
    m, r = divmod(n, 1000)
    return ('mille' if m == 1 else en_lettres(m) + ' mille') + (' ' + en_lettres(r) if r else '')


def lettres(s):
    """Suite de lettres comparables : minuscules sans accents, nombres développés, sans ponctuation."""
    s = re.sub(r'\d+', lambda m: ' ' + en_lettres(int(m.group())) + ' ', s.replace(' ', '').replace(' ', ''))
    s = unicodedata.normalize('NFD', s.lower().replace('œ', 'oe').replace('æ', 'ae'))
    return ''.join(c for c in s if c.isalpha())


def paragraphes(chemin):
    t = open(chemin, encoding='utf-8').read().strip()
    plans = []
    for p in re.split(r'\n\s*\n', t):
        mots = []
        for w in re.sub(r'\[[^\]]*\]', '', p).split():
            if mots and not any(c.isalnum() for c in w): mots[-1] += '\u00a0' + w   # « : », « — », « … » restent avec le mot d'avant
            else: mots.append(w)
        plans.append(mots)
    return plans


def caler(affiche, mots_dits):
    """Instants [début, fin] de chaque mot affiché, d'après les mots dits (recalage lettre à lettre)."""
    dit, t_deb, t_fin = '', [], []
    for w, a, b in mots_dits:
        l = lettres(w)
        for i in range(len(l)):   # instant de chaque lettre, réparti dans la durée du mot
            t_deb.append(a + (b - a) * i / max(len(l), 1)); t_fin.append(a + (b - a) * (i + 1) / max(len(l), 1))
        dit += l
    aff, propri = '', []
    for k, w in enumerate(affiche):
        l = lettres(w); aff += l; propri += [k] * len(l)
    pos = [None] * len(aff)
    for x, y, n in difflib.SequenceMatcher(None, aff, dit, autojunk=False).get_matching_blocks():
        for j in range(n): pos[x + j] = y + j
    temps = []
    for k in range(len(affiche)):
        idx = [pos[i] for i in range(len(aff)) if propri[i] == k and pos[i] is not None]
        temps.append([t_deb[min(idx)], t_fin[max(idx)]] if idx else None)
    for k in range(len(temps)):   # mot sans correspondance : entre ses voisins
        if temps[k] is None:
            av = next((temps[j][1] for j in range(k - 1, -1, -1) if temps[j]), 0.0)
            ap = next((temps[j][0] for j in range(k + 1, len(temps)) if temps[j]), av + 0.3)
            temps[k] = [av, max(ap, av + 0.05)]
    return temps


def petit(w):
    return re.sub(r'\W', '', w.lower()) in PETITS and not re.search(r'[.,:;!?…]$', w)


def grouper(mots):
    """mots : [(texte, début, fin)] → groupes de 1 à 3 mots."""
    groupes, cur = [], []
    for i, m in enumerate(mots):
        cur.append(m)
        suiv = mots[i + 1] if i + 1 < len(mots) else None
        nu = re.sub(r'\W', '', m[0].lower())
        coupe = (suiv is None or re.search(r'[.,:;!?…]$', m[0]) or suiv[1] - m[2] > PAUSE or len(cur) >= MAX_MOTS
                 or sum(len(x[0]) for x in cur) + len(suiv[0]) > MAX_LETTRES)
        if coupe and suiv is not None and nu in PETITS and not re.search(r'[.,:;!?…]$', m[0]) and suiv[1] - m[2] <= PAUSE:
            j = len(cur) - 1                                     # les petits mots de la fin passent au groupe suivant
            while j > 0 and petit(cur[j - 1][0]): j -= 1
            if j > 0: groupes.append(cur[:j]); cur = cur[j:]
            continue
        if coupe: groupes.append(cur); cur = []
    return [g for g in groupes if g]


def ass_couleur(h):
    h = h.lstrip('#'); return f'&H00{h[4:6]}{h[2:4]}{h[0:2]}&'.upper()


def ts(t):
    t = max(t, 0); cs = round(t * 100); return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


def nettoyer(w):
    return w.strip('«»"“”')


def main():
    a = sys.argv[1:]
    opt = {k: a[a.index(k) + 1] for k in ('--theme', '--y', '--x', '--global', '--y-plan', '--questions') if k in a}
    travail, entree, sortie = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] not in opt)][:3]
    y = int(opt.get('--y', 1500)); x = int(opt.get('--x', 500))
    y_plan = {int(n): int(v) for n, v in (c.split(':') for c in opt['--y-plan'].split(','))} if '--y-plan' in opt else {}
    questions = {int(n): q for n, q in json.load(open(opt['--questions'], encoding='utf-8')).items()} if '--questions' in opt else {}
    src = os.path.join(travail, 'script.txt')
    if not os.path.exists(src):
        src = os.path.join(travail, 'voix.txt'); print('NOTE : pas de script.txt, texte de voix.txt (nombres en lettres)')
    plans = paragraphes(src)
    if '--global' in opt:   # montage fini (Canva) : instants des mots sur TOUTE la vidéo (mots_whisper.py), paragraphes calés d'un bloc
        dits = json.load(open(opt['--global'], encoding='utf-8'))['mots']
        temps = caler([w for p in plans for w in p], dits)
        total = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=duration',
                                      '-of', 'csv=p=0', entree], capture_output=True, text=True, check=True).stdout)
        blocs, i = [], 0
        for p in plans:
            blocs.append([(w, t0, t1) for w, (t0, t1) in zip(p, temps[i:i + len(p)])]); i += len(p)
        blocs = [(b, 0.0, total, y) for b in blocs]
    else:
        np_ = len([x for x in os.listdir(os.path.join(travail, 'voix')) if re.fullmatch(r'p\d+\.json', x)])
        if len(plans) != np_: sys.exit(f'{src} : {len(plans)} paragraphes pour {np_} plans (voix/pN.json)')
        blocs, debut = [], 0.0
        for n in range(1, np_ + 1):
            dits = json.load(open(os.path.join(travail, 'voix', f'p{n}.json'), encoding='utf-8'))['mots']
            temps = caler(plans[n - 1], dits)
            duree = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=duration',
                                          '-of', 'csv=p=0', os.path.join(travail, 'out', f'p{n}', f'p{n}_final.mp4')],
                                         capture_output=True, text=True, check=True).stdout)
            blocs.append(([(w, debut + t0, debut + t1) for w, (t0, t1) in zip(plans[n - 1], temps)], debut, duree, y_plan.get(n, y), n)); debut += duree
    lignes = []
    for mots, debut, duree, yb, *num in blocs:
        if num and num[0] in questions:   # teaser : la grande question, tout le plan
            q = questions[num[0]]; q = q if isinstance(q, dict) else {'texte': q}
            if not q.get('texte'): continue        # texte vide : rien (le plan porte déjà son titre à l'image, ex. la pancarte de intro3)
            lignes.append(f'Dialogue: 1,{ts(debut + q.get("de", 0))},{ts(debut + min(q.get("a", duree), duree) - 0.02)},Question,,0,0,0,,{{\\an5\\pos(540,{q.get("y", Q_Y)})\\fs{q.get("taille", Q_TAILLE)}'
                          f'\\fad(0,170)\\blur9\\fscx{LARGEUR - 40}\\fscy58\\t(0,200,\\blur0\\fscx{LARGEUR + 6}\\fscy106)\\t(200,300,\\fscx{LARGEUR}\\fscy100)}}'
                          + q['texte'])
            continue
        groupes = grouper(mots)
        for gi, g in enumerate(groupes):
            fin_g = groupes[gi + 1][0][1] if gi + 1 < len(groupes) else min(g[-1][2] + 0.6, max(debut + duree, g[-1][2] + 0.1))   # mot qui déborde sur le plan suivant (chevauchement)
            if fin_g - g[-1][2] > 0.6: fin_g = g[-1][2] + 0.3          # longue pause : le texte s'efface
            taille = TAILLE_CHUTE if gi == len(groupes) - 1 else TAILLE
            for wi, (w, t0, t1) in enumerate(g):                      # un événement par mot : le mot dit en couleur
                e0 = g[0][1] if wi == 0 else t0
                e1 = g[wi + 1][1] if wi + 1 < len(g) else fin_g
                txt, total, k = [], max(sum(len(nettoyer(m2[0])) for m2 in g) - 1, 1), 0
                for wj, (w2, _, _) in enumerate(g):
                    w2 = nettoyer(w2)
                    if wj <= wi:   # déjà dit : dégradé bleu Clark, du début à la fin du groupe, lettre par lettre
                        txt.append(''.join(f'{{\\c{ass_couleur(degrade((k + i) / total))}\\3c{ass_couleur(BLANC)}\\bord4}}{ch}' for i, ch in enumerate(w2)))
                    else:
                        txt.append(f'{{\\c{ass_couleur(BLANC)}\\3c{ass_couleur(CONTOUR)}\\bord6}}{w2}')
                    k += len(w2)
                pop = (f'\\fscx{LARGEUR - 6}\\fscy94\\t(0,140,\\fscx{LARGEUR + 3}\\fscy103)\\t(140,240,\\fscx{LARGEUR}\\fscy100)'
                       if wi == 0 else f'\\fscx{LARGEUR}')
                lignes.append(f'Dialogue: 0,{ts(e0)},{ts(e1)},Mot,,0,0,0,,{{\\an5\\pos({x},{yb})\\fs{taille}{pop}}}' + ' '.join(txt))
    tete = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Question,Inter Display Black,{Q_TAILLE},{ass_couleur(BLEU_DEBUT)},{ass_couleur(BLEU_DEBUT)},{ass_couleur(BLANC)},&H78000000&,0,0,0,0,100,100,2,0,1,9,5,5,40,40,0,1
Style: Mot,Inter Display Black,{TAILLE},{ass_couleur(BLANC)},{ass_couleur(BLANC)},{ass_couleur(CONTOUR)},&H96000000&,0,0,0,0,100,100,3,0,1,6,3,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass = sortie + '.ass'
    open(ass, 'w', encoding='utf-8').write(tete + '\n'.join(lignes) + '\n')
    echap = lambda p: p.replace('\\', '\\\\').replace(':', '\\:').replace("'", "\\'")
    tmp = tempfile.mkdtemp()   # chemin sans apostrophe pour le filtre ass (« L'étoile… » cassait l'échappement)
    shutil.copy(ass, os.path.join(tmp, 'st.ass'))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', entree, '-vf',
                    f"ass=filename='{echap(os.path.join(tmp, 'st.ass'))}':fontsdir='{echap(os.path.join(ICI, 'polices'))}'",
                    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'copy',
                    '-movflags', '+faststart', sortie], check=True)
    print(f'→ {sortie} ({len(lignes)} événements, sous-titres {ass})')
    attendu = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=duration', '-of', 'csv=p=0', entree],
                             capture_output=True, text=True).stdout.strip()
    sys.exit(subprocess.run([os.path.join(ICI, 'verifier.sh'), sortie, attendu], env=dict(os.environ, AVEC_VOIX='1')).returncode)


if __name__ == '__main__':
    main()
