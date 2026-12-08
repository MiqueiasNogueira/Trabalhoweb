from django.urls import path

from . import views

app_name = 'eventos'

urlpatterns = [
    # Eventos
    path('', views.lista_eventos, name='lista_eventos'),
    path('novo/', views.criar_evento, name='criar_evento'),
    path('<int:pk>/', views.detalhe_evento, name='detalhe_evento'),
    path('<int:pk>/editar/', views.editar_evento, name='editar_evento'),
    path('<int:pk>/excluir/', views.excluir_evento, name='excluir_evento'),
    # Categorias
    path('categorias/', views.lista_categorias, name='lista_categorias'),
    path('categorias/nova/', views.criar_categoria, name='criar_categoria'),
    path('categorias/<int:pk>/', views.detalhe_categoria, name='detalhe_categoria'),
    path('categorias/<int:pk>/editar/', views.editar_categoria, name='editar_categoria'),
    path('categorias/<int:pk>/excluir/', views.excluir_categoria, name='excluir_categoria'),
    # Locais
    path('locais/', views.lista_locais, name='lista_locais'),
    path('locais/novo/', views.criar_local, name='criar_local'),
    path('locais/<int:pk>/', views.detalhe_local, name='detalhe_local'),
    path('locais/<int:pk>/editar/', views.editar_local, name='editar_local'),
    path('locais/<int:pk>/excluir/', views.excluir_local, name='excluir_local'),
]
