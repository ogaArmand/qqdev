"""
QUANTIS CI TELECOM — Finance Views v2
Nouvelles vues : Grand Livre, Balance Tiers, Balance Clients (auxiliaire),
Âge des créances, Fournisseurs (CRUD).
"""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import HttpResponse
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.db.models import Sum
from decimal import Decimal

from .models import (
    FactureAbonnement, Depense, CategorieDépense, BonCommande, LigneBonCommande,
    EcritureComptable, PeriodeComptable, Journal, Compte, Tiers, Fournisseur,
)
from .financial_statements import (
    build_tableau_bord, build_compte_resultat, build_bilan, build_balance,
    build_grand_livre, build_balance_tiers, build_balance_clients, build_age_creances,
)
from apps.clients.access import get_client_for_user


# ══════════════════════════════════════════════════════
# DASHBOARD FINANCE
# ══════════════════════════════════════════════════════

FINANCE_PATCHES = {
    'FinanceDashboardView.get':  ("check_permission(request.user, 'finance_lecture', 'read')", ),
    'FactureListView.get':       ("check_permission(request.user, 'finance_lecture', 'read')", ),
    'FactureDetailView.get':     ("check_permission(request.user, 'finance_lecture', 'read')", ),
    'FactureCreateView.get':     ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'FactureCreateView.post':    ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'FacturePublierView.post':   ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'FacturePayerView.post':     ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'GenererFacturesView.post':  ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'DepenseListView.get':       ("check_permission(request.user, 'finance_ecriture', 'read')", ),
    'DepenseCreateView.get':     ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'DepenseCreateView.post':    ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'DepenseValiderView.post':   ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'BonCommandeListView.get':   ("check_permission(request.user, 'finance_ecriture', 'read')", ),
    'BonCommandeCreateView.get': ("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'BonCommandeCreateView.post':("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'BonCommandeStatutView.post':("check_permission(request.user, 'finance_ecriture', 'write')", ),
    'EcritureListView.get':      ("check_permission(request.user, 'comptabilite', 'read')", ),
    'CompteResultatView.get':    ("check_permission(request.user, 'comptabilite', 'read')", ),
    'BilanView.get':             ("check_permission(request.user, 'comptabilite', 'read')", ),
    'BalanceView.get':           ("check_permission(request.user, 'comptabilite', 'read')", ),
    'GrandLivreView.get':        ("check_permission(request.user, 'comptabilite', 'read')", ),
    'BalanceTiersView.get':      ("check_permission(request.user, 'comptabilite', 'read')", ),
    'BalanceClientsView.get':    ("check_permission(request.user, 'comptabilite', 'read')", ),
    'AgeCreancesView.get':       ("check_permission(request.user, 'comptabilite', 'read')", ),
    'GrandLivreTiersView.get':   ("check_permission(request.user, 'comptabilite', 'read')", ),
    'FournisseurListView.get':   ("check_permission(request.user, 'fournisseurs', 'read')", ),
    'FournisseurCreateView.get': ("check_permission(request.user, 'fournisseurs', 'write')", ),
    'FournisseurCreateView.post':("check_permission(request.user, 'fournisseurs', 'write')", ),
    'FournisseurUpdateView.post':("check_permission(request.user, 'fournisseurs', 'write')", ),
    'TiersListView.get':         ("check_permission(request.user, 'tiers', 'read')", ),
}


from datetime import date
from decimal import Decimal
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, get_object_or_404
from django.db.models import Sum, Count, Q
from django.db.models.functions import Coalesce

from .models import (
    FactureAbonnement, ExerciceComptable, PeriodeComptable,
)
from .financial_statements import build_tableau_bord
from apps.accounts.permissions import check_permission, can, filter_factures_for_role

ZERO = Decimal('0.00')


class FinanceDashboardView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'finance_lecture', 'read')
        from django.core.exceptions import PermissionDenied
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied

        today = date.today()
        exercices = ExerciceComptable.objects.filter(actif=True).order_by('-date_debut')
        periodes  = PeriodeComptable.objects.filter(actif=True).order_by('-date_debut')

        # Sélection exercice / période
        periode_sel  = None
        exercice_sel = None
        if request.GET.get('periode'):
            try:
                periode_sel = PeriodeComptable.objects.get(pk=request.GET['periode'])
            except PeriodeComptable.DoesNotExist:
                pass
        elif request.GET.get('exercice'):
            try:
                exercice_sel = ExerciceComptable.objects.get(pk=request.GET['exercice'])
            except ExerciceComptable.DoesNotExist:
                pass
        else:
            # Période courante par défaut si elle existe
            periode_sel = PeriodeComptable.objects.filter(
                mois=today.month, annee=today.year, actif=True
            ).first()

        # ── KPIs comptables (depuis écritures — peut être vide) ──
        dashboard = build_tableau_bord(periode=periode_sel, exercice=exercice_sel)

        # ── KPIs télécom (depuis factures — TOUJOURS disponible) ──
        fqs = FactureAbonnement.objects.all()
        if periode_sel:
            fqs = fqs.filter(mois_periode=periode_sel.mois, annee_periode=periode_sel.annee)
            label_periode = periode_sel.nom
        elif exercice_sel:
            fqs = fqs.filter(annee_periode=exercice_sel.date_debut.year)
            label_periode = exercice_sel.nom
        else:
            # Par défaut : mois courant depuis les factures, même sans période comptable
            fqs = fqs.filter(mois_periode=today.month, annee_periode=today.year)
            MOIS = ['Janvier','Février','Mars','Avril','Mai','Juin',
                    'Juillet','Août','Septembre','Octobre','Novembre','Décembre']
            label_periode = f"{MOIS[today.month-1]} {today.year}"

        agg = fqs.aggregate(
            total_facture  = Coalesce(Sum('montant_ttc'), ZERO),
            total_encaisse = Coalesce(
                Sum('montant_ttc', filter=Q(statut=FactureAbonnement.PAYEE)), ZERO),
            montant_retard = Coalesce(
                Sum('montant_ttc', filter=Q(statut=FactureAbonnement.EN_RETARD)), ZERO),
            nb_retard      = Count('id', filter=Q(statut=FactureAbonnement.EN_RETARD)),
            nb_emises      = Count('id', filter=Q(statut__in=[
                FactureAbonnement.EMISE, FactureAbonnement.EN_RETARD])),
            nb_payees      = Count('id', filter=Q(statut=FactureAbonnement.PAYEE)),
        )

        total_facture  = agg['total_facture']  or ZERO
        total_encaisse = agg['total_encaisse'] or ZERO
        solde_impaye   = total_facture - total_encaisse
        taux = round(float(total_encaisse / total_facture * 100), 1) if total_facture else 0

        kpi = {
            'total_facture':      total_facture,
            'total_encaisse':     total_encaisse,
            'solde_impaye':       solde_impaye,
            'taux_recouvrement':  taux,
            'nb_retard':          agg['nb_retard'],
            'montant_retard':     agg['montant_retard'] or ZERO,
            'nb_factures_emises': agg['nb_emises'],
            'nb_factures_payees': agg['nb_payees'],
        }

        # Factures en retard
        retard = FactureAbonnement.objects.filter(
            statut__in=[FactureAbonnement.EMISE, FactureAbonnement.EN_RETARD]
        ).select_related('contrat__client').order_by('date_echeance')[:10]

        # Dernières factures tous statuts
        dernieres_factures = FactureAbonnement.objects.select_related(
            'contrat__client'
        ).order_by('-date_emission')[:8]

        # Liens états financiers (enrichis vs original)
        states = [
            ('web:compte-resultat', 'fa-solid fa-chart-area',    'Compte de Résultat', 'Produits et charges'),
            ('web:bilan',           'fa-solid fa-scale-balanced', 'Bilan',              'Actif / Passif'),
            ('web:balance',         'fa-solid fa-table-list',     'Balance Générale',   'Comptes soldés'),
            ('web:grand-livre',     'fa-solid fa-book-open',      'Grand Livre',        'Mouvements par compte'),
            ('web:balance-tiers',   'fa-solid fa-users',          'Balance Tiers',      'Clients / Fournisseurs'),
            ('web:balance-clients', 'fa-solid fa-handshake',      'Balance Clients',    'Auxiliaire créances'),
            ('web:age-creances',    'fa-solid fa-clock',          'Âge des créances',   'Recouvrement'),
            ('web:fournisseur-list','fa-solid fa-truck',          'Fournisseurs',       'Gestion achats'),
            ('web:tiers-list',      'fa-solid fa-id-card',        'Tiers',              'Comptabilité OHADA'),
        ]

        return render(request, 'web/finance/dashboard.html', {
            'dashboard':          dashboard,
            'kpi':                kpi,
            'label_periode':      label_periode,
            'exercices':          exercices,
            'periodes':           periodes,
            'periode_sel':        periode_sel,
            'exercice_sel':       exercice_sel,
            'retard':             retard,
            'dernieres_factures': dernieres_factures,
            'states':             states,
            # Pour le guide d'initialisation
            'annee_courante':     today.year,
            'nb_comptes_ohada':   52,  # nombre de comptes dans init_comptabilite
        })

        
