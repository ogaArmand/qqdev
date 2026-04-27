"""
QUANTIS CI TELECOM — Stock Views v2
Nouvelles fonctionnalités :
  - StockDashboardView : alertes seuil + réservations actives
  - ReservationListView / AnnulerView
  - SortieStockMissionView : sortie automatique au démarrage mission
  - StockInstallabiliteDashboardView : analyse portefeuille vs stock
"""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q, Count, Sum
from django.contrib import messages
from django.http import JsonResponse
from .models import (
    CategorieEquipement, Equipement, MouvementStock, ReservationEquipement
)
from apps.accounts.permissions import check_permission


class StockDashboardView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'stock', 'read')
        cats     = CategorieEquipement.objects.filter(active=True)
        total    = Equipement.objects.count()
        dispo    = Equipement.objects.filter(statut=Equipement.DISPONIBLE).count()
        deployes = Equipement.objects.filter(statut=Equipement.DEPLOYE).count()
        reserves = Equipement.objects.filter(statut=Equipement.RESERVE).count()
        sav      = Equipement.objects.filter(statut=Equipement.SAV).count()
        alertes  = [c for c in cats if c.stock_faible]

        derniers_mvts = MouvementStock.objects.select_related(
            'equipement', 'client', 'realise_par'
        ).order_by('-date_mouvement', '-created_at')[:15]

        reservations_actives = ReservationEquipement.objects.filter(
            statut__in=[ReservationEquipement.EN_ATTENTE, ReservationEquipement.CONFIRMEE]
        ).select_related('client', 'installation', 'equipement').order_by('-created_at')

        analyse = _analyser_installabilite()

        # BCs brouillons auto en attente de validation
        from apps.finance.models import BonCommande
        bcs_auto = BonCommande.objects.filter(
            statut=BonCommande.BROUILLON, genere_auto=True
        ).count()

        return render(request, 'web/stock/dashboard.html', {
            'categories':           cats,
            'total':                total,
            'disponibles':          dispo,
            'deployes':             deployes,
            'reserves':             reserves,
            'sav':                  sav,
            'alertes':              alertes,
            'mouvements':           derniers_mvts,
            'reservations_actives': reservations_actives,
            'analyse':              analyse,
            'bcs_auto':             bcs_auto,
        })


def _analyser_installabilite():
    """
    Analyse portefeuille d'installations en attente vs stock disponible.
    Retourne :
      - nb_en_attente : clients avec installation planifiée
      - clients_installables : combien on peut installer maintenant
      - besoins_commande : liste des équipements à commander
      - detail_clients : pour chaque client en attente, son état
    """
    from apps.operations.models import Installation
    from apps.clients.models import Client

    installations_en_attente = Installation.objects.filter(
        statut__in=['planifiee', 'en_cours']
    ).select_related('client', 'contrat').prefetch_related(
        'reservations_equipements__equipement__categorie'
    )

    nb_en_attente = installations_en_attente.count()

    # Stock disponible par catégorie
    stock_par_cat = {}
    for cat in CategorieEquipement.objects.filter(active=True):
        stock_par_cat[str(cat.pk)] = {
            'pk':        str(cat.pk),
            'nom':       cat.nom,
            'disponible': cat.stock_disponible,
            'reserve':   cat.stock_reserve,
            'alerte':    cat.stock_alerte,
            'besoin':    0,
            'manque':    0,
        }

    # Calculer les besoins depuis les réservations existantes
    reservations_actives = ReservationEquipement.objects.filter(
        statut__in=[ReservationEquipement.EN_ATTENTE, ReservationEquipement.CONFIRMEE]
    ).select_related('equipement__categorie')
    for res in reservations_actives:
        cid = str(res.equipement.categorie_id)
        if cid in stock_par_cat:
            stock_par_cat[cid]['besoin'] += 1

    # Calculer les manques et le nombre de clients installables
    besoins_commande = []
    clients_installables = nb_en_attente  # on déduit au fur et à mesure

    for cid, data in stock_par_cat.items():
        if data['besoin'] == 0:
            continue
        dispo_reel = data['disponible']  # déjà réservé = pas dispo
        manque = max(0, data['besoin'] - dispo_reel)
        data['manque'] = manque
        if manque > 0:
            besoins_commande.append({
                'categorie':  data['nom'],
                'disponible': dispo_reel,
                'besoin':     data['besoin'],
                'manque':     manque,
            })
            if dispo_reel == 0:
                clients_installables = 0
            else:
                clients_installables = min(clients_installables, dispo_reel)

    return {
        'nb_en_attente':        nb_en_attente,
        'clients_installables': max(0, clients_installables),
        'besoins_commande':     besoins_commande,
        'stock_par_cat':        [v for v in stock_par_cat.values() if v['besoin'] > 0],
        'manque_total':         sum(b['manque'] for b in besoins_commande),
    }


