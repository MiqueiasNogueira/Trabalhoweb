from django.urls import path

from . import views

app_name = 'participante'

urlpatterns = [
    path('', views.cadastrar_participante, name='cadastrar_participante'),
    path('inscricoes/', views.listar_inscricoes, name='listar_inscricoes'),
    path('sair_do_evento/<int:participante_id>/', views.sair_evento, name='sair_evento'),
]