# class FinanceDashboardView(LoginRequiredMixin, View):
#     def get(self, request):
#         if getattr(request.user, 'role', None) == 'client':
#             raise PermissionDenied
#         kpis = build_tableau_bord()
#         return render(request, 'web/finance/dashboard.html', {
#             'kpis': kpis,
#             'liens': [
#                 ('web:facture-list',    'fa-solid fa-file-invoice-dollar', 'Factures', 'Abonnements'),
#                 ('web:depense-list',    'fa-solid fa-receipt',             'Dépenses', 'Charges'),
#                 ('web:bc-list',         'fa-solid fa-cart-shopping',       'Bons de commande', 'Achats'),
#                 ('web:fournisseur-list','fa-solid fa-truck',               'Fournisseurs', 'Gestion'),
#                 ('web:tiers-list',      'fa-solid fa-users',               'Tiers', 'Comptabilité'),
#                 ('web:grand-livre',     'fa-solid fa-book-open',           'Grand Livre', 'Comptabilité'),
#                 ('web:balance',         'fa-solid fa-table-list',          'Balance Générale', 'Comptes soldés'),
#                 ('web:balance-tiers',   'fa-solid fa-balance-scale',       'Balance Tiers', 'Clients/Fournisseurs'),
#                 ('web:balance-clients', 'fa-solid fa-users-gear',          'Balance Clients', 'Auxiliaire'),
#                 ('web:age-creances',    'fa-solid fa-clock',               'Âge des créances', 'Recouvrement'),
#                 ('web:bilan',           'fa-solid fa-scale-balanced',      'Bilan', 'Actif / Passif'),
#                 ('web:compte-resultat', 'fa-solid fa-chart-line',          'Compte de résultat', 'P&L'),
#             ],
#         })


