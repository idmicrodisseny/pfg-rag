import re

from llama_index.core import Document
from llama_index.core.node_parser import SentenceSplitter
from transformers import AutoTokenizer

from . import config

RE_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
RE_TITOL = re.compile(r"^title:\s*['\"]?(.*?)['\"]?\s*$", re.MULTILINE)
# Línia formada només per etiquetes HTML/components o per un shortcode de Hugo
RE_LINIA_SOROLL = re.compile(r"^\s*(?:(?:<[^>]*>\s*)+|\{\{[<%].*?[%>]\}\})\s*$")
# Àncora al final d'un títol: "## Basic Example {#basic-example}"
RE_ANCORA = re.compile(r"\s*\{#[\w-]+\}\s*$")
RE_LINIES_BUIDES = re.compile(r"\n{3,}")


def netejar_markdown(text):
    """Treu la capçalera YAML i el soroll de maquetació, respectant els blocs de codi.
    Retorna (text_net, titol)."""
    titol = ""
    m = RE_FRONT_MATTER.match(text)
    if m:
        t = RE_TITOL.search(m.group(1))
        if t:
            titol = t.group(1).strip()
        text = text[m.end():]

    linies = []
    dins_codi = False
    for linia in text.splitlines():
        if linia.lstrip().startswith("```"):
            dins_codi = not dins_codi
        elif not dins_codi:
            if RE_LINIA_SOROLL.match(linia):
                continue
            linia = RE_ANCORA.sub("", linia)
        linies.append(linia)

    text = RE_LINIES_BUIDES.sub("\n\n", "\n".join(linies)).strip()
    return text, titol


def carregar_corpus(fonts=None):
    """Llegeix i neteja els fitxers de documentació; retorna una llista de Document."""
    fonts = fonts or list(config.EXTENSIONS_PER_FONT)
    documents = []

    for font in fonts:
        dir_font = config.DIR_CORPUS / font
        extensio = config.EXTENSIONS_PER_FONT[font]

        for ruta in sorted(dir_font.rglob(f"*{extensio}")):
            # D5: s'exclouen els fitxers de l'arrel de cada repositori
            if ruta.parent == dir_font:
                continue
            fitxer = ruta.relative_to(config.DIR_CORPUS).as_posix()
            if fitxer.startswith(config.EXCLUSIONS):
                continue

            text = ruta.read_text(encoding="utf-8")
            titol = ""
            if extensio == ".md":
                text, titol = netejar_markdown(text)

            # Pàgines sense contingut propi (p. ex. índexs de secció de Docker)
            if not text.strip():
                continue

            # Si el títol només era a la capçalera, s'afegeix al text
            if titol and not text.startswith("#"):
                text = f"# {titol}\n\n{text}"

            documents.append(Document(
                id_=fitxer,
                text=text,
                metadata={"tecnologia": font, "fitxer": fitxer, "titol": titol},
                excluded_embed_metadata_keys=["tecnologia", "fitxer", "titol"],
                excluded_llm_metadata_keys=["tecnologia", "fitxer", "titol"],
            ))

    return documents



def carregar_carpeta(carpeta):
    """Llegeix una carpeta de documentació qualsevol (corpus afegit per l'usuari).

    Es llegeixen tots els fitxers Markdown, de text i reStructuredText de la carpeta
    i de les seves subcarpetes. La ruta de cada document es desa relativa a la
    carpeta pare, de manera que comença pel nom de la carpeta (que fa de font).
    """
    from pathlib import Path
    carpeta = Path(carpeta)
    documents = []
    for ruta in sorted(carpeta.rglob("*")):
        if not ruta.is_file() or ruta.suffix.lower() not in config.EXTENSIONS_CARPETA:
            continue
        fitxer = ruta.relative_to(carpeta.parent).as_posix()
        text = ruta.read_text(encoding="utf-8", errors="replace")
        titol = ""
        if ruta.suffix.lower() in (".md", ".markdown"):
            text, titol = netejar_markdown(text)
        if not text.strip():
            continue
        if titol and not text.startswith("#"):
            text = f"# {titol}\n\n{text}"
        documents.append(Document(
            id_=fitxer, text=text,
            metadata={"tecnologia": carpeta.name, "fitxer": fitxer, "titol": titol},
            excluded_embed_metadata_keys=["tecnologia", "fitxer", "titol"],
            excluded_llm_metadata_keys=["tecnologia", "fitxer", "titol"],
        ))
    return documents


def fragmentar(documents):
    """Divideix els documents en fragments de MIDA_FRAGMENT tokens del model d'embeddings."""
    tokenitzador = AutoTokenizer.from_pretrained(config.MODEL_EMBEDDINGS)
    divisor = SentenceSplitter(
        chunk_size=config.MIDA_FRAGMENT,
        chunk_overlap=config.SOLAPAMENT,
        tokenizer=lambda text: tokenitzador.encode(text, add_special_tokens=False),
    )
    return divisor.get_nodes_from_documents(documents, show_progress=True)