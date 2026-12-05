# Données Saison 1 (Gén 1) — Mondes & Saisons

Générées le **2026-12-05** par `build-data.py` (script reproductible, cache local sous `/tmp/poke_cache`). Correctif « learnsets vides » appliqué le **2026-12-05** (voir section Repli).

## Fichiers

- `pokemon-gen1.json` — 151 espèces (dex 1→151) : nom FR, nom EN (slug PokeAPI), types FR, stats de base (pv / attaque / defense / attaque_spe / defense_spe / vitesse), learnset, champ `learnset_source`, évolution.
- `attaques.json` — 381 attaques distinctes, uniquement celles présentes dans au moins un learnset. Clé = slug PokeAPI du move (ex. `thunder-shock` = « Éclair »).

## Sources (PokeAPI — https://pokeapi.co/api/v2/)

- `/pokemon/{id}` : types, stats de base, moves + `version_group_details`.
- `/pokemon-species/{id}` : nom FR (`names`, langue `fr`), URL de la chaîne d'évolution.
- `/evolution-chain/{id}` : évolution (`vers`, `niveau`, `methode` : `niveau` | `pierre` | `echange` | `bonheur`).
- `/move/{slug}` : nom FR, `power`, `accuracy`, `damage_class` (→ `physique` / `speciale` / `statut`), type, `priority`.
- `/type/{name}` : nom FR du type.

## Méthode

- Learnset : en priorité `version_group = scarlet-violet` (Gén IX) et `move_learn_method = level-up`, trié par niveau croissant (puis slug). Si une attaque apparaît plusieurs fois, le niveau le plus bas est conservé.
- Aucune clé API, requêtes avec User-Agent navigateur, cache disque pour les ré-exécutions.

## Repli pour les espèces absentes de Gén IX (correctif 2026-12-05)

52 espèces ne sont pas présentes dans Pokémon Écarlate/Violet : PokeAPI ne leur donne aucun level-up en `scarlet-violet`, leur learnset Gén IX stricte était donc vide (injouable).

Correctif (fonction `learnset_with_fallback` dans `build-data.py`, reproductible à chaque régénération) : pour chaque espèce au learnset Gén IX vide **uniquement**, le learnset est rempli depuis le version-group le plus récent où PokeAPI lui donne des attaques `level-up`, selon cet ordre de préférence :

1. `legends-arceus`
2. `brilliant-diamond-shining-pearl`
3. `sword-shield`
4. `lets-go-pikachu-lets-go-eevee`
5. `ultra-sun-ultra-moon`
6. puis, si nécessaire, les version-groups plus anciens dans l'ordre décroissant (`sun-moon`, `omega-ruby-alpha-sapphire`, `x-y`, `black-2-white-2`, `black-white`, `heartgold-soulsilver`, `platinum`, `diamond-pearl`, `firered-leafgreen`, `emerald`, `ruby-sapphire`, `crystal`, `gold-silver`, `yellow`, `red-blue`).

Chaque espèce porte un champ `learnset_source` :

- `"gen9"` — learnset Gén IX (`scarlet-violet`) : **99 espèces**, learnsets strictement inchangés par le correctif.
- `"repli-<version-group>"` — learnset de repli : **52 espèces**.

Version-groups de repli effectivement utilisés :

| Version-group | Espèces | Dex |
|---|---|---|
| `legends-arceus` | 16 | 41–42, 46–47, 63–68, 77–78, 95, 108, 114, 122 |
| `brilliant-diamond-shining-pearl` | 36 | 10–22, 29–34, 83, 98–99, 104–105, 115, 118–121, 124, 127, 138–142 |

Aucun repli plus ancien n'a été nécessaire. Cas fidèles à la source, à connaître : Chrysacier (11) et Coconfort (14) n'ont qu'Armure (`harden`, niveau 0) en BDSP, et Abra (63) n'a que Téléport (`teleport`) dans Legends Arceus — ce sont les vraies données PokeAPI de ces version-groups, pas des trous.

Attaques ajoutées par le correctif : **39 nouvelles attaques** dans `attaques.json` (même schéma : `nom_fr`, `type` FR, `categorie`, `puissance`, `precision`, `priorite`) — ex. `string-shot` (Sécrétion), `teleport` (Téléport), `brave-bird` (Rapace), `crabhammer` (Pince-Masse), `spore` (Spore), `rock-slide` (Éboulement).

Correctif collatéral du même run : le type des 13 attaques Ténèbres déjà présentes (`bite`, `crunch`, `dark-pulse`, etc.) était resté en anglais (`"dark"`) dans la première génération, car aucun Pokémon Gén 1 n'a le type Ténèbres et la table des types FR n'était construite que depuis les types des Pokémon. `build-data.py` récupère désormais aussi les types FR des attaques ; ces 13 attaques portent maintenant `"type": "Ténèbres"`. Tous leurs autres champs sont inchangés.

## Contrôles effectués (2026-12-05, après correctif)

- Exactement **151 espèces**, dex_id 1→151 sans trou.
- **0 espèce à learnset vide** (avant correctif : 52). Aucune espèce irréductible.
- **0** slug de learnset absent de `attaques.json` (2 091 entrées de learnset au total ; avant : 1 505).
- **0** `nom_fr` vide (Pokémon et attaques).
- Stats complètes (6/6) pour les **151** espèces ; noms FR/EN, types et évolutions **inchangés** par rapport à la génération Gén IX stricte (comparaison automatisée avant/après : aucune différence, hors les 13 types d'attaques Ténèbres ci-dessus).
- Attaques distinctes : **381** (avant correctif : 342, soit +39).
- `learnset_source` présent sur les **151** espèces : 99 × `gen9`, 16 × `repli-legends-arceus`, 36 × `repli-brilliant-diamond-shining-pearl`.
- Attaques à puissance `null` : **154** ; à précision `null` : **102** (attaques de statut et attaques à précision non renseignée par PokeAPI ; c'est le comportement normal de la source).

## Limites connues

1. ~~52 espèces à learnset vide~~ — **résolu** par le repli documenté ci-dessus. Les learnsets de repli reflètent les jeux d'origine de chaque espèce (Legends Arceus / Diamant Étincelant–Perle Scintillante), pas Écarlate/Violet : niveaux et attaques peuvent donc différer de ce qu'une hypothétique présence en Gén IX aurait donné.
2. **Évoli (133)** : le schéma ne retient qu'une seule évolution ; la première branche PokeAPI (Aquali, 134, pierre) est stockée. Pyroli (136) et Voltali (135) ne sont pas représentés.
3. **Niveau 0** : PokeAPI note `0` pour les attaques apprises au moment de l'évolution (ex. Raichu) ; valeur conservée telle quelle.
4. Puissance/précision `null` = données absentes chez PokeAPI (statut notamment), pas une erreur de génération.
