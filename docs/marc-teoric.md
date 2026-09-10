# Marc teòric

**Projecte:** Comparativa de models de llenguatge grans i petits en un sistema RAG aplicat a documentació i suport tècnic informàtic
**Paquet de treball:** 2.1 (Estat de l'art i domini)
**Versió:** esborrany de la setmana 1-2

---

## 1. Què és un model de llenguatge

### 1.1 La idea bàsica

Un model de llenguatge és un sistema que, donat un fragment de text, calcula quina és la continuació més probable. Res més. Tota la complexitat aparent d'un assistent conversacional es redueix, en el fons, a repetir aquesta operació moltes vegades: rep un text, prediu la paraula següent, l'afegeix al text, i torna a començar.

Aquesta simplicitat és enganyosa, però convé tenir-la present perquè explica bona part del comportament del sistema, incloses les seves limitacions. Un model de llenguatge no consulta res, no raona sobre fets i no sap si el que diu és cert: calcula probabilitats sobre seqüències de text.

### 1.2 Tokens

El model no treballa amb paraules sinó amb **tokens**, que són fragments de text de mida variable. Una paraula curta i freqüent acostuma a ser un sol token; una de llarga o poc habitual es reparteix en diversos. Com a referència aproximada, en català o castellà un token equival a unes tres quartes parts d'una paraula.

Aquesta unitat és important per al projecte per dues raons pràctiques. La primera és que el rendiment dels models s'expressa en **tokens per segon**, que és la mesura que utilitzarem per comparar la velocitat de generació. La segona és que els serveis externs facturen per token consultat i generat, de manera que el cost per consulta es calcula a partir del recompte de tokens. El token és, doncs, el denominador comú de les dues mètriques centrals de la comparació.

### 1.3 Paràmetres i mida del model

Internament, un model és una xarxa neuronal amb un nombre determinat de **paràmetres**: valors numèrics ajustats durant l'entrenament que determinen com es transforma l'entrada en una predicció. Quan es parla d'un model de 3B o de 70B, es fa referència a milers de milions de paràmetres.

La mida importa per tres motius:

- **Capacitat.** Més paràmetres permeten capturar patrons més complexos i emmagatzemar més coneixement del text d'entrenament.
- **Memòria.** Cada paràmetre ocupa espai. Un model de 3B paràmetres amb quantització de 4 bits necessita aproximadament 2 GB; un de 70B en necessitaria uns 40 GB.
- **Velocitat.** Generar cada token exigeix recórrer tots els paràmetres del model, de manera que un model més gran genera més lentament sobre el mateix maquinari.

Aquesta relació entre mida, qualitat i cost és precisament la tensió que el projecte vol examinar.

### 1.4 Entrenament i inferència

Cal distingir dues fases completament diferents:

L'**entrenament** és el procés pel qual es determinen els valors dels paràmetres a partir de grans volums de text. És extraordinàriament costós: requereix milers d'hores de còmput especialitzat i es fa una sola vegada. En aquest projecte no s'entrena cap model.

La **inferència** és l'ús del model ja entrenat per generar respostes. És el que fa Ollama quan executa un model en local i el que fa un servei extern quan es consulta la seva API. És l'única fase que intervé en aquest treball.

Aquesta distinció és rellevant per delimitar l'abast: el projecte integra i compara components existents, no en construeix de nous des de zero.

### 1.5 Quantització

Els paràmetres d'un model s'emmagatzemen originalment amb una precisió numèrica elevada. La **quantització** redueix aquesta precisió —típicament a 4 bits— a canvi d'una pèrdua de qualitat generalment modesta.

L'efecte pràctic és substancial: un model que en precisió original ocuparia 12 GB pot reduir-se a uns 2 GB. És exactament el que fa possible executar models de milers de milions de paràmetres en maquinari de consum, i per tant una condició necessària perquè aquest projecte tingui sentit.

### 1.6 Finestra de context

El model no pot processar una quantitat il·limitada de text. La **finestra de context** és el nombre màxim de tokens que pot tenir en compte simultàniament, incloent-hi tant la pregunta com la resposta que genera.

Aquest límit és una de les raons de ser dels sistemes de recuperació: si es disposa d'un corpus de milers de documents, no és possible enviar-los tots al model. Cal seleccionar-ne prèviament les parts rellevants.

### 1.7 Temperatura i determinisme

En cada pas, el model no tria simplement el token més probable, sinó que mostreja entre els candidats segons la seva probabilitat. La **temperatura** controla aquest mostreig: amb valors alts la selecció és més variada i creativa; amb valor zero el model tendeix a escollir sempre l'opció més probable, cosa que fa la sortida pràcticament determinista.

En aquest projecte la temperatura es fixa a zero. La raó és metodològica: el requisit RVAL-04 exigeix repetir una mateixa bateria de preguntes tres vegades, i només té sentit fer-ho si la variabilitat observada prové del sistema i no de l'atzar de la generació.

---

## 2. Les limitacions que motiven el projecte

De la manera com funciona un model de llenguatge se'n deriven tres limitacions que són, precisament, el problema que els sistemes de recuperació intenten resoldre.

**El coneixement està congelat.** El model només sap el que hi havia al text amb què es va entrenar. Qualsevol informació posterior li és desconeguda, i no hi ha manera d'actualitzar-lo sense reentrenar-lo.

**No té accés a informació privada o específica.** La documentació interna d'una organització, els manuals d'un producte concret o les notes tècniques d'un sistema propietari no formen part del seu entrenament. Per molt gran que sigui el model, no pot respondre sobre allò que mai no ha vist.

**Pot generar informació falsa amb aparença de correcció.** Com que el mecanisme subjacent és predir continuacions probables, el model produeix text plausible tant si el contingut és cert com si no. Aquest fenomen es coneix com a **al·lucinació** i és especialment problemàtic en contextos de suport tècnic, on una resposta errònia però convincent pot induir l'usuari a error.

Aquestes tres limitacions comparteixen una arrel comuna: el model depèn únicament del coneixement que va interioritzar durant l'entrenament. La solució, per tant, passa per proporcionar-li informació externa en el moment de respondre.

---

## 3. Què és un sistema RAG

### 3.1 Definició

**RAG** són les sigles de *Retrieval-Augmented Generation*, que es pot traduir com a generació augmentada per recuperació. És una arquitectura que, abans de demanar una resposta al model, busca en un conjunt de documents els fragments més rellevants per a la pregunta i els incorpora al text que se li envia.

La idea és senzilla i es pot formular així: en comptes de preguntar al model *què saps sobre això*, se li pregunta *tenint aquests documents al davant, què responies a això*. El model deixa de ser una font de coneixement i passa a ser un motor de comprensió i síntesi sobre un material que se li proporciona.

### 3.2 Per què importa especialment als models petits

Aquest canvi de paper té una conseqüència que és el nucli de la hipòtesi d'aquest treball.

Si la resposta depèn del coneixement memoritzat, un model gran té un avantatge clar: n'ha memoritzat més. Però si la informació necessària se li proporciona en el mateix moment de la consulta, l'avantatge es redueix considerablement, perquè la tasca ja no és recordar sinó llegir i sintetitzar. I aquesta segona tasca és molt menys exigent que la primera.

D'aquí la pregunta que articula el projecte: en un domini concret i amb un bon mecanisme de recuperació, ¿quant avantatge li queda realment a un model gran?

### 3.3 El flux complet

Un sistema RAG opera en dues fases. La primera es fa un sol cop i prepara el corpus; la segona s'executa a cada consulta.

**Fase de preparació (indexació)**

```
Documents  →  Neteja  →  Fragmentació  →  Embeddings  →  Índex vectorial
```

1. **Ingestió.** Es carreguen els documents del corpus i se n'extreu el text.
2. **Neteja i normalització.** S'eliminen elements que no aporten contingut (marques de format, capçaleres repetides, navegació) i s'unifica el format.
3. **Fragmentació.** Cada document es divideix en fragments d'una mida manejable. La mida i el solapament entre fragments consecutius són decisions de disseny amb impacte directe en la qualitat del sistema.
4. **Generació d'embeddings.** Cada fragment es converteix en un vector numèric mitjançant un model d'embeddings.
5. **Indexació.** Els vectors s'emmagatzemen a una base de dades vectorial que permet cercar-hi de manera eficient.

**Fase de consulta**

```
Pregunta  →  Embedding  →  Cerca  →  Fragments  →  Prompt  →  Model  →  Resposta
```

1. La pregunta de l'usuari es converteix en un vector amb el mateix model d'embeddings.
2. Es cerquen a l'índex els fragments els vectors dels quals són més propers al de la pregunta.
3. Se'n seleccionen els *k* primers, on *k* és un paràmetre de configuració.
4. Aquests fragments es combinen amb la pregunta per construir el text final que s'envia al model.
5. El model genera la resposta basant-se en el material proporcionat.

### 3.4 Els embeddings i per què funcionen

El component que fa possible la recuperació és l'**embedding**: la representació d'un text com a vector de nombres, típicament de diversos centenars de dimensions.

La propietat que els fa útils és que aquests vectors es construeixen de manera que **la proximitat geomètrica aproxima la similitud semàntica**. Dos textos que parlen del mateix acaben en punts pròxims de l'espai vectorial, encara que no comparteixin cap paraula.

Això és el que distingeix la recuperació semàntica de la cerca per paraules clau. Una cerca convencional de "el servidor no arrenca" no trobaria un document titulat "resolució de fallades d'inicialització del servei"; una cerca per embeddings sí, perquè reconeix que ambdós textos ocupen la mateixa regió semàntica.

### 3.5 El prompt i l'ancoratge al context

Un cop recuperats els fragments, cal construir el text que s'envia al model. Aquesta construcció no és trivial: ha d'instruir el model perquè respongui **exclusivament** a partir del material proporcionat i perquè indiqui quan la informació no hi és present.

El requisit RF-SI-11 del projecte recull explícitament aquesta condició: en avaluar el comportament amb RAG, el sistema no ha d'utilitzar informació externa al corpus actiu. Aconseguir-ho és una qüestió de disseny del prompt i de verificació posterior, i és una de les decisions del paquet 3.2.

---

## 4. Com s'avalua un sistema RAG

Un sistema RAG pot fallar en dos punts diferents, i convé mesurar-los per separat perquè les causes i les solucions són distintes.

**Pot fallar la recuperació.** Si els fragments seleccionats no contenen la informació necessària, cap model podrà respondre correctament, per bo que sigui. Aquí es mesura si el context recuperat conté efectivament la resposta.

**Pot fallar la generació.** Fins i tot amb el context correcte, el model pot interpretar-lo malament, ometre'n informació o afegir-hi contingut que no hi és. Aquí es mesura la fidelitat de la resposta respecte del context i la seva pertinència respecte de la pregunta.

Aquesta separació és important per al treball, perquè si tots els models comparteixen el mateix mecanisme de recuperació, les diferències observades s'atribueixen a la generació i no a la cerca. És precisament el que permet que la comparació sigui justa: mateix corpus, mateixa recuperació, mateix esquema de prompt, i com a única variable el model.

---

## 5. Relació amb la hipòtesi del projecte

El recorregut anterior permet formular amb precisió allò que el treball vol determinar.

Un model gran té més coneixement memoritzat i, en absència de context, això li dona un avantatge clar. Un sistema RAG desplaça el pes de la tasca del coneixement memoritzat cap a la comprensió d'un material proporcionat. La hipòtesi és que aquest desplaçament redueix l'avantatge del model gran fins a un punt en què un model petit executat en local pot resultar una alternativa acceptable, amb els beneficis afegits de control sobre les dades, absència de dependència externa i cost marginal nul per consulta.

Determinar si això és cert, en quin grau i en quins casos, és l'objecte de la validació experimental del projecte.

---

## 6. Webgrafia

Els recursos s'agrupen per bloc temàtic. La columna de la dreta indica l'apartat d'aquest document al qual donen suport. Totes les consultes s'han fet durant el mes de setembre de 2026; la data d'accés s'haurà d'actualitzar a la memòria final.

### 6.1 Conceptes fonamentals

| Recurs | Apartat |
|---|---|
| IBM. *What is RAG (Retrieval Augmented Generation)?* — https://www.ibm.com/think/topics/retrieval-augmented-generation | 3 |
| IBM Research. *What is retrieval-augmented generation?* — https://research.ibm.com/blog/retrieval-augmented-generation-RAG | 2, 3 |
| IBM. *Retrieval Augmented Generation: architectural pattern* — https://www.ibm.com/think/architectures/patterns/genai-rag | 3.3 |
| Hugging Face. *LLM Course* — https://huggingface.co/learn/llm-course | 1 |

Les fonts d'IBM tenen un valor afegit per a aquest projecte, atès que el conjunt de dades d'avaluació prové del seu ecosistema de suport tècnic. La seva descripció del patró RAG identifica quatre components —base de coneixement, recuperador, capa d'integració i generador— i un procés de cinc etapes que va de la consulta de l'usuari fins a la resposta generada, amb atenció específica als processos d'*embedding* i fragmentació. És una descripció coherent amb l'arquitectura adoptada al projecte i útil com a referència de vocabulari.

### 6.2 Documentació oficial de les eines

| Eina | Recurs | Apartat |
|---|---|---|
| LlamaIndex | https://docs.llamaindex.ai | 3.3 |
| Chroma | https://docs.trychroma.com | 3.3 |
| Ollama | https://github.com/ollama/ollama | 1.4, 1.5 |
| Sentence Transformers | https://sbert.net | 3.4 |
| Hugging Face Datasets | https://huggingface.co/docs/datasets | domini |

Aquest bloc constitueix la font primària per a les decisions d'implementació. En cas de discrepància amb qualsevol altre recurs, preval la documentació oficial de l'eina.

### 6.3 Guies pràctiques i exemples

| Recurs | Apartat |
|---|---|
| Hugging Face. *Open-Source AI Cookbook* — https://huggingface.co/learn/cookbook/index | 3.3 |
| Hugging Face. *Advanced RAG* — https://huggingface.co/learn/cookbook/advanced_rag | 3.3, 3.5 |
| Hugging Face. *RAG Evaluation* — https://huggingface.co/learn/cookbook/en/rag_evaluation | 4 |

El recurs d'avaluació és especialment pertinent perquè tracta la construcció d'un conjunt d'avaluació i l'ús d'un model com a jutge automàtic. Hi apareix un criteri directament aplicable al paquet 3.2: els fragments han de ser prou grans per sostenir una resposta però no tant com per diluir les idees individuals, cosa que orienta la decisió sobre la mida de fragmentació.

### 6.4 Avaluació de sistemes RAG

| Recurs | Apartat |
|---|---|
| Ragas. *Documentació oficial* — https://docs.ragas.io | 4 |
| Es, S. et al. *Ragas: Automated Evaluation of Retrieval Augmented Generation* — https://arxiv.org/abs/2309.15217 | 4 |
| ACL Anthology. Versió publicada a EACL 2024, System Demonstrations, 150–158 — https://aclanthology.org/2024.eacl-demo.16/ | 4 |
| Saad-Falcon, J. et al. *ARES: An Automated Evaluation Framework for RAG Systems* — https://arxiv.org/abs/2311.09476 | 4 |

Ragas és la referència directa de les mètriques que recull la proposta aprovada del projecte. Els autors proposen un conjunt de mètriques de fidelitat, pertinència de la resposta i pertinència del context que es poden calcular sense dependre d'anotacions humanes de referència, cosa que redueix substancialment la càrrega d'avaluació manual. ARES constitueix l'alternativa principal i caldrà citar-la en justificar la tria del mètode al paquet 3.2.

### 6.5 Conjunt de dades del domini

| Recurs | Apartat |
|---|---|
| IBM. *TechQA* — https://github.com/IBM/techqa | domini |
| Castelli, V. et al. *The TechQA Dataset* — https://arxiv.org/abs/1911.02984 | domini |
| NVIDIA. *TechQA-RAG-Eval* — https://huggingface.co/datasets/nvidia/TechQA-RAG-Eval | domini |

### 6.6 Articles fundacionals accessibles en línia

Els recursos següents són articles de recerca disponibles en obert. S'inclouen en aquest apartat perquè la seva consulta s'ha fet per via web i disposen d'identificador i adreça estables.

| Recurs | Apartat |
|---|---|
| Vaswani, A. et al. *Attention Is All You Need* — https://arxiv.org/abs/1706.03762 | 1.1 |
| Lewis, P. et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* — https://arxiv.org/abs/2005.11401 | 3.1 |
| Gao, Y. et al. *Retrieval-Augmented Generation for Large Language Models: A Survey* — https://arxiv.org/abs/2312.10997 | 3, 4 |
| Reimers, N. i Gurevych, I. *Sentence-BERT* — https://arxiv.org/abs/1908.10084 | 3.4 |
| Karpukhin, V. et al. *Dense Passage Retrieval* — https://arxiv.org/abs/2004.04906 | 3.4 |
| Ji, Z. et al. *Survey of Hallucination in Natural Language Generation* — https://arxiv.org/abs/2202.03629 | 2, 4 |

Lewis et al. és l'article que introdueix el terme RAG i, per tant, la referència d'origen obligada. La revisió de Gao et al. sistematitza l'evolució dels paradigmes RAG en tres etapes —simple, avançat i modular— i examina els tres fonaments de recuperació, generació i augmentació, cosa que proporciona el vocabulari per situar l'arquitectura triada dins del panorama actual.

### 6.7 Serveis de models externs

| Recurs | Apartat |
|---|---|
| Google AI for Developers — https://ai.google.dev/gemini-api/docs | — |
| Groq. *Documentació de l'API* — https://console.groq.com/docs | — |

Les pàgines de tarifes d'aquests serveis constitueixen la font del preu de referència amb què s'estimarà el cost per consulta, atès que l'accés efectiu es fa mitjançant els seus nivells gratuïts.

---

## 7. Criteri de citació

S'han descartat deliberadament els recursos de tipus enciclopèdic general i les publicacions de divulgació sense autoria identificable. Encara que poden ser útils com a primera orientació, no es consideren citables en un treball acadèmic.

El criteri aplicat és el següent: per a decisions d'implementació preval la documentació oficial de l'eina; per a definicions conceptuals, la font que introdueix el concepte; i per a criteris de configuració, les fonts que aporten evidència experimental.

---

## 8. Pendent

- Lectura efectiva dels recursos i incorporació de citacions al cos del text. La llista anterior delimita l'àmbit de consulta, però només els recursos efectivament utilitzats han de constar a la memòria final.
- Verificació del format de citació exigit per la normativa de la titulació, incloent-hi el tractament de les dates d'accés per a recursos web.
- Registre de tots els recursos en un gestor bibliogràfic per garantir la coherència del format.
- Elaboració d'una figura del flux RAG per substituir els esquemes textuals de l'apartat 3.3.
- Ampliació de l'apartat 4 amb la definició concreta de les mètriques, un cop preses les decisions del paquet 3.2.
