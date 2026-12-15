"""URLs principais do projeto: o admin e as rotas do app chamados."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('chamados.urls')),
]
