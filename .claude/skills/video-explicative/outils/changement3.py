#!/usr/bin/python3
"""Format « 3 faits » : plan de RELANCE en « changement à vue » entre deux anecdotes (choix d'Alexis, 17/12/2026).

  /usr/bin/python3 -I changement3.py <travail> <N> --depuis P --actif K [--duree 3.0] [--voix 0.62]

Le rideau reste ouvert, comme au théâtre :
  - la caméra recule doucement du cadrage de la fin de pP au cadrage du début de pN+1 (le cadre de scène ne saute jamais) ;
  - avec --chevauche (version retenue) : l'ancien décor reste en scène et joue jusqu'au bout de la chute, le nouveau descend devant
    lui, perche dorée en bas : jamais de plateau noir. Sans --chevauche, l'ancien déroulé :
  - la lumière de scène baisse ; le décor de l'anecdote qui s'achève (toile, sol et marionnettes) monte dans les cintres, porté
    par sa perche dorée ;
  - la pancarte en bois (enseignes.py) est descendue à la main au-dessus du plateau vide, avec la réplique (« On enchaîne ! ») ;
    sous elle, les trois médaillons 1 2 3 : celui de l'anecdote finie reçoit sa coche, celui de la suivante s'éclaire ;
  - le décor de l'anecdote suivante descend des cintres et se pose, la pancarte remonte, la lumière revient ;
  - la dernière image est exactement la 1re de pN+1 : la coupe vers l'anecdote suivante est invisible.
Tous les mouvements sont lents et lissés (aucun rebond). La réplique vient de questions.json (« texte ») et le titre de
soustitres.py est alors vidé pour ce plan (« texte » : "") : c'est la pancarte qui le porte.
--voix : décalage de la voix (s) pour qu'elle tombe quand la pancarte arrive. Écrit out/pN/pN.mp4 et pN_final.mp4, puis verifier.sh.
"""
import json, math, os, subprocess, sys
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ICI)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from enseignes import Pancarte, coller as coller_np, OR
from fondus3 import mesurer, warp, image as image_video, nb_images
from intro3 import badges, FPS, W_, H_
from transition3 import coche


