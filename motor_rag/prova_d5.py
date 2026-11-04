from . import config
from .recuperacio import carregar_index, recuperar

# Pregunta i fitxers que la responen (n'hi ha prou que n'aparegui un al top k)
CASOS = [
    ("How do I create a custom management command in Django?",
     {"django/docs/howto/custom-management-commands.txt"}),
    ("How can I make several database operations atomic in Django?",
     {"django/docs/topics/db/transactions.txt"}),
    ("How do I restrict an API endpoint to authenticated users in Django REST Framework?",
     {"drf/docs/api-guide/permissions.md", "drf/docs/api-guide/authentication.md"}),
    ("How do I pass data from a parent component to a child component in Vue?",
     {"vue/src/guide/components/props.md"}),
    ("How do I show a notification message to the user with Quasar?",
     {"quasar/docs/src/pages/quasar-plugins/notify.md"}),
    # Integració entre tecnologies
    ("How should a Vue frontend send the CSRF token when calling a Django REST Framework API?",
     {"drf/docs/topics/ajax-csrf-cors.md", "django/docs/howto/csrf.txt", "django/docs/ref/csrf.txt"}),
    ("How do I make my Django service wait until the database container is ready in Docker Compose?",
     {"docker/content/manuals/compose/how-tos/startup-order.md"}),
    ("How should I provide secrets like the Django SECRET_KEY to a container in Docker Compose?",
     {"docker/content/manuals/compose/how-tos/use-secrets.md", "django/docs/howto/deployment/checklist.txt"}),
]

if __name__ == "__main__":
    # Comprovació prèvia: els fitxers esperats han d'existir al corpus
    inexistents = [f for _, esperats in CASOS for f in esperats
                   if not (config.DIR_CORPUS / f).exists()]
    if inexistents:
        print("Fitxers esperats que no existeixen:", *inexistents, sep="\n  ")
        raise SystemExit(1)

    index = carregar_index()
    encerts = 0
    for i, (pregunta, esperats) in enumerate(CASOS, start=1):
        fitxers = [r.node.metadata["fitxer"] for r in recuperar(index, pregunta)]
        posicio = next((p for p, f in enumerate(fitxers, start=1) if f in esperats), None)
        encerts += posicio is not None
        estat = f"ENCERT (posició {posicio})" if posicio else "FALLADA"
        print(f"{i}. {estat}  {pregunta}")
        if not posicio:
            print("   recuperats:", *fitxers, sep="\n     ")

    print(f"\nEncerts: {encerts}/{len(CASOS)} (llindar D5: 6)")
    print("e5 confirmat" if encerts >= 6 else "Cal provar bge-m3")