from django.urls import path
from . import views
app_name = 'incidents'
urlpatterns = [
    path('',                            views.IncidentListView.as_view(),   name='list'),
    path('nouveau/',                    views.IncidentCreateView.as_view(), name='create'),
    path('<uuid:pk>/',                  views.IncidentDetailView.as_view(), name='detail'),
    path('<uuid:pk>/statut/',           views.IncidentStatutView.as_view(), name='statut'),
    path('<uuid:pk>/commenter/',        views.CommentaireCreateView.as_view(), name='commenter'),
    # Portail client
    path('signaler/',                   views.SignalerIncidentView.as_view(), name='signaler'),
]
