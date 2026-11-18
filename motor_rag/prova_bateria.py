"""Prova de recuperació diagnòstica sobre la bateria congelada (v1).

Per a cada pregunta es recuperen els k fragments més semblants i es comprova si
hi apareixen els fitxers font de la bateria. És una mètrica diagnòstica: no
forma part de la classificació dels models (decisió de la jerarquia de mètriques).

Ús:  python -m motor_rag.prova_bateria [versio]     (per defecte, v1)
"""
import csv
import json
import statistics
import subprocess
import sys
import time
from collections import defaultdict

from . import config
from .recuperacio import carregar_index, recuperar

DIR_BATERIA = config.ARREL / "evaluation" / "bateria"
DIR_RESULTATS = config.ARREL / "results"


def hash_bateria(fitxer):
    """Hash del darrer commit que va modificar el fitxer de la bateria."""
    try:
        sortida = subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", str(fitxer)],
            cwd=config.ARREL, capture_output=True, text=True, check=True)
        return sortida.stdout.strip() or "sense commit"
    except (OSError, subprocess.CalledProcessError):
        return "desconegut"


def avaluar(index, pregunta):
    """Recupera els fragments d'una pregunta i calcula les mètriques de recuperació."""
    t = time.perf_counter()
    resultats = recuperar(index, pregunta["pregunta"])
    temps = time.perf_counter() - t

    recuperats = [r.node.metadata["fitxer"] for r in resultats]
    puntuacions = [round(r.score, 4) for r in resultats]
    fonts = set(pregunta.get("fitxers_font", []))

    posicio = next((p for p, f in enumerate(recuperats, start=1) if f in fonts), None)
    trobats = fonts & set(recuperats)
    return {
        "id": pregunta["id"],
        "tipus": pregunta.get("tipus", "control"),
        "dificultat": pregunta.get("dificultat", "-"),
        "integracio": pregunta.get("integracio", False),
        "control": pregunta.get("control_sense_resposta", False),
        "encert": posicio is not None,
        "posicio": posicio,
        "rr": 1 / posicio if posicio else 0.0,
        "fonts_trobades": len(trobats),
        "fonts_totals": len(fonts),
        "cobertura": len(trobats) / len(fonts) if fonts else None,
        "puntuacio_max": puntuacions[0] if puntuacions else None,
        "temps_s": round(temps, 3),
        "recuperats": recuperats,
        "puntuacions": puntuacions,
    }


def resum(files):
    """Encerts, MRR i cobertura mitjana d'un grup de preguntes."""
    n = len(files)
    return {
        "n": n,
        "encerts": sum(f["encert"] for f in files),
        "hit@k": sum(f["encert"] for f in files) / n,
        "mrr": sum(f["rr"] for f in files) / n,
        "cobertura": statistics.mean(f["cobertura"] for f in files),
    }


def imprimir_grup(titol, grups):
    print(f"\n{titol}")
    for clau, files in grups.items():
        r = resum(files)
        print(f"  {str(clau):12} {r['encerts']:2}/{r['n']:<2}  hit@{config.K} {r['hit@k']:.2f}"
              f"  MRR {r['mrr']:.2f}  cobertura {r['cobertura']:.2f}")


if __name__ == "__main__":
    versio = sys.argv[1] if len(sys.argv) > 1 else "v1"
    fitxer = DIR_BATERIA / f"preguntes_{versio}.json"
    bateria = json.loads(fitxer.read_text(encoding="utf-8"))
    preguntes = bateria["preguntes"]

    # Comprovació prèvia: tots els fitxers font han d'existir al corpus
    inexistents = [(p["id"], f) for p in preguntes for f in p.get("fitxers_font", [])
                   if not (config.DIR_CORPUS / f).exists()]
    if inexistents:
        print("Fitxers font que no existeixen:", *inexistents, sep="\n  ")
        raise SystemExit(1)

    commit = hash_bateria(fitxer)
    print(f"Bateria {bateria['versio']} ({bateria['estat']}), commit {commit[:7]}")
    print(f"Model {config.MODEL_EMBEDDINGS}, k = {config.K}, dispositiu {config.DISPOSITIU}")

    t0 = time.perf_counter()
    index = carregar_index()
    print(f"Càrrega de l'índex i del model: {time.perf_counter() - t0:.1f} s\n")

    files = [avaluar(index, p) for p in preguntes]
    principals = [f for f in files if not f["control"]]
    control = [f for f in files if f["control"]]

    for f in principals:
        estat = f"ENCERT (posició {f['posicio']})" if f["encert"] else "FALLADA"
        print(f"{f['id']:3} {f['dificultat']:7} {estat:20} fonts {f['fonts_trobades']}/{f['fonts_totals']}"
              f"  puntuació màx. {f['puntuacio_max']:.3f}")
        if not f["encert"]:
            print("      recuperats:", *f["recuperats"], sep="\n        ")

    g = resum(principals)
    print(f"\nTOTAL {g['encerts']}/{g['n']}  hit@{config.K} {g['hit@k']:.2f}"
          f"  MRR {g['mrr']:.2f}  cobertura {g['cobertura']:.2f}")

    for titol, camp in [("Per tipus", "tipus"), ("Per dificultat", "dificultat"),
                        ("Per integració", "integracio")]:
        grups = defaultdict(list)
        for f in principals:
            grups[f[camp]].append(f)
        imprimir_grup(titol, grups)

    # Preguntes de control: no tenen fitxers font; s'observa la similitud màxima
    print("\nPreguntes de control (sense resposta al corpus)")
    for f in control:
        print(f"  {f['id']}  puntuació màx. {f['puntuacio_max']:.3f}  top 1: {f['recuperats'][0]}")
    mitjana_p = statistics.mean(f["puntuacio_max"] for f in principals)
    mitjana_c = statistics.mean(f["puntuacio_max"] for f in control)
    print(f"  Mitjana de la puntuació màxima: principals {mitjana_p:.3f}, control {mitjana_c:.3f}")

    # Desament dels resultats
    DIR_RESULTATS.mkdir(exist_ok=True)
    base = DIR_RESULTATS / f"recuperacio_bateria_{versio}"
    meta = {"bateria": bateria["versio"], "commit_bateria": commit,
            "model": config.MODEL_EMBEDDINGS, "k": config.K, "dispositiu": config.DISPOSITIU,
            "data": time.strftime("%Y-%m-%d %H:%M"), "total": g}
    base.with_suffix(".json").write_text(
        json.dumps({"meta": meta, "preguntes": files}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    camps = ["id", "tipus", "dificultat", "integracio", "control", "encert", "posicio", "rr",
             "fonts_trobades", "fonts_totals", "cobertura", "puntuacio_max", "temps_s"]
    with base.with_suffix(".csv").open("w", newline="", encoding="utf-8") as fh:
        escriptor = csv.DictWriter(fh, fieldnames=camps, extrasaction="ignore")
        escriptor.writeheader()
        escriptor.writerows(files)
    print(f"\nResultats desats a {base.name}.json i {base.name}.csv")
