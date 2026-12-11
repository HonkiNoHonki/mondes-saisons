# Mondes & Saisons — appli v1.3

Appli web statique (une seule page) de la méta-campagne D&D Pokémon
« Mondes & Saisons » : 9 saisons (Kanto → Paldea) + Tournoi des Champions,
héritage synchronisé entre saisons, mode de résolution **B+ hybride** en
**SOLO** pour la v1 (Muse résout les tours dans le fil ; l'appli porte la
machine d'état du tour et importe les résolutions JSON).

**v1.1** : passe visuelle complète (structure et composants de Chant &
Festin, re-teintés aux couleurs de Mondes & Saisons : bleu nuit `#0e154e`
+ accents des quatre saisons — sakura, été, érable, glace) et **aide de
choix du MJ** dans l'écran Jouer (champ `propositions`, voir plus bas).
Aucun changement de format de sauvegarde : les mondes créés en v1 se
chargent tels quels.

**v1.3** : **liaison backend Supabase dédié** — l'annonce part toute
seule et la résolution du MJ arrive toute seule, fini les copier-coller
de JSON (voir « Liaison backend » plus bas). L'import manuel reste le
repli. Tant que la config vaut le placeholder, aucun appel backend :
comportement v1.2.1 strict.

Design de référence : `../DESIGN.md`. Règles de jeu : la Bible de Kanto
(`~/workspace/dnd-pokemon/REGLES-DURES.md`), inchangée.

## Lancer

```bash
cd ~/workspace/mondes-saisons/app
python3 -m http.server 8000
# puis ouvrir http://localhost:8000/
```

Un serveur HTTP est nécessaire : l'appli charge ses données par `fetch`
(`data/pokemon-gen1.json`, `data/attaques.json`), ce que `file://` bloque.

## Données (servies depuis `data/`, schéma contractuel)

- `data/pokemon-gen1.json` : `[{dex_id, nom_fr, nom_en, types:[FR],
  stats:{pv,attaque,defense,attaque_spe,defense_spe,vitesse},
  learnset:[{niveau, attaque}], evolution:{vers, niveau, methode}|null}]`
  — 151 espèces.
- `data/attaques.json` : `{slug: {nom_fr, type, categorie:
  "physique"|"speciale"|"statut", puissance|null, precision|null, priorite}}`.

Images et sprites : PokeAPI (official-artwork + sprites face/dos, variantes
shiny) via `raw.githubusercontent.com/PokeAPI/sprites`.

## Persistance

`localStorage` : index des mondes sous `mondes-saisons-mondes`, un état par
monde sous `mondes-saisons-monde-<id>`. L'état reste la source locale ;
la liaison backend (v1.3, ci-dessous) ne fait que transporter annonces
et résolutions.

### Transfert de monde entre navigateurs (v1.2)

Le `localStorage` est propre à chaque navigateur : un monde créé dans le
navigateur intégré d'une appli n'existe pas dans Safari (et inversement).
L'écran **Accueil** permet donc, pour chaque monde, un **export** en fichier
`.json` — enveloppe `{format: "mondes-saisons-export", version: 1,
exporteLe: <date ISO>, monde: {…}}` — avec repli presse-papiers si le
téléchargement est impossible (webview iOS), puis repli texte à copier.
En face, **« 📥 Importer un monde »** accepte le fichier (ou le texte collé) :
validation stricte de la structure, reconstruction d'un monde propre au
schéma v1/v1.1 (inchangé), nouvel `id` attribué en cas de collision. Le
monde importé apparaît dans « Mes mondes » et est immédiatement jouable.
Un monde brut (sans enveloppe) est aussi accepté, sous la même validation.

Filet de sécurité : à chaque démarrage, si l'index stocké est non vide,
l'appli en écrit une copie de secours (clés suffixées `-secours`, index et
mondes) avant toute autre écriture ; si l'index a disparu alors qu'une
copie non vide existe, elle restaure depuis la copie et le signale. Et
`sauverIndex` refuse d'écraser un index stocké non vide par une liste vide.

## Liaison backend — résolutions automatiques (v1.3)

Backend **Supabase dédié**, table `ms_tours` (`id`, `code`, `tour`,
`annonce`, `etat_monde` jsonb, `statut` `en_attente|resolu`, `resolution`
jsonb, `cree_le`, `resolu_le` ; unique `(code, tour)`), accès anon par
REST (PostgREST) avec la clé anon publique.

