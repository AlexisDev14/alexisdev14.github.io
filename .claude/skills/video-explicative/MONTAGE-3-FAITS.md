# Montage « 3 faits » : la recette validée

Recette établie sur la 1re vidéo, « 3 légendes que le marketing vous a vendues » (Black Friday → Michael Jackson → Père Noël), du 17 au 18/12/2026.

Chaque règle ci-dessous vient d'un retour d'Alexis. Ce fichier sert à refaire une vidéo du même format sans repasser par les essais. Le pourquoi et l'historique des essais sont dans `FORMAT-3-FAITS.md`.

Conventions :
- `OUTILS` = `outils/`.
- `W` = le dossier de travail.
- Lancer en `/usr/bin/python3 -I` (numpy et PIL y sont installés).
- Un seul travail lourd à la fois.

---

## 1. Ce que voit le spectateur, dans l'ordre

| # | Bloc | Ce qui se passe | Durée |
|---|---|---|---|
| 0 | Couverture | L'affiche est affichée d'emblée, sans son, puis coupe franche vers l'intro. | ¼ s (8 images) |
| 1 | Intro | Le triptyque se construit bande par bande (droite / gauche / droite). Chaque bande porte sa grosse question et son titre de partie. Les cases à venir montrent un « ? » doré animé. Sur « Bouge pas, on y répond ! », la pancarte en bois tombe, tout se rallume, puis la case 1 s'agrandit jusqu'au plein écran. | ≈ 7 s |
| 2 | Anecdote 1 | Un plan par phrase, avec une respiration courte après chaque phrase. Fondus recadrés entre les plans ; environ une coupe franche gardée par anecdote. | ≤ 45 s |
| 3 | Changement à vue | La scène continue de jouer pendant que son décor remonte et que la voix finit sa phrase. Un temps, puis la pancarte « On enchaîne ! » descend avec le décor suivant, qui joue déjà, assombri et muet. La pancarte remonte, la lumière revient et la voix repart. | ≈ 4 s |
| 4 | Anecdote 2 | Comme l'anecdote 1. | ≤ 45 s |
| 5 | Changement à vue | « Et la dernière ! », même mécanique. | ≈ 4 s |
| 6 | Anecdote 3 | Comme l'anecdote 1. | ≤ 45 s |
| 7 | Fin | La dernière image se rétracte dans la case 3. Le triptyque revient : chaque case reprend son titre en même temps que sa coche dorée, puis les trois cases se rallument. Pas de réplique. | 3 s |
| 8 | Conclusion Clark | Fondu enchaîné, image et son, du triptyque vers la conclusion. | 0,8 s + 5 s |

---

## 2. Règles de mise en scène (retours d'Alexis)

### Intro
- Aucun rideau d'ouverture : l'action démarre dès la 1re image.
- Le découpage EST l'intro : le triptyque se construit pendant que les questions sont posées.
- Les « ? » sont animés mais calmes : mouvements lents et amples, sans frénésie, effets discrets (« on n'a même pas le temps d'écouter »).
- Chaque partie a un **titre à son identité**, en haut à droite de sa bande, via `enseignes.py`. Styles disponibles :
  - `etiquette` : étiquette de prix ;
  - `marquee` : fronton de music-hall à ampoules ;
  - `ruban` : ruban de Noël.
  Un style s'ajoute dans `enseignes.py` pour un nouveau thème.
- « Bouge pas, on y répond ! » s'écrit sur une **pancarte en bois** qui descend des cintres, pas en titre central.

### Anecdotes
- Il y avait trop de coupes, ça saccadait. Remède :
  - **respirations** (pause figée de 0,2 à 0,6 s après chaque phrase, voix gardée à 1,1) ;
  - **fondus** pendant ces respirations.
- Il faut garder « quelques coupes nettes, mais pas tout le temps » : environ une par anecdote, sur un vrai changement de lieu.
- **Le recul face au rideau doit rester constant.** Les plans ont des cadrages qui diffèrent de 7 à 12 %. À chaque coupe :
  1. le cadrage du plan suivant est d'abord aligné sur celui du précédent ;
  2. puis la caméra revient en douceur à son vrai cadrage (0,8 s, sans rebond).
