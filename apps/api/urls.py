from django.urls import path, include
urlpatterns = [
    path('clients/',      include('apps.clients.urls')),
    path('offres/',       include('apps.offres.urls')),
    path('stock/',        include('apps.stock.urls')),
    path('operations/',   include('apps.operations.urls')),
    path('incidents/',    include('apps.incidents.urls')),
    path('finance/',      include('apps.finance.urls')),
    path('notifications/',include('apps.notifications.urls')),
]