Configuration : deux constantes en tête du script de `index.html`,
`MS_SUPABASE_URL` et `MS_SUPABASE_ANON`, livrées à `"A_REMPLACER"`.
**Tant qu'elles valent le placeholder, l'appli ne fait aucun appel
backend** et se comporte exactement comme la v1.2.1 (import manuel).

Chaque monde porte un **`code`** de liaison (10 caractères, alphabet
sans 0/O/1/I), généré à la création et stocké dans l'état du monde ;
les mondes créés avant la v1.3 le reçoivent silencieusement à leur
première ouverture (aucun autre champ touché). Le code s'affiche en
petit dans l'écran Jouer (diagnostic). Il suit le monde lors d'un
export/import (une copie réimportée avec collision d'id reçoit un
nouveau code).

Flux :

- **Envoi** — à l'envoi de l'annonce, POST mono-ligne sur
  `/rest/v1/ms_tours` : `{code, tour, annonce, etat_monde (snapshot
  complet), statut: "en_attente"}`. Succès (ou 409 = ligne déjà là) →
  `monde.liaisonEnvoyee = tour`. Échec réseau → rien ne casse : l'état
  local reste « résolution en cours », un message discret signale
  l'échec et l'import manuel reste possible. Si un tour attend sans
  être parti (`liaisonEnvoyee !== tour`), l'envoi est retenté à
  l'ouverture du monde et au retour au premier plan.
- **Réception** — GET mono-ligne filtré
  `?code=eq.…&tour=eq.…&select=resolution,statut` : à l'ouverture du
  monde, au retour au premier plan (`visibilitychange`), par le bouton
  « 🔄 Vérifier la résolution », et par un sondage espacé de **45 s**
  uniquement tant que l'écran Jouer est affiché et le tour en attente
  (arrêt dès l'application ou la sortie de l'écran). Une ligne
  `resolu` avec résolution est appliquée par la fonction d'import
  existante (`appliquerResolution`, mêmes gardes : idempotence par id,
  cohérence du tour). **Aucun realtime, aucun polling rapide, aucun
  rechargement global** — discipline réseau héritée de la leçon Kanto.

Preuves : `tests/test-v13.js` (PostgREST simulé en mémoire, config
factice injectée par le harnais ; le fichier livré reste en
placeholder).

## Format de résolution (JSON importable, écran « Jouer »)

Voir `exemple-resolution.json` pour un tour complet et commenté par l'usage.
Structure :

```json
{
  "type": "resolution",
  "id": "exemple-tour-12",
  "tour": 12,
  "horloge": {"duree_minutes": 15, "affichage": "Jour 3 — 14:20"},
  "narration": "Texte narratif du tour…",
  "details_techniques": "🎲 Détails des calculs : …",
  "combat": {                      // optionnel
    "lieu": "plaine",              // plaine | grotte | foret | mer | arene | ville
    "joueur":     {"fiche": "Volt", "espece": 25, "surnom": "Volt", "niveau": 12, "pv_max": 48, "shiny": false},
    "adversaire": {"espece": 19, "surnom": null, "niveau": 10, "pv_max": 40, "shiny": false},
    "evenements": [
      {"kind": "entree"},
      {"kind": "attaque", "camp": "joueur", "attaque": "thunder-shock",
       "de": {"face": 20, "modificateur": 3, "total": 23}, "seuil": 4,
       "resultat": "nette", "critique": true, "degats": 18, "pv_cible_apres": 22},
      {"kind": "statut", "camp": "adversaire", "statut": "paralysie"},
      {"kind": "ko", "camp": "adversaire"},
      {"kind": "fin", "issue": "victoire"}
    ]
  },
  "effets": {                      // optionnel, appliqués à l'état
    "pv": [{"fiche": "Volt", "pv_actuels": 45}],
    "caracteres": [{"fiche": "Volt", "caractere": "Farceur"}],
    "niveaux": [{"fiche": "Volt", "niveau": 13, "nouvelle_attaque": "iron-tail", "evolution": null}],
    "captures": [{"espece": 19, "surnom": "Miette", "niveau": 10, "pv_max": 40, "pv_actuels": 22, "caractere": "Méfiant"}],
    "retraits": [{"fiche": "Miette", "espece_dex": 19}],
    "dex_vus": [19, 25],
    "argent_delta": 450,
    "objets": [{"nom": "Potion", "delta": 1}],
    "badge": null,
    "recompenses": [{"beneficiaire": "Axel", "detail": "₽450 du dresseur vaincu"}]
  }
}
```