- **Mouvements doux, sans rebond ni accélération brusque.** « Dynamique » veut dire sans temps mort, pas précipité.

### Changements à vue entre anecdotes
- Pas de triptyque ni d'écran noir : **le rideau reste ouvert**. La lumière baisse, le décor fini monte aux cintres, le nouveau décor descend.
- **Aucun arrêt sur image :**
  - la scène qui part continue de jouer pendant qu'elle monte (chevauchement) ;
  - la scène qui arrive joue déjà pendant qu'elle descend. C'est un **prélude muet** : on rend le plan suivant « avant son début », avec son mouvement de repos (balancement, lumières, entrée en marche).
- **Minutage**, dans l'ordre :
  1. Le décor part sur la fin de la dernière phrase.
  2. La pancarte arrive **0,25 s après** cette phrase, avec le décor suivant. La réplique est dite quand la pancarte se pose.
  3. La voix de l'anecdote suivante reprend **au moment où la pancarte remonte**, pendant que la lumière revient.
- La pancarte porte les médaillons 1-2-3 : coche sur la partie finie, la suivante s'éclaire.
- Il ne doit jamais y avoir de plateau vide et sombre qui dure. Le décor qui sort croise la pancarte qui arrive.

### Fin
- Pas de « Alors… combien sur trois ? » : ni voix, ni titre.
- Le triptyque revient avec, sur chaque case, **le titre de sa partie qui arrive avec sa coche**. Le titre est calé à gauche de la coche.
- Le triptyque reste lisible environ 1 s, puis **fondu de 0,8 s vers la conclusion**.

### Couverture
- Elle est vue d'abord en tête de la vidéo (¼ s), puis sert de miniature.
- Pour une vidéo « 3 faits » : les trois héros côte à côte sur scène, chacun avec son objet. Le central est plus grand.
- Le titre sur l'enseigne tient en 3 lignes (ex. « 3 LÉGENDES — que le marketing vous a — VENDUES »). Couleur du thème (`affiche.py`).
- **Bras qui portent un objet**, réglé sur la pile de cadeaux :
  - le bras avant passe devant l'objet et le tient par le côté proche du corps ;
  - le bras arrière est caché derrière l'objet, et sa main ressort sur le bord opposé.
  
  Ordre de dessin : personnage, objet, personnage sans son bras arrière.
- Visages toujours dégagés : un bras levé de profil ne passe pas devant la tête.
- Règles générales : `outils/MEMO-AFFICHE.md`.

---

## 3. Chaîne de production (dans l'ordre)

Prérequis : les plans `out/pN/pN_final.mp4` sont rendus. Il y a 28 plans globaux pour 3 anecdotes : p1–p4 pour l'intro, puis anecdotes et relances. La voix vient d'un seul appel ElevenLabs (`voix3.py`, vitesse 1,1).

Fichiers de réglage dans `W` :
- **`intro.json`** : sources, extraits de voix, `titres` (`[[texte, style], …]`) et `pancarte` (`[ligne, …]`).
- **`questions.json`** :
  - les teasers, `{"texte", "y", "taille"}` ;
  - les relances, `{"replique": "ON ENCHAÎNE !", "texte": ""}` ;
  - la fin, `{"texte": ""}`.
  
  `texte` vide signifie : rien en sous-titre sur ce plan.
- **`fondus.json`** : la clé N désigne la coupe pN → pN+1. Les valeurs sont `fondu` (même lieu), `lieu` (fondu avec un léger creux de lumière) ou `net` (environ une par anecdote).

Commandes :

