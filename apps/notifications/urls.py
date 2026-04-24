from django.urls import path
from . import views
app_name = 'notifications'
urlpatterns = [
    path('',                    views.NotificationListView.as_view(), name='list'),
    path('<uuid:pk>/lire/',     views.MarquerLueView.as_view(),       name='lire'),
    path('tout-lire/',          views.ToutLireView.as_view(),         name='tout-lire'),
    path('ajax/compteur/',      views.CompteurAjax.as_view(),         name='compteur'),
]