class StockInstallabiliteDashboardView(LoginRequiredMixin, View):
    """Tableau de bord : combien de clients peut-on installer ? Que commander ?"""
    def get(self, request):
        check_permission(request.user, 'stock', 'read')
        analyse  = _analyser_installabilite()
        alertes  = [c for c in CategorieEquipement.objects.filter(active=True) if c.stock_faible]
        from apps.finance.models import BonCommande
        bcs_auto = BonCommande.objects.filter(
            statut=BonCommande.BROUILLON, genere_auto=True
        ).select_related().order_by('-created_at')
        return render(request, 'web/stock/installabilite.html', {
            'analyse': analyse,
            'alertes': alertes,
            'bcs_auto': bcs_auto,
        })

    def post(self, request):
        """Générer les BCs brouillons pour tous les équipements manquants."""
        check_permission(request.user, 'stock', 'write')
        nb = 0
        for cat in CategorieEquipement.objects.filter(active=True):
            if cat.stock_faible:
                bc = cat.verifier_et_proposer_bc()
                if bc:
                    nb += 1
        if nb:
            messages.success(request, f'{nb} bon(s) de commande brouillon(s) créé(s).')
        else:
            messages.info(request, 'Aucun bon de commande à créer (tous déjà existants).')
        return redirect('web:stock-installabilite')


class EquipementListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'stock', 'read')
        qs  = Equipement.objects.select_related('categorie', 'client').all()
        q   = request.GET.get('q', '')
        cat = request.GET.get('categorie', '')
        st  = request.GET.get('statut', '')
        if q:
            qs = qs.filter(
                Q(reference__icontains=q) | Q(designation__icontains=q) |
                Q(numero_serie__icontains=q) | Q(marque__icontains=q))
        if cat:
            qs = qs.filter(categorie_id=cat)
        if st:
            qs = qs.filter(statut=st)
        return render(request, 'web/stock/list.html', {
            'equipements':    qs,
            'categories':     CategorieEquipement.objects.filter(active=True),
            'statut_choices': Equipement.STATUT_CHOICES,
            'q': q, 'cat_filter': cat, 'statut_filter': st,
        })


class EquipementCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'stock', 'write')
        return render(request, 'web/stock/form.html', {
            'categories':     CategorieEquipement.objects.filter(active=True),
            'statut_choices': Equipement.STATUT_CHOICES,
        })

    def post(self, request):
        check_permission(request.user, 'stock', 'write')
        from decimal import Decimal
        p = request.POST
        try:
            Equipement.objects.create(
                categorie_id      = p['categorie'],
                designation       = p['designation'],
                marque            = p.get('marque', ''),
                modele            = p.get('modele', ''),
                numero_serie      = p.get('numero_serie') or None,
                statut            = p.get('statut', Equipement.DISPONIBLE),
                emplacement       = p.get('emplacement', ''),
                date_achat        = p.get('date_achat') or None,
                prix_achat_ht     = Decimal(p['prix_achat_ht']) if p.get('prix_achat_ht') else None,
                fournisseur       = p.get('fournisseur', ''),
                date_fin_garantie = p.get('date_fin_garantie') or None,
                notes             = p.get('notes', ''),
                created_by        = request.user,
            )
            messages.success(request, 'Équipement enregistré.')
            return redirect('web:stock-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return render(request, 'web/stock/form.html', {
                'categories':     CategorieEquipement.objects.filter(active=True),
                'statut_choices': Equipement.STATUT_CHOICES,
                'post': p,
            })


class EquipementDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        check_permission(request.user, 'stock', 'read')
        eq = get_object_or_404(
            Equipement.objects.select_related('categorie', 'client'), pk=pk)
        return render(request, 'web/stock/detail.html', {
            'equipement': eq,
            'mouvements': eq.mouvements.select_related('client', 'realise_par').all(),
            'reservations': eq.reservations.select_related('client', 'installation').all(),
        })


class EquipementUpdateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        check_permission(request.user, 'stock', 'write')
        eq = get_object_or_404(Equipement, pk=pk)
        return render(request, 'web/stock/form.html', {
            'equipement':     eq,
            'categories':     CategorieEquipement.objects.filter(active=True),
            'statut_choices': Equipement.STATUT_CHOICES,
        })

    def post(self, request, pk):
        check_permission(request.user, 'stock', 'write')
        eq = get_object_or_404(Equipement, pk=pk)
        for f in ['designation', 'marque', 'modele', 'statut', 'emplacement', 'notes', 'fournisseur']:
            setattr(eq, f, request.POST.get(f, getattr(eq, f)))
        eq.save()
        messages.success(request, 'Équipement mis à jour.')
        return redirect('web:stock-detail', pk=eq.pk)


class MouvementCreateView(LoginRequiredMixin, View):
    def post(self, request):
        check_permission(request.user, 'stock', 'write')
        from datetime import date as dt
        p  = request.POST
        eq = get_object_or_404(Equipement, pk=p['equipement'])
        MouvementStock.objects.create(
            equipement     = eq,
            type_mouvement = p['type_mouvement'],
            date_mouvement = p.get('date_mouvement') or dt.today(),
            client_id      = p.get('client') or None,
            motif          = p.get('motif', ''),
            notes          = p.get('notes', ''),
            realise_par    = request.user,
        )
        messages.success(request, 'Mouvement enregistré.')
        return redirect('web:stock-detail', pk=eq.pk)


# ══════════════════════════════════════════════
# RÉSERVATIONS
# ══════════════════════════════════════════════

class ReservationListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'stock', 'read')
        qs = ReservationEquipement.objects.select_related(
            'equipement__categorie', 'client', 'installation'
        ).filter(
            statut__in=[ReservationEquipement.EN_ATTENTE, ReservationEquipement.CONFIRMEE]
        ).order_by('-created_at')
        return render(request, 'web/stock/reservations.html', {'reservations': qs})


class ReservationConfirmerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'stock', 'write')
        reservation = get_object_or_404(ReservationEquipement, pk=pk)
        reservation.confirmer()
        messages.success(request,
            f'Équipement {reservation.equipement.reference} réservé pour '
            f'{reservation.client.raison_sociale}.')
        return redirect('web:stock-reservations')


class ReservationAnnulerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'stock', 'write')
        reservation = get_object_or_404(ReservationEquipement, pk=pk)
        reservation.annuler()
        messages.success(request, 'Réservation annulée. Équipement remis disponible.')
        return redirect('web:stock-reservations')


class SortieStockMissionView(LoginRequiredMixin, View):
    """
    Déclenche la sortie de stock pour toutes les réservations
    liées à une mission. Appelé quand la mission passe EN_COURS.
    """
    def post(self, request, mission_pk):
        check_permission(request.user, 'stock', 'write')
        from apps.operations.models import OrdreMission
        mission = get_object_or_404(OrdreMission, pk=mission_pk)

        if not mission.installation:
            messages.warning(request, 'Cette mission n\'est pas liée à une installation.')
            return redirect('web:mission-detail', pk=mission_pk)

        reservations = ReservationEquipement.objects.filter(
            installation = mission.installation,
            statut__in   = [
                ReservationEquipement.EN_ATTENTE,
                ReservationEquipement.CONFIRMEE
            ]
        )

        nb = 0
        for res in reservations:
            res.consommer(mission=mission, realise_par=request.user)
            nb += 1

        if nb:
            messages.success(request,
                f'{nb} sortie(s) de stock effectuée(s) automatiquement.')
        else:
            messages.info(request,
                'Aucune réservation active pour cette installation.')

        # Mettre à jour le statut de la mission
        mission.statut = OrdreMission.EN_COURS
        from django.utils import timezone
        mission.date_realisee = None
        mission.save(update_fields=['statut'])
        return redirect('web:mission-detail', pk=mission_pk)
