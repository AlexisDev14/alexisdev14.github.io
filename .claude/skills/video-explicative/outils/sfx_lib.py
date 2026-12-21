# Bruitages du théâtre de marionnettes : bibliothèque CC0 (dossier sons/, voir sons/LICENCES.md) + synthèse.
# Usage dans le mixage.py d'un plan :
#   import sys; sys.path.insert(0, '<outils>'); from sfx_lib import Mix, events
#   E = events('timeline.js'); m = Mix(mots=[(4.3, 4.9), ...])   # mots-clés de la voix à laisser libres
#   m.rideau_ouvre(E['rideau0'], E['rideau1']); m.decor_monte(1.6, 2.85, poids='lourd'); m.apparition(4.4)
#   m.write('sfx.wav')
# Tous les niveaux sont des crêtes en dBFS. Les préréglages sont calibrés pour rester SOUS la voix off :
# un bruitage « principal » ≈ −28, un détail ≈ −34 à −40. Plafond global −24 dBFS (jamais plus fort).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # numpy est fourni à côté (utile sous python3 -I)
try:
    import numpy as np
except ImportError:  # python3 sans numpy (routines) : relance la même commande avec le python3 système, qui l'a
    import os as _o, sys as _s
    if _o.environ.get('CLARK_PY_RELANCE') or not _o.path.exists('/usr/bin/python3'): raise
    _o.environ['CLARK_PY_RELANCE'] = '1'
    _o.execv('/usr/bin/python3', ['/usr/bin/python3'] + list(getattr(_s, 'orig_argv', [_s.executable] + _s.argv))[1:])
import wave, subprocess, re

SR, DUR, DEBUT = 48000, 10.0, None
# Durée du plan = durée de sa voix (duree.json, écrit par construire.sh dans le dossier du plan, d'après <video>/durees.json) ;
# DEBUT = instant global du début du plan (somme des durées des plans précédents), pour la conduite du rideau.
if os.path.exists('duree.json'):
    import json as _j
    _d = _j.load(open('duree.json')); DUR, DEBUT = float(_d['duree']), float(_d['debut'])
N = int(round(SR * DUR))
SONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sons')
PLAFOND = -24.0


