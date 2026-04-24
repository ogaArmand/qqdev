from django.urls import path
from . import views
app_name = 'operations'
urlpatterns = [
    # Installations
    path('installations/',                      views.InstallationListView.as_view(),   name='install-list'),
    path('installations/nouvelle/',             views.InstallationCreateView.as_view(), name='install-create'),
    path('installations/<uuid:pk>/',            views.InstallationDetailView.as_view(), name='install-detail'),
    path('installations/<uuid:pk>/modifier/',   views.InstallationUpdateView.as_view(), name='install-update'),
    # Ordres de mission
    path('missions/',                       views.OrdreMissionListView.as_view(),   name='mission-list'),
    path('missions/nouveau/',               views.OrdreMissionCreateView.as_view(), name='mission-create'),
    path('missions/<uuid:pk>/',             views.OrdreMissionDetailView.as_view(), name='mission-detail'),
    path('missions/<uuid:pk>/modifier/',    views.OrdreMissionUpdateView.as_view(), name='mission-update'),
    path('missions/<uuid:pk>/statut/',      views.OrdreMissionStatutView.as_view(), name='mission-statut'),
    path('missions/<uuid:pk>/imprimer/',    views.OrdreMissionPrintView.as_view(),  name='mission-print'),
]