### Effet `retraits` (v1.4.1)

`"retraits": [{"fiche": "Piafabec", "espece_dex": 21}]` retire la fiche
de l'équipe (relâcher, échange, correction d'une capture non choisie).
`espece_dex` (optionnel) retire aussi l'espèce des **capturés** du dex ;
les **vus** ne sont jamais touchés — le Pokémon a bien été rencontré.
Combiné à `"objets": [{"nom": "Poké Ball", "delta": 2}]`, il permet
d'annuler proprement une capture : fiche retirée, Balls restituées.

### Champ optionnel `combat_etat` (combat interactif, v1.4)

Depuis la v1.4, les combats se jouent **aux boutons, comme dans les
jeux** : le MJ ne résout plus jamais un combat entier d'un bloc. La
résolution d'ouverture pose l'état, chaque round est décidé par le
joueur, la résolution de clôture l'efface.

```json
"combat_etat": {"debut": {"adversaire": {"espece": 21, "niveau": 6, "pv_max": 36},
                          "actif": "Clafoutis", "sauvage": true, "lieu": "plaine"}}
"combat_etat": {"maj": {"pv_adversaire": 30, "round": 2}}        // round suivant
"combat_etat": {"maj": {"actif": null}}                          // actif K.O. : choix forcé
"combat_etat": {"fin": "victoire"}                               // victoire|defaite|fuite|capture
```

- Le bloc `combat` d'ouverture ne contient que l'événement `entree`
  (aucun dégât) ; chaque bloc `combat` de round ne contient que les
  événements du round, avec `pv_actuels` de départ sur `joueur` /
  `adversaire` pour que les barres du rejeu partent juste.
- Pendant un combat, l'appli affiche les boutons : attaques du
  Pokémon actif (learnset), **Poké Ball** (compteur réel du sac,
  sauvage seulement), **Échanger**, **Fuir** (sauvage seulement).
  Si l'actif est K.O. (`pv_actuels` 0 ou `actif: null`), seuls les
  boutons d'échange s'affichent.
- Chaque bouton envoie l'ordre comme une annonce ordinaire :
  `⚔️ Combat — <Fiche> utilise <Attaque> (<slug>)` ·
  `⚔️ Combat — Lancer une Poké Ball` ·
  `⚔️ Combat — Échanger : <Fiche> entre au combat` ·
  `⚔️ Combat — Fuir`.
- L'état `monde.combat` suit le monde (export/import compris) et
  voyage dans le snapshot `etat_monde` envoyé au backend.

### Combat autonome (v1.5) — le combat entier se joue dans l'appli

**v1.7 (11 déc. 2026) — vrai double 2 contre 2 + musique de combat.**
Demande d'Axel après la fuite du tour 62 : « c'était un combat double
mais j'ai qu'un seul poke de mon côté — si y'a 2 ennemis, mets-moi
2 poke, c'est unfair ». Quand `debut.adversaires` compte 2 adversaires
simultanés, l'appli demande d'abord le **partenaire** du joueur (2e
Pokémon aligné, bouton « Combattre seul (1 contre 2) » toujours
offert) ; chaque round collecte ensuite **un ordre par Pokémon du
joueur** (attaque ou Ball avec sa propre cible au clic, échange,
fuite d'équipe) avant de résoudre le round entier. Les adversaires
choisissent leur cible (meilleure espérance de dégâts, règle 10).
Le MJ peut imposer le 1 contre 2 avec `"solo_contre_deux": true`
dans `debut` (défi assumé, jamais par défaut). **Musique** : le thème
de combat du dépôt Chant & Festin d'Axel (boucle sans couture, lecteur
double `<audio>` porté tel quel) démarre à l'ouverture de tout combat
et s'arrête à sa fin ; bouton 🎵 Musique (préférence mémorisée).


Demande d'Axel (11 déc. 2026) : « un vrai combat comme dans les jeux
vidéo, plutôt qu'un truc qui prend des plombes ». Si `debut` porte
`"autonome": true`, l'appli résout **tout le combat en temps réel**
avec les mécaniques de la campagne (Bible) — plus aucun aller-retour
par round. Le mode v1.4 (ordres par annonce) reste le repli si
`autonome` est absent.

