"""
URL configuration for core project.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.shortcuts import render
from django.urls import include, path
from django.views.decorators.http import require_GET

from . import views as core_views


@require_GET
def home(request):
    return render(request, 'home.html')


urlpatterns = [
    path('', home, name='home'),
    path('admin/', admin.site.urls),
    path('accounts/cadastro/', core_views.cadastro, name='cadastro'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('eventos/', include('eventos.urls')),
    path('palestrante/', include('palestrante.urls')),
    path('participante/', include('participante.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
