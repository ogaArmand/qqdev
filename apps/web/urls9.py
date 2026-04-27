from django.urls import path
from . import views
from apps.accounts.views import (
    LoginView, logout_view, ProfileView, ClientAccountCreateView,
    UserListView, UserCreateView, UserUpdateView, UserToggleActiveView,
)
from apps.clients.views import (
    ClientInfosAjax, SiteInstallationCreateView,
    EchangeClientCreateView, AvenantContratCreateView, AvenantAppliquerView,
)
from apps.incidents.views import RapportEchangeView
from apps.finance.views import (
    FacturePublierView,
    FournisseurListView, FournisseurCreateView,
    FournisseurDetailView, FournisseurUpdateView,
    TiersListView,
    GrandLivreView, BalanceTiersView, BalanceClientsView, AgeCreancesView,
    GrandLivreTiersView,
)
from apps.stock.views import (
    ReservationListView, ReservationCreateView, ReservationAnnulerView,
    DeclenchemntSortieStockMissionView, StockInstallabiliteDashboardView,
)

app_name = 'web'

urlpatterns = [
    # ── Auth ──────────────────────────────────────────────────────────────────
    path('login/',   LoginView.as_view(),   name='login'),
    path('logout/',  logout_view,           name='logout'),
    path('profil/',  ProfileView.as_view(), name='profil'),

    # ── Gestion utilisateurs (ADMIN) ──────────────────────────────────────────
    path('utilisateurs/',                        UserListView.as_view(),       name='user-list'),
    path('utilisateurs/nouveau/',                UserCreateView.as_view(),     name='user-create'),
    path('utilisateurs/<uuid:pk>/modifier/',     UserUpdateView.as_view(),     name='user-update'),
    path('utilisateurs/<uuid:pk>/toggle/',       UserToggleActiveView.as_view(),name='user-toggle'),

    # ── Dashboard ─────────────────────────────────────────────────────────────
    path('',           views.DashboardView.as_view(),           name='dashboard'),
    path('dashboard/', views.DashboardView.as_view(),           name='dashboard-alt'),
    path('portail/client/', views.ClientPortalDashboardView.as_view(), name='client-portal'),

    # ── Clients ───────────────────────────────────────────────────────────────
    path('clients/',                          views.ClientListView.as_view(),   name='client-list'),
    path('clients/nouveau/',                  views.ClientCreateView.as_view(), name='client-create'),
    path('clients/<uuid:pk>/',                views.ClientDetailView.as_view(), name='client-detail'),
    path('clients/<uuid:pk>/modifier/',       views.ClientUpdateView.as_view(), name='client-update'),
    path('clients/<uuid:pk>/contrat/',        views.ContratCreateView.as_view(), name='contrat-create'),
    path('clients/<uuid:pk>/sites/nouveau/',  SiteInstallationCreateView.as_view(), name='site-create'),
    path('clients/<uuid:pk>/echange/',        EchangeClientCreateView.as_view(), name='echange-create'),
    path('clients/<uuid:pk>/infos/',          ClientInfosAjax.as_view(), name='client-infos'),
    path('clients/comptes/nouveau/',          ClientAccountCreateView.as_view(), name='client-account-create'),
    path('clients/ajax/search/',              views.ClientSearchAjax.as_view(), name='client-search'),

    # ── Avenants ──────────────────────────────────────────────────────────────
    path('contrats/<uuid:pk>/avenant/',       AvenantContratCreateView.as_view(), name='avenant-create'),
    path('avenants/<uuid:pk>/appliquer/',     AvenantAppliquerView.as_view(),     name='avenant-appliquer'),

    # ── Prospects ─────────────────────────────────────────────────────────────
    path('prospects/',         views.ProspectListView.as_view(),   name='prospect-list'),
    path('prospects/nouveau/', views.ProspectCreateView.as_view(), name='prospect-create'),

    # ── Offres ────────────────────────────────────────────────────────────────
    path('offres/',                    views.OffreListView.as_view(),   name='offre-list'),
    path('offres/nouvelle/',           views.OffreCreateView.as_view(), name='offre-create'),
    path('offres/<uuid:pk>/',          views.OffreDetailView.as_view(), name='offre-detail'),
    path('offres/<uuid:pk>/modifier/', views.OffreUpdateView.as_view(), name='offre-update'),

    # ── Installations ─────────────────────────────────────────────────────────
    path('installations/',                       views.InstallationListView.as_view(),    name='install-list'),
    path('installations/nouvelle/',              views.InstallationCreateView.as_view(),  name='install-create'),
    path('installations/client/<uuid:pk>/data/', views.ClientInstallationDataView.as_view(), name='install-client-data'),
    path('installations/<uuid:pk>/',             views.InstallationDetailView.as_view(),  name='install-detail'),
    path('installations/<uuid:pk>/modifier/',    views.InstallationUpdateView.as_view(),  name='install-update'),

    # ── Ordres de mission ─────────────────────────────────────────────────────
    path('missions/',                         views.OrdreMissionListView.as_view(),   name='mission-list'),
    path('missions/nouveau/',                 views.OrdreMissionCreateView.as_view(), name='mission-create'),
    path('missions/client/<uuid:pk>/data/',   views.ClientMissionDataView.as_view(),  name='mission-client-data'),
    path('missions/<uuid:pk>/',               views.OrdreMissionDetailView.as_view(), name='mission-detail'),
    path('missions/<uuid:pk>/modifier/',      views.OrdreMissionUpdateView.as_view(), name='mission-update'),
    path('missions/<uuid:pk>/statut/',        views.OrdreMissionStatutView.as_view(), name='mission-statut'),
    path('missions/<uuid:pk>/imprimer/',      views.OrdreMissionPrintView.as_view(),  name='mission-print'),
    path('missions/<uuid:pk>/sortie-stock/',  DeclenchemntSortieStockMissionView.as_view(), name='mission-sortie-stock'),

    # ── Stock ─────────────────────────────────────────────────────────────────
    path('stock/',                                views.StockDashboardView.as_view(),     name='stock-dashboard'),
    path('stock/installabilite/',                 StockInstallabiliteDashboardView.as_view(), name='stock-installabilite'),
    path('stock/equipements/',                    views.EquipementListView.as_view(),     name='stock-list'),
    path('stock/equipements/nouveau/',            views.EquipementCreateView.as_view(),   name='stock-create'),
    path('stock/equipements/<uuid:pk>/',          views.EquipementDetailView.as_view(),   name='stock-detail'),
    path('stock/equipements/<uuid:pk>/modifier/', views.EquipementUpdateView.as_view(),   name='stock-update'),
    path('stock/mouvement/',                      views.MouvementCreateView.as_view(),    name='stock-mouvement'),
    path('stock/reservations/',                   ReservationListView.as_view(),          name='stock-reservations'),
    path('stock/reservations/nouveau/',           ReservationCreateView.as_view(),        name='stock-reservation-create'),
    path('stock/reservations/<uuid:pk>/annuler/', ReservationAnnulerView.as_view(),       name='stock-reservation-annuler'),

    # ── Incidents ─────────────────────────────────────────────────────────────
    path('incidents/',                     views.IncidentListView.as_view(),      name='incident-list'),
    path('incidents/nouveau/',             views.IncidentCreateView.as_view(),    name='incident-create'),
    path('incidents/<uuid:pk>/',           views.IncidentDetailView.as_view(),    name='incident-detail'),
    path('incidents/<uuid:pk>/statut/',    views.IncidentStatutView.as_view(),    name='incident-statut'),
    path('incidents/<uuid:pk>/commenter/', views.CommentaireCreateView.as_view(), name='incident-commenter'),
    path('incidents/<uuid:pk>/rapport/',   RapportEchangeView.as_view(),          name='incident-rapport'),
    path('incidents/signaler/',            views.SignalerIncidentView.as_view(),  name='incident-signaler'),

    # ── Finance ───────────────────────────────────────────────────────────────
    path('finance/',                              views.FinanceDashboardView.as_view(),   name='finance-dashboard'),
    path('finance/factures/',                     views.FactureListView.as_view(),        name='facture-list'),
    path('finance/factures/nouvelle/',            views.FactureCreateView.as_view(),      name='facture-create'),
    path('finance/factures/<uuid:pk>/',           views.FactureDetailView.as_view(),      name='facture-detail'),
    path('finance/factures/<uuid:pk>/payer/',     views.FacturePayerView.as_view(),       name='facture-payer'),
    path('finance/factures/<uuid:pk>/pdf/',       views.FacturePrintView.as_view(),       name='facture-print'),
    path('finance/factures/<uuid:pk>/publier/',   FacturePublierView.as_view(),           name='facture-publier'),
    path('finance/factures/generer/',             views.GenererFacturesView.as_view(),    name='factures-generer'),
    path('finance/depenses/',                     views.DepenseListView.as_view(),        name='depense-list'),
    path('finance/depenses/nouvelle/',            views.DepenseCreateView.as_view(),      name='depense-create'),
    path('finance/depenses/<uuid:pk>/',           views.DepenseDetailView.as_view(),      name='depense-detail'),
    path('finance/depenses/<uuid:pk>/valider/',   views.DepenseValiderView.as_view(),     name='depense-valider'),

    # ── Fournisseurs ──────────────────────────────────────────────────────────
    path('finance/fournisseurs/',                    FournisseurListView.as_view(),       name='fournisseur-list'),
    path('finance/fournisseurs/nouveau/',            FournisseurCreateView.as_view(),     name='fournisseur-create'),
    path('finance/fournisseurs/<uuid:pk>/',          FournisseurDetailView.as_view(),     name='fournisseur-detail'),
    path('finance/fournisseurs/<uuid:pk>/modifier/', FournisseurUpdateView.as_view(),     name='fournisseur-update'),

    # ── Tiers & Comptabilité ──────────────────────────────────────────────────
    path('finance/tiers/',                        TiersListView.as_view(),                name='tiers-list'),
    path('finance/bons-commande/',                views.BonCommandeListView.as_view(),    name='bc-list'),
    path('finance/bons-commande/nouveau/',        views.BonCommandeCreateView.as_view(),  name='bc-create'),
    path('finance/bons-commande/<uuid:pk>/',      views.BonCommandeDetailView.as_view(),  name='bc-detail'),
    path('finance/bons-commande/<uuid:pk>/statut/', views.BonCommandeStatutView.as_view(), name='bc-statut'),
    path('finance/bons-commande/<uuid:pk>/pdf/',  views.BonCommandePrintView.as_view(),   name='bc-print'),
    path('finance/ecritures/',                    views.EcritureListView.as_view(),       name='ecriture-list'),
    path('finance/compte-de-resultat/',           views.CompteResultatView.as_view(),     name='compte-resultat'),
    path('finance/bilan/',                        views.BilanView.as_view(),              name='bilan'),
    path('finance/balance/',                      views.BalanceView.as_view(),            name='balance'),
    path('finance/grand-livre/',                  GrandLivreView.as_view(),               name='grand-livre'),
    path('finance/grand-livre-tiers/',            GrandLivreTiersView.as_view(),          name='grand-livre-tiers'),
    path('finance/balance-tiers/',                BalanceTiersView.as_view(),             name='balance-tiers'),
    path('finance/balance-clients/',              BalanceClientsView.as_view(),           name='balance-clients'),
    path('finance/age-creances/',                 AgeCreancesView.as_view(),              name='age-creances'),

    # ── Notifications ─────────────────────────────────────────────────────────
    path('notifications/',                views.NotificationListView.as_view(), name='notifications-list'),
    path('notifications/<uuid:pk>/lire/', views.MarquerLueView.as_view(),       name='notification-lire'),
    path('notifications/tout-lire/',      views.ToutLireView.as_view(),         name='notifications-tout-lire'),
    path('notifications/ajax/compteur/',  views.CompteurAjax.as_view(),         name='notifications-compteur'),
]