```json
"combat_etat": {"debut": {"adversaire": {"espece": 95, "niveau": 12, "pv_max": 52,
                            "caractere": "Farouche", "attaques_bonus": "rock-throw"},
                          "actif": "Clafoutis", "sauvage": true, "lieu": "grotte",
                          "autonome": true,
                          "dresseur": "Pierre",
                          "file": [{"espece": 74, "niveau": 12}],
                          "lien": false, "caractere_capture": "Têtu",
                          "mods_jets": {"equipe": 1}}}
```

- `file` : Pokémon restants d'un dresseur (envoyés un par un, à la
  fin du round où le précédent tombe — jamais d'attaque gratuite à
  l'entrée). `dresseur` : nom affiché. `attaques_bonus` : attaque
  signature ajoutée au learnset (règle 14 des champions).
- **Combat double (v1.6)** : `debut` peut porter `"adversaires":
  [ {…}, {…} ]` (2 max) au lieu de `"adversaire"` — deux adversaires
  **simultanés** face au seul Pokémon actif du joueur. Le joueur
  désigne la **cible au clic** sur le sprite ou la fiche de
  l'adversaire (🎯 + halo doré) : ses attaques et ses Balls la visent
  (repli automatique sur le premier adversaire debout si la cible
  tombe avant son action). Chaque adversaire debout agit une fois par
  round (ordre global : priorité, puis Vitesse) et vise le Pokémon du
  joueur. Une capture réussie sur l'un des deux ne termine le combat
  que s'il ne reste plus d'adversaire ; sinon le combat continue et
  les autres attaquent. Fuite : plus rapide que **tous**, sinon d20
  ≥ 10. Victoire quand les deux sont K.O./capturés.
- `caractere` (adversaire) / `caractere_capture` : caractère de
  l'adversaire, et caractère que recevra la fiche **si capture** —
  décidé par le MJ à la pose, invisible pour le joueur avant capture.
- `lien` : un moment de lien a précédé la rencontre → **+1 sur le jet
  de capture**, affiché dans le journal du round.
- `mods_jets` : modificateurs de jets déclarés par le MJ pour CE
  combat (`equipe`, `adversaire`, ou par fiche) — ex. médaillon Roche
  en grotte : `{"equipe": 1}`.
- Mécaniques appliquées par l'appli : dégâts ⌊puissance/10⌋ + dé de
  niveau (d4 1–10, d6 11–20, d8 21+) ; seuil de précision
  24 − précision/5 ; nette / partielle (÷2 après multiplicateurs) /
  échec ; **20 naturel = critique ×2** (flats inclus) ; multiplicateurs
  de types (table complète) ; ordre par priorité puis Vitesse ;
  caractères (Farouche +2 à la 1re attaque, Têtu +2 sous la moitié des
  PV, Héliotrope −2 en grotte) ; capture : seuil 12 − 3/2/1 selon les
  PV restants (≤25 % / ≤50 % / ≤75 %), d20, la Ball occupe l'action et
  passe avant l'attaque adverse ; échange : l'adversaire frappe
  l'entrant ; remplacement après K.O. : entre en fin de round, sans
  attaque ; fuite (sauvage) : auto si plus rapide, sinon d20 ≥ 10,
  échec = attaque adverse.
- Statuts (traduction Bible des stages) : auto-buffs à précision nulle
  = réussite auto (Croissance +2 dégâts, plafond +6 ; Danse Lames +4 ;
  Reflet/Hâte/Puissance…) ; statuts ciblés au jet de précision
  (Vampigraine : drain ⌊PV max/8⌋ en fin de round ; Cage Éclair /
  Para-Spore : paralysie — Vitesse ÷2 pour l'ordre et 1 chance sur 4
  de perdre son action ; Poudre Dodo : 1–3 actions perdues ; Poudre Toxik : poison
  ⌊PV max/8⌋ par round ; Jet de Sable / Rugissement / Grincement /
  Armure… : ±2 par cran, plafond ±6). Les crans d'un Pokémon se
  réinitialisent quand il quitte le combat ; paralysie, poison et
  sommeil persistent. L'adversaire joue pour gagner (règle 10) :
  statut utile tôt, sinon meilleure espérance de dégâts ; un sauvage
  est moins optimal.
