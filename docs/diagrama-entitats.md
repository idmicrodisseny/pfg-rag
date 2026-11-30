# Model d'entitats del registre d'experiments

Aquest document descriu les entitats que el prototip ha de guardar per poder repetir qualsevol experiment i justificar cadascuna de les xifres de la memòria. El diagrama de classes UML de la figura recull les dotze entitats, els seus atributs i les relacions entre elles. Aquestes entitats es convertiran en els models de Django de l'aplicació `experiments`, i Django en generarà les taules de la base de dades SQLite. El codi font del diagrama és al fitxer `diagrama-entitats.mmd`, en format Mermaid, de manera que es pot modificar i tornar a generar.

![Diagrama de classes UML de les entitats del registre](diagrama-entitats.png)

## Notació

Cada caixa representa una entitat amb els seus atributs i el tipus de dada de cadascun. Les fletxes indiquen una associació i van acompanyades de la multiplicitat a cada extrem: «1» vol dir exactament un, «0..1» vol dir cap o un, «*» vol dir qualsevol nombre i «k» vol dir el nombre de fragments recuperats definit a l'experiment. El rombe ple indica una composició, és a dir, una relació en què la part no té sentit sense el tot: si s'elimina el tot, també se n'eliminen les parts. Per exemple, una recuperació no té sentit fora de l'experiment que l'ha generat.

## Entitats d'organització i material de partida

Un **projecte** és el contenidor de nivell més alt i agrupa els corpus i els experiments d'una mateixa línia de treball (RF-UI-01, RD-01). Un **corpus** és el conjunt de documents sobre el qual treballa el sistema RAG i guarda també els paràmetres amb què s'ha indexat (model d'embeddings, mida dels fragments i solapament) i el resultat de la indexació (nombre de fragments, data, dispositiu de càlcul i durada). Cada corpus està format per **documents**, un per fitxer, amb la ruta, la font de procedència, el hash i el nombre de fragments que n'han sortit (RD-02).

El **model de llenguatge** és un catàleg dels models que es poden comparar. Per a cadascun guarda el proveïdor, l'identificador exacte, si és local o extern, la versió (en el cas d'Ollama, el resum criptogràfic dels pesos) i les tarifes públiques per milió de tokens, que serveixen per estimar el cost de les API externes.

Una **bateria** és un conjunt versionat de **preguntes**. Cada pregunta conserva els camps de la bateria v1: codi, text, tipus, dificultat, tecnologies implicades, si és d'integració, si és un cas real, si és una pregunta de control sense resposta al corpus, la resposta de referència, els punts clau, els fitxers font i una nota lliure (que per a les preguntes de control recull com es va verificar que el corpus no conté la resposta). El camp d'idioma permet afegir més endavant preguntes traduïdes al català (D4). Les consultes individuals (RF-UI-07) també es guarden com a preguntes, sense bateria associada.

## Entitats d'execució

Un **experiment** fixa tota la configuració d'una prova (RF-UI-06, RD-03): el corpus i la bateria utilitzats, els models comparats, el nombre de fragments recuperats, el nombre de repeticions, la temperatura, el límit de tokens de sortida, la mida de la finestra de context i la versió del prompt. L'experiment conserva també una còpia del text del prompt, de manera que si la plantilla canvia més endavant, els experiments antics continuen indicant amb quin prompt es van fer.

La **recuperació** és el pas en què el sistema busca a l'índex els fragments més rellevants per a una pregunta. Com que l'índex i el paràmetre k són comuns, tots els models reben el mateix context per a una mateixa pregunta. Per això la recuperació es fa i es guarda una sola vegada per cada parella d'experiment i pregunta, i totes les execucions d'aquella pregunta la comparteixen. Aquesta decisió deixa constància explícita que tots els models es comparen en igualtat de condicions, tal com exigeix el protocol comú de la proposta. La recuperació guarda el temps que ha trigat i dues mesures de diagnòstic de la qualitat de la recuperació: si algun fitxer font de la pregunta apareix entre els cinc primers fragments i en quina posició apareix el primer encert. Cada recuperació retorna k **fragments recuperats**, amb l'ordre, el text i la puntuació de similitud, i cada fragment està vinculat al document del qual prové (RF-UI-10).

Una **execució** és una crida a un model per a una pregunta concreta dins d'una repetició. Guarda la resposta, el temps de generació i el temps total amb resolució de dècimes de segon (RNF-02), els tokens d'entrada i de sortida, el cost estimat en euros, la memòria màxima i el dispositiu per als models locals (D9), si el model s'ha abstingut amb la frase fixa i, si n'hi ha hagut, el missatge d'error. Les mitjanes i les desviacions de les tres repeticions (D7) no es guarden, sinó que es calculen a partir de les execucions en el moment de mostrar-les o exportar-les.

## Entitats d'avaluació

Cada execució té com a màxim una **avaluació**, feta pel model jutge, amb les puntuacions de fidelitat (faithfulness) i de rellevància de la resposta (answer relevancy), el model i la versió del jutge (D10), la resposta completa del jutge i el cost de la crida. Guardar la resposta completa permet revisar després per què el jutge va assignar una puntuació. Finalment, una part de les avaluacions té una **revisió manual**, que recull la fidelitat i la rellevància assignades a mà i si coincideixen amb les del jutge (diferència màxima de 0,25 en totes dues), i que serveix per validar la fiabilitat del jutge sobre una mostra d'unes trenta respostes. La revisió es fa a cegues: la puntuació del jutge només es mostra després de desar la pròpia.
