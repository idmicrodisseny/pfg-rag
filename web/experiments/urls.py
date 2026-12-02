from django.urls import path

from . import views, views_gestio

app_name = "experiments"

urlpatterns = [
    path("", views_gestio.inici, name="llista"),
    path("projecte/<int:pk>/", views_gestio.projecte, name="projecte"),
    path("projecte/<int:pk>/corpus/", views_gestio.corpus, name="corpus"),
    path("projecte/<int:pk>/experiment/nou/", views_gestio.experiment_nou, name="experiment_nou"),
    path("experiment/<int:pk>/execucio/", views_gestio.execucio, name="execucio"),
    path("projecte/<int:pk>/consulta/", views_gestio.consulta, name="consulta"),
    path("consulta/<int:pk>/", views_gestio.consulta_resultat, name="consulta_resultat"),
    path("experiment/<int:pk>/", views.detall_experiment, name="experiment"),
    path("experiment/<int:pk>/pregunta/<str:codi>/", views.detall_pregunta, name="pregunta"),
    path("experiment/<int:pk>/exportar.<str:format>", views.exportar, name="exportar"),
    path("experiment/<int:pk>/revisio/", views.revisio_llista, name="revisio_llista"),
    path("experiment/<int:pk>/revisio/<int:avaluacio_id>/", views.revisio_detall, name="revisio"),
]
