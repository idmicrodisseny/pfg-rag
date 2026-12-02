"""Llançament de les tasques llargues en segon pla des de la interfície web.

L'execució d'un experiment, l'avaluació amb el jutge i la indexació poden durar
hores, de manera que no es fan dins de la petició web: s'engega l'ordre de
gestió corresponent com un procés independent, amb la sortida en un fitxer de
results/, i les pantalles consulten el registre per mostrar-ne l'avenç.
"""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from django.conf import settings

ARREL = Path(settings.BASE_DIR).parent
DIR_REGISTRES = ARREL / "results"


def llancar(args, nom):
    """Engega `python <args>` en segon pla. Retorna la ruta del fitxer de sortida."""
    DIR_REGISTRES.mkdir(exist_ok=True)
    sortida = DIR_REGISTRES / f"{nom}_{datetime.now():%Y%m%d_%H%M%S}.txt"
    entorn = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}
    opcions = {}
    if os.name == "nt":   # Windows: el procés continua encara que es tanqui el servidor web
        opcions["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        opcions["start_new_session"] = True
    with open(sortida, "w", encoding="utf-8") as f:
        subprocess.Popen([sys.executable, *args], stdout=f, stderr=subprocess.STDOUT,
                         cwd=settings.BASE_DIR, env=entorn, **opcions)
    return sortida


def executar_experiment(experiment):
    return llancar(["-u", "manage.py", "executar_experiment", str(experiment.pk)], f"exec_{experiment.pk}")


def avaluar_experiment(experiment):
    return llancar(["-u", "manage.py", "avaluar_experiment", str(experiment.pk)], f"avaluacio_{experiment.pk}")


def reindexar():
    """Reconstrueix l'índex del corpus (motor_rag.indexar) i després actualitza el registre."""
    return llancar(["-u", "-c",
                    "import subprocess, sys; "
                    "r = subprocess.run([sys.executable, '-u', '-m', 'motor_rag.indexar'], cwd='..'); "
                    "sys.exit(r.returncode or subprocess.run([sys.executable, '-u', 'manage.py', "
                    "'carregar_dades_inicials']).returncode)"],
                   "indexacio")


def indexar_carpeta(projecte, nom):
    """Indexa una carpeta afegida (corpus/usuari/<nom>) i la registra al projecte."""
    carpeta = f"corpus/usuari/{nom}"
    return llancar(["-u", "-c",
                    "import subprocess, sys; "
                    f"r = subprocess.run([sys.executable, '-u', '-m', 'motor_rag.indexar', '--carpeta', '{carpeta}', "
                    f"'--colleccio', 'corpus_{nom}'], cwd='..'); "
                    "sys.exit(r.returncode or subprocess.run([sys.executable, '-u', 'manage.py', "
                    f"'registrar_corpus', '{projecte.pk}', '{nom}']).returncode)"],
                   f"indexacio_{nom}")


def consulta(experiment, pregunta):
    """Executa una consulta individual: una pregunta, una repetició, amb els models triats."""
    return llancar(["-u", "manage.py", "executar_experiment", str(experiment.pk), "--pregunta", str(pregunta.pk)],
                   f"consulta_{experiment.pk}")


def ultimes_linies(ruta, n=12):
    """Últimes línies d'un fitxer de sortida, per mostrar-les a la pantalla."""
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []


def ultim_registre(nom):
    """Fitxer de sortida més recent d'una tasca (per exemple exec_2)."""
    fitxers = sorted(DIR_REGISTRES.glob(f"{nom}_2*.txt"))
    return fitxers[-1] if fitxers else None
