import os
from pathlib import Path

from dotenv import load_dotenv

# Rutes del projecte
ARREL = Path(__file__).resolve().parent.parent
# Variables d'entorn del fitxer .env (claus d'API i ajustos de l'equip)
load_dotenv(ARREL / ".env")
DIR_CORPUS = ARREL / "corpus" / "raw"
DIR_INDEX = ARREL / "index" / "chroma"
COLLECCIO = "corpus_v1"

# Embeddings (D5)
MODEL_EMBEDDINGS = "intfloat/multilingual-e5-base"
PREFIX_PASSATGE = "passage: "
PREFIX_CONSULTA = "query: "
# Indexació: tots els fragments, amb la GPU. "cuda" al portàtil del TFG (NVIDIA);
# en un Mac amb Apple Silicon es pot posar DISPOSITIU_INDEXACIO=mps al .env
DISPOSITIU = os.getenv("DISPOSITIU_INDEXACIO", "cuda")
# Consultes: una pregunta cada vegada, a la CPU, perquè el model d'embeddings
# no ocupi la memòria de la GPU que necessiten els models d'Ollama
DISPOSITIU_CONSULTA = "cpu"

# Fragmentació i recuperació (D5)
MIDA_FRAGMENT = 400
SOLAPAMENT = 50
K = 5

# Ingestió: extensió dels fitxers de documentació de cada font
EXTENSIONS_PER_FONT = {
    "django": ".txt",   # reStructuredText amb extensió .txt
    "drf": ".md",
    "vue": ".md",
    "quasar": ".md",
    "docker": ".md",
}

# Ingestió de les carpetes de documentació afegides per l'usuari
EXTENSIONS_CARPETA = (".md", ".markdown", ".txt", ".rst")

# Ingestió: rutes que no són contingut de documentació sinó
# infraestructura del lloc web (temes, compilació, instruccions internes)
EXCLUSIONS = (
    "django/docs/_theme/",
    "django/docs/requirements.txt",
    "drf/docs/theme/",
    "quasar/docs/build/",
    "quasar/docs/README.md",
    "quasar/docs/AGENTS.md",
)

# Variables d'entorn (claus d'API i paràmetres de reproductibilitat), llegides de .env
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
# Proveïdor fix dins d'OpenRouter (p. ex. el que es triï a la prova); buit = el que triï OpenRouter
OPENROUTER_PROVEIDOR = os.getenv("OPENROUTER_PROVEIDOR", "")
SEED = int(os.getenv("SEED", "42"))

# Generació (D7, D8 i prompt v1)
TEMPERATURA = 0.0
MAX_TOKENS = 512
NUM_CTX = 4096
VERSIO_PROMPT = "v1"
# Raonament intern de Gemini 3.x. gemini-3.8-flash no admet MINIMAL; amb LOW, el nivell
# més baix que admet, no genera tokens de raonament (prova del 30-11-2026), com qwen3 sense "think"
GEMINI_NIVELL_PENSAMENT = os.getenv("GEMINI_NIVELL_PENSAMENT") or "LOW"

# Hipòtesis per estimar el cost (D9), decidides el 2-12-2026
# Potència durant la generació local: cota superior amb la GPU i el processador al màxim,
# perquè els models no caben sencers a la GPU i una part s'executa al processador.
#   GPU RTX 3050 Laptop: 60 W (nvidia-smi, Max Power Limit)
#   CPU Intel Core i7-11800H: 45 W (potència de disseny del fabricant, TDP)
POTENCIA_INFERENCIA_W = 60 + 45
# Preu mitjà de l'electricitat per a llars a Espanya, primer semestre de 2025 (Eurostat, nrg_pc_204,
# consum de 2.500 a 5.000 kWh/any, impostos inclosos): 26,1 € per 100 kWh
PREU_KWH_EUR = 0.261
# Canvi de referència del BCE de l'11-11-2026: 1 EUR = 1,1127 USD
TIPUS_CANVI_USD_EUR = round(1 / 1.1127, 4)

# Model jutge (D10): DeepSeek, compatible amb l'API d'OpenAI
JUTGE_MODEL = "deepseek-flash"
JUTGE_URL = "https://api.deepseek.com"
