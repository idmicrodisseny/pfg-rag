# Mapa del codi i dels fitxers del projecte

Aquest document descriu els fitxers que fa servir el prototip, què fa cadascun i per què existeix. Està ordenat per carpetes, seguint el recorregut de les dades: des de la documentació original fins al registre dels experiments. Estat a 26 de novembre de 2026.

## Visió de conjunt

El projecte té dues peces de codi separades. El **motor RAG** (`motor_rag/`) és un paquet de Python que llegeix el corpus, construeix l'índex, recupera fragments i parla amb els models de llenguatge. L'**aplicació web** (`web/`) és un projecte Django que guarda el registre dels experiments i oferirà les pantalles. L'aplicació web només accedeix al motor a través d'un únic fitxer, `web/experiments/serveis.py`. Aquesta separació respon al requisit RNF-08, que exigeix mòduls diferenciats, i permet provar el motor des de la línia d'ordres sense la web.

```
pfg-rag/
├── corpus/raw/        documentació original (5 fonts)
├── index/chroma/      índex vectorial persistent
├── evaluation/        bateria de preguntes
├── motor_rag/         motor RAG (paquet de Python)
├── web/               aplicació Django i registre
├── data/              base de dades del registre
├── results/           resultats de les proves
└── docs/              documentació de treball
```

## Configuració de l'entorn (arrel)

| Fitxer | Què fa | Per què |
|---|---|---|
| `.env` | Guarda les claus d'API (Gemini, Groq, DeepSeek), l'adreça d'Ollama i la llavor aleatòria. | Les claus no poden anar al codi ni al repositori. És exclòs de git. |
| `.env.example` | Plantilla del `.env` amb les claus buides. | Documenta quines variables calen per reproduir l'entorn en un altre equip. |
| `.gitignore` | Indica a git quins fitxers no s'han de versionar: entorns virtuals, `.env`, índex, base de dades i resultats generats. | Evita pujar secrets i fitxers grans o regenerables. |
| `requirements.in` | Llista llegible de les dependències directes. | És el que es modifica quan s'afegeix una llibreria. |
| `requirements.txt` | Versions exactes de tots els paquets, amb PyTorch fixat a la variant CUDA 12.4. | Permet reproduir l'entorn exacte (incidència de PyTorch per a CPU del 2 de novembre). |
| `venv/` | Entorn virtual de Python 3.12 amb el motor i Django. | És l'únic entorn que s'ha de fer servir. `venv312` i `venv-314-old` són entorns antics que es poden esborrar. |

## Corpus i índex

| Fitxer o carpeta | Què fa | Per què |
|---|---|---|
| `corpus/raw/<font>/` | Documentació oficial de Django, DRF, Vue, Quasar i Docker, descarregada amb git sparse-checkout el 9 d'octubre. | És la base de coneixement del RAG. No s'entrena cap model amb ella: només s'hi busca. |
| `corpus/manifest.md` | Per a cada font: data de descàrrega, hash del commit, nombre de fitxers i llicència. | Permet tornar a descarregar exactament la mateixa versió de la documentació i justificar-ne l'ús legal. |
| `index/chroma/` | Índex vectorial de Chroma amb els 16.384 fragments i els seus embeddings. | Es calcula una sola vegada i el comparteixen tots els models, cosa que garanteix que es comparen en igualtat de condicions. |

## Bateria de preguntes

| Fitxer | Què fa | Per què |
|---|---|---|
| `evaluation/bateria/preguntes_v0.json` | Esborrany de la bateria. | Conserva la història de la redacció. |
| `evaluation/bateria/preguntes_v1.json` | Bateria congelada: 32 preguntes principals i 4 de control, amb tipus, dificultat, tecnologies, resposta de referència, punts clau i fitxers font. | És l'única versió que es fa servir als experiments (commit `c37e91e`). Les preguntes de control mesuren si els models s'abstenen quan el corpus no té la resposta. |

## Motor RAG (`motor_rag/`)

### `config.py`
Centralitza tots els paràmetres del motor: rutes del corpus i de l'índex, nom de la col·lecció, model d'embeddings i prefixos (D5), mida dels fragments, solapament i k (D5), extensions i exclusions de la ingestió, dispositius de càlcul, claus llegides del `.env`, i paràmetres de generació (temperatura 0, 512 tokens de sortida, finestra de 4.096 tokens, versió del prompt). Existeix perquè cap altre fitxer tingui valors escrits a mà: si es canvia una decisió, es canvia en un sol lloc.

La indexació fa servir la GPU (`DISPOSITIU`), però les consultes fan servir la CPU (`DISPOSITIU_CONSULTA`). Calcular el vector d'una sola pregunta a la CPU és gairebé instantani, i així el model d'embeddings no ocupa la memòria de la GPU que necessiten els models d'Ollama.

