\- Separades per categoría dificultat i tecnologies

\- Les preguntes marcades amb ★ són casos reals utilitzats a la meva empresa



Factuales ID	Pregunta	Dif.	Tecnologías

* F1 ★ Which Python versions are supported by Django 5.2?	B	Django
* F2 ★ How can I read the value of a Quasar brand color such as primary from JavaScript code?	B	Quasar
* F3 ★ Which Dockerfile syntax allows a RUN instruction to use the host’s SSH agent, for example to clone a private repository during the build?	B	Docker
* F4 ★ In DRF’s PageNumberPagination, which attributes control the default page size, let the client choose a different page size, and limit the maximum?	M	DRF
* F5 Which third-party package does the DRF documentation recommend to allow a frontend served from another origin to call the API (CORS)?	B	DRF + Vue
* F6 How do I run Django database migrations inside a Docker Compose service that is already running?	B	Django + Docker
* F7 What value should the HOST of a Django database connection have when PostgreSQL runs as another service in the same Docker Compose project, and why?	M	Django+Docker
* F8 What do I need to add to a Django project, and which command must I run, to use DRF’s TokenAuthentication?	M	DRF + Django



Comparativas (2 B · 4 M · 2 A)

ID	Pregunta	Dif.	Tecnologías

* C1 ★ What is the difference between ref() and reactive() in Vue 3?	B	Vue
* C2 ★ What is the difference between markRaw() and toRaw() in Vue 3, and when should each be used?	M	Vue
* C3 ★ What are the differences between named volumes and bind mounts in Docker, and when is each recommended?	M	Docker
* C4 What is the difference between static files and media files in Django, and how do STATIC\_ROOT and MEDIA\_ROOT differ?	M	Django
* C5 How does DRF’s Response differ from Django’s HttpResponse and JsonResponse?	B	DRF + Django
* C6 ★ What is the difference between paginating with Django’s Paginator and with DRF’s pagination classes in an API view?	M	DRF + Django
* C7 What are the differences between running a containerized Django app with runserver and with Gunicorn, and which should be used in production?	A	Django + Docker
* C8 ★ What changes when a Django application defined in a Compose file is deployed with docker stack deploy on Docker Swarm instead of docker compose up?	A	Docker + Django


Explicativas (3 B · 3 M · 2 A)



&#x20;  ID	Pregunta	Dif.	Tecnologías

* E1	 What does Django’s collectstatic command do and when does it need to be run?	B	Django
* E2 ★ How does Docker’s build cache decide whether to reuse a layer, and why can a change in requirements.txt not be reflected in the image?	M	Docker
* E3 ★ How does v-model work on a custom Vue 3 component, and how can several values be bound with v-model arguments?	M	Vue
* E4	 What are Quasar boot files, what do they receive, and when are they executed?	B	Quasar
* E5 ★ Why does DRF return 401 for some authentication failures and 403 for others, and how does this help a Vue frontend detect an expired token?	M	DRF + Vue
* E6	 Why must a Django development server inside a container listen on 0.0.0.0 instead of 127.0.0.1 to be reachable through a published port?	B	Django + Docker
* E7 ★ How does server-side pagination in Quasar’s QTable work, and how can it be connected to a paginated DRF endpoint?	A	Quasar + DRF
* E8	 How can a multi-stage Docker build be used to build a Quasar SPA and serve only the compiled files?	A	Docker + Quasar



Síntesis (2 M · 6 A)



&#x20;  ID	Pregunta	Dif.	Tecnologías

* S1	 How should Docker Compose be configured to run a Django project with a PostgreSQL database, including the services and the storage for static and media files? M Django + Docker
* S2	 What should be checked and changed in a Django project’s settings before deploying it to production?	M	Django
* S3 ★ What are the main changes required to upgrade a project from Quasar 1 to Quasar 2?	A	Quasar
* S4	 What are the steps to expose a Django model as a full CRUD API with DRF using a serializer, a viewset and a router?	A	DRF
* S5	 What are the different levels at which input data can be validated in a DRF serializer, and how is each implemented?	A	DRF
* S6 ★ What must be configured on both the DRF backend and a Quasar frontend served from another origin so that the SPA can authenticate with tokens and call the API?   A	DRF + Quasar
* S7	How can Django and DRF permissions be combined so that only the owner of an object can edit it, while other authenticated users can only read it?	A	DRF + Django
* S8	How can a file selected in a Quasar component be uploaded to a DRF endpoint, and what must the DRF view configure to receive it?

