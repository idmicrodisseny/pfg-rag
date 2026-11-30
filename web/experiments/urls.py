from django.urls import path

from . import views

app_name = "experiments"

urlpatterns = [
    path("", views.llista_experiments, name="llista"),
    path("experiment/<int:pk>/", views.detall_experiment, name="experiment"),
    path("experiment/<int:pk>/pregunta/<str:codi>/", views.detall_pregunta, name="pregunta"),
    path("experiment/<int:pk>/exportar.<str:format>", views.exportar, name="exportar"),
    path("experiment/<int:pk>/revisio/", views.revisio_llista, name="revisio_llista"),
    path("experiment/<int:pk>/revisio/<int:avaluacio_id>/", views.revisio_detall, name="revisio"),
]
