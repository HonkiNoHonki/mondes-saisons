#!/usr/bin/env python3
"""
Build data Saison 1 (Gen 1) for Mondes & Saisons.
Sources: PokeAPI https://pokeapi.co/api/v2/
 - /pokemon/{id} : types, stats, moves + version_group_details
 - /pokemon-species/{id} : nom FR, evolution_chain url
 - /evolution-chain/{id} : chaine d'evolution
 - /move/{slug} : nom FR, power, accuracy, damage_class, type, priority
 - /type/{name} : nom FR du type
Cache local sous /tmp/poke_cache pour ne pas refrapper l'API.
Usage: python3 build-data.py

Correctif learnsets vides (2026-12-05) :
 Les especes absentes de Pokemon Ecarlate/Violet n'ont aucun level-up en
 scarlet-violet. Pour celles-la uniquement, repli sur le version-group le
 plus recent (ordre FALLBACK_ORDER) ou PokeAPI donne des attaques level-up.
 Chaque espece porte un champ "learnset_source" : "gen9" si le learnset
 vient de scarlet-violet, "repli-<version-group>" sinon.
"""
import json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

BASE = "https://pokeapi.co/api/v2"
CACHE = "/tmp/poke_cache"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
os.makedirs(CACHE, exist_ok=True)

def fetch(url, cache_name):
    path = os.path.join(CACHE, cache_name)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            return data
        except Exception as e:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))

def fr_name(names, fallback):
    for n in names or []:
        if n.get("language", {}).get("name") == "fr":
            return n.get("name") or fallback
    return fallback

STAT_MAP = {"hp": "pv", "attack": "attaque", "defense": "defense",
            "special-attack": "attaque_spe", "special-defense": "defense_spe", "speed": "vitesse"}
CAT_MAP = {"physical": "physique", "special": "speciale", "status": "statut"}

# Ordre de repli pour les especes sans learnset Gen IX (scarlet-violet) :
# du version-group le plus recent au plus ancien.
FALLBACK_ORDER = [
    "legends-arceus",
    "brilliant-diamond-shining-pearl",
    "sword-shield",
    "lets-go-pikachu-lets-go-eevee",
    "ultra-sun-ultra-moon",
    "sun-moon",
    "omega-ruby-alpha-sapphire",
    "x-y",
    "black-2-white-2",
    "black-white",
    "heartgold-soulsilver",
    "platinum",
    "diamond-pearl",
    "firered-leafgreen",
    "emerald",
    "ruby-sapphire",
    "crystal",
    "gold-silver",
    "yellow",
    "red-blue",
]

def extract_learnset(pokemon, version_group):
    """Level-up moves for one version_group; lowest level kept per move."""
    learnset = []
    for m in pokemon["moves"]:
        slug = m["move"]["name"]
        best = None
        for vg in m["version_group_details"]:
            if vg["version_group"]["name"] == version_group and vg["move_learn_method"]["name"] == "level-up":
                lvl = vg["level_learned_at"]
                if best is None or lvl < best:
                    best = lvl
        if best is not None:
            learnset.append({"niveau": best, "attaque": slug})
    learnset.sort(key=lambda x: (x["niveau"], x["attaque"]))
    return learnset

def learnset_with_fallback(pokemon):
    """Returns (learnset, learnset_source). Gen IX strict first, then fallback."""
    learnset = extract_learnset(pokemon, "scarlet-violet")
    if learnset:
        return learnset, "gen9"
    for vg_name in FALLBACK_ORDER:
        learnset = extract_learnset(pokemon, vg_name)
        if learnset:
            return learnset, f"repli-{vg_name}"
    return [], "aucun"