### `corpus.py`
- `netejar_markdown(text)`: treu la capçalera YAML, les línies que només són etiquetes HTML o codis de maquetació i les àncores dels títols, sense tocar els blocs de codi. Retorna el text net i el títol.
- `carregar_corpus(fonts)`: recorre les cinc fonts, aplica les exclusions de D5 (fitxers de l'arrel i d'infraestructura del lloc web), neteja el Markdown, descarta les pàgines buides i crea un document de LlamaIndex per fitxer amb les metadades de tecnologia, fitxer i títol.
- `fragmentar(documents)`: divideix els documents en fragments de 400 tokens amb solapament de 50, comptant els tokens amb el mateix tokenitzador del model e5.

Per què: la qualitat de la recuperació depèn que el text indexat sigui contingut real i no soroll de maquetació, i que els fragments es mesurin en les mateixes unitats que fa servir el model d'embeddings.

### `recuperacio.py`
- `model_embeddings(dispositiu)`: crea el model e5 amb els prefixos `passage:` i `query:` que exigeix.
- `construir_index(fragments)`: calcula els embeddings i els desa a Chroma, substituint l'índex anterior.
- `carregar_index()`: obre l'índex ja construït sense recalcular res.
- `recuperar(index, pregunta, k)`: retorna els k fragments més semblants amb la puntuació de similitud.
- `construir_context(resultats)`: converteix els fragments en el text de context del prompt, numerats i amb el fitxer d'origen.

Per què: és el nucli del RAG i separa la construcció de l'índex (lenta, una vegada) de la consulta (ràpida, a cada pregunta).

### `indexar.py`
Programa que construeix l'índex de punta a punta (`python -m motor_rag.indexar`) i informa del nombre de fragments, del dispositiu i del temps de cada fase. En acabar comprova quants fragments hi ha realment desats a Chroma, mesura afegida després de la incidència de la col·lecció desapareguda.

### `prompt.py`
- `PROMPTS`: les plantilles versionades. La v1 reprodueix exactament `docs/template.txt`.
- `missatges(pregunta, context, versio)`: omple la plantilla i retorna el missatge de sistema i el d'usuari.
- `text_complet(versio)`: el text de la plantilla tal com es desa a cada experiment.
- `es_abstencio(resposta)`: detecta si la resposta és només una abstenció, acceptant les variants que hi afegeixen el tema; si el model continua responent després de la frase, no compta com a abstenció.
- `es_abstencio_literal(resposta)`: detecta si el model ha reproduït la frase exacta.

Per què: tots els models han de rebre exactament el mateix prompt, i una versió publicada no es pot modificar. La detecció de l'abstenció es fa en un sol lloc perquè el criteri sigui el mateix a tot arreu.

### `models.py`
- `generar(proveidor, identificador, pregunta, context, ...)`: punt d'entrada únic. Envia la pregunta a Ollama, Google o Groq amb els mateixos paràmetres i retorna un `ResultatGeneracio` amb la resposta, el temps, els tokens d'entrada, sortida i raonament, la versió del model, la memòria i el dispositiu, o bé l'error.
- `preparar_model_local(identificador)`: carrega un model d'Ollama a memòria abans de mesurar, perquè el temps de càrrega no es compti com a temps de generació.
- `_generar_ollama`, `_generar_google`, `_generar_groq`: la connexió concreta amb cada proveïdor. A Ollama es desactiva el raonament intern als models que en tenen (qwen3).
- `_memoria_ollama`, `_versio_ollama`: obtenen la memòria que ocupa el model i quina part és a la GPU (D9), i el digest que identifica els pesos exactes.
- `_reintentar`: torna a provar fins a cinc vegades quan una API respon que s'ha superat el límit de peticions.

Per què: la comparació només és justa si tots els models es criden de la mateixa manera, i el registre necessita les mateixes mesures de tots. Els errors es retornen en lloc d'aturar el programa perquè una fallada puntual no interrompi una bateria de centenars d'execucions.

### `avaluacio.py`
Buit. Contindrà el càlcul de les mètriques i la crida al model jutge (paquet de treball 5).

### Programes de prova
| Fitxer | Què fa | Per què |
|---|---|---|
| `prova_recuperacio.py` | Fa unes quantes preguntes i mostra els fitxers recuperats, la puntuació i el temps. | Comprovació ràpida que la recuperació funciona (pas 7 del motor). |
| `prova_d5.py` | Prova de les 8 preguntes per validar el model e5 (resultat 7/8, MRR 0,60). | Era la condició de D5 per confirmar e5 o canviar a bge-m3. |
| `prova_bateria.py` | Recuperació diagnòstica sobre la bateria v1 (29/32, MRR 0,68); desa els resultats a `results/`. | Mesura la qualitat de la recuperació abans d'avaluar els models. |
| `prova_models.py` | Recupera el context de F1 i K1, allibera la GPU i envia les dues preguntes a cada model disponible. Amb `--llistar-gemini` mostra els models Flash disponibles. | Prova d'integració del paquet 4.2. |

