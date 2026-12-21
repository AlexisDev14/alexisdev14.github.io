#!/usr/bin/env python3
"""Enseignes de l'intro « 3 faits » (intro3.py) : un titre par partie, en haut à droite de sa bande, chacun avec son identité,
et la pancarte en bois « Bouge pas, on y répond ! » qui descend des cintres.

  - Titre(k, texte, style) : style « etiquette » (étiquette de prix noire, gros autocollant rouge en étoile), « marquee »
    (fronton de music-hall : ampoules qui s'allument une à une puis chassent, lettres dorées qui grésillent, couronne),
    « ruban » (ruban rouge de Noël, neige sur le dessus, houx, flocons qui tombent). .image(u) → sprite RGBA à u s de son
    apparition (entrée animée comprise) ; centre du sprite = point d'ancrage.
  - Pancarte(lignes) : planches de bois veinées, cadre, clous, lettres peintes ; .poser(img, u, sortie) dessine la pancarte,
    ses cordes et son ombre sur l'image numpy (chute, rebond sur les cordes, balancement amorti, remontée).
Essai seul : python3 enseignes.py <dossier> → planche d'images clés.
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ICI = os.path.dirname(os.path.abspath(__file__))
OR = (201, 164, 68)
S = 3   # suréchantillonnage du dessin statique


def police(nom, taille):
    return ImageFont.truetype(os.path.join(ICI, 'polices', nom), int(taille))


def ease_out_back(u, k=1.7):
    u = min(max(u, 0.0), 1.0); return 1 + (k + 1) * (u - 1) ** 3 + k * (u - 1) ** 2


def smooth(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def texte_masque(txt, f, stroke=0):
    b = f.getbbox(txt, stroke_width=stroke)
    m = Image.new('L', (b[2] - b[0] + 8, b[3] - b[1] + 8), 0)
    ImageDraw.Draw(m).text((4 - b[0], 4 - b[1]), txt, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
    return m


def degrade(w, h, haut, bas):
    a = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    arr = np.array(haut, np.float32) * (1 - a) + np.array(bas, np.float32) * a
    return Image.fromarray(np.broadcast_to(arr, (h, w, 3)).astype(np.uint8), 'RGB').convert('RGBA')


def peindre(fond, masque, couleur_ou_image, x, y):
    """Colle sur fond (RGBA) une couleur ou une image, découpée par masque (L), à x, y."""
    src = couleur_ou_image if isinstance(couleur_ou_image, Image.Image) else Image.new('RGBA', masque.size, couleur_ou_image)
    if src.size != masque.size: src = src.resize(masque.size)
    calque = Image.new('RGBA', fond.size, (0, 0, 0, 0)); calque.paste(src, (int(x), int(y)), masque)
    fond.alpha_composite(calque)


def ombre(fond, masque, x, y, dx, dy, flou, a=150, couleur=(0, 0, 0)):
    m = Image.new('L', fond.size, 0); m.paste(masque, (int(x + dx), int(y + dy)))
    m = m.filter(ImageFilter.GaussianBlur(flou)).point(lambda v: v * a // 255)
    fond.alpha_composite(Image.merge('RGBA', [Image.new('L', fond.size, c) for c in couleur] + [m]))


def reduire(im):
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def etoile(n, cx, cy, r1, r2, rot=0.0):
    return [(cx + math.cos(rot + math.pi * i / n) * (r1 if i % 2 == 0 else r2),
             cy + math.sin(rot + math.pi * i / n) * (r1 if i % 2 == 0 else r2)) for i in range(2 * n)]


def transformer(spr, echelle, angle, alpha=1.0):
    if echelle <= 0.02 or alpha <= 0.01: return None
    if abs(echelle - 1) > 1e-3: spr = spr.resize((max(2, int(spr.width * echelle)), max(2, int(spr.height * echelle))), Image.BICUBIC)
    if abs(angle) > 0.05: spr = spr.rotate(angle, Image.BICUBIC, expand=True)
    if alpha < 0.999:
        a = spr.getchannel('A').point(lambda v: int(v * alpha)); spr = spr.copy(); spr.putalpha(a)
    return spr


def coller(img, spr, cx, cy, lum=1.0, alpha=1.0, clip=None):
    """img : numpy float32 H×W×3 ; spr : RGBA centré en (cx, cy) ; lum : assombrissement de la bande porteuse."""
    if spr is None: return
    x0, y0 = int(round(cx - spr.width / 2)), int(round(cy - spr.height / 2))
    H, W = img.shape[:2]
    ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(W, x0 + spr.width), min(H, y0 + spr.height)
    if clip: ay0, ay1 = max(ay0, clip[0]), min(ay1, clip[1])          # ne pas déborder de sa bande
    if ax1 <= ax0 or ay1 <= ay0: return
    a = np.asarray(spr, np.float32)[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0]
    al = a[..., 3:4] * (alpha / 255.0)
    zone = img[ay0:ay1, ax0:ax1]
    zone[:] = zone * (1 - al) + a[..., :3] * lum * al


# ------------------------------------------------------------------------------------------------------------------ titres
class Titre:
    def __init__(self, texte, style):
        self.style = style
        getattr(self, '_prep_' + style)(texte)
        self.larg = self.base.width          # largeur hors tout (sert à caler le bord droit)

    # ---- 1. étiquette de prix « Black Friday »
    def _prep_etiquette(self, texte):
        f = police('Anton-Regular.woff', 62 * S)
        m = texte_masque(texte, f)
        n = 46 * S; mx = 22 * S; w = n + m.width + 2 * mx; h = 104 * S; pad = 40 * S
        im = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        P = lambda x, y: (x + pad, y + pad)
        corps = [P(0, h / 2), P(n, 0), P(w - 12 * S, 0), P(w, 12 * S), P(w, h - 12 * S), P(w - 12 * S, h), P(n, h)]
        mk = Image.new('L', im.size, 0); ImageDraw.Draw(mk).polygon(corps, fill=255)
        ombre(im, mk, 0, 0, 7 * S, 10 * S, 9 * S, 170)
        peindre(im, mk, degrade(im.width, im.height, (46, 46, 50), (10, 10, 12)), 0, 0)
        d = ImageDraw.Draw(im)
        inset = 9 * S                                                       # surpiqûre pointillée
        pts = [P(inset * 1.6, h / 2), P(n + inset * 0.4, inset), P(w - inset, inset), P(w - inset, h - inset), P(n + inset * 0.4, h - inset), P(inset * 1.6, h / 2)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            L = math.hypot(x1 - x0, y1 - y0); k = int(L / (9 * S))
            for i in range(0, k, 2):
                a, b = i / k, min(1, (i + 1) / k)
                d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)], fill=(150, 150, 150, 200), width=int(1.6 * S))
        hx, hy = P(n * 0.62, h / 2); r = 11 * S                              # œillet doré + trou
        d.ellipse((hx - r - 5 * S, hy - r - 5 * S, hx + r + 5 * S, hy + r + 5 * S), fill=OR + (255,))
        d.ellipse((hx - r - 2 * S, hy - r - 2 * S, hx + r + 2 * S, hy + r + 2 * S), fill=(255, 226, 140, 255))
        d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=(0, 0, 0, 0))
        d.line([(hx - r * 0.3, hy), (hx - 30 * S, hy - 18 * S), (pad - 14 * S, pad - 26 * S)], fill=(232, 220, 196, 255), width=int(3 * S), joint='curve')  # ficelle
        tx, ty = pad + n + mx, pad + (h - m.height) / 2
        ombre(im, m, tx, ty, 0, 3 * S, 2 * S, 200)
        peindre(im, m, degrade(m.width, m.height, (255, 255, 255), (214, 214, 220)), tx, ty)
        bar = Image.new('L', (m.width, int(5 * S)), 255)                     # trait rouge soldes sous le texte
        peindre(im, bar, (215, 38, 46, 255), tx, ty + m.height + 2 * S)
        self.base = reduire(im)
        # autocollant rouge en étoile « -70 % »
        R = 52 * S; pad2 = 16 * S; st = Image.new('RGBA', (2 * (R + pad2),) * 2, (0, 0, 0, 0)); c = R + pad2
        ms = Image.new('L', st.size, 0); ImageDraw.Draw(ms).polygon(etoile(14, c, c, R, R * 0.83), fill=255)
        ombre(st, ms, 0, 0, 3 * S, 5 * S, 4 * S, 160)
        peindre(st, ms, degrade(st.width, st.height, (240, 70, 60), (170, 18, 28)), 0, 0)
        ImageDraw.Draw(st).ellipse((c - R * 0.7, c - R * 0.7, c + R * 0.7, c + R * 0.7), outline=(255, 210, 200, 200), width=int(1.5 * S))
        fs = police('Anton-Regular.woff', 34 * S); mt = texte_masque('-70%', fs)
        peindre(st, mt, (255, 255, 255, 255), c - mt.width / 2, c - mt.height / 2)
        self.etoile = reduire(st)
        self.e_pos = (self.base.width / 2 - 30, -self.base.height / 2 + 34)   # coin haut droit de l'étiquette

    def _image_etiquette(self, u):
        e = ease_out_back(u / 0.32, 2.0)
        ang = -4 + (1 - e) * 28 + 1.6 * math.sin(2.1 * u) * smooth(u / 0.5)     # arrive en tournant, puis se balance au bout de sa ficelle
        out = Image.new('RGBA', (self.base.width + 90, self.base.height + 110), (0, 0, 0, 0))
        b = self.base
        if 0.3 < u < 0.85:                                                    # reflet qui traverse l'étiquette
            b = b.copy(); v = (u - 0.3) / 0.55; xx = int(-80 + v * (b.width + 160))
            g = Image.new('L', b.size, 0); ImageDraw.Draw(g).polygon([(xx, 0), (xx + 40, 0), (xx - 10, b.height), (xx - 50, b.height)], fill=110)
            g = g.filter(ImageFilter.GaussianBlur(6)); g = Image.fromarray(np.minimum(np.asarray(g), np.asarray(b.getchannel('A'))))
            peindre(b, g, (255, 255, 255, 255), 0, 0)
        out.alpha_composite(b, ((out.width - b.width) // 2, (out.height - b.height) // 2))
        es = ease_out_back((u - 0.22) / 0.25, 2.6) * (1 + 0.04 * math.sin(6.5 * u))
        if es > 0.02:
            st = transformer(self.etoile, es, -14 - 40 * (1 - min(1, (u - 0.22) / 0.25)) + 4 * math.sin(1.3 * u))
            out.alpha_composite(st, (int(out.width / 2 + self.e_pos[0] - st.width / 2), int(out.height / 2 + self.e_pos[1] - st.height / 2)))
        return transformer(out, 0.35 + 0.65 * e, ang, min(1, u / 0.08))

    # ---- 2. fronton de music-hall « Michael Jackson »
    def _prep_marquee(self, texte):
        lignes = texte.split('\n')
        f = police('Limelight-Regular.woff', 50 * S)
        ms = [texte_masque(l, f) for l in lignes]
        w = max(m.width for m in ms) + 92 * S; ecart = 4 * S
        h = sum(m.height for m in ms) + ecart * (len(ms) - 1) + 64 * S; pad = 46 * S
        im = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        bx0, by0, bx1, by1 = pad, pad, pad + w, pad + h
        mk = Image.new('L', im.size, 0); ImageDraw.Draw(mk).rounded_rectangle((bx0, by0, bx1, by1), 16 * S, fill=255)
        ombre(im, mk, 0, 0, 6 * S, 10 * S, 10 * S, 170)
        peindre(im, mk, degrade(im.width, im.height, (30, 44, 86), (9, 14, 34)), 0, 0)
        d.rounded_rectangle((bx0, by0, bx1, by1), 16 * S, outline=OR + (255,), width=int(6 * S))
        d.rounded_rectangle((bx0 + 9 * S, by0 + 9 * S, bx1 - 9 * S, by1 - 9 * S), 11 * S, outline=(255, 222, 140, 255), width=int(1.6 * S))
        d.rounded_rectangle((bx0 + 24 * S, by0 + 24 * S, bx1 - 24 * S, by1 - 24 * S), 6 * S, outline=OR + (150,), width=int(1.4 * S))
        cx = (bx0 + bx1) / 2                                                   # couronne posée sur le fronton
        cw, ch = 70 * S, 40 * S; cb = by0 + 4 * S
        cour = [(cx - cw / 2, cb), (cx - cw / 2 - 6 * S, cb - ch), (cx - cw / 4, cb - ch * 0.45), (cx, cb - ch * 1.25),
                (cx + cw / 4, cb - ch * 0.45), (cx + cw / 2 + 6 * S, cb - ch), (cx + cw / 2, cb)]
        mc = Image.new('L', im.size, 0); ImageDraw.Draw(mc).polygon(cour, fill=255)
        ombre(im, mc, 0, 0, 2 * S, 4 * S, 3 * S, 150)
        peindre(im, mc, degrade(im.width, im.height, (255, 236, 160), (176, 128, 36)), 0, 0)
        d.polygon(cour, outline=(120, 84, 20, 255), width=int(1.5 * S))
        for px, py, col in ((cx - cw / 2 - 6 * S, cb - ch, (255, 240, 200)), (cx, cb - ch * 1.25, (255, 240, 200)), (cx + cw / 2 + 6 * S, cb - ch, (255, 240, 200))):
            d.ellipse((px - 6 * S, py - 6 * S, px + 6 * S, py + 6 * S), fill=col + (255,))
        d.ellipse((cx - 7 * S, cb - 17 * S, cx + 7 * S, cb - 3 * S), fill=(200, 30, 50, 255))
        self.base = reduire(im)
        # lettres dorées (calque à part : elles grésillent à l'allumage)
        tl = Image.new('RGBA', im.size, (0, 0, 0, 0)); y = by0 + 32 * S
        for m in ms:
            x = cx - m.width / 2
            ombre(tl, m, x, y, 0, 0, 9 * S, 200, (255, 190, 60))
            ombre(tl, m, x, y, 0, 3 * S, 2 * S, 220)
            peindre(tl, m, degrade(m.width, m.height, (255, 246, 196), (214, 154, 40)), x, y)
            y += m.height + ecart
        self.lettres = reduire(tl)
        # ampoules le long du cadre
        self.ampoules = []
        x0, y0, x1, y1 = [v / S for v in (bx0 + 16 * S, by0 + 16 * S, bx1 - 16 * S, by1 - 16 * S)]
        per = 2 * ((x1 - x0) + (y1 - y0)); nb = int(per / 26); nb -= nb % 3
        for i in range(nb):
            s = per * i / nb
            if s < x1 - x0: p = (x0 + s, y0)
            elif s < (x1 - x0) + (y1 - y0): p = (x1, y0 + s - (x1 - x0))
            elif s < 2 * (x1 - x0) + (y1 - y0): p = (x1 - (s - (x1 - x0) - (y1 - y0)), y1)
            else: p = (x0, y1 - (s - 2 * (x1 - x0) - (y1 - y0)))
            self.ampoules.append(p)
        def ampoule(on):
            a = Image.new('RGBA', (40 * S, 40 * S), (0, 0, 0, 0)); c = 20 * S
            if on:
                g = Image.new('L', a.size, 0); ImageDraw.Draw(g).ellipse((c - 15 * S, c - 15 * S, c + 15 * S, c + 15 * S), fill=170)
                g = g.filter(ImageFilter.GaussianBlur(6 * S)); peindre(a, g, (255, 200, 90, 255), 0, 0)
            dd = ImageDraw.Draw(a)
            dd.ellipse((c - 6.5 * S, c - 6.5 * S, c + 6.5 * S, c + 6.5 * S), fill=((255, 247, 214) if on else (92, 78, 46)) + (255,), outline=(120, 90, 30, 255), width=S)
            if on: dd.ellipse((c - 3 * S, c - 4 * S, c, c - 1 * S), fill=(255, 255, 255, 255))
            return reduire(a)
        self.amp_on, self.amp_off = ampoule(True), ampoule(False)
        self.ox, self.oy = 0, 0

    def _image_marquee(self, u):
        out = self.base.copy()
        nb = len(self.ampoules)
        for i, (x, y) in enumerate(self.ampoules):
            allume = u > 0.12 + 0.4 * i / nb                                  # s'allument une à une, en tour de cadre…
            if allume and u > 0.6: allume = (i + int(u * 9)) % 3 != 0          # …puis chassent
            a = self.amp_on if allume else self.amp_off
            out.alpha_composite(a, (int(x - a.width / 2), int(y - a.height / 2)))
        motif = [(0.18, 0), (0.22, 1), (0.26, 0.15), (0.31, 1), (0.34, 0.4), (0.38, 1)]   # néon qui grésille avant de tenir
        al = 0.0
        for tt, v in motif:
            if u >= tt: al = v
        if al > 0:
            l = self.lettres
            if al < 1: l = l.copy(); l.putalpha(l.getchannel('A').point(lambda v: int(v * al)))
            out.alpha_composite(l)
        e = ease_out_back(u / 0.3, 1.8)
        return transformer(out, 0.55 + 0.45 * e, 3 * (1 - e) + 0.8 * math.sin(1.6 * u), min(1, u / 0.1))

    # ---- 3. ruban rouge « Père Noël »
    def _prep_ruban(self, texte):
        f = police('MountainsOfChristmas-Bold.woff', 72 * S)
        m = texte_masque(texte, f)
        w = m.width + 70 * S; h = 96 * S; q = 44 * S; pad = 50 * S
        im = Image.new('RGBA', (w + 2 * q + 2 * pad, h + 2 * pad + 30 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        x0, y0 = pad + q, pad + 26 * S; x1, y1 = x0 + w, y0 + h
        for sx, xa in ((-1, x0), (1, x1)):                                     # queues du ruban, en retrait, fourchues
            xb = xa + sx * (q + 6 * S)
            pq = [(xa - sx * 20 * S, y0 + 16 * S), (xb, y0 + 16 * S), (xb - sx * 20 * S, (y0 + y1) / 2 + 12 * S), (xb, y1 + 16 * S), (xa - sx * 20 * S, y1 + 16 * S)]
            mq = Image.new('L', im.size, 0); ImageDraw.Draw(mq).polygon(pq, fill=255)
            ombre(im, mq, 0, 0, 4 * S, 7 * S, 6 * S, 150)
            peindre(im, mq, degrade(im.width, im.height, (150, 16, 24), (92, 8, 14)), 0, 0)
            d.polygon([(xa, y1), (xa - sx * 20 * S, y1 + 16 * S), (xa - sx * 20 * S, y1)], fill=(60, 4, 8, 255))
        mk = Image.new('L', im.size, 0); ImageDraw.Draw(mk).rectangle((x0, y0, x1, y1), fill=255)
        ombre(im, mk, 0, 0, 5 * S, 9 * S, 8 * S, 170)
        peindre(im, mk, degrade(im.width, im.height, (226, 44, 44), (140, 12, 20)), 0, 0)
        for yy in (y0 + 9 * S, y1 - 9 * S):                                    # galons dorés
            d.line([(x0 + 6 * S, yy), (x1 - 6 * S, yy)], fill=OR + (255,), width=int(2.5 * S))
        tx, ty = (x0 + x1) / 2 - m.width / 2, (y0 + y1) / 2 - m.height / 2 + 4 * S
        ombre(im, m, tx, ty, 0, 4 * S, 2 * S, 210, (70, 0, 6))
        peindre(im, m, degrade(m.width, m.height, (255, 255, 255), (232, 236, 244)), tx, ty)
        rnd = np.random.default_rng(7)                                          # neige posée sur le dessus, qui coule un peu
        neige = Image.new('L', im.size, 0); dn = ImageDraw.Draw(neige)
        x = x0 - 10 * S
        while x < x1 + 10 * S:
            r = rnd.uniform(9, 17) * S; dn.ellipse((x - r, y0 - r * 0.75, x + r, y0 + r * 0.55), fill=255); x += r * 1.1
        for _ in range(5):
            xx = rnd.uniform(x0 + 20 * S, x1 - 20 * S); L = rnd.uniform(10, 22) * S
            dn.rounded_rectangle((xx - 5 * S, y0, xx + 5 * S, y0 + L), 5 * S, fill=255)
        ombre(im, neige, 0, 0, 0, 4 * S, 4 * S, 110, (60, 0, 10))
        peindre(im, neige, degrade(im.width, im.height, (255, 255, 255), (206, 222, 240)), 0, 0)
        hx, hy = x0 + 8 * S, y0 - 4 * S                                         # houx : deux feuilles et trois baies
        for ang in (-35, 25):
            a = math.radians(ang); pts = []
            for i in range(9):
                t = i / 8; rr = 34 * S * t; dev = (7 if i % 2 else 12) * S * math.sin(math.pi * t)
                pts.append((hx + math.cos(a) * rr - math.sin(a) * dev, hy - math.sin(a) * rr * 0.6 - math.cos(a) * dev * 0.6 - 8 * S))
            for i in range(8, -1, -1):
                t = i / 8; rr = 34 * S * t; dev = (7 if i % 2 else 12) * S * math.sin(math.pi * t)
                pts.append((hx + math.cos(a) * rr + math.sin(a) * dev, hy - math.sin(a) * rr * 0.6 + math.cos(a) * dev * 0.6 - 8 * S))
            d.polygon(pts, fill=(34, 110, 52, 255), outline=(14, 60, 26, 255))
        for bx, by in ((0, 0), (11, -5), (6, 9)):
            d.ellipse((hx + bx * S - 7 * S, hy + by * S - 7 * S - 6 * S, hx + bx * S + 7 * S, hy + by * S + 7 * S - 6 * S), fill=(214, 26, 36, 255), outline=(110, 0, 10, 255), width=S)
            d.ellipse((hx + bx * S - 3 * S, hy + by * S - 10 * S, hx + bx * S, hy + by * S - 7 * S), fill=(255, 200, 200, 255))
        self.base = reduire(im)
        self.flocons = [(rnd.uniform(0, 1), rnd.uniform(0, 1), rnd.uniform(1.6, 3.4), rnd.uniform(0.25, 0.45)) for _ in range(22)]

    def _image_ruban(self, u):
        out = Image.new('RGBA', (self.base.width + 40, self.base.height + 90), (0, 0, 0, 0))
        out.alpha_composite(self.base, (20, 70))
        d = ImageDraw.Draw(out)
        for fx, fy, r, v in self.flocons:                                       # flocons qui tombent autour du ruban
            y = ((fy + u * v) % 1.0) * out.height; x = fx * out.width + 6 * math.sin(3 * u + fx * 9)
            a = int(230 * min(1, u / 0.3) * min(1, (1 - y / out.height) * 3))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a))
        k = (u - 0.0) / 0.34                                                    # tombe d'en haut, rebondit, se balance puis s'arrête
        dy = -160 * (1 - ease_out_back(k, 2.2))
        ang = 7 * math.exp(-3.2 * u) * math.sin(9 * u) if u > 0.2 else 0
        spr = transformer(out, 1.0, ang, min(1, u / 0.08))
        self.dy = dy
        return spr

    # ---- 4 à 6. panneaux simples, un par univers : « plaque » (laiton gravé vissé), « diner » (enseigne de restaurant rouge
    #      à ampoules), « concert » (affiche de concert, disque vinyle qui tourne derrière)
    PANNEAUX = {   # police, corps, dégradé du fond, contour, dégradé des lettres, ombre des lettres
        'plaque': ('Limelight-Regular.woff', 54, ((244, 214, 132), (164, 118, 42)), (92, 62, 18), ((74, 46, 12), (44, 26, 6)), (255, 240, 190)),
        'diner': ('Rye-Regular.woff', 56, ((214, 44, 38), (138, 14, 20)), (255, 214, 96), ((255, 248, 222), (255, 214, 96)), (70, 4, 8)),
        'concert': ('Anton-Regular.woff', 62, ((250, 236, 204), (226, 200, 150)), (26, 24, 30), ((196, 40, 40), (120, 16, 24)), (255, 252, 240)),
    }

    def _prep_panneau(self, texte):
        nom, corps, (h0, b0), bord, (h1, b1), omb = self.PANNEAUX[self.style]
        lignes = texte.split('\n'); f = police(nom, corps * S); ms = [texte_masque(l, f) for l in lignes]
        ec = 12 * S; w = max(m.width for m in ms) + 72 * S; h = sum(m.height for m in ms) + ec * (len(ms) - 1) + 54 * S; pad = 44 * S
        im = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); box = (pad, pad, pad + w, pad + h)
        ray = {'plaque': 8, 'diner': 30, 'concert': 3}[self.style] * S
        mk = Image.new('L', im.size, 0); ImageDraw.Draw(mk).rounded_rectangle(box, ray, fill=255)
        ombre(im, mk, 0, 0, 5 * S, 9 * S, 9 * S, 175)
        peindre(im, mk, degrade(im.width, im.height, h0, b0), 0, 0)
        if self.style == 'plaque':                                                # laiton brossé
            a = np.asarray(im, np.float32).copy(); n = np.random.default_rng(5).normal(0, 7, (im.height, 1))
            a[..., :3] += n[..., None] * (np.asarray(mk)[..., None] > 0); im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(box, ray, outline=bord + (255,), width=5 * S)
        d.rounded_rectangle((pad + 11 * S, pad + 11 * S, pad + w - 11 * S, pad + h - 11 * S), max(2, ray - 9 * S), outline=bord + (190,), width=int(1.6 * S))
        if self.style == 'plaque':
            for x in (pad + 21 * S, pad + w - 21 * S):
                for y in (pad + 21 * S, pad + h - 21 * S):
                    d.ellipse((x - 6 * S, y - 6 * S, x + 6 * S, y + 6 * S), fill=(120, 84, 30, 255), outline=(60, 38, 10, 255), width=S)
                    d.line([(x - 4 * S, y - 3 * S), (x + 4 * S, y + 3 * S)], fill=(50, 30, 8, 255), width=int(1.6 * S))
        y = pad + 27 * S
        for m in ms:
            x = pad + (w - m.width) / 2
            ombre(im, m, x, y, 0, 2 * S, 1.2 * S, 230, omb)
            peindre(im, m, degrade(m.width, m.height, h1, b1), x, y); y += m.height + ec
        self.base = reduire(im)
        self.points = []
        if self.style == 'diner':
            W2, H2, p = self.base.width, self.base.height, pad / S
            nx = max(4, int((W2 - 2 * p) / 34))
            for i in range(nx + 1):
                xx = p + 14 + (W2 - 2 * p - 28) * i / nx; self.points += [(xx, p - 2), (xx, H2 - p + 2)]
        if self.style == 'concert':
            R = 86 * S; v = Image.new('RGBA', (2 * R, 2 * R), (0, 0, 0, 0)); dv = ImageDraw.Draw(v)
            dv.ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=(16, 16, 20, 255))
            for r in range(int(R * 0.42), int(R * 0.96), 5 * S): dv.ellipse((R - r, R - r, R + r, R + r), outline=(48, 48, 56, 255), width=S)
            dv.ellipse((R * 0.62, R * 0.62, R * 1.38, R * 1.38), fill=(196, 40, 40, 255)); dv.ellipse((R * 0.94, R * 0.94, R * 1.06, R * 1.06), fill=(240, 230, 210, 255))
            for a0 in (20, 200): dv.pieslice((8 * S, 8 * S, 2 * R - 8 * S, 2 * R - 8 * S), a0, a0 + 16, fill=(90, 90, 104, 90))
            dv.ellipse((R * 0.62, R * 0.62, R * 1.38, R * 1.38), fill=(196, 40, 40, 255)); dv.rectangle((R * 0.98, R * 0.66, R * 1.02, R * 0.84), fill=(255, 230, 190, 255))
            self.vinyle = reduire(v)

    _prep_plaque = _prep_diner = _prep_concert = _prep_panneau

    def _image_panneau(self, u):
        mx = 70 if self.style == 'concert' else 0
        out = Image.new('RGBA', (self.base.width + mx, self.base.height + 40), (0, 0, 0, 0)); e = ease_out_back(u / 0.34, 1.5)
        if mx:                                                                    # le vinyle sort de derrière l'affiche, à gauche
            v = self.vinyle.rotate(-120 * u, Image.BICUBIC); k = smooth((u - 0.2) / 0.4)
            out.alpha_composite(v, (int(mx + 52 - 92 * k), int(out.height / 2 - v.height / 2)))
        b = self.base
        c = (u - 0.35) / 0.6
        if self.style != 'concert' and 0 < c < 1:                                 # reflet
            b = b.copy(); xx = int(-80 + c * (b.width + 160)); g = Image.new('L', b.size, 0)
            ImageDraw.Draw(g).polygon([(xx, 0), (xx + 46, 0), (xx - 14, b.height), (xx - 60, b.height)], fill=70)
            g = g.filter(ImageFilter.GaussianBlur(7)); g = Image.fromarray(np.minimum(np.asarray(g), np.asarray(b.getchannel('A')) // 2))
            peindre(b, g, (255, 255, 255, 255), 0, 0)
        out.alpha_composite(b, (mx, 20)); d = ImageDraw.Draw(out)
        for i, (x, y) in enumerate(self.points):
            on = u > 0.25 + 0.012 * i and (i // 2 + int(u * 7)) % 3 != 0
            if on: d.ellipse((x - 9, y + 11, x + 9, y + 29), fill=(255, 196, 80, 90))
            d.ellipse((x - 5, y + 15, x + 5, y + 25), fill=((255, 244, 200) if on else (120, 74, 30)) + (255,))
        return transformer(out, 0.5 + 0.5 * e, -3 + 7 * (1 - e) + 0.9 * math.sin(1.7 * u), min(1, u / 0.08))

    _image_plaque = _image_diner = _image_concert = _image_panneau

    def image(self, u):
        self.dy = 0
        return getattr(self, '_image_' + self.style)(u)


class Tampon:
    """Gros coup de tampon encreur rouge (le verdict de l'intro : « REFUSÉE »). .poser(img, u, cx, cy, lum) : u = s depuis le mot ;
    il tombe de 2,4× à sa taille en 0,13 s, s'écrase, puis reste ; .choc(u) = secousse de la bande (px)."""
    def __init__(self, texte, angle=-8, taille=120, larg_max=640):
        f = police('Anton-Regular.woff', taille * S); m = texte_masque(texte, f)
        w, h = m.width + 76 * S, m.height + 62 * S; pad = 26 * S
        mk = Image.new('L', (w + 2 * pad, h + 2 * pad), 0); d = ImageDraw.Draw(mk)
        d.rounded_rectangle((pad, pad, pad + w, pad + h), 16 * S, outline=255, width=11 * S)
        d.rounded_rectangle((pad + 17 * S, pad + 17 * S, pad + w - 17 * S, pad + h - 17 * S), 8 * S, outline=255, width=3 * S)
        mk.paste(m, (pad + 38 * S, pad + 31 * S), m)
        rnd = np.random.default_rng(len(texte))                                   # encre inégale : grain fin et manques
        g = Image.fromarray((rnd.random((mk.height // (3 * S), mk.width // (3 * S))) * 255).astype(np.uint8)).resize(mk.size, Image.BICUBIC)
        g2 = Image.fromarray((rnd.random((6, 14)) * 255).astype(np.uint8)).resize(mk.size, Image.BICUBIC)
        n = np.asarray(g, np.float32) / 255 * 0.55 + np.asarray(g2, np.float32) / 255 * 0.45
        encre = np.asarray(mk, np.float32) * np.clip((n - 0.17) / 0.12, 0.25, 1)
        halo = mk.filter(ImageFilter.MaxFilter(4 * S + 1)).filter(ImageFilter.GaussianBlur(2 * S))
        im = Image.new('RGBA', mk.size, (0, 0, 0, 0))
        fond = Image.new('L', mk.size, 0); ImageDraw.Draw(fond).rounded_rectangle((pad, pad, pad + w, pad + h), 16 * S, fill=250)
        peindre(im, fond, (250, 240, 218, 255), 0, 0)                             # papier crème : lisible sur tout décor
        ombre(im, halo, 0, 0, 0, 0, 2 * S, 60, (120, 0, 0))
        peindre(im, Image.fromarray(encre.astype(np.uint8)), (200, 22, 30, 255), 0, 0)
        im = reduire(im)
        if im.width > larg_max: im = im.resize((larg_max, int(im.height * larg_max / im.width)), Image.LANCZOS)
        self.base, self.angle = im, angle
        self.omb = Image.merge('RGBA', [Image.new('L', im.size, 0)] * 3 + [im.getchannel('A').filter(ImageFilter.GaussianBlur(7)).point(lambda v: v * 150 // 255)])

    def choc(self, u):
        v = u - 0.13
        return 0.0 if v < 0 or v > 0.45 else 15 * math.exp(-9 * v) * math.cos(52 * v)

    def poser(self, img, u, cx, cy, lum=1.0, clip=None, bis=None, alpha=1.0):
        """bis : s depuis un second coup (rappel : gonfle de 12 % puis revient)."""
        if u < 0: return
        q = u / 0.13
        k = 2.4 - 1.4 * q ** 2 if q < 1 else 1 - 0.07 * math.exp(-16 * (u - 0.13)) * math.cos(30 * (u - 0.13))
        if bis is not None and 0 <= bis < 0.5: k *= 1 + 0.12 * math.sin(math.pi * min(1, bis / 0.32))
        al = min(1, 0.25 + q) * alpha; ech = 6 + 30 * max(0, 1 - q)
        coller(img, transformer(self.omb, k, self.angle), cx + ech * 0.7, cy + ech, 1.0, al, clip)
        coller(img, transformer(self.base, k, self.angle), cx, cy, lum, al, clip)


# ------------------------------------------------------------------------------------------------------------------ pancarte
class Pancarte:
    def __init__(self, lignes, largeur=840, hauteur=320):
        w, h = largeur * S, hauteur * S; pad = 30 * S
        im = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        rnd = np.random.default_rng(3)
        # planches : bois veiné procédural
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nbp = 3; ph = h / nbp; bois = np.zeros((h, w, 3), np.float32)
        teintes = [(150, 98, 52), (138, 88, 46), (158, 104, 56)]
        for p in range(nbp):
            sl = slice(int(p * ph), int((p + 1) * ph)); yl = yy[sl] - p * ph; xl = xx[sl]
            f1, f2, ph1 = rnd.uniform(0.010, 0.016) / S, rnd.uniform(0.002, 0.004) / S, rnd.uniform(0, 6)
            veine = np.sin((yl * f1 * 9 + np.sin(xl * f2 + ph1) * 2.4 + np.sin(xl * f2 * 3.1 + ph1 * 2) * 0.8) * 3.0)
            fin = np.sin(yl * 0.35 / S + np.sin(xl * 0.004 / S + p) * 3)
            v = 1 + 0.09 * veine + 0.04 * fin
            for _ in range(2):                                                     # nœuds
                kx, ky = rnd.uniform(0.1, 0.9) * w, rnd.uniform(0.25, 0.75) * ph; rr = rnd.uniform(10, 18) * S
                dist = np.sqrt(((xl - kx) / 1.8) ** 2 + (yl - ky) ** 2)
                v *= 1 - 0.28 * np.exp(-(dist / rr) ** 2) * (0.6 + 0.4 * np.sin(dist / (2.2 * S)))
            ombrage = 1 - 0.22 * (np.exp(-yl / (8 * S)) * 0 + np.exp(-(ph - yl) / (7 * S)))   # bas de planche plus sombre
            haut = 1 + 0.12 * np.exp(-yl / (5 * S))                                            # arête éclairée
            bois[sl] = np.array(teintes[p], np.float32) * (v * ombrage * haut)[..., None]
        vign = 1 - 0.25 * ((np.abs(xx / w - 0.5) * 2) ** 3)
        bois *= vign[..., None]
        corps = Image.fromarray(np.clip(bois, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
        mk = Image.new('L', im.size, 0); ImageDraw.Draw(mk).rounded_rectangle((pad, pad, pad + w, pad + h), 10 * S, fill=255)
        ombre(im, mk, 0, 0, 0, 6 * S, 6 * S, 160)
        im.paste(corps, (pad, pad), mk.crop((pad, pad, pad + w, pad + h)))
        d = ImageDraw.Draw(im)
        for p in range(1, nbp):                                                      # joints entre planches
            y = pad + p * ph; d.line([(pad + 4 * S, y), (pad + w - 4 * S, y)], fill=(52, 30, 14, 255), width=int(3 * S))
            d.line([(pad + 4 * S, y + 3 * S), (pad + w - 4 * S, y + 3 * S)], fill=(196, 146, 92, 120), width=int(1.2 * S))
        c = 22 * S                                                                    # cadre : baguettes plus sombres
        for (a, b) in (((pad, pad), (pad + w, pad + c)), ((pad, pad + h - c), (pad + w, pad + h)), ((pad, pad), (pad + c, pad + h)), ((pad + w - c, pad), (pad + w, pad + h))):
            d.rectangle((a, b), fill=(84, 50, 24, 235))
        d.rounded_rectangle((pad, pad, pad + w, pad + h), 10 * S, outline=(40, 22, 10, 255), width=int(3 * S))
        d.rectangle((pad + c, pad + c, pad + w - c, pad + h - c), outline=(40, 22, 10, 200), width=int(2 * S))
        d.line([(pad + c, pad + c + 2 * S), (pad + w - c, pad + c + 2 * S)], fill=(0, 0, 0, 70), width=int(3 * S))
        d.line([(pad + 4 * S, pad + 3 * S), (pad + w - 4 * S, pad + 3 * S)], fill=(214, 160, 100, 160), width=int(1.5 * S))
        for x in (pad + c / 2, pad + w - c / 2):                                       # clous
            for y in (pad + c / 2, pad + h - c / 2):
                d.ellipse((x - 6 * S, y - 6 * S, x + 6 * S, y + 6 * S), fill=(120, 116, 110, 255), outline=(40, 36, 32, 255), width=S)
                d.ellipse((x - 3 * S, y - 4 * S, x, y - 1 * S), fill=(230, 226, 214, 255))
        self.anneaux = [(pad + 150 * S, pad + 4 * S), (pad + w - 150 * S, pad + 4 * S)]
        for x, y in self.anneaux:                                                     # pitons dorés des cordes
            d.ellipse((x - 13 * S, y - 26 * S, x + 13 * S, y), outline=OR + (255,), width=int(5 * S))
            d.ellipse((x - 9 * S, y - 3 * S, x + 9 * S, y + 7 * S), fill=(110, 84, 30, 255))
        # lettres peintes
        f = police('Rye-Regular.woff', 92 * S)
        ms = [texte_masque(l, f) for l in lignes]
        ecart = 14 * S; th = sum(m.height for m in ms) + ecart * (len(ms) - 1); y = pad + (h - th) / 2 + 4 * S
        for i, m in enumerate(ms):
            if m.width > w - 2 * c - 40 * S:
                m = m.resize((int(w - 2 * c - 40 * S), m.height), Image.LANCZOS)
            x = pad + (w - m.width) / 2
            ombre(im, m, x, y, 0, 0, 3 * S, 255, (44, 22, 8))                           # liseré sombre
            ombre(im, m, x, y, 3 * S, 6 * S, 3 * S, 200, (30, 14, 4))
            haut, bas = ((255, 244, 210), (238, 206, 140)) if i == 0 else ((255, 226, 130), (214, 150, 40))
            peindre(im, m, degrade(m.width, m.height, haut, bas), x, y)
            y += m.height + ecart
        self.base = reduire(im)
        self.anneaux = [(x / S, y / S - 20) for x, y in self.anneaux]

    def poser(self, img, u, sortie, cx=540, cy=1010, partie='tout', douce=False):
        """u : s depuis le début de la chute ; sortie : s depuis le début de la remontée (< 0 : pas encore).
        partie : 'fond' (ombre + cordes, à dessiner sous les titres), 'corps' (la pancarte) ou 'tout'."""
        if u < 0: return None
        if douce:                                                                 # descendue à la main, sans chute ni rebond
            T = 0.6; e = 1 - (1 - min(u / T, 1.0)) ** 3
            y = cy - (cy + 440) * (1 - e)
            v = max(0.0, u - T * 0.5); ang = 1.4 * math.exp(-1.6 * v) * math.sin(4.0 * v)
            if sortie > 0: y -= (cy + 460) * smooth(sortie / 0.5)
        else:
            T = 0.26
            if u < T: y = cy - (cy + 400) * (1 - (u / T) ** 2)                   # chute libre depuis les cintres
            else:
                v = u - T; y = cy + 30 * math.exp(-7 * v) * math.sin(16 * v)      # rebond sur les cordes
            ang = 0.0 if u < T else 3.2 * math.exp(-2.6 * (u - T)) * math.sin(8.5 * (u - T) + 0.6)
            if sortie > 0: y -= (cy + 420) * smooth(sortie / 0.34) ** 1.4
        spr = self.base.rotate(ang, Image.BICUBIC, expand=True)
        if partie == 'corps': coller(img, spr, cx, y); return y, ang
        # ombre portée sur les bandes
        a = np.asarray(spr.getchannel('A').filter(ImageFilter.GaussianBlur(14)), np.float32) / 255 * 0.55
        H, W = img.shape[:2]; x0 = int(cx - spr.width / 2 + 20); y0 = int(y - spr.height / 2 + 30)
        ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(W, x0 + spr.width), min(H, y0 + spr.height)
        if ax1 > ax0 and ay1 > ay0:
            img[ay0:ay1, ax0:ax1] *= 1 - a[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0, None]
        # cordes : des cintres (hors champ) aux pitons, tournés avec la pancarte
        calque = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(calque)
        r = math.radians(-ang); bcx, bcy = self.base.width / 2, self.base.height / 2
        for k, (px, py) in enumerate(self.anneaux):
            ox, oy = px - bcx, py - bcy
            ex, ey = cx + ox * math.cos(r) - oy * math.sin(r), y + ox * math.sin(r) + oy * math.cos(r)
            sx, sy = cx, y - 1240                                                 # les deux cordes montent en V vers un crochet unique
            d.line([(sx, sy), (ex, ey)], fill=(70, 50, 30, 255), width=7)
            n = int(max(1, math.hypot(ex - sx, ey - sy) / 14))
            for i in range(n):                                                    # torsade de la corde
                t0 = i / n; t1 = (i + 0.5) / n
                d.line([(sx + (ex - sx) * t0 - 2, sy + (ey - sy) * t0), (sx + (ex - sx) * t1 + 2, sy + (ey - sy) * t1)], fill=(176, 140, 92, 255), width=3)
        coller(img, calque, W / 2, H / 2)
        if partie == 'tout': coller(img, spr, cx, y)
        return y, ang


if __name__ == '__main__':
    # essai : planche de rendus clés sur fond gris-bleu
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    titres = [Titre('BLACK FRIDAY', 'etiquette'), Titre('MICHAEL\nJACKSON', 'marquee'), Titre('PÈRE NOËL', 'ruban')]
    pan = Pancarte(['BOUGE PAS,', 'ON Y RÉPOND !'])
    vues = []
    for u in (0.05, 0.15, 0.25, 0.4, 0.7, 1.2):
        img = np.zeros((1920, 1080, 3), np.float32); img[:] = (60, 70, 90)
        for k, t in enumerate(titres):
            spr = t.image(u); coller(img, spr, 850, 110 + 640 * k + t.dy)
        pan.poser(img, u, -1)
        vues.append(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((360, 640)))
    pl = Image.new('RGB', (360 * len(vues), 640))
    for i, v in enumerate(vues): pl.paste(v, (360 * i, 0))
    pl.save(os.path.join(out, 'enseignes.png'))
    big = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)); big.save(os.path.join(out, 'enseignes_fin.png'))