- Fin du combat : l'appli envoie le **rapport comme annonce
  ordinaire** (issue, rounds, participants et PV finaux, Balls
  utilisées, déroulé round par round). Le MJ raconte ensuite et
  applique la règle 11 (niveaux) par sa résolution, comme avant.
  L'état complet du combat vit dans `monde.combat` : fermer l'appli
  en plein combat ne perd rien, « Reprendre le combat » le réaffiche.

### Champ optionnel `propositions` (aide de choix du MJ, v1.1)

La résolution peut porter, pour le **tour suivant**, les propositions du
MJ par joueur (c'est l'aide de choix de la campagne Kanto, portée de
Chant & Festin) :

```json
"propositions": {
  "Axel": [
    {"texte": "Explorer la Route 1…", "couleur": "vert"},
    // Tolérance v1.4.2 : un champ "emoji" ("🟢", "🔴", "🟡", "🔵") vaut "couleur".
    {"texte": "Faire chanter Miette près des hautes herbes…", "couleur": "bleu", "marqueur": "🔵"},
    {"texte": "Forcer le passage de nuit…", "couleur": "rouge"},
    {"texte": "Défier tous les dresseurs de la Route 1…"}
  ],
  "Julien": [
    {"texte": "Prendre la Route 1 vers Jadielle à son rythme"}
  ]
}
```

- **Rétrocompatible** : champ absent (ou liste vide) → rien ne s'affiche.
  Forme courte acceptée : `propositions` peut aussi être un simple
  tableau (il vaut alors pour le joueur du monde), et chaque option peut
  être une chaîne — un cercle en tête (`"🟢 Explorer…"`) est alors lu
  comme la couleur et retiré du texte.
