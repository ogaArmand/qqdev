from django.urls import path
from . import views

app_name = 'finance'

urlpatterns = [
    # Dashboard
    path('',                                    views.FinanceDashboardView.as_view(),    name='dashboard'),
    # Factures
    path('factures/',                           views.FactureListView.as_view(),         name='facture-list'),
    path('factures/nouvelle/',                  views.FactureCreateView.as_view(),       name='facture-create'),
    path('factures/<uuid:pk>/',                 views.FactureDetailView.as_view(),       name='facture-detail'),
    path('factures/<uuid:pk>/payer/',           views.FacturePayerView.as_view(),        name='facture-payer'),
    path('factures/<uuid:pk>/imprimer/',        views.FacturePrintView.as_view(),        name='facture-print'),
    path('factures/generer/',                   views.GenererFacturesView.as_view(),     name='factures-generer'),
    # Dépenses
    path('depenses/',                           views.DepenseListView.as_view(),         name='depense-list'),
    path('depenses/nouvelle/',                  views.DepenseCreateView.as_view(),       name='depense-create'),
    path('depenses/<uuid:pk>/',                 views.DepenseDetailView.as_view(),       name='depense-detail'),
    path('depenses/<uuid:pk>/valider/',         views.DepenseValiderView.as_view(),      name='depense-valider'),
    # Bons de commande
    path('bons-commande/',                      views.BonCommandeListView.as_view(),     name='bc-list'),
    path('bons-commande/nouveau/',              views.BonCommandeCreateView.as_view(),   name='bc-create'),
    path('bons-commande/<uuid:pk>/',            views.BonCommandeDetailView.as_view(),   name='bc-detail'),
    path('bons-commande/<uuid:pk>/statut/',     views.BonCommandeStatutView.as_view(),   name='bc-statut'),
    path('bons-commande/<uuid:pk>/imprimer/',   views.BonCommandePrintView.as_view(),    name='bc-print'),
    # Écritures comptables
    path('ecritures/',                          views.EcritureListView.as_view(),        name='ecriture-list'),
    # États financiers
    path('tableau-de-bord/',                    views.FinanceDashboardView.as_view(),    name='tdb'),
    path('compte-de-resultat/',                 views.CompteResultatView.as_view(),      name='compte-resultat'),
    path('bilan/',                              views.BilanView.as_view(),               name='bilan'),
    path('balance/',                            views.BalanceView.as_view(),             name='balance'),
]
