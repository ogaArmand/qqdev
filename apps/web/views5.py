"""
Web views — point d'entrée unique avec habilitations injectées sur chaque vue.
"""
from apps.accounts.views import LoginView, logout_view, ProfileView, ClientAccountCreateView
from apps.accounts.views import UserListView, UserCreateView, UserUpdateView, UserToggleActiveView
from apps.clients.views  import (ClientListView, ClientCreateView, ClientDetailView,
                                  ClientUpdateView, ContratCreateView, ClientSearchAjax,
                                  ClientInfosAjax, SiteInstallationCreateView,
                                  EchangeClientCreateView, AvenantContratCreateView,
                                  AvenantAppliquerView)
from apps.offres.views   import (OffreListView, OffreCreateView,
                                  OffreDetailView, OffreUpdateView)
from apps.operations.views import (InstallationListView, InstallationCreateView,
                                    InstallationDetailView, InstallationUpdateView,
                                    ClientInstallationDataView,
                                    OrdreMissionListView, OrdreMissionCreateView,
                                    OrdreMissionDetailView, OrdreMissionUpdateView,
                                    OrdreMissionStatutView, OrdreMissionPrintView,
                                    ClientMissionDataView)
from apps.stock.views    import (StockDashboardView, EquipementListView,
                                  EquipementCreateView, EquipementDetailView,
                                  EquipementUpdateView, MouvementCreateView,
                                  ReservationListView, ReservationCreateView,
                                  ReservationAnnulerView,
                                  DeclenchemntSortieStockMissionView,
                                  StockInstallabiliteDashboardView)
from apps.incidents.views import (IncidentListView, IncidentCreateView,
                                   IncidentDetailView, IncidentStatutView,
                                   CommentaireCreateView, SignalerIncidentView,
                                   RapportEchangeView)
from apps.finance.views  import (FinanceDashboardView, FactureListView, FactureCreateView,
                                   FactureDetailView, FacturePayerView, FacturePrintView,
                                   FacturePublierView, GenererFacturesView,
                                   DepenseListView, DepenseCreateView,
                                   DepenseDetailView, DepenseValiderView,
                                   BonCommandeListView, BonCommandeCreateView,
                                   BonCommandeDetailView, BonCommandeStatutView,
                                   BonCommandePrintView, EcritureListView,
                                   CompteResultatView, BilanView, BalanceView,
                                   GrandLivreView, BalanceTiersView,
                                   BalanceClientsView, AgeCreancesView,
                                   FournisseurListView, FournisseurCreateView,
                                   FournisseurDetailView, FournisseurUpdateView,
                                   TiersListView, GrandLivreTiersView)
from apps.notifications.views import (NotificationListView, MarquerLueView,
                                       ToutLireView, CompteurAjax)

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.views import View
from django.shortcuts import render, redirect
from django.db.models import Count, Q, Sum
from datetime import date
from apps.clients.access import get_client_for_user
from apps.accounts.permissions import check_permission, can, filter_clients_for_role


class DashboardView(LoginRequiredMixin, View):
    template_name = 'web/dashboard.html'

    def get(self, request):
        if getattr(request.user, 'role', None) == 'client':
            return redirect('web:client-portal')

        from apps.clients.models   import Client, ContratClient
        from apps.incidents.models import Incident
        from apps.operations.models import OrdreMission, Installation
        from apps.finance.models   import FactureAbonnement
        from apps.stock.models     import Equipement, CategorieEquipement

        today = date.today()
        role  = request.user.role

        # KPIs adaptés au rôle
        ctx = {}

        if can(request.user, 'clients', 'read'):
            qs_clients = filter_clients_for_role(
                request.user, Client.objects.filter(statut=Client.ACTIF)
            )
            ctx['total_clients']     = qs_clients.count()
            ctx['nouveaux_clients']  = qs_clients.filter(
                created_at__month=today.month, created_at__year=today.year).count()

        if can(request.user, 'incidents', 'read'):
            from apps.accounts.permissions import filter_incidents_for_role
            qs_inc = filter_incidents_for_role(
                request.user, Incident.objects.all()
            )
            ctx['incidents_ouverts']  = qs_inc.filter(
                statut__in=[Incident.NOUVEAU, Incident.ASSIGNE, Incident.EN_COURS]).count()
            ctx['incidents_critiques'] = qs_inc.filter(
                priorite=Incident.CRITIQUE,
                statut__in=[Incident.NOUVEAU, Incident.ASSIGNE, Incident.EN_COURS]).count()

        if can(request.user, 'missions', 'read'):
            from apps.accounts.permissions import filter_missions_for_role
            qs_miss = filter_missions_for_role(request.user, OrdreMission.objects.all())
            ctx['missions_en_cours']  = qs_miss.filter(
                statut__in=[OrdreMission.NOUVEAU, OrdreMission.ASSIGNE, OrdreMission.EN_COURS]).count()
            ctx['missions_today']     = qs_miss.filter(date_prevue=today).count()

        if can(request.user, 'finance_lecture', 'read'):
            from apps.accounts.permissions import filter_factures_for_role
            qs_fac = filter_factures_for_role(request.user, FactureAbonnement.objects.all())
            ctx['factures_impayees']  = qs_fac.filter(
                statut__in=[FactureAbonnement.EMISE, FactureAbonnement.EN_RETARD]).count()
            ctx['chiffre_affaires']   = qs_fac.filter(
                statut=FactureAbonnement.PAYEE,
                mois_periode=today.month, annee_periode=today.year
            ).aggregate(t=Sum('montant_ttc'))['t'] or 0

        if can(request.user, 'stock', 'read'):
            ctx['alertes_stock'] = sum(
                1 for c in CategorieEquipement.objects.filter(active=True)
                if c.stock_faible
            )

        # Incidents récents visibles par le rôle
        if can(request.user, 'incidents', 'read'):
            from apps.accounts.permissions import filter_incidents_for_role
            ctx['incidents_recents'] = filter_incidents_for_role(
                request.user, Incident.objects.select_related('client')
            ).order_by('-date_signalement')[:5]

        # Missions du jour pour le technicien
        if role == 'technicien':
            ctx['mes_missions_today'] = OrdreMission.objects.filter(
                technicien=request.user, date_prevue=today
            ).select_related('client')[:5]

        return render(request, self.template_name, ctx)