## Aplicació web (`web/`)

### Configuració del projecte
| Fitxer | Què fa | Per què |
|---|---|---|
| `manage.py` | Punt d'entrada de les ordres de Django (`migrate`, `runserver`, ordres pròpies). | Estàndard de Django. |
| `config/settings.py` | Configuració: afegeix l'arrel del repositori a la ruta de Python per poder importar `motor_rag`, activa l'aplicació `experiments`, situa la base de dades a `data/registre.sqlite3` i fixa el català i l'hora de Madrid. | Connecta la web amb el motor i amb el registre. |
| `config/urls.py` | Rutes de la web; ara només l'administració. | S'hi afegiran les pantalles. |
| `config/asgi.py`, `config/wsgi.py` | Punts d'entrada per a servidors web. | Generats per Django; el prototip no els fa servir. |

### Aplicació `experiments/`
| Fitxer | Què fa | Per què |
|---|---|---|
| `models.py` | Les dotze entitats del registre (projecte, corpus, document, model de llenguatge, bateria, pregunta, experiment, recuperació, fragment recuperat, execució, avaluació i revisió manual) amb les seves relacions i restriccions d'unicitat. | És el registre que fa els experiments reproduïbles (RD-01 a RD-05). Segueix el diagrama `docs/diagrama-entitats.png`. |
| `migrations/0001_initial.py` | Instruccions que creen les taules a la base de dades. | Permeten reconstruir la base de dades en qualsevol equip. |
| `admin.py` | Registra les entitats a l'administració de Django. | Permet consultar el registre mentre no hi ha pantalles pròpies. |
| `apps.py` | Nom de l'aplicació («Registre d'experiments»). | Estàndard de Django. |
| `serveis.py` | Frontera amb el motor: `parametres_corpus()`, `estat_index()` (fragments per fitxer, llegits de Chroma) i `ruta_document()`. | És l'únic fitxer de la web que importa `motor_rag` (RNF-08). Aquí s'hi afegiran la recuperació i la generació per als experiments. |
| `management/commands/carregar_dades_inicials.py` | Ordre que carrega o actualitza el projecte, el corpus amb els 2.193 documents i el seu hash, els 6 models i la bateria v1, tot en una sola transacció. | El registre necessita el material de partida abans de poder llançar experiments. Es pot repetir sense duplicar res. |
| `dades/models_llm.json` | Catàleg dels sis models de la comparació (D1). | Separa les dades del codi: canviar un identificador no obliga a tocar Python. |
| `views.py`, `tests.py` | Buits. | Hi aniran les pantalles i les proves. |

## Dades i resultats

| Fitxer | Què fa | Per què |
|---|---|---|
| `data/registre.sqlite3` | Base de dades del registre d'experiments. | No es versiona: el que es comparteix són les exportacions en CSV o JSON. |
| `results/recuperacio_bateria_v1.csv` i `.json` | Resultat de la prova de recuperació diagnòstica. | Dades de la memòria sobre la qualitat de la recuperació. |

## Documentació de treball (`docs/`)

| Fitxer | Contingut |
|---|---|
| `template.txt` | Plantilla del prompt v1. És la font del text de `motor_rag/prompt.py`. |
| `Decisions.txt` | Resum de les decisions tancades. |
| `entorn.txt` | Llista de paquets i versions instal·lats. |
| `diagrama-entitats.md`, `.png`, `.mmd` | Diagrama UML del registre, la seva explicació i el codi font. |
| `marc-teoric.md` | Esborrany del marc teòric. |
| `proposta de preguntes.md` i `.txt` | Proposta inicial de la bateria. |
| `Control_requisits_funcionals.xlsx` | Seguiment de l'estat dels requisits funcionals. |
| `Matriz Trazabilidad y Paquetes.docx` | Matriu de traçabilitat entre requisits i paquets de treball. |
| `Memoria_TFG_esborrany.docx` | Esborrany de la memòria. |

## Fitxers sobrers

Les carpetes `corpus/__init__.py`, `retrieval/`, `models/` (a l'arrel), `evaluation/__init__.py` i `scripts/` són restes de l'estructura inicial: contenen fitxers buits o res. El codi real és a `motor_rag/`. Es poden eliminar quan es vulgui, excepte `evaluation/bateria/` i `corpus/raw/`, que contenen dades.

Les carpetes `corpus/raw/<font>/` estan registrades a git com a referències a altres repositoris i no com a fitxers. Això vol dir que qui cloni el repositori no rebrà la documentació, sinó només el commit de cada font. Per reproduir el corpus cal tornar-la a descarregar seguint `corpus/manifest.md`, que conté aquests mateixos commits.
