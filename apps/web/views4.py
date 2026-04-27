"""
Web views — importe et réexporte toutes les vues des apps.
Pattern identique à Comitas : un seul point d'entrée web.
"""
from apps.accounts.views import LoginView, logout_view, ProfileView
from apps.clients.views  import (ClientListView, ClientCreateView, ClientDetailView,
                                  ClientUpdateView, ContratCreateView, ClientSearchAjax)
from apps.offres.views   import (OffreListView, OffreCreateView,
                                  OffreDetailView, OffreUpdateView)
from apps.operations.views import (InstallationListView, InstallationCreateView,
                                    InstallationDetailView, InstallationUpdateView, ClientInstallationDataView,
                                    OrdreMissionListView, OrdreMissionCreateView,
                                    OrdreMissionDetailView, OrdreMissionUpdateView,
                                    OrdreMissionStatutView, OrdreMissionPrintView,
                                    ClientMissionDataView)
from apps.stock.views    import (StockDashboardView, EquipementListView,
                                  EquipementCreateView, EquipementDetailView,
                                  EquipementUpdateView, MouvementCreateView)
from apps.incidents.views import (IncidentListView, IncidentCreateView,
                                   IncidentDetailView, IncidentStatutView,
                                   CommentaireCreateView, SignalerIncidentView)
from apps.finance.views  import (FinanceDashboardView, FactureListView, FactureCreateView,
                                   FactureDetailView, FacturePayerView, FacturePrintView,
                                   GenererFacturesView, DepenseListView, DepenseCreateView,
                                   DepenseDetailView, DepenseValiderView,
                                   BonCommandeListView, BonCommandeCreateView,
                                   BonCommandeDetailView, BonCommandeStatutView,
                                   BonCommandePrintView, EcritureListView,
                                   CompteResultatView, BilanView, BalanceView)
from apps.notifications.views import (NotificationListView, MarquerLueView,
                                       ToutLireView, CompteurAjax)

from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect
from django.db.models import Count, Q, Sum
from datetime import date
from apps.clients.access import get_client_for_user


class DashboardView(LoginRequiredMixin, View):
    template_name = 'web/dashboard.html'

    def get(self, request):
        if getattr(request.user, 'role', None) == 'client':
            return redirect('web:client-portal')
        from apps.clients.models  import Client, ContratClient
        from apps.incidents.models import Incident
        from apps.operations.models import OrdreMission, Installation
        from apps.finance.models  import FactureAbonnement
        from apps.stock.models    import Equipement, CategorieEquipement
        from apps.notifications.models import Notification

        today = date.today()

        ctx = {
            # Clients
            'total_clients'    : Client.objects.filter(statut=Client.ACTIF).count(),
            'nouveaux_clients' : Client.objects.filter(created_at__month=today.month,
                                                        created_at__year=today.year).count(),
            # Factures
            'factures_emises'  : FactureAbonnement.objects.filter(statut=FactureAbonnement.EMISE).count(),
            'factures_retard'  : FactureAbonnement.objects.filter(statut=FactureAbonnement.EN_RETARD).count(),
            'ca_mois'          : FactureAbonnement.objects.filter(
                                    statut=FactureAbonnement.PAYEE,
                                    date_paiement__month=today.month,
                                    date_paiement__year=today.year,
                                 ).aggregate(t=Sum('montant_ttc'))['t'] or 0,
            # Incidents
            'incidents_ouverts' : Incident.objects.filter(
                                    statut__in=[Incident.NOUVEAU,Incident.ASSIGNE,Incident.EN_COURS]
                                  ).count(),
            'incidents_critiques': Incident.objects.filter(
                                    priorite=Incident.CRITIQUE,
                                    statut__in=[Incident.NOUVEAU,Incident.ASSIGNE,Incident.EN_COURS]
                                   ).count(),
            # Missions
            'missions_aujourd_hui': OrdreMission.objects.filter(
                                     date_prevue=today,
                                     statut__in=[OrdreMission.ASSIGNE,OrdreMission.EN_COURS]
                                    ).count(),
            # Stock
            'stock_alertes': sum(1 for c in CategorieEquipement.objects.all() if c.stock_faible),
            # Notifications
            'nb_notifs'     : Notification.objects.filter(destinataire=request.user, lue=False).count(),
            # Listes courtes pour le dashboard
            'derniers_clients'  : Client.objects.order_by('-created_at')[:5],
            'incidents_recents' : Incident.objects.filter(
                                    statut__in=[Incident.NOUVEAU,Incident.ASSIGNE,Incident.EN_COURS]
                                  ).select_related('client').order_by('-date_signalement')[:5],
            'missions_recentes' : OrdreMission.objects.select_related('client','technicien').order_by('-created_at')[:5],
            'factures_retard_liste': FactureAbonnement.objects.filter(
                                       statut=FactureAbonnement.EN_RETARD
                                     ).select_related('contrat__client').order_by('date_echeance')[:5],
        }
        return render(request, self.template_name, ctx)


class ProspectListView(LoginRequiredMixin, View):
    def get(self, request):
        from apps.clients.models import Client
        from django.db.models import Q
        qs = Client.objects.filter(statut=Client.PROSPECT).order_by('-created_at')
        q  = request.GET.get('q','')
        if q:
            qs = qs.filter(Q(raison_sociale__icontains=q)|Q(reference__icontains=q))
        return render(request, 'web/clients/prospect_list.html', {'prospects': qs, 'q': q})


class ProspectCreateView(LoginRequiredMixin, View):
    def get(self, request):
        from apps.offres.models import Offre
        return render(request, 'web/clients/prospect_form.html', {
            'offres': Offre.objects.filter(active=True),
        })

    def post(self, request):
        from apps.clients.models import Client
        p = request.POST
        try:
            client = Client.objects.create(
                type_client    = p.get('type_client','entreprise'),
                raison_sociale = p['raison_sociale'],
                rep_nom        = p.get('rep_nom',''),
                rep_prenom     = p.get('rep_prenom',''),
                tel_principal  = p['tel_principal'],
                email_pro      = p.get('email_pro',''),
                siege_ville    = p.get('siege_ville',''),
                statut         = Client.PROSPECT,
                notes          = p.get('notes',''),
                created_by     = request.user,
            )
            from django.contrib import messages
            messages.success(request, f'Prospect {client.reference} enregistré.')
            return __import__('django.shortcuts', fromlist=['redirect']).redirect('web:prospect-list')
        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erreur : {e}')
            return __import__('django.shortcuts', fromlist=['redirect']).redirect('web:prospect-list')


class ClientPortalDashboardView(LoginRequiredMixin, View):
    template_name = 'web/client_portal/dashboard.html'

    def get(self, request):
        if getattr(request.user, 'role', None) != 'client':
            return redirect('web:dashboard')

        from apps.finance.models import FactureAbonnement
        from apps.incidents.models import Incident

        client = get_client_for_user(request.user)
        if not client:
            return render(request, self.template_name, {
                'client_not_linked': True,
            })

        contrat = client.contrats.select_related('offre').order_by('-created_at').first()
        factures = FactureAbonnement.objects.filter(contrat__client=client).order_by('-date_emission')[:10]
        incidents = Incident.objects.filter(client=client).order_by('-date_signalement')[:10]
        return render(request, self.template_name, {
            'portal_client': client,
            'contrat': contrat,
            'factures': factures,
            'incidents': incidents,
        })