```bash
# 1. Intro (p1–p4) : triptyque, « ? », titres, pancarte
/usr/bin/python3 -I OUTILS/intro3.py W

# 2. Respirations à la fin des plans d'anecdote (idempotent ; sauvegarde dans avant_respiration/)
/usr/bin/python3 -I OUTILS/respirer3.py W

# 3. Préludes muets des 1ers plans des anecdotes 2 et 3 (60 images aux temps négatifs).
#    Un correctif propre au prélude se fait dans W/prelude_pN/scene.js, après la 1re copie
#    (ex. Père Noël : x = 225 + 100·t pour t < 0, pour qu'il entre en marchant).
bash OUTILS/prelude3.sh W 13
bash OUTILS/prelude3.sh W 22

# 4. Changements à vue (relance N, anecdote précédente P, anecdote suivante K).
#    --chevauche : 2 s ; 1,3 s si le dernier plan de l'anecdote est court (< 3 s).
#    Raccourcit pP à la fin et pN+1 au début ; originaux dans avant_changement/.
/usr/bin/python3 -I OUTILS/changement3.py W 12 --depuis 11 --actif 2 --chevauche 2.0 --prelude W/out/prelude_p13
/usr/bin/python3 -I OUTILS/changement3.py W 21 --depuis 20 --actif 3 --chevauche 1.3 --prelude W/out/prelude_p22

# 5. Fin : triptyque avec titres et coches, sans réplique
/usr/bin/python3 -I OUTILS/transition3.py W 28 --mode fin --depuis 27 --duree 3.0 --voix non

# 6. Assemblage + fondu vers la conclusion Clark
FONDU_CONCLUSION=0.8 bash OUTILS/assembler.sh W

# 7. Fondus recadrés entre plans (mesures en cache dans W/cadrages.json ; à supprimer si un plan change de cadrage)
/usr/bin/python3 -I OUTILS/fondus3.py W W/out/video_complete.mp4 W/out/video_douce.mp4

# 8. Sous-titres
/usr/bin/python3 -I OUTILS/soustitres.py W W/out/video_douce.mp4 W/out/video_sous_titree.mp4 --questions W/questions.json

# 9. Affiche (agent video-atelier, MEMO-AFFICHE.md), puis couverture en tête de la vidéo finale
bash OUTILS/couverture_debut.sh W/out/video_sous_titree.mp4 "W/out/<Sujet> — affiche.png" "W/out/<Sujet> — vidéo complète sous-titrée.mp4" 8
AVEC_VOIX=1 bash OUTILS/verifier.sh "W/out/<Sujet> — vidéo complète sous-titrée.mp4" <durée>
```

### Contrôles attendus
- `verifier.sh` doit être tout OK sur la vidéo finale : −14 LUFS, crête ≤ −1 dBFS.
- `fluidite.py`, lancé par `assembler.sh`, affiche ÉCHEC sur les coupes internes et sur les relances : **c'est attendu**, les fondus et changements à vue les traitent ensuite.
- Le contrôle de `transition3.py --voix non` signale « sonie » en ÉCHEC sur p28, puisqu'il n'y a pas de voix : c'est attendu.
- Planches à regarder avant d'envoyer :
  - deux ou trois coupes internes (fondu, lieu, net) ;
  - chaque changement à vue, de la dernière phrase à la reprise de la voix ;
  - les 12 premières images (couverture puis intro) ;
  - les 10 dernières secondes.

### Pièges déjà rencontrés
- `fondus3.py` lit les vidéos image par image. Ne jamais charger un plan entier en mémoire : la session est tuée faute de mémoire.
- Les positions réelles des coupes sont décalées d'une image par rapport aux cumuls de `durees.json`. `fondus3.py` les retrouve (maximum de la différence d'image, ±4 images).
- Les 0,5 dernière seconde d'un plan d'anecdote peut contenir un zoom de raccord. Le chevauchement l'écarte et tient la dernière image vivante.
- Un plan qui perd des mots à cause d'un chevauchement garde ses mots dans `voix/pN.json` : `soustitres.py` laisse déborder le dernier groupe sur le plan suivant.
- Le fondu vers la conclusion se cale sur la durée de l'image (nombre d'images ÷ 30), pas sur celle du conteneur.

---

## 4. Textes de publication (modèle)
- Le **titre** reprend celui de l'affiche, en version phrase (≤ 80 caractères).
- La **description** : 2 à 3 phrases, une par légende, chacune avec son retournement en clin d'œil, puis une question au spectateur (« Vous en connaissiez combien ? »). Un emoji au plus.
- **5 hashtags** : le thème, les sujets, `#culturegenerale`, puis un tag large.
