#!/usr/bin/python3
# Format « 3 faits » (FORMAT-3-FAITS.md) : l'INTRO d'un seul tenant, sans temps mort (demande d'Alexis, 17/12/2026).
#   /usr/bin/python3 -I intro3.py <travail> [<travail>/intro.json]
# Déroulé (plans globaux p1–p4, toujours découpés ainsi pour soustitres.py et assembler.sh) :
#   p1 : la bande 1 (fait 1) entre de la DROITE en glissant (léger dépassement), la voix pose la question 1 ;
#   p2 : la bande 1 s'assombrit, la bande 2 entre de la GAUCHE ; question 2 ;
#   p3 : la bande 2 s'assombrit, la bande 3 entre de la DROITE ; question 3 ;
#   p4 : « Bouge pas, on y répond » : tout se rallume (petit éclat), puis la bande 1 s'agrandit jusqu'au plein écran
#        (zoom sur le fait 1) ; coupe franche vers p5.
# Bandes = recadrages 1080 × 626 (y 827–1453) des rendus muets des teasers out/p1..p3/pN.mp4, joués depuis « debut » puis en
# aller-retour sur leurs 0,6 dernières secondes. Voix : un extrait de chaque voix/pN.mp3 d'origine (« de » → « a », sans relance
# d'ElevenLabs), précédé de « avance » s de silence ; la durée du plan = avance + extrait + « queue ».
# intro.json : {"sources": {"1": 0.0, "2": 0.3, "3": 1.5},
#               "voix": {"1": [de, a], …, "4": [de, a]}, "avance": {"1": 0.1, …}, "queue": {"1": 0.06, …, "4": 0.45},
#               "tampons": [["REFUSÉE", 1.33], …]   (verdict de chaque bande, tamponné en rouge sur ce mot ; instant dans la voix d'origine ;
#                                                  la bande tressaute ; tous les tampons regonflent sur "rappel" (s, voix de p4)),
#               "pancarte_a": 2.2                  (instant de la voix d'origine de p4 où la pancarte tombe ; défaut : aussitôt),
#               "origine": "avant_intro"}   (dossier, dans <travail>, des voix/pN.mp3 et pN.json d'origine — jamais écrasés)
# Écrit : voix/p1..p4.mp3 et .json (mots recalés), durees.json (p1–p4), out/pN/pN_final.mp4 (+ planche, verifier.sh) ;
# ne touche pas aux rendus muets out/p1..p3/pN.mp4 (le triptyque des relances les relit).
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from enseignes import Titre, Pancarte, Tampon, coller as coller_np

ICI = os.path.dirname(os.path.abspath(__file__))
W_, H_, FPS = 1080, 1920, 30
BH, CY = 626, 827
YS = [7, 647, 1287]
FOND = np.array([3, 10, 22], np.float32)
OR = (201, 164, 68)
TITRE_Y = {'etiquette': 96, 'marquee': 118, 'ruban': 92, 'plaque': 88, 'diner': 116, 'concert': 104}   # centre du titre sous le haut de sa bande (px)
SOMBRE = 0.42
TITRE = 0.62        # toutes les cases sous le titre « Bouge pas, on y répond »
ENTREE = 0.28          # s : glissement d'entrée d'une bande
ZOOM = 0.5             # s : agrandissement final de la bande 1


def ease_out_back(u, k=1.4):
    u = min(max(u, 0.0), 1.0) - 1
    return 1 + (k + 1) * u ** 3 + k * u ** 2


def smooth(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def lire(src, crop):
    """Toutes les images d'un mp4 en uint8 (N, h, 1080, 3) ; crop = (y, h) ou None."""
    vf = ['-vf', f'crop=1080:{crop[1]}:0:{crop[0]}'] if crop else []
    h = crop[1] if crop else H_
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src] + vf + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, W_, 3)


def premiere(src):
    """Première image d'un mp4 (float32, plein cadre)."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H_, W_, 3).astype(np.float32)


def indice(n, t):
    """Image source à l'instant t (s) : lecture puis aller-retour sur les 0,6 dernières secondes."""
    f = int(round(t * FPS))
    if f < n: return max(f, 0)
    L = min(18, n - 1); k = (f - (n - 1)) % (2 * L)
    return (n - 1) - k if k <= L else (n - 1) - (2 * L - k)