class Mix:
    def __init__(self, sons=SONS, seed=1, mots=()):
        self.dir = sons
        self.buf = np.zeros((N, 2))
        self.rng = np.random.default_rng(seed)
        self.mots = list(mots)          # [(t0, t1)] mots-clés de la voix : aucun bruitage marqué dessus
        self.cache = {}
        self.log = []

    # ------------------------------------------------------------ bas niveau
    def load(self, nom, af=None):
        """Charge sons/<nom>.mp3 (48 kHz stéréo), avec un filtre ffmpeg optionnel (ex. 'lowpass=f=2000')."""
        k = (nom, af)
        if k not in self.cache:
            cmd = ['ffmpeg', '-loglevel', 'error', '-i', os.path.join(self.dir, nom + '.mp3')]
            if af: cmd += ['-af', af]
            raw = subprocess.run(cmd + ['-ar', str(SR), '-ac', '2', '-f', 's16le', '-'], capture_output=True, check=True).stdout
            self.cache[k] = np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(float) / 32768
        return self.cache[k]

    def _put(self, st, at, label):
        i0 = int(round(at * SR))
        if i0 < 0: st = st[-i0:]; i0 = 0
        i1 = min(N, i0 + len(st))
        if i1 > i0: self.buf[i0:i1] += st[:i1 - i0]
        self.log.append((round(at, 2), label))

    @staticmethod
    def _pan(x, pan):
        return np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.41

    def place(self, nom, at, db, pan=0.0, start=0.0, end=None, af=None, rate=1.0, fin=0.004, fout=0.08, label=None):
        """Pose un échantillon (crête = db) à l'instant at. rate < 1 = plus grave et plus lent."""
        if rate != 1.0:
            af = ((af + ',') if af else '') + f'asetrate={int(SR * rate)},aresample={SR}'
        src = self.load(nom, af)
        seg = src[int(start * SR):int(end * SR) if end else None].mean(1)
        if not len(seg): return
        seg = seg / (np.abs(seg).max() + 1e-9) * 10 ** (db / 20)
        n = len(seg); env = np.ones(n); fi, fo = min(n, int(fin * SR)), min(n, int(fout * SR))
        if fi: env[:fi] = np.linspace(0, 1, fi)
        if fo: env[-fo:] *= np.linspace(1, 0, fo)
        self._put(self._pan(seg * env, pan), at, label or nom)

    def add(self, sig, at, db, pan=0.0, label='synth'):
        sig = sig / (np.abs(sig).max() + 1e-9) * 10 ** (db / 20)
        self._put(self._pan(sig, pan), at, label)

    def bandpass(self, x, lo, hi):
        X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
        g = np.clip((f - lo * 0.7) / (lo * 0.3 + 1e-9), 0, 1) * np.clip((hi * 1.4 - f) / (hi * 0.4), 0, 1)
        return np.fft.irfft(X * g, len(x))

    # ------------------------------------------------------------ synthèse (matières du théâtre)
    def swish(self, t0, t1, db, pan=0.0, lo=250, hi=2600, forme=1.4, label='frottement'):
        """Frottement de tissu / de carton : bruit filtré, enveloppe en cloche, grain irrégulier."""
        n = max(1, int((t1 - t0) * SR)); d = np.arange(n) / n
        x = self.bandpass(self.rng.standard_normal(n), lo, hi)
        grain = np.clip(0.7 + 0.3 * np.abs(self.bandpass(self.rng.standard_normal(n), 3, 18)) / 0.05, 0, 1.6)
        self.add(x * np.sin(np.pi * d) ** forme * grain, t0, db, pan, label)

    def rings(self, t0, t1, db, pan=0.0, n=9, label='anneaux de tringle'):
        """Anneaux de laiton qui roulent sur la tringle : cliquetis métalliques irréguliers."""
        out = np.zeros(int((t1 - t0 + 0.2) * SR)); L = int(0.05 * SR); tt = np.arange(L) / SR
        for k in range(n):
            f0 = self.rng.uniform(2100, 3300)
            cl = sum(a * np.sin(2 * np.pi * f0 * r * tt) for r, a in [(1, 1), (1.51, 0.5), (2.37, 0.3)]) * np.exp(-tt / 0.012)
            i0 = max(0, int((k / n * (t1 - t0) + self.rng.uniform(-0.03, 0.03)) * SR))
            out[i0:i0 + L] += cl[:len(out) - i0] * self.rng.uniform(0.4, 1)
        self.add(out, t0, db, pan, label)

    def creak(self, t0, t1, db, f0=520, pan=0.0, rate=32, label='poulie'):
        """Poulie / corde qui grince : impulsions de frottement (stick-slip) résonantes."""
        n = max(1, int((t1 - t0) * SR)); out = np.zeros(n)
        L = int(0.03 * SR); tt = np.arange(L) / SR; t = 0.0
        while t < t1 - t0:
            f = f0 * (1 + 0.12 * np.sin(2 * np.pi * 1.3 * t)) * self.rng.uniform(0.97, 1.03)
            g = sum(a * np.sin(2 * np.pi * f * r * tt) for r, a in [(1, 1), (2, 0.45), (3.1, 0.25)]) * np.exp(-tt / 0.008)
            i0 = int(t * SR); i1 = min(n, i0 + L); out[i0:i1] += g[:i1 - i0] * self.rng.uniform(0.5, 1)
            t += 1 / (rate * self.rng.uniform(0.8, 1.25))
        d = np.arange(n) / n
        out *= np.minimum(1, d / 0.08) * np.minimum(1, (1 - d) / 0.15) * (0.6 + 0.4 * np.sin(np.pi * d * 3) ** 2)
        self.add(out, t0, db, pan, label)

    def clac(self, at, db, pan=0.0, f=900, label='clac de bois'):
        """Petit claquement sec de marionnette en bois."""
        L = int(0.06 * SR); tt = np.arange(L) / SR
        x = self.bandpass(self.rng.standard_normal(L * 4), 1200, 5000)[:L] * np.exp(-tt / 0.006) + 0.8 * np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.018)
        self.add(x * np.minimum(1, tt / 0.0008), at, db, pan, label)

    def tampon(self, at, db=-24, pan=0.0):
        """Gros coup de tampon encreur : choc grave du manche, claquement de bois, papier écrasé."""
        t = np.arange(int(0.30 * SR)) / SR
        f = 48 + 90 * np.exp(-t / 0.025); g = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.075)
        b = self.bandpass(self.rng.standard_normal(len(t)), 180, 2400) * np.exp(-t / 0.018)
        self.add(g + 0.55 * b / (np.abs(b).max() + 1e-9), at, db, pan, 'coup de tampon')

    def note(self, at, f, db=-30, pan=0.0):
        """Note de célesta (coches de la fin : trois notes montantes)."""
        t = np.arange(int(1.3 * SR)) / SR
        s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / d) for r, a, d in ((1, 1, .42), (2, .35, .25), (4.02, .22, .1), (6.8, .08, .05)))
        self.add(s * np.minimum(1, t / 0.002), at, db, pan, 'note de célesta')

    def carillon(self, at, db=-34, pan=0.0, notes=(1318.5, 1975.5)):
        """Petit carillon (boîte à musique) : réservé à un « ding » de satisfaction, après le mot."""
        L = int(1.2 * SR); tt = np.arange(L) / SR; x = np.zeros(L)
        for k, f in enumerate(notes):
            i0 = int(k * 0.11 * SR); e = np.exp(-tt[:L - i0] / 0.35)
            x[i0:] += (np.sin(2 * np.pi * f * tt[:L - i0]) + 0.3 * np.sin(2 * np.pi * 2.76 * f * tt[:L - i0]) * np.exp(-tt[:L - i0] / 0.08)) * e
        self.add(x, at, db, pan, 'carillon')

    def murmure(self, *a, **k):
        """INTERDIT : aucun son qui ressemble à une voix humaine (murmure, brouhaha, foule qui parle, voix ralentie) :
        il brouillerait la voix off. Une foule visible se rend par des pas, un piétinement, des objets."""
        raise ValueError('murmure interdit : aucun son de voix humaine sous la voix off (foule = pas, piétinement, objets)')

    def applaudissements(self, t0, t1, db=-36, n_people=30):
        """Applaudissements polis (impulsions filtrées) — seulement s'ils sont visibles à l'image."""
        out = np.zeros(int((t1 - t0 + 0.3) * SR))
        for _ in range(n_people):
            rate = self.rng.uniform(3.2, 5.0); lo = self.rng.uniform(700, 1500)
            L = int(0.1 * SR); tt = np.arange(L) / SR
            cl = self.bandpass(self.rng.standard_normal(L * 4), lo, lo * 2.8)[:L] * np.minimum(1, tt / 0.001) * np.exp(-tt / self.rng.uniform(0.012, 0.03))
            t = self.rng.uniform(0, 0.4)
            while t < t1 - t0 - self.rng.uniform(0, 0.4):
                i0 = int(t * SR); i1 = min(len(out), i0 + L); out[i0:i1] += cl[:i1 - i0] * self.rng.uniform(0.5, 1)
                t += 1 / rate * self.rng.uniform(0.85, 1.15)
        d = np.arange(len(out)) / SR
        out *= np.minimum(1, d / 0.3) * np.minimum(1, np.maximum(0, (t1 - t0 - d)) / 0.6)
        self.add(out, t0, db, 0.0, 'applaudissements')

    # ------------------------------------------------------------ PRÉRÉGLAGES (à utiliser en priorité)
    def rideau_ouvre(self, t0, t1, db=-28):
        """Le rideau de velours s'ouvre (deux pans qui glissent vers les côtés) :
        velours grave et lent sur chaque pan, anneaux de laiton sur la tringle, le tissu se pose à la fin."""
        d = t1 - t0
        for pan, dl in ((-0.55, 0.0), (0.55, 0.04)):
            self.place('velours', t0 + dl, db - 1, pan, rate=0.72, af='lowpass=f=3200', fin=0.12, fout=0.35, label='rideau (velours)')
            self.rings(t0 + 0.05 + dl, t0 + 0.05 + dl + d * 0.8, db - 12, pan * 1.3, n=max(6, int(d * 9)))
        self.swish(t0, t1 + 0.15, db - 6, 0.0, lo=180, hi=1800, label='rideau (souffle)')
        self.place('velours', t1 - 0.05, db - 9, 0.0, start=1.6, rate=0.6, af='lowpass=f=1500', fin=0.05, fout=0.4, label='rideau (le tissu se pose)')

    def rideau_ferme(self, t0, t1, db=-28):
        """Le rideau se ferme : les deux pans glissent vers le centre et se rejoignent avec un « flomp » feutré."""
        d = t1 - t0
        for pan, dl in ((-0.5, 0.0), (0.5, 0.03)):
            self.place('velours', t0 + dl, db - 1, pan * 0.7, rate=0.75, af='lowpass=f=3000', fin=0.1, fout=0.25, label='rideau (velours)')
            self.rings(t0 + dl, t0 + dl + d * 0.85, db - 12, pan, n=max(6, int(d * 9)))
        self.swish(t0, t1, db - 6, 0.0, lo=180, hi=1800, label='rideau (souffle)')
        self.place('choc_sourd', t1 - 0.01, db - 6, 0.0, af='lowpass=f=450', fin=0.003, fout=0.3, label='rideau (les pans se rejoignent)')

    def rideau_change(self, t_ferme0, t_ferme1, t_ouvre0, t_ouvre1, db=-29):
        """Changement de scène par le rideau (fermeture puis réouverture rapides)."""
        self.rideau_ferme(t_ferme0, t_ferme1, db)
        self.rideau_ouvre(t_ouvre0, t_ouvre1, db - 1)

    def rideau_demi(self, t0, t1, t2, t3, db=-31):
        """Les pans se resserrent à moitié puis se rouvrent (ellipse « plus tard ») : velours et anneaux, sans « flomp »."""
        for (a, b) in ((t0, t1), (t2, t3)):
            for pan, dl in ((-0.5, 0.0), (0.5, 0.03)):
                self.place('velours', a + dl, db - 2, pan * 0.7, end=b - a + 0.5, rate=0.8, af='lowpass=f=2800', fin=0.08, fout=0.25, label='rideau (demi)')
                self.rings(a + dl, a + dl + (b - a) * 0.8, db - 13, pan, n=max(5, int((b - a) * 8)))

    def rideau_conduite(self, chemin='rideau.json', plan=None):
        """Bruitages du rideau d'après la conduite de toute la vidéo (temps globaux) : place ceux qui touchent ce plan,
        y compris un mouvement commencé dans le plan précédent ou fini dans le suivant (coupé net aux bords : mis bout à
        bout, les deux plans redonnent exactement le même son, car chaque repère a sa propre graine)."""
        import json
        if not os.path.exists(chemin): return
        if plan is None: plan = int((re.findall(r'\d+', os.path.basename(os.getcwd())) or ['1'])[0])
        T0 = DEBUT if DEBUT is not None else (plan - 1) * DUR
        cues = sorted(json.load(open(chemin))['cues'], key=lambda q: q['a'])
        for i, q in enumerate(cues):
            fin = max(q.get(k, q['a']) for k in 'abcd')
            if fin + 2.5 < T0 or q['a'] > T0 + DUR: continue
            r = lambda k: q[k] - T0
            sauve, self.rng = self.rng, np.random.default_rng(900 + i)
            if q['type'] == 'ouvre': self.rideau_ouvre(r('a'), r('b'))
            elif q['type'] == 'ferme': self.rideau_ferme(r('a'), r('b'))
            elif q['type'] == 'change': self.rideau_change(r('a'), r('b'), r('c'), r('d'))
            elif q['type'] == 'demi': self.rideau_demi(r('a'), r('b'), r('c'), r('d'))
            self.rng = sauve

    def decor_monte(self, t0, t1, pan=0.0, poids='leger', db=-30):
        """Un décor en carton monte de la trappe (ou descend des cintres, voir decor_descend) :
        poulie qui grince + corde, puis butée de bois à l'arrivée (t1) avec un petit tremblement."""
        lourd = poids == 'lourd'
        self.creak(t0, t1, db - 8, f0=430 if lourd else 640, pan=pan, rate=26 if lourd else 36)
        self.swish(t0, t1, db - 12, pan, lo=900, hi=4200, forme=0.8, label='corde')
        if lourd: self.place('bois_grince', t0 + (t1 - t0) * 0.3, db - 8, pan, end=0.9, af='highpass=f=200,lowpass=f=3500', fin=0.05, fout=0.25)
        self.place('bois_butee' if lourd else 'bois_petit', t1 - 0.01, db, pan, af='lowpass=f=5000', label='butée')
        self.clac(t1 + 0.11, db - 10, pan, f=640); self.clac(t1 + 0.2, db - 15, pan, f=700)

    def decor_descend(self, t0, t1, pan=0.0, poids='leger', db=-30):
        """Un décor descend des cintres sur ses câbles : corde qui file + poulie, butée douce à l'arrivée."""
        self.swish(t0, t1, db - 9, pan, lo=1200, hi=5000, forme=0.9, label='câbles qui filent')
        self.creak(t0, t1, db - 10, f0=560 if poids == 'lourd' else 720, pan=pan, rate=40)
        self.place('bois_butee' if poids == 'lourd' else 'bois_petit', t1 - 0.01, db - 1, pan, af='lowpass=f=4000', label='butée')
        self.clac(t1 + 0.12, db - 13, pan, f=620)

    def decor_tombe(self, t, pan=0.0, db=-27):
        """Un décor de carton bascule et tombe à plat (« flomp » + bois)."""
        self.place('choc_sourd', t - 0.02, db, pan, af='lowpass=f=900', fout=0.35, label='décor qui tombe')
        self.place('bois_petit', t + 0.03, db - 6, pan * 1.2, label='décor qui tombe (bois)')

    def apparition(self, t, pan=0.0, db=-33):
        """Une marionnette entre en scène / apparaît par la fente : la tige glisse, petit clac à l'arrêt (t)."""
        self.swish(t - 0.28, t + 0.02, db - 7, pan, lo=700, hi=3800, forme=1.0, label='tige qui glisse')
        self.clac(t, db, pan, f=820)

    def disparition(self, t, pan=0.0, db=-35):
        """Une marionnette quitte la scène par la fente (t = début) : glissement descendant, toc sous la scène."""
        self.swish(t, t + 0.3, db - 6, pan, lo=500, hi=2600, forme=1.0, label='tige qui descend')
        self.place('bois_petit', t + 0.3, db - 2, pan, af='lowpass=f=1500', label='toc sous la scène')

    def glisse(self, t0, t1, pan0=0.0, pan1=0.0, db=-38, sauts=()):
        """Déplacement d'une marionnette sur sa tige : frottement léger + clacs aux sautillements."""
        self.swish(t0, t1, db, (pan0 + pan1) / 2, lo=400, hi=2000, forme=0.6, label='glissement')
        for k, ts in enumerate(sauts):
            u = (ts - t0) / max(1e-3, t1 - t0)
            self.clac(ts, db + 4 - (k % 2), pan0 + (pan1 - pan0) * u, f=760 + 40 * (k % 3))

    def pas(self, instants, pan=0.0, db=-31):
        for k, t in enumerate(instants): self.place(f'pas{k % 3 + 1}', t - 0.005, db - (k % 2), pan, label='pas')

    def objet_pose(self, t, pan=0.0, db=-33):
        """Un petit accessoire posé / attrapé (couronne, chapeau, rouleau)."""
        self.place('bois_petit', t - 0.005, db, pan, af='lowpass=f=3000', label='objet posé')

    def chute(self, t, pan=0.0, db=-26):
        """Une marionnette tombe à plat sur le plancher."""
        self.place('chute_corps', t - 0.01, db, pan, af='lowpass=f=2400', fout=0.25, label='chute')

    def papier(self, t, pan=0.0, long=False, db=-30):
        self.place('papier_deroule_long' if long else 'papier_deroule_court', t - 0.01, db, pan, af='highpass=f=150', fout=0.12, label='papier')

    AMBIANCES_SYNTH = ('interieur', 'machine', 'horloge', 'feu', 'eau')

    def ambiance(self, nom, t0=0.0, t1=None, db=-42, pan=0.0, af=None):
        """Ambiance du lieu, très basse (au moins une par plan) : un clip de sons/ ('vent', 'ressac', 'vent_herbe',
        'sabots_neige'…) ou une ambiance synthétisée : 'interieur' (salle calme), 'machine' (ronron mécanique), 'horloge'
        (tic-tac), 'feu' (crépitement), 'eau' (ruissellement). Jamais de voix humaine.
        t1 omis (ou ≥ 10) = jusqu'à la fin du plan, quelle que soit sa durée."""
        t1 = DUR if t1 is None or t1 >= 10 else min(t1, DUR)
        if nom not in self.AMBIANCES_SYNTH:
            self.place(nom, t0, db, pan, end=t1 - t0, af=af, fin=0.5, fout=0.8, label=f'ambiance {nom}')
            return
        n = int((t1 - t0) * SR); d = np.arange(n) / SR; r = self.rng.standard_normal
        if nom == 'interieur':
            x = self.bandpass(np.cumsum(r(n)) * 0.02 + r(n) * 0.2, 60, 600)
        elif nom == 'machine':
            x = np.sin(2 * np.pi * 55 * d) + 0.5 * np.sin(2 * np.pi * 110 * d) + 0.3 * self.bandpass(r(n), 200, 1500)
            x *= 0.8 + 0.2 * np.sin(2 * np.pi * 2.2 * d)
        elif nom == 'horloge':
            x = np.zeros(n); L = int(0.03 * SR); tt = np.arange(L) / SR
            for k, t in enumerate(np.arange(0.2, t1 - t0, 0.5)):
                i0 = int(t * SR); i1 = min(n, i0 + L)
                x[i0:i1] += (self.bandpass(r(L), 1800 if k % 2 else 2600, 6000) * np.exp(-tt / 0.006))[:i1 - i0]
        elif nom == 'feu':
            x = self.bandpass(r(n), 150, 900) * 0.3
            for t in self.rng.uniform(0, t1 - t0, int((t1 - t0) * 9)):
                i0 = int(t * SR); L = int(0.02 * SR); i1 = min(n, i0 + L)
                x[i0:i1] += (self.bandpass(r(L), 1500, 7000) * np.exp(-np.arange(L) / SR / 0.004))[:i1 - i0] * self.rng.uniform(0.5, 2)
        else:  # eau
            x = self.bandpass(r(n), 400, 4000) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.4 * d) * np.sin(2 * np.pi * 1.3 * d))
        x *= np.minimum(1, d / 0.5) * np.minimum(1, (t1 - t0 - d) / 0.8)
        self.add(x, t0, db, pan, f'ambiance {nom}')

    # ------------------------------------------------------------ sortie
    def verifier(self):
        """Signale tout bruitage marqué (> −32 dBFS localement) qui démarre sur un mot-clé de la voix, et un plan sans ambiance."""
        alertes = [] if any(lab.startswith('ambiance') for _, lab in self.log) else \
            ["aucune ambiance du lieu : ajouter m.ambiance(...) très basse (lieu, machine, faune, nature ; jamais de voix)"]
        for (t, lab) in self.log:
            for (a, b) in self.mots:
                if a - 0.05 <= t <= b:
                    i0, i1 = int(t * SR), int(min(DUR, t + 0.2) * SR)
                    if i1 > i0 and 20 * np.log10(np.abs(self.buf[i0:i1]).max() + 1e-9) > -32:
                        alertes.append(f'{t:.2f} s « {lab} » sur un mot-clé ({a:.2f}–{b:.2f})')
        return alertes

    def write(self, out):
        pk = np.abs(self.buf).max()
        if pk > 10 ** (PLAFOND / 20): self.buf *= 10 ** (PLAFOND / 20) / pk
        o = wave.open(out, 'wb'); o.setnchannels(2); o.setsampwidth(2); o.setframerate(SR)
        o.writeframes((np.clip(self.buf, -1, 1) * 32767).astype(np.int16).tobytes()); o.close()
        print('crête', round(20 * np.log10(np.abs(self.buf).max() + 1e-9), 1), 'dBFS —', len(self.log), 'bruitages')
        for a in self.verifier(): print('ATTENTION', a)
        for t, lab in sorted(self.log): print(f'  {t:5.2f} s  {lab}')


