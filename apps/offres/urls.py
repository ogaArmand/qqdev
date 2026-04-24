from django.urls import path
from . import views
app_name = 'offres'
urlpatterns = [
    path('',              views.OffreListView.as_view(),   name='list'),
    path('nouvelle/',     views.OffreCreateView.as_view(), name='create'),
    path('<uuid:pk>/',    views.OffreDetailView.as_view(), name='detail'),
    path('<uuid:pk>/modifier/', views.OffreUpdateView.as_view(), name='update'),
]