from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import PermissionDenied
from apps.clients.access import get_client_for_user


class ClientPortalDashboardView(LoginRequiredMixin, View):
    template_name = 'web/client_portal/dashboard.html'

    def get(self, request):
        if getattr(request.user, 'role', None) != 'client':
            return redirect('web:dashboard')

        from apps.finance.models   import FactureAbonnement
        from apps.incidents.models import Incident, CommentaireIncident
        from apps.operations.models import Installation, OrdreMission
        from apps.clients.models   import ContratClient, SiteInstallation
        from decimal import Decimal

        client = get_client_for_user(request.user)
        if not client:
            return render(request, self.template_name, {'client_not_linked': True})

        # ── Contrats ──────────────────────────────────────────────
        contrats = client.contrats.select_related('offre').order_by('-created_at')
        contrat_actif = contrats.filter(statut='actif').first() \
                     or contrats.first()

        # ── Factures (toutes, visibles uniquement si émises/payées) ──
        factures = FactureAbonnement.objects.filter(
            contrat__client=client,
            statut__in=['emise', 'payee', 'en_retard']
        ).order_by('-date_emission')

        # KPIs factures
        from django.db.models import Sum, Count, Q
        from django.db.models.functions import Coalesce
        ZERO = Decimal('0.00')
        fac_agg = factures.aggregate(
            total_facture  = Coalesce(Sum('montant_ttc'), ZERO),
            total_encaisse = Coalesce(Sum('montant_ttc', filter=Q(statut='payee')), ZERO),
            nb_retard      = Count('id', filter=Q(statut='en_retard')),
        )
        solde_du = fac_agg['total_facture'] - fac_agg['total_encaisse']

        # ── Incidents (tous, avec commentaires non-internes) ──────
        incidents = Incident.objects.filter(
            client=client
        ).select_related('technicien').order_by('-date_signalement')

        # Compteurs incidents
        incidents_ouverts = incidents.filter(
            statut__in=['nouveau', 'assigne', 'en_cours', 'en_attente']
        ).count()

        # ── Installations ─────────────────────────────────────────
        installations = Installation.objects.filter(
            client=client
        ).select_related('technicien', 'contrat').order_by('-created_at')

        # ── Sites d'installation ──────────────────────────────────
        sites = SiteInstallation.objects.filter(client=client).order_by('-principal', 'nom')

        # ── Équipements déployés ──────────────────────────────────
        equipement = getattr(client, 'equipement', None)

        # ── Offre active ──────────────────────────────────────────
        offre = contrat_actif.offre if contrat_actif and contrat_actif.offre else None

        return render(request, self.template_name, {
            'portal_client':    client,
            # Contrats
            'contrats':         contrats,
            'contrat_actif':    contrat_actif,
            # Factures
            'factures':         factures,
            'total_facture':    fac_agg['total_facture'],
            'total_encaisse':   fac_agg['total_encaisse'],
            'solde_du':         solde_du,
            'nb_retard':        fac_agg['nb_retard'],
            # Incidents
            'incidents':        incidents,
            'incidents_ouverts': incidents_ouverts,
            # Installations & équipements
            'installations':    installations,
            'sites':            sites,
            'equipement':       equipement,
            # Offre
            'offre':            offre,
        })


class ProspectListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'prospects', 'read')
        from apps.clients.models import Client
        prospects = Client.objects.filter(statut=Client.PROSPECT)
        if request.user.role == 'commercial':
            prospects = prospects.filter(commercial=request.user)
        return render(request, 'web/clients/prospect_list.html', {'prospects': prospects})


class ProspectCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'prospects', 'write')
        return render(request, 'web/clients/prospect_form.html')

    def post(self, request):
        check_permission(request.user, 'prospects', 'write')
        from apps.clients.models import Client
        p = request.POST
        Client.objects.create(
            raison_sociale = p['raison_sociale'],
            rep_nom        = p.get('rep_nom', ''),
            rep_prenom     = p.get('rep_prenom', ''),
            tel_principal  = p['tel_principal'],
            email_pro      = p.get('email_pro', ''),
            siege_ville    = p.get('siege_ville', ''),
            statut         = Client.PROSPECT,
            commercial     = request.user if request.user.role == 'commercial' else None,
            created_by     = request.user,
        )
        from django.contrib import messages
        messages.success(request, 'Prospect créé.')
        return redirect('web:prospect-list')
