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

# Hipòtesis per estimar el cost (D9). Mentre valguin None, el cost no es calcula
# i es pot recalcular més endavant a partir dels temps i dels tokens desats.
POTENCIA_GPU_W = None        # potència màxima de la GPU (nvidia-smi -q -d POWER)
PREU_KWH_EUR = None          # preu de l'electricitat, en euros per kWh
TIPUS_CANVI_USD_EUR = None   # euros per dòlar, per a les tarifes publicades en dòlars

# Model jutge (D10): DeepSeek, compatible amb l'API d'OpenAI
JUTGE_MODEL = "deepseek-flash"
JUTGE_URL = "https://api.deepseek.com"