- **Affichage** : les options du joueur du monde apparaissent sous la
  zone d'annonce (écran Jouer) tant que le tour est en attente d'annonce.
  Un tap sélectionne (2 choix max, dans l'ordre tapé) et ajoute le texte
  à l'annonce, séparé par « Puis : » ; un second tap retire le choix.
  Le texte reste librement modifiable avant l'envoi. L'envoi de
  l'annonce consomme les propositions.
- **Version AXEL = avec couleurs** (si le dresseur du monde s'appelle
  Axel) : la couleur fournie par le MJ s'affiche (pastille + teinte) et
  le marqueur aussi. Sémantique Kanto, fournie par le MJ — **l'appli ne
  génère jamais ni couleur ni marqueur** : 🟢 = option la plus fidèle au
  personnage, 🔴 = meilleure pour l'histoire, 🔵 = option qui joue un
  trait du personnage (marqueur d'Axel).
- **Version JULIEN = sans couleurs** (tout autre dresseur) : boutons
  neutres ; couleurs et marqueurs éventuellement présents dans le JSON
  sont ignorés à l'affichage — aucune trace du système d'Axel.
- Les propositions reçues sont stockées dans l'état du monde
  (`propositions`, `propsSel`) : elles survivent à un rechargement.
  Les sauvegardes v1, qui n'ont pas ces champs, se chargent normalement.

Machine d'état du tour (côté client) :
`attente_annonce` → (envoi de l'annonce) → `resolution_en_cours` →
(import de la résolution) → `resolu` (transitoire, interne) → le monde
passe au **tour suivant, revenu en `attente_annonce`** (la pastille
affiche « EN ATTENTE D'ANNONCE » pour le nouveau tour).

Gardes à l'import (tous refus explicites, aucun effet appliqué) :

- **État** : l'import est refusé si `etatTour` n'est pas
  `resolution_en_cours` — il faut d'abord déposer une annonce.
- **Cohérence de tour** : `resolution.tour` doit égaler le tour courant
  du monde, sinon rejet (« tour attendu X, tour reçu Y »).
- **Idempotence** : une résolution pour un tour déjà résolu est rejetée
  par le contrôle de tour ; de plus, le champ optionnel `"id"` de la
  résolution est mémorisé dans `idsAppliques` de l'état du monde — un
  réimport du même `id` est rejeté comme « déjà appliquée ».
- **Effets sans cible** : un effet `pv` / `niveaux` visant une fiche
  absente de l'équipe n'est **jamais ignoré en silence** : il est listé
  dans la zone d'alertes de l'import, dans le récap d'import
  (« Appliqué » / « Non appliqué » distingués) et dans l'entrée de
  journal du tour.
- **Horloge unique** : si la résolution fournit `horloge.affichage`,
  cette chaîne est stockée (`horlogeAffichage`) et s'affiche partout —
  en-tête ET journal — en primant sur l'horloge interne calculée.

**Règle d'or (§5b du design)** : aucune donnée inventée côté affichage.
Pas de `degats` → aucun dégât affiché ; critique seulement si
`critique: true` **et** face du dé = 20 (20 naturel = face uniquement) ;
les bénéficiaires de récompenses s'affichent tels que déclarés.

## Formule PV

PV max de référence (base déterministe v1, documentée dans le code) :

```
PV max = 20 + 2 × niveau + ⌊stat PV de base ÷ 10⌋
```

Elle sert à créer les fiches de capture **sauf si la capture fournit son
propre `pv_max`** — dans ce cas, c'est le `pv_max` fourni qui est
respecté (ex. celui du combat). **Les PV fournis par une résolution
font toujours foi** (combat : `pv_max` / `pv_cible_apres` ; état :
`effets.pv`). Montée de niveau : +2 PV max par niveau (Bible).

## Starter (création du monde)

À la création, le joueur choisit son starter — **Bulbizarre (1),
Salamèche (4) ou Carapuce (7)**, niveau 5, PV pleins selon la formule
ci-dessus, surnom optionnel. La fiche est créée dans l'équipe dès le
départ (et l'espèce est marquée vue + capturée au Dex).

## Écrans livrés (v1)

Accueil méta-campagne (liste des mondes + création), Création (dresseur,
monde, ton Léger/Sombre — variante CSS —, S1 Kanto imposée, état initial
₽3 000 / jour 1 08:00), Saisons (9 + Tournoi, S1 active, autres verrouillées,
mécaniques signature S6–S9 « au moment venu »), Jouer (annonce + import),
Combat plein écran (plateaux CSS par lieu, sprites face/dos + shiny, PV
animés par snapshot, coins Poké Balls, effets par catégorie d'attaque,
critique amplifié sur face 20, échec visible, icônes de statuts, K.O.
chute + fondu, sons WebAudio synthétisés avec bouton ON/OFF global, lecture
pas à pas ou auto), Équipe, Journal (détails techniques repliables),
Dex Gén 1 (vu/capturé, compteur, bonus de complétion 50 %/100 %), Sac,
Passeport (titres + 8 médaillons de Kanto avec effets passifs déclarés dès
la création), Héritage (verrouillé, règles chiffrées §2 affichées), écran
Badge plein écran (confettis + fanfare) quand une résolution attribue un badge.

## Limites v1 (assumées)

- **S1 seule jouable** ; S2–S9 et le Tournoi sont affichés verrouillés.
- **Solo uniquement** : la machine d'état prévoit un second joueur
  (états par joueur) mais rien ne l'exige ni ne le branche en v1.
- **Pas de notifications push** : le backend minimal (état du tour +
  abonnements push) du mode B+ n'est pas dans la v1 statique ; l'état du
  tour est visible dans l'appli. Le test push réel sur le téléphone d'Axel
  reste obligatoire avant toute annonce « les notifications marchent ».
- **Héritage** : écran présent avec les règles chiffrées, mais le choix
  effectif (3 Pokémon, objets legacy, Parc Héritage) s'ouvrira avec la fin
  de saison — la mise en scène complète (parade, médaillons qui s'allument)
  est pour la version d'entre-saison.
- Écrans **Carte** et **Persos** du design §5 non livrés en v1.
- Pas de musique de fond (seuls les effets sonores synthétisés, bouton
  global 🔊).
- Cris Pokémon non inclus (les sœurs les chargent depuis PokeAPI ; à porter
  dans le cycle d'updates commun §5c).
- Les attaques connues d'une fiche = learnset filtré au niveau (4 dernières)
  + signature éventuelle. Le champ `nouvelle_attaque` d'une résolution est
  **réel** : il est stocké comme attaque **signature** de la fiche
  (`f.signature = slug`) et affiché sur la fiche Équipe avec ★ / mention
  « signature », même si le learnset au niveau ne contient pas (encore)
  cette attaque.
