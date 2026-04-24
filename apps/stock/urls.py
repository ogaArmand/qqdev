from django.urls import path
from . import views
app_name = 'stock'
urlpatterns = [
    path('',                                views.StockDashboardView.as_view(),   name='dashboard'),
    path('equipements/',                    views.EquipementListView.as_view(),   name='list'),
    path('equipements/nouveau/',            views.EquipementCreateView.as_view(), name='create'),
    path('equipements/<uuid:pk>/',          views.EquipementDetailView.as_view(), name='detail'),
    path('equipements/<uuid:pk>/modifier/', views.EquipementUpdateView.as_view(), name='update'),
    path('mouvements/nouveau/',             views.MouvementCreateView.as_view(),  name='mouvement-create'),
]