def smooth(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def doux(u):                       # ease-in-out plus étiré que smooth (départ et arrivée très tendres)
    u = min(max(u, 0.0), 1.0); return 0.5 - 0.5 * math.cos(math.pi * u) if u < 1 else 1.0


BAS = 0        # px : la toile descend un peu sur le plancher (roues, pieds et ombres partent avec leur décor)


def lisser_masque(m, ferme=9, ouvre=5):
    im = Image.fromarray((m * 255).astype(np.uint8))
    im = im.filter(ImageFilter.MaxFilter(ferme)).filter(ImageFilter.MinFilter(ferme))
    im = im.filter(ImageFilter.MinFilter(ouvre)).filter(ImageFilter.MaxFilter(ouvre))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255


def geometrie(Ac, Bc, cov, large):
    """Masque du cadre de scène (rideaux, lambrequin, avant-scène : devant le décor) et rectangle du décor, dans le repère du
    plan le plus large. Lambrequin et avant-scène : là où les deux plans sont identiques ; montants : colonnes rouges."""
    H, W = large.shape[:2]
    d = np.abs(Ac.astype(np.int16) - Bc.astype(np.int16)).max(axis=2)
    egal = (d < 24) | ~cov
    r, g, b = [large[..., i].astype(np.int16) for i in range(3)]
    rouge = (r > 90) & (r > g * 1.7) & (r > b * 1.7)
    prof = rouge[400:1400].mean(axis=0)
    gauche = [x for x in range(0, W // 3) if prof[x] > 0.85]; droite = [x for x in range(2 * W // 3, W) if prof[x] > 0.85]
    x0 = (max(gauche) + 1) if gauche else 120; x1 = min(droite) if droite else W - 120
    # bas du décor : début de l'avant-scène, mesuré à côté de la trappe du souffleur
    cols = np.r_[x0 + 10:x0 + 110, x1 - 110:x1 - 10]
    fr = egal[:, cols].mean(axis=1)
    yb = next((y for y in range(1300, H) if fr[y:y + 12].min() > 0.85), H - 280)
    # haut : bas du lambrequin (festons)
    centre = egal[:, x0 + 30:x1 - 30].mean(axis=1)
    yv = next((y for y in range(120, 600) if centre[y:y + 6].max() < 0.25), 320)
    yb += BAS
    cadre = np.ones((H, W), np.float32)
    cadre[:yb, x0:x1] = 0
    haut = egal[:yv + 30, x0:x1].astype(np.float32); cadre[:yv + 30, x0:x1] = haut      # festons du lambrequin
    return lisser_masque(cadre), (x0, x1, yv, yb)


def toile(src, cadre, geo):
    """Le décor d'un plan, détaché du cadre : rectangle x0..x1 × 0..yb ; les pixels cachés par le cadre (festons, souffleur)
    sont bouchés par la ligne visible la plus proche, pour qu'une copie du cadre ne s'envole pas avec le décor."""
    x0, x1, yv, yb = geo
    t = src[:yb, x0:x1].astype(np.float32).copy(); m = cadre[:yb, x0:x1] > 0.5
    for x in range(t.shape[1]):
        col = m[:, x]
        if not col.any(): continue
        vis = np.where(~col)[0]
        if len(vis) == 0: continue
        for y in np.where(col)[0]:
            t[y, x] = t[vis[np.argmin(np.abs(vis - y))], x]
    return t


def main():
    a = sys.argv[1:]
    W, N = os.path.abspath(a[0]), int(a[1])
    opt = dict(zip(a[2::2], a[3::2]))
    P, K = int(opt['--depuis']), int(opt['--actif'])
    D = float(opt.get('--duree', 3.0)); VX = float(opt.get('--voix', 0.62))
    CH = float(opt.get('--chevauche', 0)); RAC = int(opt.get('--raccord', 0))   # RAC : images de raccord caméra à écarter en fin de pP
    vivant = None
    if CH:
        # chevauchement : les CH dernières secondes de pP passent dans la transition ; la scène continue de jouer (et la
        # voix de finir sa phrase) pendant que le décor remonte, puis la pancarte arrive. Les 0,5 s de raccord caméra de
        # la fin de pP sont écartées (la dernière image vivante est tenue). pP d'origine gardé dans avant_changement/.
        sauv = os.path.join(W, 'avant_changement'); os.makedirs(sauv, exist_ok=True)
        dP = os.path.join(W, 'out', f'p{P}'); src = {}
        for nom in (f'p{P}.mp4', f'p{P}_final.mp4'):
            b = os.path.join(sauv, nom.replace('.mp4', '_entier.mp4'))
            if not os.path.exists(b): subprocess.run(['cp', os.path.join(dP, nom), b], check=True)
            src[nom] = b
        nP = nb_images(src[f'p{P}_final.mp4']); M = round(CH * FPS); R = RAC; keep = nP - M; tk = keep / FPS
        enc_v = ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart']
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src[f'p{P}_final.mp4'], '-frames:v', str(keep), '-af', f'atrim=0:{tk}']
                       + enc_v + ['-c:a', 'aac', '-b:a', '192k', os.path.join(dP, f'p{P}_final.mp4')], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src[f'p{P}.mp4'], '-frames:v', str(keep), '-an'] + enc_v
                       + [os.path.join(dP, f'p{P}.mp4')], check=True)
        queue = os.path.join(W, f'p{N}', 'queue.wav'); os.makedirs(os.path.dirname(queue), exist_ok=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{tk:.4f}', '-i', src[f'p{P}_final.mp4'], '-vn', '-ar', '48000', '-ac', '2',
                        queue], check=True)
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{tk:.4f}', '-i', src[f'p{P}.mp4'], '-frames:v', str(M - R),
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
        vivant = np.frombuffer(r.stdout, np.uint8).reshape(-1, H_, W_, 3)
        fin_voix = json.load(open(os.path.join(W, 'voix', f'p{P}.json'), encoding='utf-8'))['mots'][-1][2] - tk
        # la pancarte attend un temps après la dernière phrase ; « On enchaîne » est dit quand elle se pose
        T_PAN = fin_voix + 0.25; VX = T_PAN + 0.45; T_SORT = T_PAN + 1.70; D = T_PAN + 2.30
        # côté suivant : le décor de pN+1 descend avec la pancarte et joue déjà, assombri et sans voix (prélude rendu aux
        # temps négatifs du plan par prelude3.sh) ; sa voix part quand la pancarte remonte. Les images de pN+1 jouées
        # dans la transition (et leur son) en sont retirées au début.
        fB0 = round(T_SORT * FPS); M2 = math.ceil(D * FPS - 1e-6) - fB0
        pre = opt['--prelude']
        noms = lambda i: os.path.join(pre, 'still_' + str(i).rjust(4, '0') + '.png')
        KP = 0
        while os.path.exists(noms(-(KP + 1))): KP += 1
        if KP < fB0 - round((T_PAN - 0.05) * FPS): raise SystemExit(f"prélude trop court : {KP} images (il en faut {fB0 - round((T_PAN - 0.05) * FPS)})")
        prelude = {i: np.asarray(Image.open(noms(i)).convert('RGB')) for i in range(-KP, 0)}
        dS = os.path.join(W, 'out', f'p{N + 1}'); srcB = {}
        for nom in (f'p{N + 1}.mp4', f'p{N + 1}_final.mp4'):
            b = os.path.join(sauv, nom.replace('.mp4', '_entier.mp4'))
            if not os.path.exists(b): subprocess.run(['cp', os.path.join(dS, nom), b], check=True)
            srcB[nom] = b
        jb = os.path.join(sauv, f'voix_p{N + 1}_entier.json')
        if not os.path.exists(jb): subprocess.run(['cp', os.path.join(W, 'voix', f'p{N + 1}.json'), jb], check=True)
        nB = nb_images(srcB[f'p{N + 1}_final.mp4']); t2 = M2 / FPS
        coupe = f'trim=start_frame={M2},setpts=PTS-STARTPTS'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', srcB[f'p{N + 1}_final.mp4'], '-vf', coupe, '-af', f'atrim=start={t2:.4f},asetpts=PTS-STARTPTS']
                       + enc_v + ['-c:a', 'aac', '-b:a', '192k', os.path.join(dS, f'p{N + 1}_final.mp4')], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', srcB[f'p{N + 1}.mp4'], '-vf', coupe, '-an'] + enc_v
                       + [os.path.join(dS, f'p{N + 1}.mp4')], check=True)
        tete = os.path.join(W, f'p{N}', 'tete.wav')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', srcB[f'p{N + 1}_final.mp4'], '-vn', '-af', f'atrim=0:{t2:.4f}', '-ar', '48000', '-ac', '2',
                        tete], check=True)
        r = subprocess.run(['ffmpeg', '-v', 'error', '-i', srcB[f'p{N + 1}_final.mp4'], '-frames:v', str(M2),
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
        vivB = np.frombuffer(r.stdout, np.uint8).reshape(-1, H_, W_, 3)
        jv = json.load(open(jb, encoding='utf-8'))
        jv['mots'] = [[w, round(a_ - t2, 3), round(b_ - t2, 3)] for w, a_, b_ in jv['mots']]
        if 'duree' in jv: jv['duree'] = round(jv['duree'] - t2, 3)
        json.dump(jv, open(os.path.join(W, 'voix', f'p{N + 1}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        dj = json.load(open(os.path.join(W, 'durees.json')))
        dj['images'][P - 1] = keep; dj['durees'][P - 1] = round(keep / FPS, 4)
        dj['images'][N] = nB - M2; dj['durees'][N] = round((nB - M2) / FPS, 4)
        json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
        print(f'chevauchement : p{P} raccourci de {M} images ({len(vivant)} vivantes), fin de sa voix à {fin_voix:.2f} s, pancarte à {T_PAN:.2f} s')
    q = json.load(open(os.path.join(W, 'questions.json')))[str(N)]
    replique = q['replique'] if isinstance(q, dict) and 'replique' in q else (q['texte'] if isinstance(q, dict) else q)
    lignes = [l.strip() for l in replique.replace('\\N', '\n').split('\n') if l.strip()]
    # --- voix : décalée sur l'arrivée de la pancarte, complétée de silence jusqu'à D (original gardé dans avant_transitions/)
    org = os.path.join(W, 'avant_transitions'); os.makedirs(org, exist_ok=True)
    vx = os.path.join(W, 'voix', f'p{N}.mp3'); vj = os.path.join(W, 'voix', f'p{N}.json')
    for f in (vx, vj):
        if not os.path.exists(os.path.join(org, os.path.basename(f))): subprocess.run(['cp', f, org], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(org, f'p{N}.mp3'), '-af',
                    f'adelay={int(VX * 1000)}:all=1,apad=whole_dur={D},atrim=0:{D}', '-b:a', '192k', vx], check=True)
    j = json.load(open(os.path.join(org, f'p{N}.json'), encoding='utf-8'))
    j['mots'] = [[w, round(t0 + VX, 3), round(t1 + VX, 3)] for w, t0, t1 in j['mots']]; j['duree'] = D
    json.dump(j, open(vj, 'w', encoding='utf-8'), ensure_ascii=False)
    images = math.ceil(D * FPS - 1e-6)
    dj = json.load(open(os.path.join(W, 'durees.json')))
    dj['images'][N - 1] = images; dj['durees'][N - 1] = round(images / FPS, 4)
    dj['debuts'] = [round(sum(dj['durees'][:i]), 3) for i in range(len(dj['durees']))]; dj['total'] = round(sum(dj['durees']), 3)
    json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
    pdir = os.path.join(W, f'p{N}'); os.makedirs(pdir, exist_ok=True)
    subprocess.run(['python3', '-I', os.path.join(ICI, 'duree.py'), W, pdir, f'p{N}'], capture_output=True, check=True)
    # --- les deux images et leurs cadrages
    A = vivant[-1] if CH else image_video(os.path.join(W, 'out', f'p{P}', f'p{P}.mp4'), derniere=True)
    B = vivB[0] if CH else image_video(os.path.join(W, 'out', f'p{N + 1}', f'p{N + 1}.mp4'))
    s, dx, dy, e0, e1 = mesurer(A, B)                          # warp(B, s, d) ≈ A
    plein = np.full((H_, W_), 255, np.uint8)
    if s >= 1:      # pN+1 plus large : on travaille dans son repère, la caméra part serrée (cadrage de A) et recule
        Ac, Bc, large = warp(A, 1 / s, -dx / s, -dy / s), B, B
        cov = warp(plein, 1 / s, -dx / s, -dy / s) > 250
        cam0, cam1 = (s, dx, dy), (1.0, 0.0, 0.0)
    else:           # A plus large : repère de A, la caméra avance vers le cadrage de B
        Ac, Bc, large = A, warp(B, s, dx, dy), A
        cov = warp(plein, s, dx, dy) > 250
        cam0, cam1 = (1.0, 0.0, 0.0), (1 / s, -dx / s, -dy / s)
    global BAS
    if CH: BAS = 40
    cadre, geo = geometrie(Ac, Bc, cov, large)
    # contour de scène commun : en cadrage constant, celui du premier changement (décors bien différents) sert aux suivants ;
    # deux décors qui se ressemblent en haut (deux ciels de nuit) fausseraient la mesure. Supprimer cadre_scene.npz pour remesurer.
    f_cad = os.path.join(W, 'cadre_scene.npz')
    if CH and abs(s - 1) < 1e-3:
        if os.path.exists(f_cad): z_ = np.load(f_cad); cadre, geo = z_['cadre'], tuple(int(v) for v in z_['geo'])
        else: np.savez_compressed(f_cad, cadre=cadre, geo=np.array(geo))
    x0, x1, yv, yb = geo
    print(f'cadrage ×{s:.3f} ({dx:+.0f}, {dy:+.0f}) écart {e0:.1f} → {e1:.1f} ; décor x {x0}–{x1}, festons {yv}, avant-scène {yb}')
    tA, tB = toile(Ac, cadre, geo), toile(Bc, cadre, geo)
    fond_cadre = large.astype(np.float32)
    hh = yb; ww = x1 - x0
    # plateau vide : fond de scène sombre, halo chaud au centre
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    g = (yy / hh)[..., None]
    vide = np.array([12, 14, 24], np.float32) * (1 - g) + np.array([34, 26, 22], np.float32) * g
    halo = np.exp(-(((xx - ww / 2) / (ww * 0.42)) ** 2 + ((yy - hh * 0.5) / (hh * 0.42)) ** 2))[..., None]
    vide = vide + np.array([70, 52, 30], np.float32) * halo
    perche = np.zeros((16, ww, 3), np.float32); perche[:] = (150, 116, 44); perche[2:5] = (236, 204, 120); perche[12:] = (70, 50, 18)
    pan = Pancarte(lignes, largeur=780, hauteur=210 if len(lignes) == 1 else 300)
    bad = badges(); ch = coche().resize((64, 64), Image.LANCZOS)
    # --- calendrier (s)
    ech = D / 3.6                                                 # minutage écrit pour 3,6 s, mis à l'échelle de --duree
    T_CAM = (0.10 * ech, 1.30 * ech); T_NOIR = (0.10 * ech, 0.85 * ech); T_RALLUME = (D - 1.15 * ech, D - 0.45 * ech)
    T_MONTE = (0.35 * ech, 1.65 * ech); T_DESCEND = (1.40 * ech, D - 0.75 * ech)
    T_PAN, T_PAN_SORT = 0.40 * ech, D - 1.25 * ech; T_COCHE = 1.30 * ech
    if CH:          # la scène joue jusqu'au bout ; le décor suivant descend DEVANT elle : le plateau n'est jamais vide (20/12/2026)
        ech = 1.0; T_PAN = VX - 0.45
        m0 = max(0.1, fin_voix - 0.1)                              # la lumière ne baisse qu'une fois la chute dite
        T_CAM = (m0 - 0.1, m0 + 1.1); T_NOIR = (m0 - 0.1, m0 + 0.8); T_MONTE = (1e6, 1e6 + 1)
        T_COCHE = T_PAN + 0.80; T_DESCEND = (T_PAN - 0.05, T_PAN + 1.20)
        T_PAN_SORT = T_SORT; T_RALLUME = (T_SORT - 0.10, T_SORT + 0.50)
    def cote_a(f):  # image de pP (dans le repère de travail) et sa toile, pour l'image f de la transition
        if vivant is None: return Ac, tA
        a_ = vivant[min(f, len(vivant) - 1)]
        if s >= 1: a_ = warp(a_, 1 / s, -dx / s, -dy / s)
        return a_, toile(a_, cadre, geo)
    def cote_b(f):  # pN+1 qui joue déjà : (image dans le repère de travail, sa toile, image écran)
        if not CH: return Bc, tB, Bf
        i_ = f - fB0
        b_ = vivB[min(i_, len(vivB) - 1)] if i_ >= 0 else prelude[max(i_, -KP)]
        bw = warp(b_, s, dx, dy) if s < 1 else b_
        return bw, toile(bw, cadre, geo), b_.astype(np.float32)
    os.makedirs(os.path.join(W, 'out', f'p{N}'), exist_ok=True)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W_}x{H_}', '-r', '30', '-i', '-',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart',
                            os.path.join(W, 'out', f'p{N}', f'p{N}.mp4')], stdin=subprocess.PIPE)
    Bf = B.astype(np.float32); Af = A.astype(np.float32)
    for f in range(images):
        t = f / FPS
        noir = doux((t - T_NOIR[0]) / (T_NOIR[1] - T_NOIR[0])) * (1 - doux((t - T_RALLUME[0]) / (T_RALLUME[1] - T_RALLUME[0])))
        l_in, l_fr = 1 - 0.55 * noir, 1 - 0.22 * noir
        oA = -(yb + 60) * doux((t - T_MONTE[0]) / (T_MONTE[1] - T_MONTE[0])) ** 1.15
        oB = -(yb + 60) * (1 - doux((t - T_DESCEND[0]) / (T_DESCEND[1] - T_DESCEND[0])))
        scene = vide.copy()
        if vivant is not None and (f == 0 or f < len(vivant)): Acf, tAf = cote_a(f)
        elif vivant is None: Acf, tAf = Ac, tA
        Bcf, tBf, Bff = cote_b(f)
        for tt, o in ((tAf, oA), (tBf, oB)):
            o = int(round(o))
            if o <= -(hh + 16): continue
            y_src0 = max(0, -o); hv = hh - y_src0
            if hv > 0: scene[0:hv] = tt[y_src0:hh]
            yp = hh + o                                         # perche dorée et son ombre, sous la toile
            if 0 <= yp < hh:
                sh = slice(yp, min(hh, yp + 40)); k = np.linspace(0.55, 0, sh.stop - sh.start)[:, None, None]
                scene[sh] *= 1 - k
                scene[yp:min(hh, yp + 16)] = perche[:min(16, hh - yp)]
        img = fond_cadre.copy()
        if CH:                                                  # plancher : celui de l'ancien plan, puis celui du nouveau quand il se pose
            kb = smooth((t - T_DESCEND[1] + 0.25) / 0.25)
            img[yb:] = Acf[yb:].astype(np.float32) * (1 - kb) + Bcf[yb:].astype(np.float32) * kb
        zone = img[:yb, x0:x1]
        m = cadre[:yb, x0:x1, None]
        zone[:] = zone * m + scene * (1 - m) * l_in
        img[:yb, x0:x1] *= 1 - m * (1 - l_fr)                   # cadre : légèrement assombri, lui aussi
        img[yb:] *= l_fr; img[:yb, :x0] *= l_fr; img[:yb, x1:] *= l_fr
        a0 = 1 - smooth((t - 0.04) / 0.3)                       # départ : exactement la dernière image de pP
        if a0 > 0: img = img * (1 - a0 * cov[..., None]) + Acf.astype(np.float32) * (a0 * cov[..., None])
        a1 = smooth((t - (D - 0.55 * ech)) / (0.3 * ech))                     # arrivée : la première image de pN+1
        if a1 > 0: img = img * (1 - a1) + Bcf.astype(np.float32) * a1
        c = doux((t - T_CAM[0]) / (T_CAM[1] - T_CAM[0]))
        cs, cdx, cdy = [p0 + (p1 - p0) * c for p0, p1 in zip(cam0, cam1)]
        img = warp(np.clip(img + 0.5, 0, 255).astype(np.uint8), cs, cdx, cdy).astype(np.float32)
        # pancarte et médaillons (repère de l'écran)
        r = pan.poser(img, t - T_PAN, t - T_PAN_SORT, cy=800, douce=True)
        if r:
            py, ang = r; base = py + pan.base.height / 2 - 18
            out = Image.fromarray(np.clip(img + 0.5, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(out)
            for i in range(3):
                n = i + 1; mx = 540 + (i - 1) * 170; my = base + 92
                rr = math.radians(-ang); ox = mx - 540; oy = my - py
                mx, my = 540 + ox * math.cos(rr) - oy * math.sin(rr), py + ox * math.sin(rr) + oy * math.cos(rr)
                hx = 540 + (i - 1) * 170 * 0.92; hy = base
                d.line([(hx, hy), (mx, my - 48)], fill=(176, 140, 72, 255), width=4)
                e = 0.86
                if n == K:                                       # médaillon de l'anecdote suivante : il s'éclaire
                    e = 0.86 + 0.14 * smooth((t - T_COCHE - 0.3) / 0.4)
                    lum = smooth((t - T_COCHE - 0.3) / 0.4)
                    if lum > 0:
                        gl = Image.new('L', out.size, 0); ImageDraw.Draw(gl).ellipse((mx - 78, my - 78, mx + 78, my + 78), fill=int(150 * lum))
                        gl = gl.filter(ImageFilter.GaussianBlur(18))
                        out.alpha_composite(Image.merge('RGBA', [Image.new('L', out.size, v) for v in (255, 210, 120)] + [gl]))
                bd = bad[i].resize((int(112 * e), int(112 * e)), Image.LANCZOS)
                if n > K: bd = Image.fromarray((np.asarray(bd).astype(np.float32) * [0.6, 0.6, 0.6, 1]).astype(np.uint8))
                out.alpha_composite(bd, (int(mx - bd.width / 2), int(my - bd.height / 2)))
                if n < K or (n == K - 1):
                    u = smooth((t - T_COCHE) / 0.35) if n == K - 1 else 1.0
                    if u > 0.02:
                        cc = ch.resize((max(2, int(64 * (0.6 + 0.4 * u))),) * 2, Image.LANCZOS)
                        al = cc.getchannel('A').point(lambda v: int(v * u)); cc.putalpha(al)
                        out.alpha_composite(cc, (int(mx + 30 - cc.width / 2), int(my - 34 - cc.height / 2)))
            img = np.asarray(out.convert('RGB'), np.float32)
        if t < 0.04: img = vivant[0].astype(np.float32) if CH else Af                                     # exactement la dernière image de pP
        if t >= D - 0.2: img = Bff                                 # exactement la 1re image de pN+1
        enc.stdin.write(np.clip(img + 0.5, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close(); enc.wait()
    # --- son : décor qui monte, pancarte, coche, décor qui descend
    sons = ((f"m.decor_monte({T_MONTE[0]:.2f}, {T_MONTE[1]:.2f}, 0.0, db=-31)\n" if not CH else "")
            + f"m.glisse({T_PAN:.2f}, {T_PAN + 0.6:.2f}, 0.0, 0.0, db=-36)\n"
            f"m.carillon({T_COCHE + 0.1:.2f}, db=-34, pan=0.0)\n"
            f"m.decor_descend({T_DESCEND[0]:.2f}, {T_DESCEND[1]:.2f}, 0.0, db=-31)\n"
            f"m.glisse({T_PAN_SORT:.2f}, {T_PAN_SORT + 0.5:.2f}, 0.0, 0.0, db=-37)\n")
    subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import Mix\nm = Mix(seed=%d)\n" % N
                    + sons + "m.write('sfx.wav')\n", ICI], cwd=pdir, check=True)
    if CH:          # la fin du son de pP (voix + bruitages déjà mixés) passe sous la transition, sans regain
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'sfx.wav', '-i', 'queue.wav', '-i', 'tete.wav', '-filter_complex',
                        '[0:a]aresample=48000,aformat=channel_layouts=stereo[a];[1:a]aformat=channel_layouts=stereo[b];'
                        f'[2:a]aformat=channel_layouts=stereo,adelay={int(fB0 * 1000 / FPS)}:all=1[c];'
                        '[a][b][c]amix=inputs=3:normalize=0:duration=first[m]', '-map', '[m]', 'sfx_q.wav'], cwd=pdir, check=True)
        os.replace(os.path.join(pdir, 'sfx_q.wav'), os.path.join(pdir, 'sfx.wav'))
    v = os.path.join(W, 'out', f'p{N}'); final = os.path.join(v, f'p{N}_final.mp4')
    subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import mux; mux(*sys.argv[2:])", ICI,
                    os.path.join(v, f'p{N}.mp4'), os.path.join(pdir, 'sfx.wav'), final, vx], cwd=pdir, check=True)
    sys.exit(subprocess.run([os.path.join(ICI, 'verifier.sh'), final], cwd=pdir).returncode)


if __name__ == '__main__':
    main()
