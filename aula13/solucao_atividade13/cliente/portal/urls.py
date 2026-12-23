from django.urls import path
from . import views

urlpatterns = [
    path("", views.catalogo, name="catalogo"),
    path("pedido/", views.fazer_pedido, name="fazer_pedido"),
]
