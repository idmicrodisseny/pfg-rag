import sys
import time

from .recuperacio import carregar_index, recuperar

PREGUNTES = [
    "How do I serialize a model with a nested relationship in Django REST Framework?",
    "How do I pass environment variables to a service in Docker Compose?",
    "What is the difference between a computed property and a method in Vue?",
]

if __name__ == "__main__":
    preguntes = sys.argv[1:] or PREGUNTES

    t0 = time.perf_counter()
    index = carregar_index()
    print(f"Càrrega de l'índex i del model: {time.perf_counter() - t0:.1f} s")

    for pregunta in preguntes:
        t = time.perf_counter()
        resultats = recuperar(index, pregunta)
        temps = time.perf_counter() - t
        print(f"\n{pregunta}  ({temps:.2f} s)")
        for r in resultats:
            print(f"  {r.score:.3f}  {r.node.metadata['fitxer']}")