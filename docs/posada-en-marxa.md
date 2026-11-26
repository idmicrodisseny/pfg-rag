# Posada en marxa del projecte en un altre equip

Aquest document explica com reproduir el projecte en un equip nou a partir del repositori. El repositori conté tot el codi, la bateria de preguntes i la documentació, però no conté quatre elements que s'han de preparar a part: la documentació del corpus, l'índex vectorial, el registre d'experiments i les claus d'API. Els motius són la mida (l'índex ocupa uns 340 MB), les llicències de les fonts (el corpus es descarrega de cada projecte original) i la seguretat (les claus no es poden publicar).

## Què hi ha al repositori i què no

| Element | Al repositori | Com s'obté en un equip nou |
|---|---|---|
| Codi del motor i de la web | Sí | `git clone` |
| Bateria de preguntes v1 | Sí | `git clone` |
| Corpus (`corpus/raw/`) | Només el commit de cada font | Es descarrega de nou (pas 3) |
| Índex vectorial (`index/chroma/`) | No | Es copia o es reconstrueix (pas 5) |
| Registre (`data/registre.sqlite3`) | No | Es copia o es crea de nou (pas 6) |
| Claus d'API (`.env`) | No (només la plantilla `.env.example`) | Es copia o s'omple a mà (pas 4) |
| Models locals d'Ollama | No | `ollama pull` (pas 7) |

## 1. Clonar el repositori

```powershell
git clone https://github.com/idmicrodisseny/pfg-rag.git C:\dev\pfg-rag
cd C:\dev\pfg-rag
```

## 2. Entorn de Python

Cal Python 3.12. PyTorch per a CUDA 12.4 no té versions per a Python 3.14, de manera que l'entorn s'ha de crear indicant la versió explícitament.

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python --version                        # 3.12.x
pip install -r requirements.txt
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

En un equip sense GPU NVIDIA (per exemple, un Mac), la línia de PyTorch amb `+cu124` no s'instal·la. En aquest cas cal treure del fitxer les dues primeres línies (`--extra-index-url` i `torch==2.6.0+cu124`) i instal·lar `torch==2.6.0` del repositori general. El motor funciona igual, perquè les consultes fan servir la CPU; només la reconstrucció de l'índex serà molt més lenta.

## 3. Corpus

Les cinc fonts es descarreguen amb git sparse-checkout, que només baixa la carpeta de documentació de cada repositori, i es fixen al mateix commit que consta a `corpus/manifest.md`. Així el corpus és idèntic al de l'equip original.

```powershell
function Baixar-Font($nom, $url, $carpeta, $commit) {
    git clone --filter=blob:none --no-checkout $url "corpus\raw\$nom"
    git -C "corpus\raw\$nom" sparse-checkout set $carpeta
    git -C "corpus\raw\$nom" checkout $commit
}
Baixar-Font django https://github.com/django/django.git                     docs    8be9ec4c04115c681b7d78985263591864b2ffe3
Baixar-Font drf    https://github.com/encode/django-rest-framework.git      docs    6f6f44bca2e193509ea108914c9e52b102ec6642
Baixar-Font vue    https://github.com/vuejs/docs.git                        src     40aa88af0094f7bab4aaf786e55c748a6a251d88
Baixar-Font quasar https://github.com/quasarframework/quasar.git            docs    e282e82e21ffda4a0ea171aa4da4625681cb7af3
Baixar-Font docker https://github.com/docker/docs.git                       content d0fb9d7d27a2e45d502a277746c5a6f4a9a687cc
```

Si la carpeta `corpus\raw\<font>` ja existeix buida després del clonatge, cal esborrar-la abans.

## 4. Fitxer `.env`

```powershell
copy .env.example .env
```

S'hi han d'omplir les claus d'API (`GEMINI_API_KEY`, `GROQ_API_KEY` i, més endavant, `DEEPSEEK_API_KEY`). Una alternativa és copiar el `.env` de l'equip original per un mitjà privat. El fitxer no s'ha de pujar mai al repositori ni enviar per correu.

## 5. Índex vectorial

Hi ha dues opcions:

- **Copiar l'índex** (recomanat): copiar la carpeta `index\chroma` de l'equip original. És la manera de garantir que l'índex és exactament el mateix.
- **Reconstruir-lo**: `python -m motor_rag.indexar`. Amb la GPU de l'equip original triga uns vuit minuts; sense GPU pot trigar més d'una hora, i cal canviar `DISPOSITIU = "cuda"` per `"cpu"` a `motor_rag/config.py`. El primer cop es descarrega el model d'embeddings e5 (1,1 GB).

En qualsevol dels dos casos, comprovar que la col·lecció té els 16.384 fragments.

## 6. Registre d'experiments

- **Per continuar els experiments ja començats**: copiar `data\registre.sqlite3` de l'equip original.
- **Per començar de zero**:

```powershell
cd web
python manage.py migrate
python manage.py carregar_dades_inicials
python manage.py createsuperuser
```

## 7. Models locals

Cal instal·lar Ollama i descarregar els quatre models:

```powershell
ollama pull llama3.2:3b
ollama pull phi4-mini
ollama pull qwen3:8b
ollama pull mistral:7b-instruct
ollama list
```

Una etiqueta com `qwen3:8b` pot apuntar a pesos nous si el model s'ha actualitzat des de la primera descàrrega. Per comprovar que són els mateixos models, el digest que mostra `ollama list` ha de coincidir amb el que hi ha al registre (camp versió del model de llenguatge) i al diari d'integració dels models.

## 8. Comprovació final

```powershell
python -m motor_rag.prova_models llama3.2:3b
cd web
python manage.py check
python manage.py runserver
```

## Criteri per als experiments

Els experiments definitius s'han d'executar sempre al mateix equip, el portàtil del TFG (RTX 3050 Laptop de 4 GB, Intel Core i7-11800H, 16 GB de RAM), amb els mateixos digests dels models. Els temps de resposta i el cost local depenen del maquinari, de manera que execucions fetes en equips diferents no són comparables entre si. Un segon equip serveix per desenvolupar la interfície, revisar resultats i redactar la memòria, però no per generar resultats.