def events(timeline_js):
    """Lit TL.EVENTS de timeline.js → {nom: instant}."""
    s = open(timeline_js).read()
    return {k: float(v) for k, v in re.findall(r"(\w+):\s*(-?[\d.]+)", s.split('TL.EVENTS =')[1].split('};')[0])}


VOIX_LUFS = -14.0      # sonie de la voix off dans le plan (réglage de montage de l'utilisateur : −14 LUFS, crête −1 dBFS)


def sonie(fichier):
    """Sonie intégrée (LUFS) d'un fichier audio, mesurée par ffmpeg (ebur128)."""
    err = subprocess.run(['ffmpeg', '-nostats', '-i', fichier, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', err)[-1])


def mux(video, sfx, sortie, voix=None):
    """Assemble l'image et les bruitages ; avec voix (pN.mp3 d'ElevenLabs), la voix off est posée à 0 s, amenée à
    VOIX_LUFS, mêlée aux bruitages (inchangés, déjà calibrés sous la voix) puis limitée à −1 dBFS."""
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', video, '-i', sfx]
    if voix and os.path.exists(voix):
        g = VOIX_LUFS - sonie(voix)
        cmd += ['-i', voix, '-filter_complex',
                f'[2:a]volume={g:.2f}dB,aresample=48000,aformat=channel_layouts=stereo,apad[v];'
                '[1:a][v]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.891:level=false[a]',
                '-map', '0:v', '-map', '[a]']
    else:
        cmd += ['-map', '0:v', '-map', '1:a']
    subprocess.run(cmd + ['-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-shortest', sortie], check=True)
    print('→', sortie, '(voix off incluse)' if voix and os.path.exists(voix) else '(bruitages seuls : pas de voix/' + os.path.basename(sortie).split('_')[0] + '.mp3)')


DESCRIPTIONS = {
    'rideau_conduite': "sonorise le rideau d'après rideau.json (toute la vidéo) ; à appeler en premier, rien d'autre à écrire",
    'decor_monte': "décor qui monte de la trappe : poulie, corde, butée en t1 (poids='lourd' = plus grave)",
    'decor_descend': "décor qui descend des cintres : câbles qui filent, butée douce en t1",
    'decor_tombe': "décor de carton qui bascule et tombe à plat en t",
    'apparition': "marionnette qui entre par la fente : tige qui glisse, clac à l'arrêt (t)",
    'disparition': "marionnette qui sort par la fente (t = début) : glissement descendant, toc",
    'glisse': "déplacement sur la tige de t0 à t1 : frottement + clacs aux instants de 'sauts'",
    'pas': "un pas à chaque instant de la liste 'instants'",
    'objet_pose': "petit accessoire posé ou attrapé en t",
    'chute': "marionnette qui tombe à plat sur le plancher en t",
    'papier': "papier qui se déroule en t (long=True : version longue)",
    'ambiance': "ambiance du lieu, AU MOINS UNE PAR PLAN, très basse : clip de sons/ ('vent', 'ressac', 'vent_herbe', 'sabots_neige') ou synthèse ('interieur', 'machine', 'horloge', 'feu', 'eau') ; jamais de voix humaine",
    'place': "pose un son de la bibliothèque 'nom' en 'at' (secondes) ; pour les cas sans préréglage",
}


def aide():
    import inspect
    L = ["Structure d'un mixage.py (voir gabarits/mixage.py) : import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import Mix, events",
         "  E = events('timeline.js') (repères du plan) ; m = Mix(mots=MOTS) ; m.rideau_conduite() ; préréglages ci-dessous ; m.write(sys.argv[2])",
         "Temps en secondes du plan (0 à sa durée, voir duree.json), pan -1 (gauche) à 1 (droite), db = crête en dBFS (plafond -24). 3 à 8 bruitages + au moins une ambiance du lieu ; AUCUN son de voix humaine (murmure, foule qui parle, voix ralentie)."]
    for nom, d in DESCRIPTIONS.items():
        sig = str(inspect.signature(getattr(Mix, nom))).replace('(self, ', '(').replace('(self)', '()')
        L.append(f"m.{nom}{sig} : {d}")
    L += ["m.verifier() -> liste d'alertes ; ATTENTION si un bruitage marqué commence dans un mot-clé de la voix (mots=)."]
    print('\n'.join(L))


if __name__ == '__main__' and '--aide' in sys.argv:
    aide()
