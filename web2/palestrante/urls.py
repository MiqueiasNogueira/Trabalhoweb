from django.urls import path

from . import views

app_name = 'programacao'

urlpatterns = [
    path('', views.index, name='index'),
    # Palestrantes
    path('palestrantes/', views.lista_palestrantes, name='lista_palestrantes'),
    path('palestrantes/novo/', views.criar_palestrante, name='criar_palestrante'),
    path('palestrantes/<int:pk>/', views.detalhe_palestrante, name='detalhe_palestrante'),
    path('palestrantes/<int:pk>/editar/', views.editar_palestrante, name='editar_palestrante'),
    path('palestrantes/<int:pk>/excluir/', views.excluir_palestrante, name='excluir_palestrante'),
    # Atividades
    path('atividades/', views.lista_atividades, name='lista_atividades'),
    path('atividades/novo/', views.criar_atividade, name='criar_atividade'),
    path('atividades/<int:pk>/', views.detalhe_atividade, name='detalhe_atividade'),
    path('atividades/<int:pk>/editar/', views.editar_atividade, name='editar_atividade'),
    path('atividades/<int:pk>/excluir/', views.excluir_atividade, name='excluir_atividade'),
    # Patrocinadores
    path('patrocinadores/', views.lista_patrocinadores, name='lista_patrocinadores'),
    path('patrocinadores/novo/', views.criar_patrocinador, name='criar_patrocinador'),
    path('patrocinadores/<int:pk>/', views.detalhe_patrocinador, name='detalhe_patrocinador'),
    path('patrocinadores/<int:pk>/editar/', views.editar_patrocinador, name='editar_patrocinador'),
    path('patrocinadores/<int:pk>/excluir/', views.excluir_patrocinador, name='excluir_patrocinador'),
]
