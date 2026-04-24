from django.urls import path
from . import views

app_name = 'clients'

urlpatterns = [
    path('',                          views.ClientListView.as_view(),   name='list'),
    path('nouveau/',                  views.ClientCreateView.as_view(), name='create'),
    path('<uuid:pk>/',                views.ClientDetailView.as_view(), name='detail'),
    path('<uuid:pk>/modifier/',       views.ClientUpdateView.as_view(), name='update'),
    path('<uuid:pk>/contrat/nouveau/',views.ContratCreateView.as_view(),name='contrat-create'),
    # AJAX
    path('ajax/search/',             views.ClientSearchAjax.as_view(), name='ajax-search'),
]