def main():
    # Types FR
    type_fr = {}
    # collect type names later from pokemon data; pre-fetch all 18/20 types via pokemon
    pokemon_raw = {}
    species_raw = {}
    def load_poke(i):
        pokemon_raw[i] = fetch(f"{BASE}/pokemon/{i}", f"pokemon_{i}.json")
        species_raw[i] = fetch(f"{BASE}/pokemon-species/{i}", f"species_{i}.json")
    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(load_poke, range(1, 152)))

    type_names = set()
    for i in range(1, 152):
        for t in pokemon_raw[i]["types"]:
            type_names.add(t["type"]["name"])
    for tn in sorted(type_names):
        d = fetch(f"{BASE}/type/{tn}", f"type_{tn}.json")
        type_fr[tn] = fr_name(d.get("names"), tn)

    # Evolution chains
    chain_urls = {}
    for i in range(1, 152):
        url = species_raw[i]["evolution_chain"]["url"]
        cid = int(url.rstrip("/").split("/")[-1])
        chain_urls.setdefault(cid, url)
    chains = {}
    def load_chain(cid):
        chains[cid] = fetch(chain_urls[cid], f"evochain_{cid}.json")
    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(load_chain, chain_urls.keys()))

    # Build evolution map: dex_id -> {"vers":..., "niveau":..., "methode":...} or None
    # species name -> dex id (from species_raw varieties? use species name matching pokemon-species order: id is dex for gen1)
    name_to_id = {}
    for i in range(1, 152):
        name_to_id[species_raw[i]["name"]] = i

    evo_map = {i: None for i in range(1, 152)}
    def walk(node):
        cur_name = node["species"]["name"]
        cur_id = name_to_id.get(cur_name)
        for child in node.get("evolves_to", []):
            child_name = child["species"]["name"]
            child_id = name_to_id.get(child_name)
            if cur_id is not None and child_id is not None:
                details = child["evolution_details"][0] if child.get("evolution_details") else {}
                trigger = (details.get("trigger") or {}).get("name", "")
                min_level = details.get("min_level")
                item = (details.get("item") or {}).get("name") if details.get("item") else None
                if trigger == "use-item" or item:
                    methode = "pierre"
                    niveau = None
                elif trigger == "trade":
                    methode = "echange"
                    niveau = None
                elif trigger == "level-up":
                    if details.get("min_happiness") is not None:
                        methode = "bonheur"
                        niveau = min_level
                    elif details.get("time_of_day"):
                        methode = "niveau"  # ex Eevee variants hors Gen1 scope, garde niveau
                        niveau = min_level
                    else:
                        methode = "niveau"
                        niveau = min_level
                else:
                    methode = trigger or "special"
                    niveau = min_level
                evo_map[cur_id] = {"vers": child_id, "niveau": niveau, "methode": methode}
            walk(child)
    for c in chains.values():
        walk(c["chain"])

    # Pokemon entries + collect moves
    all_moves = set()
    pokemons = []
    for i in range(1, 152):
        p = pokemon_raw[i]
        s = species_raw[i]
        nom_fr = fr_name(s.get("names"), p["name"])
        types = [type_fr[t["type"]["name"]] for t in sorted(p["types"], key=lambda x: x["slot"])]
        stats = {}
        for st in p["stats"]:
            key = STAT_MAP.get(st["stat"]["name"])
            if key:
                stats[key] = st["base_stat"]
        # ensure order pv, attaque, defense, attaque_spe, defense_spe, vitesse
        stats = {k: stats[k] for k in ["pv","attaque","defense","attaque_spe","defense_spe","vitesse"]}
        learnset, learnset_source = learnset_with_fallback(p)
        for ls in learnset:
            all_moves.add(ls["attaque"])
        pokemons.append({
            "dex_id": i,
            "nom_fr": nom_fr,
            "nom_en": p["name"],
            "types": types,
            "stats": stats,
            "learnset": learnset,
            "learnset_source": learnset_source,
            "evolution": evo_map[i],
        })

    # Moves
    moves_raw = {}
    def load_move(slug):
        moves_raw[slug] = fetch(f"{BASE}/move/{slug}", f"move_{slug}.json")
    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(load_move, sorted(all_moves)))

    # Types FR supplementaires eventuels (types d'attaques absents des types Pokemon)
    for slug in sorted(all_moves):
        tn = moves_raw[slug]["type"]["name"]
        if tn not in type_fr:
            d_type = fetch(f"{BASE}/type/{tn}", f"type_{tn}.json")
            type_fr[tn] = fr_name(d_type.get("names"), tn)

    attaques = {}
    for slug in sorted(all_moves):
        d = moves_raw[slug]
        attaques[slug] = {
            "nom_fr": fr_name(d.get("names"), slug),
            "type": type_fr.get(d["type"]["name"], d["type"]["name"]),
            "categorie": CAT_MAP.get(d["damage_class"]["name"], d["damage_class"]["name"]),
            "puissance": d.get("power"),
            "precision": d.get("accuracy"),
            "priorite": d.get("priority", 0),
        }

    with open(os.path.join(OUT_DIR, "pokemon-gen1.json"), "w", encoding="utf-8") as f:
        json.dump(pokemons, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "attaques.json"), "w", encoding="utf-8") as f:
        json.dump(attaques, f, ensure_ascii=False, indent=2, sort_keys=True)

    # Controls
    assert len(pokemons) == 151, len(pokemons)
    assert [p["dex_id"] for p in pokemons] == list(range(1, 152))
    missing = []
    for p in pokemons:
        assert p["nom_fr"], f"nom_fr vide {p['dex_id']}"
        assert len(p["stats"]) == 6, p["dex_id"]
        for ls in p["learnset"]:
            if ls["attaque"] not in attaques:
                missing.append(ls["attaque"])
    null_power = [k for k, v in attaques.items() if v["puissance"] is None]
    null_acc = [k for k, v in attaques.items() if v["precision"] is None]
    print(f"Especes: {len(pokemons)}")
    print(f"Attaques distinctes: {len(attaques)}")
    print(f"Slugs learnset absents de attaques.json: {len(missing)}")
    print(f"Attaques puissance null: {len(null_power)}")
    print(f"Attaques precision null: {len(null_acc)}")
    print(f"Evolutions non-null: {sum(1 for p in pokemons if p['evolution'])}")
    print(f"Learnsets vides: {[p['dex_id'] for p in pokemons if not p['learnset']]}")
    from collections import Counter
    print(f"Learnset sources: {dict(Counter(p['learnset_source'] for p in pokemons))}")

if __name__ == "__main__":
    main()