def badges():
    f = ImageFont.truetype(os.path.join(ICI, 'polices', 'InterDisplay-Black.otf'), 64)
    out = []
    for k in (1, 2, 3):
        im = Image.new('RGBA', (112, 112), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.ellipse((4, 4, 108, 108), fill=(19, 51, 93, 255), outline=OR + (255,), width=6)
        w = d.textlength(str(k), font=f); d.text(((112 - w) / 2, 14), str(k), font=f, fill=(255, 255, 255, 255))
        out.append(im)
    return out


class Attente:
    """Cases 2 et 3 en attente (annoncent la suite, pas d'écran vide) : fond bleu nuit à rayures qui défilent, vignettage, filet
    doré ; grand « ? » doré (dégradé, contour, ombre) qui naît en rebond, flotte, se balance, respire, s'impatiente quand la question
    d'avant est posée, est traversé d'un reflet, entouré d'un halo qui pulse et d'étincelles qui scintillent ; éclate en pop quand
    sa bande arrive."""
    def __init__(self, bad):
        from PIL import ImageFilter
        self.bad = bad
        st = Image.new('RGB', (W_ + 92, BH), (11, 26, 48)); d = ImageDraw.Draw(st)
        for x in range(-BH, W_ + 92 + BH, 46): d.line([(x, 0), (x - BH, BH)], fill=(17, 38, 67), width=13)
        self.rayures = np.asarray(st, np.float32)
        yy, xx = np.mgrid[0:BH, 0:W_].astype(np.float32)
        r = np.sqrt(((xx - W_ / 2) / (W_ / 2)) ** 2 + ((yy - BH / 2) / (BH / 2)) ** 2)
        self.vignette = np.clip(1.08 - 0.42 * r ** 2, 0.55, 1.08)[..., None]
        f = ImageFont.truetype(os.path.join(ICI, 'polices', 'InterDisplay-Black.otf'), 360)
        G = 470
        m = Image.new('L', (G, G), 0); ImageDraw.Draw(m).text((G / 2, G / 2 + 10), '?', font=f, anchor='mm', fill=255)
        mc = Image.new('L', (G, G), 0); ImageDraw.Draw(mc).text((G / 2, G / 2 + 10), '?', font=f, anchor='mm', fill=255,
                                                                  stroke_width=11, stroke_fill=255)
        v = np.linspace(0, 1, G)[:, None] * np.ones((1, G))
        haut, bas = np.array([250, 226, 150.]), np.array([176, 134, 40.])
        grad = haut * (1 - v[..., None]) + bas * v[..., None]
        a = np.asarray(m, np.float32) / 255; ac = np.asarray(mc, np.float32) / 255
        rgb = grad * a[..., None] + np.array([6, 18, 38.]) * (1 - a[..., None])
        self.glyphe_rgb, self.glyphe_a = rgb, ac                                   # « ? » doré + contour bleu nuit
        self.ombre = np.asarray(mc.filter(ImageFilter.GaussianBlur(9)), np.float32) / 255
        self.halo = np.asarray(mc.filter(ImageFilter.GaussianBlur(38)), np.float32) / 255
        self.uv = np.mgrid[0:G, 0:G].astype(np.float32) / G                       # (v, u)
        self.G = G
        rng = np.random.default_rng(3)
        self.etincelles = [(W_ / 2 + sx * rng.uniform(150, 360), BH / 2 + rng.uniform(-220, 220), rng.uniform(12, 26), rng.uniform(0, 6.3),
                            rng.uniform(0.6, 1.1)) for sx in (-1, 1) for _ in range(6)]

    def _glyphe(self, t, ph, reflet):
        """« ? » RGBA (uint8) avec reflet, avant rotation."""
        v, u = self.uv
        c = ((t + ph) % 2.4) / 0.8                                              # passage du reflet : 0,8 s toutes les 2,4 s
        lum = np.exp(-(((u + 0.45 * v) - (-0.3 + 1.9 * c)) / 0.07) ** 2) * (c < 1) * 0.85 * reflet
        rgb = self.glyphe_rgb + (255 - self.glyphe_rgb) * lum[..., None]
        out = np.dstack([np.clip(rgb, 0, 255), self.glyphe_a * 255]).astype(np.uint8)
        return Image.fromarray(out, 'RGBA')

    def image(self, k, t, ne, sort, impatient):
        """Case k (1 ou 2) à l'instant t ; ne = naissance, sort = arrivée de sa bande, impatient = instant où la question d'avant est posée."""
        ph = 0.37 * k
        x0 = int((t * 38) % 46)
        img = self.rayures[:, x0:x0 + W_] * self.vignette
        a = t - ne
        s0 = 0.0 if a <= 0 else ease_out_back(a / 0.4, 2.2)
        e = 1.0 if t >= impatient else 0.35
        q = min(max((t - sort) / 0.16, 0.0), 1.0)                                # éclat de sortie
        ech = s0 * (1 + 0.03 * math.sin(2 * math.pi * 0.9 * t + ph)) * (1 + 0.4 * q)
        alpha = 1 - q
        ang = (3 + 2.5 * e) * math.sin(2 * math.pi * (0.45 + 0.15 * e) * t + ph)
        saut = (5 + 6 * e) * abs(math.sin(math.pi * (0.7 + 0.25 * e) * t + ph))
        cx, cy = W_ / 2, BH / 2 + 8 - saut
        out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')
        dr = ImageDraw.Draw(out)
        dr.rectangle((10, 10, W_ - 11, BH - 11), outline=OR + (110,), width=3)
        if ech > 0.02 and alpha > 0.01:
            G = self.G; n = max(4, int(G * ech))
            # halo doré qui pulse
            hal = (self.halo * (0.55 + 0.12 * math.sin(2 * math.pi * 0.7 * t + ph)) * alpha * 255).astype(np.uint8)
            h = Image.new('RGBA', (G, G), OR + (0,)); h.putalpha(Image.fromarray(hal))
            h = h.resize((int(n * 1.25), int(n * 1.25)), Image.BILINEAR)
            out.alpha_composite(h, (int(cx - h.width / 2), int(cy - h.height / 2)))
            # ombre portée
            o = Image.new('RGBA', (G, G), (0, 0, 0, 0)); o.putalpha(Image.fromarray((self.ombre * 150 * alpha).astype(np.uint8)))
            o = o.resize((n, n), Image.BILINEAR).rotate(ang, Image.BICUBIC)
            out.alpha_composite(o, (int(cx - n / 2 + 10), int(cy - n / 2 + 14 + saut * 0.5)))
            g = self._glyphe(t, ph, 1.0).resize((n, n), Image.LANCZOS).rotate(ang, Image.BICUBIC)
            if alpha < 1: g.putalpha(g.getchannel('A').point(lambda p: int(p * alpha)))
            out.alpha_composite(g, (int(cx - n / 2), int(cy - n / 2)))
        # étincelles (étoiles à 4 branches) qui scintillent autour du « ? »
        if s0 > 0.4:
            for (ex, ey, sz, eph, fr) in self.etincelles:
                tw = max(0.0, math.sin(2 * math.pi * fr * t + eph)) ** 3 * min(1, s0) * alpha
                if tw < 0.05: continue
                r = sz * (0.5 + 0.5 * tw); r2 = r * 0.22
                pts = [(ex, ey - r), (ex + r2, ey - r2), (ex + r, ey), (ex + r2, ey + r2), (ex, ey + r), (ex - r2, ey + r2), (ex - r, ey), (ex - r2, ey - r2)]
                dr.polygon(pts, fill=(255, 238, 180, int(255 * tw)))
        b = ease_out_back((t - ne - 0.1) / 0.3, 2.2) if t > ne + 0.1 else 0
        if b > 0.02:
            bb = self.bad[k].resize((max(2, int(112 * b)), max(2, int(112 * b))), Image.LANCZOS)
            out.alpha_composite(bb, (int(80 - bb.width / 2), int(76 - bb.height / 2)))
        return np.asarray(out.convert('RGB'), np.float32)


def bords(img, yd, h, a):
    """Arêtes d'une fenêtre qui se rétracte / s'agrandit : filet doré lumineux, halo doré vers l'intérieur, ombre vers l'extérieur."""
    if a <= 0.01: return
    o = np.array(OR, np.float32)
    for ye, d in ((yd, -1), (yd + h - 1, 1)):
        if ye < -40 or ye > H_ + 40: continue
        for i in range(40):                                                     # ombre portée hors de la fenêtre
            y = ye + d * (i + 1)
            if 0 <= y < H_: img[y] *= 1 - 0.5 * a * (1 - i / 40) ** 2
        for i in range(14):                                                     # halo doré dans la fenêtre
            y = ye - d * i
            if 0 <= y < H_: img[y] += (o * 0.55 + 60) * a * (1 - i / 14) ** 2
        for i in range(4):                                                      # filet doré
            y = ye - d * i
            if 0 <= y < H_: img[y] = img[y] * (1 - a) + (o * 1.15) * a


_UV = None
def reflet(img, y0, pos, force=0.33):
    """Reflet de lumière en biais sur une bande (y0 … y0 + BH) ; pos : 0 → 1 de gauche à droite."""
    global _UV
    if _UV is None: _UV = np.mgrid[0:BH, 0:W_].astype(np.float32); _UV = (_UV[1] / W_, _UV[0] / BH)
    u, v = _UV
    k = np.exp(-(((u + 0.3 * v) - (-0.35 + 1.7 * pos)) / 0.06) ** 2) * force
    a, b = max(0, y0), min(H_, y0 + BH)
    if b > a: img[a:b] += (255 - img[a:b]) * k[a - y0:b - y0, :, None]


def eclat(out, cx, cy, u):
    """Impact de tampon : onde dorée qui s'élargit et gerbe d'étincelles (u : 0 → 1)."""
    if not 0 <= u < 1: return
    d = ImageDraw.Draw(out)
    R = 60 + 120 * (1 - (1 - u) ** 2); w = max(1, int(9 * (1 - u)))
    d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=OR + (int(230 * (1 - u)),), width=w)
    for i in range(10):
        an = math.radians(i * 36 + 15); dist = 70 + 150 * (1 - (1 - u) ** 2)
        ex, ey = cx + math.cos(an) * dist, cy + math.sin(an) * dist
        r = 15 * (1 - u) + 2; r2 = r * 0.25
        d.polygon([(ex, ey - r), (ex + r2, ey - r2), (ex + r, ey), (ex + r2, ey + r2), (ex, ey + r), (ex - r2, ey + r2), (ex - r, ey), (ex - r2, ey - r2)],
                  fill=(255, 236, 170, int(255 * (1 - u))))


