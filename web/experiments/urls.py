from django.urls import path

from . import views

app_name = "experiments"

urlpatterns = [
    path("", views.llista_experiments, name="llista"),
    path("experiment/<int:pk>/", views.detall_experiment, name="experiment"),
    path("experiment/<int:pk>/pregunta/<str:codi>/", views.detall_pregunta, name="pregunta"),
    path("experiment/<int:pk>/exportar.<str:format>", views.exportar, name="exportar"),
]
