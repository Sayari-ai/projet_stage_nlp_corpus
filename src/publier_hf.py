"""Prépare le dataset Hugging Face pour l'aperçu (Dataset Viewer) avec des onglets train / validation / test.

Sur le dépôt, le split n'est qu'une colonne de provenance/<code>.jsonl : le viewer ne peut pas en faire des
onglets. Ce script crée, pour chaque langue, un fichier Parquet par split (texte + provenance réunis) :

    data/train/<code>.parquet   data/validation/<code>.parquet   data/test/<code>.parquet

puis déclare dans le README (bloc YAML « configs ») :
    - le sous-ensemble « default » : toutes les langues, onglets train / validation / test ;
    - un sous-ensemble par langue (menu déroulant du viewer).

Les fichiers corpus/ et provenance/ déjà en ligne ne sont pas modifiés.

À lancer dans Google Colab (ou toute machine avec ~15 Go libres), après une connexion avec un jeton en
écriture sur l'organisation :
    python publier_hf.py                       # toutes les langues
    python publier_hf.py --langues ha yo       # seulement ces langues (les autres fichiers data/ restent)
"""
import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from huggingface_hub import HfApi, hf_hub_download, metadata_update

DEPOT = "Sayari-ai/AfricanLanguagesCorpusfinal_v1"
SPLITS = ("train", "validation", "test")
TAILLE_LOT = 20_000

SCHEMA = pa.schema([
    ("text", pa.string()), ("language_code", pa.string()), ("text_sha256", pa.string()),
    ("source_url", pa.string()), ("source_dump", pa.string()), ("revision_date", pa.string()),
    ("collected_at", pa.string()), ("license", pa.string()), ("quality_flags", pa.list_(pa.string())),
])
CHAMPS = [f.name for f in SCHEMA]


def convertir_langue(chemin_corpus, chemin_provenance, dossier_sortie, code):
    """Lit corpus et provenance en parallèle (même ordre de lignes, écrits ensemble à l'export) et écrit
    un Parquet par split. Vérifie que chaque texte correspond bien à sa provenance (empreinte SHA-256).
    Retourne {split: nombre de textes}."""
    ecrivains, lots, comptes = {}, {s: [] for s in SPLITS}, {s: 0 for s in SPLITS}

    def vider(split):
        if not lots[split]:
            return
        if split not in ecrivains:
            chemin = dossier_sortie / "data" / split / f"{code}.parquet"
            chemin.parent.mkdir(parents=True, exist_ok=True)
            ecrivains[split] = pq.ParquetWriter(chemin, SCHEMA, compression="zstd")
        colonnes = {c: [r.get(c) for r in lots[split]] for c in CHAMPS}
        ecrivains[split].write_table(pa.table(colonnes, schema=SCHEMA))
        lots[split] = []

    with open(chemin_corpus, encoding="utf-8") as fc, open(chemin_provenance, encoding="utf-8") as fp:
        for i, (lc, lp) in enumerate(zip(fc, fp)):
            texte = json.loads(lc)["text"]
            prov = json.loads(lp)
            if hashlib.sha256(texte.encode("utf-8")).hexdigest() != prov["text_sha256"]:
                raise ValueError(f"{code} ligne {i} : le texte ne correspond pas à sa provenance")
            split = prov["split"]
            lots[split].append({**prov, "text": texte})
            comptes[split] += 1
            if len(lots[split]) >= TAILLE_LOT:
                vider(split)
        if fc.readline() or fp.readline():
            raise ValueError(f"{code} : corpus et provenance n'ont pas le même nombre de lignes")
    for s in SPLITS:
        vider(s)
    for e in ecrivains.values():
        e.close()
    return comptes


def configs_yaml(comptes_par_langue):
    """Bloc « configs » du README : default (toutes langues) + un sous-ensemble par langue."""
    configs = [{"config_name": "default", "default": True,
                "data_files": [{"split": s, "path": f"data/{s}/*.parquet"} for s in SPLITS]}]
    for code in sorted(comptes_par_langue):
        presents = [s for s in SPLITS if comptes_par_langue[code].get(s, 0) > 0]
        if presents:
            configs.append({"config_name": code,
                            "data_files": [{"split": s, "path": f"data/{s}/{code}.parquet"} for s in presents]})
    return configs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--depot", default=DEPOT)
    ap.add_argument("--langues", nargs="+", help="codes à traiter (défaut : toutes les langues du dépôt)")
    args = ap.parse_args(argv)

    api = HfApi()
    fichiers = api.list_repo_files(args.depot, repo_type="dataset")
    disponibles = sorted(f[len("corpus/"):-len(".jsonl")] for f in fichiers
                         if f.startswith("corpus/") and f.endswith(".jsonl"))
    langues = args.langues or disponibles
    manquantes = [c for c in langues if c not in disponibles]
    if manquantes:
        raise SystemExit(f"Absentes du dépôt : {', '.join(manquantes)}")

    sortie = Path(tempfile.mkdtemp(prefix="hf_splits_"))
    telechargements = Path(tempfile.mkdtemp(prefix="hf_src_"))
    comptes = {}
    for n, code in enumerate(langues, 1):
        c = hf_hub_download(args.depot, f"corpus/{code}.jsonl", repo_type="dataset", local_dir=telechargements)
        p = hf_hub_download(args.depot, f"provenance/{code}.jsonl", repo_type="dataset", local_dir=telechargements)
        comptes[code] = convertir_langue(c, p, sortie, code)
        Path(c).unlink()
        Path(p).unlink()                     # on ne garde jamais les sources : disque borné à une langue
        print(f"[{n}/{len(langues)}] {code} : " + ", ".join(f"{s} {comptes[code][s]}" for s in SPLITS), flush=True)
    shutil.rmtree(telechargements, ignore_errors=True)

    print("Envoi des fichiers Parquet vers le dépôt…", flush=True)
    api.upload_folder(repo_id=args.depot, folder_path=sortie, repo_type="dataset",
                      commit_message="Fichiers Parquet par split et par langue (data/)")

    # sous-ensembles par langue : on garde ceux déjà déclarés pour les langues non traitées cette fois
    if args.langues:
        for code in disponibles:
            if code not in comptes:
                presents = {s: int(f"data/{s}/{code}.parquet" in fichiers) for s in SPLITS}
                if any(presents.values()):
                    comptes[code] = presents
    metadata_update(args.depot, {"configs": configs_yaml(comptes)}, repo_type="dataset", overwrite=True,
                    commit_message="Viewer : sous-ensembles par langue et splits train/validation/test")

    total = {s: sum(v.get(s, 0) for v in comptes.values() if args.langues is None) for s in SPLITS}
    print("Terminé." + ("" if args.langues else " Totaux : " + ", ".join(f"{s} {total[s]}" for s in SPLITS)))
    shutil.rmtree(sortie, ignore_errors=True)


if __name__ == "__main__":
    main()