# ══════════════════════════════════════════════════════
# FACTURES
# ══════════════════════════════════════════════════════

class FactureListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'finance_lecture', 'read')
        qs = FactureAbonnement.objects.select_related('contrat__client', 'tiers').all()
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(
                contrat__client=client,
                statut__in=[FactureAbonnement.EMISE, FactureAbonnement.PAYEE, FactureAbonnement.EN_RETARD]
            ) if client else qs.none()
        st = request.GET.get('statut', '')
        if st:
            qs = qs.filter(statut=st)
        return render(request, 'web/finance/facture_list.html', {
            'factures': qs,
            'statut_choices': FactureAbonnement.STATUT_CHOICES,
            'statut_filter': st,
        })


class FactureCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        from apps.clients.models import ContratClient
        return render(request, 'web/finance/facture_form.html', {
            'contrats': ContratClient.objects.filter(statut='actif').select_related('client'),
        })

    def post(self, request):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        from apps.clients.models import ContratClient
        p = request.POST
        try:
            contrat = ContratClient.objects.get(pk=p['contrat'])
            tiers   = Tiers.creer_depuis_client(contrat.client)
            FactureAbonnement.objects.create(
                contrat         = contrat,
                tiers           = tiers,
                libelle_periode = p.get('libelle_periode', ''),
                mois_periode    = int(p.get('mois_periode', 1)),
                annee_periode   = int(p.get('annee_periode', 2025)),
                offre_nom       = p.get('offre_nom', contrat.offre_nom),
                montant_ht      = Decimal(p['montant_ht']),
                taux_tva        = Decimal(p.get('taux_tva', '18')),
                date_emission   = p['date_emission'],
                date_echeance   = p['date_echeance'],
                mode_paiement   = p.get('mode_paiement', 'virement'),
                statut          = FactureAbonnement.BROUILLON,
                genere_auto     = False,
                cree_par        = request.user,
            )
            messages.success(request, 'Facture créée en brouillon.')
            return redirect('web:facture-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            from apps.clients.models import ContratClient
            return render(request, 'web/finance/facture_form.html', {
                'contrats': ContratClient.objects.filter(statut='actif').select_related('client'),
            })


class FactureDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        check_permission(request.user, 'finance_lecture', 'read')
        qs = FactureAbonnement.objects.select_related('contrat__client', 'tiers')
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(
                contrat__client=client,
                statut__in=[FactureAbonnement.EMISE, FactureAbonnement.PAYEE, FactureAbonnement.EN_RETARD]
            ) if client else qs.none()
        f = get_object_or_404(qs, pk=pk)
        return render(request, 'web/finance/facture_detail.html', {
            'facture': f,
            'can_publish': (f.statut == FactureAbonnement.BROUILLON
                            and request.user.role != 'client'),
        })


class FacturePublierView(LoginRequiredMixin, View):
    """Brouillon → Émise (visible client + email auto si configuré)."""
    def post(self, request, pk):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        facture = get_object_or_404(FactureAbonnement, pk=pk)
        if facture.statut != FactureAbonnement.BROUILLON:
            messages.warning(request, f'La facture n\'est pas en brouillon.')
            return redirect('web:facture-detail', pk=facture.pk)
        facture.statut = FactureAbonnement.EMISE
        facture.save(update_fields=['statut', 'updated_at'])
        # Email au client
        try:
            client = facture.contrat.client
            if client.email_pro and facture.contrat.envoi_email_auto:
                from django.core.mail import send_mail
                from django.conf import settings
                send_mail(
                    subject=f"Facture {facture.reference} disponible — QUANTIS CI TELECOM",
                    message=(
                        f"Votre facture {facture.reference} pour {facture.libelle_periode} "
                        f"est disponible. Montant TTC : {facture.montant_ttc:,.0f} FCFA. "
                        f"Échéance : {facture.date_echeance.strftime('%d/%m/%Y')}."
                    ),
                    from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@quantis-ci.com'),
                    recipient_list=[client.email_pro] + ([client.email_cc] if client.email_cc else []),
                    fail_silently=True,
                )
        except Exception:
            pass
        messages.success(request, f'Facture {facture.reference} publiée.')
        return redirect('web:facture-detail', pk=facture.pk)


class FacturePayerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied("Validation de paiement réservée au personnel interne.")
        f = get_object_or_404(FactureAbonnement, pk=pk)
        f.statut = FactureAbonnement.PAYEE
        f.date_paiement = timezone.now()
        if request.POST.get('mode_paiement'):
            f.mode_paiement = request.POST['mode_paiement']
        f.save()
        messages.success(request, f'Facture {f.reference} marquée comme payée.')
        return redirect('web:facture-detail', pk=f.pk)


class FacturePrintView(LoginRequiredMixin, View):
    def get(self, request, pk):
        qs = FactureAbonnement.objects.select_related('contrat__client', 'tiers')
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(contrat__client=client,
                           statut__in=[FactureAbonnement.EMISE, FactureAbonnement.PAYEE,
                                       FactureAbonnement.EN_RETARD]) if client else qs.none()
        f = get_object_or_404(qs, pk=pk)
        html = render(request, 'web/finance/facture_print.html', {'facture': f})
        try:
            from weasyprint import HTML
            pdf  = HTML(string=html.content.decode('utf-8')).write_pdf()
            resp = HttpResponse(pdf, content_type='application/pdf')
            resp['Content-Disposition'] = f'inline; filename="{f.reference}.pdf"'
            return resp
        except Exception:
            return html


class GenererFacturesView(LoginRequiredMixin, View):
    def post(self, request):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        from .billing_service import generer_factures_du_jour
        nb = generer_factures_du_jour()
        messages.success(request, f'{nb} facture(s) générée(s).')
        return redirect('web:facture-list')


# ══════════════════════════════════════════════════════
# DÉPENSES
# ══════════════════════════════════════════════════════

class DepenseListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'finance_ecriture', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        qs = Depense.objects.select_related('categorie', 'fournisseur_obj').all()
        return render(request, 'web/finance/depense_list.html', {'depenses': qs})


class DepenseCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        return render(request, 'web/finance/depense_form.html', {
            'categories':    CategorieDépense.objects.filter(actif=True),
            'fournisseurs':  Fournisseur.objects.filter(actif=True),
            'tiers_fournisseurs': Tiers.objects.filter(type_tiers='fournisseur', actif=True),
        })

    def post(self, request):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        p = request.POST
        try:
            Depense.objects.create(
                date_depense    = p['date_depense'],
                categorie_id    = p['categorie'],
                libelle         = p['libelle'],
                montant_ht      = Decimal(p['montant_ht']),
                taux_tva        = Decimal(p.get('taux_tva', '18')),
                montant_ttc     = Decimal(p['montant_ht']) * Decimal(p.get('taux_tva', '18')) / 100 + Decimal(p['montant_ht']),
                fournisseur_id  = p.get('fournisseur') or None,
                fournisseur_obj_id = p.get('fournisseur_obj') or None,
                notes           = p.get('notes', ''),
                cree_par        = request.user,
            )
            messages.success(request, 'Dépense enregistrée.')
            return redirect('web:depense-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:depense-list')


class DepenseDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        d = get_object_or_404(Depense.objects.select_related('categorie', 'fournisseur_obj'), pk=pk)
        return render(request, 'web/finance/depense_detail.html', {'depense': d})


class DepenseValiderView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'finance_ecriture', 'write')
        dep = get_object_or_404(Depense, pk=pk)
        dep.statut = Depense.VALIDEE
        dep.save(update_fields=['statut', 'updated_at'])
        messages.success(request, 'Dépense validée.')
        return redirect('web:depense-detail', pk=dep.pk)


