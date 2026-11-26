"""Plantilles de prompt versionades.

Cada versió fixa el missatge de sistema i el missatge d'usuari. Els experiments
desen la versió i el text del prompt, de manera que una versió publicada
no s'ha de modificar mai: qualsevol canvi es fa en una versió nova.
"""

import re

FRASE_ABSTENCIO = "The provided documentation does not contain this information."

PROMPTS = {
    # v1 = plantilla B (decisió del 21 d'octubre de 2026): mateix missatge de sistema
    # per a tots els models, només el context, frase fixa d'abstenció, sense citacions
    # obligatòries ni raonament pas a pas, resposta en anglès.
    "v1": {
        # Text idèntic al de docs/template.txt (commit 3befc07, 2 de novembre de 2026)
        "sistema": (
            "You are a technical support assistant for web projects built with Django,\n"
            "Django REST Framework, Vue, Quasar and Docker.\n"
            "Answer the question using ONLY the information in the context below.\n"
            "Do not use any prior knowledge.\n"
            "If the context does not contain the answer, reply exactly:\n"
            f'"{FRASE_ABSTENCIO}"\n'
            "Be concise and precise."
        ),
        "usuari": "Context:\n{context}\n\nQuestion: {pregunta}",
    },
}


def missatges(pregunta, context, versio="v1"):
    """Retorna el missatge de sistema i el missatge d'usuari d'una versió del prompt."""
    plantilla = PROMPTS[versio]
    return plantilla["sistema"], plantilla["usuari"].format(context=context, pregunta=pregunta)


def text_complet(versio="v1"):
    """Text de la plantilla tal com es desa a l'experiment."""
    plantilla = PROMPTS[versio]
    return f"[system]\n{plantilla['sistema']}\n\n[user]\n{plantilla['usuari']}"


# Arrel comuna de la frase d'abstenció i de les variants que fan servir alguns models
# ("does not contain information on <tema>")
ARREL_ABSTENCIO = "the provided documentation does not contain"


def es_abstencio(resposta):
    """Cert si la resposta és només una abstenció.

    Compta com a abstenció la frase fixa i les variants que comencen igual i
    només hi afegeixen el tema de la pregunta. No ho és si, després de la frase,
    el model continua responent (per exemple amb coneixement extern al corpus):
    aquest cas es tracta com una resposta i l'avalua el jutge.
    """
    text = " ".join(resposta.lower().split())
    if not text.startswith(ARREL_ABSTENCIO):
        return False
    # Final de la primera frase: un punt seguit d'espai o de final de text
    # (els punts de "Django 5.2" o "3.x" no tanquen la frase)
    final = re.search(r"\.(\s|$)", text)
    return final is None or not text[final.end():].strip()


def es_abstencio_literal(resposta):
    """Cert si el model ha reproduït exactament la frase fixa del prompt."""
    return " ".join(resposta.split()).rstrip(".") == FRASE_ABSTENCIO.rstrip(".")