def coller(img, badge, x, y, s):
    if s <= 0.02: return
    b = badge.resize((max(2, int(112 * s)), max(2, int(112 * s))), Image.LANCZOS)
    img.alpha_composite(b, (int(x + 56 - b.width / 2), int(y + 56 - b.height / 2)))


def main():
    W = os.path.abspath(sys.argv[1])
    cfg = json.load(open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(W, 'intro.json')))
    org = os.path.join(W, cfg.get('origine', 'avant_intro'))
    # --- voix : extraits, durées des 4 plans
    durs, mots = {}, {}
    for n in (1, 2, 3, 4):
        de, a = cfg['voix'][str(n)]; av, q = cfg['avance'][str(n)], cfg['queue'][str(n)]
        img = math.ceil((av + (a - de) + q) * FPS - 1e-6); durs[n] = img
        d = img / FPS
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(org, f'p{n}.mp3'), '-af',
                        f'atrim={de}:{a},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st={a - de - 0.03:.3f}:d=0.03,'
                        f'adelay={int(av * 1000)}:all=1,apad=whole_dur={d:.4f},atrim=0:{d:.4f}', '-b:a', '192k',
                        os.path.join(W, 'voix', f'p{n}.mp3')], check=True)
        j = json.load(open(os.path.join(org, f'p{n}.json'), encoding='utf-8'))
        j['mots'] = [[w, round(t0 - de + av, 3), round(min(t1, a) - de + av, 3)] for w, t0, t1 in j['mots'] if t0 >= de - 0.02 and t0 < a]
        j['duree'] = round(d, 3); mots[n] = j['mots']
        json.dump(j, open(os.path.join(W, 'voix', f'p{n}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    dj = json.load(open(os.path.join(W, 'durees.json')))
    for n in (1, 2, 3, 4): dj['images'][n - 1] = durs[n]; dj['durees'][n - 1] = round(durs[n] / FPS, 4)
    dj['debuts'] = [round(sum(dj['durees'][:i]), 3) for i in range(len(dj['durees']))]; dj['total'] = round(sum(dj['durees']), 3)
    json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
    T = [0.0]
    for n in (1, 2, 3, 4): T.append(T[-1] + durs[n] / FPS)       # débuts des plans p1..p4, puis fin
    total = sum(durs.values())
    print('intro :', {n: round(durs[n] / FPS, 2) for n in durs}, f'= {total / FPS:.2f} s')
    # --- sources
    plein1 = lire(os.path.join(W, 'out', 'p1', 'p1.mp4'), None)
    suite = premiere(os.path.join(W, 'out', 'p5', 'p5.mp4'))      # l'agrandissement finit sur la 1re image de p5 : coupe invisible
    bandes = [plein1[:, CY:CY + BH]] + [lire(os.path.join(W, 'out', f'p{k}', f'p{k}.mp4'), (CY, BH)) for k in (2, 3)]
    deb = [float(cfg['sources'][str(k)]) for k in (1, 2, 3)]
    bad = badges()
    entree = [T[0] - 0.12, T[1], T[2]]; sens = [1, -1, 1]   # la bande 1 est déjà à moitié entrée sur la 1re image
    attente = Attente(bad)                  # 1 : arrive de la droite
    t_zoom = T[4] - ZOOM - 0.02
    # enseignes (enseignes.py) : un titre par partie en haut à droite de sa bande, pancarte « Bouge pas… » qui descend des cintres
    titres = [Titre(txt, style) for txt, style in cfg.get('titres', [])]
    t_titre = [entree[k] + 0.26 for k in range(3)]
    pan = Pancarte(cfg['pancarte']) if cfg.get('pancarte') else None
    vers = lambda n, x: T[n - 1] + x - cfg['voix'][str(n)][0] + cfg['avance'][str(n)]   # instant de la voix d'origine → intro
    t_pan, t_pan_sortie = (vers(4, cfg['pancarte_a']) if 'pancarte_a' in cfg else T[3] + 0.05), t_zoom - 0.12
    tampons = [Tampon(x[0], angle=(-8, -6, -9)[i]) for i, x in enumerate(cfg.get('tampons', []))]
    t_tamp = [vers(i + 1, x[1]) - 0.08 for i, x in enumerate(cfg.get('tampons', []))]      # l'impact (0,13 s après) tombe dans le mot
    t_rappel = vers(4, cfg['rappel']) if 'rappel' in cfg else 1e9
    # --- encodeurs : un par plan
    enc, cur = None, 0
    bornes = [0, durs[1], durs[1] + durs[2], durs[1] + durs[2] + durs[3], total]
    for f in range(total):
        if f == bornes[cur]:
            if enc: enc.stdin.close(); enc.wait()
            n = cur + 1; os.makedirs(os.path.join(W, 'out', f'p{n}'), exist_ok=True)
            enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920', '-r', '30',
                                    '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium',
                                    '-movflags', '+faststart', os.path.join(W, 'out', f'p{n}', f'p{n}_intro.mp4')], stdin=subprocess.PIPE)
            cur += 1
        t = f / FPS
        img = np.empty((H_, W_, 3), np.float32); img[:] = FOND
        z = smooth((t - t_zoom) / ZOOM)                                # 0 → 1 : agrandissement de la bande 1
        poses = []                                                     # (bande, dx, y, lum, opacité du titre)
        # filets dorés (présents dès que la bande du dessous est entrée), poussés vers le bas par le zoom
        y_bas1 = YS[0] + BH + z * (H_ - YS[0] - BH)
        for k in (1, 2):
            if t < entree[k] + ENTREE: img[YS[k]:YS[k] + BH] = attente.image(k, t, -0.2 + 0.08 * k, entree[k], entree[k - 1] + 0.3)
        for k in range(3):
            if t < entree[k]: continue
            u = ease_out_back((t - entree[k]) / ENTREE)
            dx = int(round(sens[k] * (1 - u) * W_))
            ts = t - entree[k] + deb[k]
            # luminosité : s'assombrit quand la bande suivante entre (bande 3 : au début de p4), tout se rallume avec un éclat en p4
            lum = 1.0
            fin_k = entree[k + 1] if k < 2 else T[3]
            if t >= fin_k: lum = 1 - (1 - SOMBRE) * smooth((t - fin_k) / 0.2)
            if t >= T[3] + 0.12:
                r = smooth((t - T[3] - 0.12) / 0.18); lum = lum + (1 - lum) * r       # tout se rallume…
                lum *= 1 + 0.18 * math.exp(-((t - T[3] - 0.32) / 0.12) ** 2)
                lum *= 1 - (1 - TITRE) * smooth((t - max(T[3] + 0.4, t_pan)) / 0.2)               # …puis s'assombrit un peu sous le titre
                if k == 0: lum = lum + (1 - lum) * smooth((t - t_zoom) / 0.2)          # la case 1 reprend sa lumière en s'agrandissant
            if k == 0 and z > 0:                                       # bande 1 : la fenêtre s'ouvre jusqu'au plein écran
                h = int(round(BH + z * (H_ - BH))); ys = int(round(CY * (1 - z))); yd = int(round(YS[0] * (1 - z)))
                v = smooth((t - t_zoom) / (ZOOM * 0.6))
                src = plein1[indice(len(plein1), ts)][ys:ys + h] * (1 - v) + suite[ys:ys + h] * v
                img[yd:yd + h] = src * lum
                bords(img, yd, h, math.sin(math.pi * z))
                poses.append((0, 0, yd, lum, 1 - smooth(z * 2.5)))
                continue
            y = YS[k] if k == 0 else int(round(YS[k] + z * (H_ - YS[0] - BH + 40)))
            if y >= H_: continue
            choc = tampons[k].choc(t - t_tamp[k]) if k < len(tampons) else 0.0          # la bande tressaute sous le tampon
            src = bandes[k][indice(len(bandes[k]), ts)].astype(np.float32) * lum
            hh = min(BH, H_ - y)
            x0, x1 = max(0, dx), min(W_, W_ + dx)
            if abs(choc) > 0.3:                                        # secousse : léger grossissement pour ne jamais découvrir de bord
                im_ = Image.fromarray(np.clip(src, 0, 255).astype(np.uint8)); e_ = 1.05
                src = np.asarray(im_.transform((W_, BH), Image.AFFINE, (1 / e_, 0, W_ / 2 * (1 - 1 / e_) - choc * 0.6, 0, 1 / e_, BH / 2 * (1 - 1 / e_) - choc),
                                               Image.BILINEAR), np.float32)
            if x1 > x0: img[y:y + hh, x0:x1] = src[:hh, x0 - dx:x1 - dx]
            poses.append((k, dx, y, lum, 1.0))
        if t_zoom - 0.5 <= t < t_zoom + 0.05: reflet(img, YS[0], (t - t_zoom + 0.5) / 0.55)
        for yy in (640, 1280):
            yy2 = int(round(yy + z * (H_ - YS[0] - BH + 40)))
            if yy2 < H_: img[yy2:yy2 + 3] = OR
        if pan: pan.poser(img, t - t_pan, t - t_pan_sortie, partie='fond')          # cordes sous les titres
        for k, dx, y, lum, al in poses:
            if k < len(titres) and t >= t_titre[k] and al > 0.01:
                tt = titres[k]; spr = tt.image(t - t_titre[k])
                coller_np(img, spr, 1040 - tt.larg / 2 + dx, y + TITRE_Y[tt.style] + tt.dy, lum, al, (max(0, y), y + BH))
        for k, dx, y, lum, al in poses:
            if k < len(tampons) and al > 0.01:
                tampons[k].poser(img, t - t_tamp[k], 660 + dx, y + 400, max(lum, 0.72), (max(0, y), y + BH), t - t_rappel - 0.07 * k, al)
        if pan: pan.poser(img, t - t_pan, t - t_pan_sortie, partie='corps')
        out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')
        for k in range(3):                                             # pastilles 1 2 3 : pop à l'entrée, s'effacent au zoom
            if t < entree[k] + 0.12 or z >= 1: continue
            s = ease_out_back((t - entree[k] - 0.12) / 0.22, 2.2) * (1 - z)
            y = YS[k] if k == 0 else YS[k] + z * (H_ - YS[0] - BH + 40)
            coller(out, bad[k], 24, y + 20, s)
        enc.stdin.write(out.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()
    # --- son de chaque plan : glissements d'entrée, éclat, zoom ; puis voix (mux de sfx_lib), planche, verifier
    sons = {1: "m.glisse(0.0, 0.26, 0.6, 0.0, db=-30)\nm.objet_pose(%.2f, 0.0, db=-30)\n" % max(0.0, 0.34 - deb[0]),
            2: "m.glisse(0.0, 0.26, -0.6, 0.0, db=-30)\nm.apparition(0.30, 0.5, db=-31)\n",
            3: "m.glisse(0.0, 0.26, 0.6, 0.0, db=-30)\nm.carillon(0.28, db=-29, pan=0.5)\n",
            4: "m.apparition(0.12, 0.0, db=-33)\nm.decor_descend(0.05, 0.31, 0.0, db=-30)\nm.clac(0.31, -26)\nm.glisse(%.2f, %.2f, 0.0, 0.0, db=-31)\n" % (t_zoom - T[3], t_zoom - T[3] + ZOOM)}
    for i in range(len(tampons)): sons[i + 1] += "m.tampon(%.2f, db=-24)\n" % (t_tamp[i] + 0.13 - T[i])
    if t_rappel < 1e8: sons[4] += "m.tampon(%.2f, db=-29)\n" % (t_rappel + 0.1 - T[3])
    if 'pancarte_a' in cfg:
        d_ = t_pan - T[3]
        sons[4] = sons[4].replace("m.decor_descend(0.05, 0.31, 0.0, db=-30)\nm.clac(0.31, -26)", f"m.decor_descend({d_:.2f}, {d_ + 0.26:.2f}, 0.0, db=-30)\nm.clac({d_ + 0.26:.2f}, -26)")
    code = 0
    for n in (1, 2, 3, 4):
        d = os.path.join(W, 'intro', f'p{n}'); os.makedirs(d, exist_ok=True)
        json.dump({'plan': n, 'duree': durs[n] / FPS, 'debut': T[n - 1], 'images': durs[n]}, open(os.path.join(d, 'duree.json'), 'w'))
        subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import Mix\nm = Mix(seed=%d)\n" % n
                        + sons[n] + "m.write('sfx.wav')\n", ICI], cwd=d, check=True)
        v = os.path.join(W, 'out', f'p{n}')
        subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import mux; mux(*sys.argv[2:])", ICI,
                        os.path.join(v, f'p{n}_intro.mp4'), os.path.join(d, 'sfx.wav'), os.path.join(v, f'p{n}_final.mp4'),
                        os.path.join(W, 'voix', f'p{n}.mp3')], cwd=d, check=True)
        os.makedirs(os.path.join(W, f'p{n}'), exist_ok=True)                       # duree.json du plan, lu par verifier.sh
        subprocess.run(['python3', '-I', os.path.join(ICI, 'duree.py'), W, os.path.join(W, f'p{n}'), f'p{n}'], capture_output=True, check=True)
        r = subprocess.run([os.path.join(ICI, 'verifier.sh'), os.path.join(v, f'p{n}_final.mp4')], cwd=d, capture_output=True, text=True)
        print(f'p{n} :', ' | '.join(l for l in r.stdout.splitlines() if not l.startswith('OK')) or 'verifier OK'); code |= r.returncode
    sys.exit(code)


if __name__ == '__main__':
    main()
