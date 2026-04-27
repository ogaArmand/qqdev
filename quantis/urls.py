from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenRefreshView
from apps.accounts.views import CustomTokenObtainPairView

admin.site.site_header  = "QUANTIS CI TELECOM"        # bandeau en haut
admin.site.site_title   = "Administration QUANTIS"     # onglet du navigateur  
admin.site.index_title  = "Panneau d'administration — Serenae Group"  # titre de la page d'accueil

urlpatterns = [
    path('admin/', admin.site.urls),
    # Interface web
    path('', include('apps.web.urls', namespace='web')),
    # Auth JWT (API mobile)
    path('api/auth/login/',   CustomTokenObtainPairView.as_view(), name='token_obtain'),
    path('api/auth/refresh/', TokenRefreshView.as_view(),          name='token_refresh'),
    # API REST
    path('api/', include('apps.api.urls')),
    # Documentation
    path('api/schema/', SpectacularAPIView.as_view(),                          name='schema'),
    path('api/docs/',   SpectacularSwaggerView.as_view(url_name='schema'),     name='swagger-ui'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# En développement : servir les fichiers statiques
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

handler403 = 'apps.accounts.error_views.handler403'