# ══════════════════════════════════════════════════════
# FOURNISSEURS
# ══════════════════════════════════════════════════════

class FournisseurListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'fournisseurs', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        qs = Fournisseur.objects.prefetch_related('categories_fournitures').filter(actif=True)
        q  = request.GET.get('q', '')
        if q:
            from django.db.models import Q
            qs = qs.filter(
                Q(raison_sociale__icontains=q) | Q(reference__icontains=q) |
                Q(email__icontains=q) | Q(telephone__icontains=q)
            )
        return render(request, 'web/finance/fournisseur_list.html', {
            'fournisseurs': qs, 'q': q,
        })


class FournisseurCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'fournisseurs', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        from apps.stock.models import CategorieEquipement
        return render(request, 'web/finance/fournisseur_form.html', {
            'categories': CategorieEquipement.objects.filter(active=True),
        })

    def post(self, request):
        check_permission(request.user, 'fournisseurs', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        from apps.stock.models import CategorieEquipement
        p = request.POST
        try:
            frn = Fournisseur.objects.create(
                raison_sociale         = p['raison_sociale'],
                rccm                   = p.get('rccm', ''),
                ncc                    = p.get('ncc', ''),
                secteur_activite       = p.get('secteur_activite', ''),
                contact_nom            = p.get('contact_nom', ''),
                telephone              = p.get('telephone', ''),
                email                  = p.get('email', ''),
                site_web               = p.get('site_web', ''),
                adresse                = p.get('adresse', ''),
                ville                  = p.get('ville', ''),
                pays                   = p.get('pays', "Côte d'Ivoire"),
                delai_livraison_jours  = int(p.get('delai_livraison', 7)),
                conditions_paiement    = p.get('conditions_paiement', ''),
                devise                 = p.get('devise', 'XOF'),
                notes                  = p.get('notes', ''),
                created_by             = request.user,
            )
            cats = request.POST.getlist('categories')
            if cats:
                frn.categories_fournitures.set(
                    CategorieEquipement.objects.filter(pk__in=cats)
                )
            messages.success(request, f'Fournisseur {frn.reference} créé. Tiers comptable généré automatiquement.')
            return redirect('web:fournisseur-detail', pk=frn.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return render(request, 'web/finance/fournisseur_form.html', {
                'categories': CategorieEquipement.objects.filter(active=True),
            })


class FournisseurDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        frn = get_object_or_404(
            Fournisseur.objects.prefetch_related('categories_fournitures', 'bons_commande'),
            pk=pk)
        return render(request, 'web/finance/fournisseur_detail.html', {
            'fournisseur': frn,
            'tiers':       frn.tiers_comptable,
            'bons':        frn.bons_commande.order_by('-created_at')[:10],
        })


class FournisseurUpdateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        frn = get_object_or_404(Fournisseur, pk=pk)
        from apps.stock.models import CategorieEquipement
        return render(request, 'web/finance/fournisseur_form.html', {
            'fournisseur': frn,
            'categories':  CategorieEquipement.objects.filter(active=True),
        })

    def post(self, request, pk):
        check_permission(request.user, 'fournisseurs', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        frn = get_object_or_404(Fournisseur, pk=pk)
        from apps.stock.models import CategorieEquipement
        p = request.POST
        for f in ['raison_sociale', 'rccm', 'ncc', 'contact_nom', 'telephone',
                  'email', 'adresse', 'ville', 'conditions_paiement', 'notes']:
            setattr(frn, f, p.get(f, getattr(frn, f)))
        frn.delai_livraison_jours = int(p.get('delai_livraison', frn.delai_livraison_jours))
        frn.save()  # save() met aussi à jour le Tiers lié
        cats = request.POST.getlist('categories')
        frn.categories_fournitures.set(CategorieEquipement.objects.filter(pk__in=cats))
        messages.success(request, 'Fournisseur mis à jour.')
        return redirect('web:fournisseur-detail', pk=frn.pk)


# ══════════════════════════════════════════════════════
# TIERS
# ══════════════════════════════════════════════════════

class TiersListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'tiers', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        from django.db.models import Q
        qs = Tiers.objects.select_related('client_lie', 'fournisseur_lie').all()
        tp = request.GET.get('type', '')
        q  = request.GET.get('q', '')
        if tp:
            qs = qs.filter(type_tiers=tp)
        if q:
            qs = qs.filter(Q(nom__icontains=q) | Q(code__icontains=q))
        return render(request, 'web/finance/tiers_list.html', {
            'tiers':         qs,
            'type_choices':  Tiers.TYPE_CHOICES,
            'type_filter':   tp,
            'q':             q,
        })


# ══════════════════════════════════════════════════════
# BONS DE COMMANDE
# ══════════════════════════════════════════════════════

class BonCommandeListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'finance_ecriture', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        qs = BonCommande.objects.select_related('fournisseur', 'fournisseur_obj').all()
        st = request.GET.get('statut', '')
        if st:
            qs = qs.filter(statut=st)
        # Mettre en avant les BCs auto (propositions du système)
        nb_auto = qs.filter(genere_auto=True, statut=BonCommande.BROUILLON).count()
        return render(request, 'web/finance/bc_list.html', {
            'bons':            qs,
            'statut_choices':  BonCommande.STATUT_CHOICES,
            'statut_filter':   st,
            'nb_propositions': nb_auto,
        })


class BonCommandeCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        return render(request, 'web/finance/bc_form.html', {
            'fournisseurs':  Fournisseur.objects.filter(actif=True),
            'tiers_fournisseurs': Tiers.objects.filter(type_tiers='fournisseur', actif=True),
            'statut_choices': BonCommande.STATUT_CHOICES,
        })

    def post(self, request):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        p = request.POST
        try:
            frn_tiers = Tiers.objects.filter(pk=p.get('fournisseur')).first() if p.get('fournisseur') else None
            frn_obj   = Fournisseur.objects.filter(pk=p.get('fournisseur_obj')).first() if p.get('fournisseur_obj') else None
            bc = BonCommande.objects.create(
                titre               = p.get('titre', ''),
                fournisseur         = frn_tiers,
                fournisseur_obj     = frn_obj,
                statut              = p.get('statut', BonCommande.BROUILLON),
                date_commande       = p.get('date_commande') or None,
                date_livraison_prevue = p.get('date_livraison_prevue') or None,
                notes               = p.get('notes', ''),
                cree_par            = request.user,
            )
            # Lignes
            designations  = request.POST.getlist('designation[]')
            quantites     = request.POST.getlist('quantite[]')
            prix          = request.POST.getlist('prix_unitaire_ht[]')
            for i, des in enumerate(designations):
                if des.strip():
                    LigneBonCommande.objects.create(
                        bon_commande      = bc,
                        designation       = des,
                        quantite          = int(quantites[i]) if i < len(quantites) else 1,
                        prix_unitaire_ht  = Decimal(prix[i]) if i < len(prix) and prix[i] else 0,
                    )
            messages.success(request, f'Bon de commande {bc.reference} créé.')
            return redirect('web:bc-detail', pk=bc.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:bc-list')


class BonCommandeDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        bc = get_object_or_404(
            BonCommande.objects.select_related('fournisseur', 'fournisseur_obj')
            .prefetch_related('lignes'),
            pk=pk)
        return render(request, 'web/finance/bc_detail.html', {
            'bc': bc,
            'statut_choices': BonCommande.STATUT_CHOICES,
        })


class BonCommandeStatutView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'finance_ecriture', 'write')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        bc = get_object_or_404(BonCommande, pk=pk)
        nouveau = request.POST.get('statut')
        if nouveau in [s for s, _ in BonCommande.STATUT_CHOICES]:
            bc.statut = nouveau
            if nouveau == BonCommande.RECEPTIONNE:
                bc.date_reception = request.POST.get('date_reception') or None
                # À la réception : créer les entrées de stock automatiquement
                _creer_entrees_stock_depuis_bc(bc, request.user)
            bc.save()
            messages.success(request, f'Bon de commande {bc.reference} : statut mis à jour.')
        return redirect('web:bc-detail', pk=bc.pk)


def _creer_entrees_stock_depuis_bc(bc, user):
    """
    À la réception d'un bon de commande, créer les équipements en stock
    pour chaque ligne qui a une catégorie liée.
    """
    from apps.stock.models import Equipement, MouvementStock
    for ligne in bc.lignes.filter(recu=False):
        if ligne.categorie:
            for _ in range(ligne.quantite):
                frn_nom = (
                    bc.fournisseur_obj.raison_sociale if bc.fournisseur_obj
                    else (str(bc.fournisseur) if bc.fournisseur else '')
                )
                Equipement.objects.create(
                    categorie       = ligne.categorie,
                    designation     = ligne.designation,
                    statut          = Equipement.DISPONIBLE,
                    prix_achat_ht   = ligne.prix_unitaire_ht,
                    fournisseur     = frn_nom,
                    fournisseur_tiers = bc.fournisseur,
                    bon_commande_ref = bc.reference,
                    date_achat      = bc.date_reception,
                )
        ligne.recu = True
        ligne.quantite_recue = ligne.quantite
        ligne.save(update_fields=['recu', 'quantite_recue'])


class BonCommandePrintView(LoginRequiredMixin, View):
    def get(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        bc = get_object_or_404(BonCommande.objects.prefetch_related('lignes'), pk=pk)
        return render(request, 'web/finance/bc_print.html', {'bc': bc})


# ══════════════════════════════════════════════════════
# ÉTATS FINANCIERS
# ══════════════════════════════════════════════════════

class EcritureListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        qs = EcritureComptable.objects.select_related('journal', 'periode').all()[:100]
        return render(request, 'web/finance/ecriture_list.html', {'ecritures': qs})


class CompteResultatView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        periodes = PeriodeComptable.objects.filter(statut='ouvert').order_by('-date_debut')
        pid = request.GET.get('periode')
        cr = build_compte_resultat(
            periode=PeriodeComptable.objects.get(pk=pid) if pid else None
        )
        return render(request, 'web/finance/compte_resultat.html', {
            'cr': cr, 'periodes': periodes, 'periode_id': pid,
        })


class BilanView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        periodes = PeriodeComptable.objects.filter(statut='ouvert').order_by('-date_debut')
        pid = request.GET.get('periode')
        bilan = build_bilan(
            periode=PeriodeComptable.objects.get(pk=pid) if pid else None
        )
        return render(request, 'web/finance/bilan.html', {
            'bilan': bilan, 'periodes': periodes, 'periode_id': pid,
        })


class BalanceView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        periodes = PeriodeComptable.objects.all().order_by('-date_debut')
        pid  = request.GET.get('periode')
        balance = build_balance(periode_id=pid) if pid else None
        return render(request, 'web/finance/balance.html', {
            'balance': balance, 'periodes': periodes, 'periode_id': pid,
        })


class GrandLivreView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        periodes    = PeriodeComptable.objects.all().order_by('-date_debut')
        comptes     = Compte.objects.filter(actif=True).order_by('numero')
        pid         = request.GET.get('periode')
        compte_id   = request.GET.get('compte')
        num_debut   = request.GET.get('num_debut', '')
        num_fin     = request.GET.get('num_fin', '')
        date_debut  = request.GET.get('date_debut', '')
        date_fin    = request.GET.get('date_fin', '')

        grand_livre = build_grand_livre(
            compte_id   = compte_id or None,
            numero_debut = num_debut or None,
            numero_fin   = num_fin or None,
            periode_id   = pid or None,
            date_debut   = date_debut or None,
            date_fin     = date_fin or None,
        )
        return render(request, 'web/finance/grand_livre.html', {
            'grand_livre': grand_livre,
            'periodes': periodes, 'comptes': comptes,
            'periode_id': pid, 'compte_id': compte_id,
            'num_debut': num_debut, 'num_fin': num_fin,
        })


class BalanceTiersView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        type_tiers  = request.GET.get('type', '')
        date_debut  = request.GET.get('date_debut', '')
        date_fin    = request.GET.get('date_fin', '')
        balance = build_balance_tiers(
            type_tiers = type_tiers or None,
            date_debut = date_debut or None,
            date_fin   = date_fin or None,
        )
        return render(request, 'web/finance/balance_tiers.html', {
            'balance':      balance,
            'type_choices': Tiers.TYPE_CHOICES,
            'type_filter':  type_tiers,
        })


class BalanceClientsView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        date_debut = request.GET.get('date_debut', '')
        date_fin   = request.GET.get('date_fin', '')
        balance = build_balance_clients(
            date_debut=date_debut or None,
            date_fin=date_fin or None,
        )
        return render(request, 'web/finance/balance_clients.html', {'balance': balance})


class AgeCreancesView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        data = build_age_creances()
        return render(request, 'web/finance/age_creances.html', {'data': data})



class GrandLivreTiersView(LoginRequiredMixin, View):
    """Grand Livre Tiers : mouvements par tiers (clients, fournisseurs…)."""
    def get(self, request):
        check_permission(request.user, 'comptabilite', 'read')
        from django.core.exceptions import PermissionDenied
        if getattr(request.user, "role", None) == "client":
            raise PermissionDenied
        from .financial_statements import build_grand_livre_tiers
        type_filter  = request.GET.get("type", "")
        tiers_filtre = request.GET.get("tiers", "")
        date_debut   = request.GET.get("date_debut", "")
        date_fin     = request.GET.get("date_fin", "")

        grand_livre_tiers = build_grand_livre_tiers(
            type_tiers  = type_filter  or None,
            tiers_code  = tiers_filtre or None,
            date_debut  = date_debut   or None,
            date_fin    = date_fin     or None,
        )
        return render(request, "web/finance/grand_livre_tiers.html", {
            "grand_livre_tiers": grand_livre_tiers,
            "type_choices":      Tiers.TYPE_CHOICES,
            "type_filter":       type_filter,
            "tiers_filtre":      tiers_filtre,
        })