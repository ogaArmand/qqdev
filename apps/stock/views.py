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


def _get_categorie_pour_offre(offre_nom, offre_type=''):
    """
    Détermine la catégorie d'équipement requise pour une offre.
    Se base sur le type_offre (VSAT_STD, STARLINK…) puis sur le nom.
    """
    offre_nom_lower  = (offre_nom or '').lower()
    offre_type_lower = (offre_type or '').lower()

    # Priorité au type_offre
    if 'starlink' in offre_type_lower:
        return CategorieEquipement.objects.filter(
            type_tech=CategorieEquipement.STARLINK, active=True).first()
    if 'vsat' in offre_type_lower:
        return CategorieEquipement.objects.filter(
            type_tech=CategorieEquipement.VSAT, active=True).first()

    # Fallback sur le nom de l'offre
    if 'starlink' in offre_nom_lower:
        return CategorieEquipement.objects.filter(
            type_tech=CategorieEquipement.STARLINK, active=True).first()
    if any(k in offre_nom_lower for k in ['vsat', 'satellite', 'ku', 'ka', 'c-band', 'idirect', 'hughes']):
        return CategorieEquipement.objects.filter(
            type_tech=CategorieEquipement.VSAT, active=True).first()

    # Fallback : première catégorie active
    return CategorieEquipement.objects.filter(active=True).first()


def _analyser_installabilite():
    """
    Analyse réelle portefeuille vs stock :
    Pour chaque installation planifiée, détermine la catégorie d'équipement
    requise via l'offre souscrite, puis vérifie le stock disponible.
    Résultat précis même si aucune réservation n'a encore été créée.
    """
    from apps.operations.models import Installation

    installations_en_attente = Installation.objects.filter(
        statut__in=['planifiee', 'en_cours']
    ).select_related('client', 'contrat__offre')

    nb_en_attente = installations_en_attente.count()

    if nb_en_attente == 0:
        return {
            'nb_en_attente': 0,
            'clients_installables': 0,
            'besoins_commande': [],
            'stock_par_cat': [],
            'manque_total': 0,
            'detail_clients': [],
        }

    # Compter les besoins par catégorie
    besoins_par_cat = {}  # {categorie_id: {'cat': cat, 'besoin': n}}
    detail_clients  = []

    for inst in installations_en_attente:
        # Récupérer l'offre
        contrat    = inst.contrat
        offre_nom  = inst.offre_nom or ''
        offre_type = ''
        if contrat and contrat.offre:
            offre_nom  = offre_nom or contrat.offre.nom
            offre_type = contrat.offre.type_offre
        elif contrat:
            offre_nom = offre_nom or contrat.offre_nom or ''

        # Déterminer la catégorie requise
        cat = _get_categorie_pour_offre(offre_nom, offre_type)

        # Si aucune catégorie détectée → prendre la première catégorie active
        # (on ne peut pas ignorer l'installation : elle a besoin d'équipement)
        if cat is None:
            cat = CategorieEquipement.objects.filter(active=True).order_by('ordre').first()

        detail_clients.append({
            'client':      inst.client.raison_sociale,
            'reference':   inst.reference,
            'offre':       offre_nom or '(offre non renseignée)',
            'categorie':   cat.nom if cat else '—',
            'installable': False,  # mis à jour après
        })

        if cat:
            cid = str(cat.pk)
            if cid not in besoins_par_cat:
                besoins_par_cat[cid] = {'cat': cat, 'besoin': 0}
            besoins_par_cat[cid]['besoin'] += 1
        else:
            # Aucune catégorie du tout en base → forcer besoin non satisfait
            detail_clients[-1]['installable'] = False

    # Si aucun besoin calculé (pas de catégorie en base) → non installables
    if not besoins_par_cat and nb_en_attente > 0:
        return {
            'nb_en_attente':        nb_en_attente,
            'clients_installables': 0,
            'besoins_commande':     [{'categorie': 'Équipements (catégories non configurées)',
                                      'disponible': 0, 'besoin': nb_en_attente, 'manque': nb_en_attente}],
            'stock_par_cat':        [],
            'manque_total':         nb_en_attente,
            'detail_clients':       detail_clients,
        }

    # Calculer stock disponible vs besoins
    besoins_commande    = []
    stock_par_cat       = []
    clients_installables = nb_en_attente

    for cid, data in besoins_par_cat.items():
        cat    = data['cat']
        besoin = data['besoin']
        dispo  = cat.stock_disponible  # uniquement DISPONIBLE (pas réservé)
        manque = max(0, besoin - dispo)

        stock_par_cat.append({
            'nom':        cat.nom,
            'disponible': dispo,
            'besoin':     besoin,
            'manque':     manque,
        })

        if manque > 0:
            besoins_commande.append({
                'categorie':  cat.nom,
                'disponible': dispo,
                'besoin':     besoin,
                'manque':     manque,
            })
            if dispo == 0:
                clients_installables = 0
            else:
                clients_installables = min(clients_installables, dispo)

    # Mettre à jour le détail clients (installable si stock >= besoin pour sa catégorie)
    for detail in detail_clients:
        for s in stock_par_cat:
            if s['nom'] == detail['categorie']:
                detail['installable'] = s['manque'] == 0
                break

    return {
        'nb_en_attente':        nb_en_attente,
        'clients_installables': max(0, clients_installables),
        'besoins_commande':     besoins_commande,
        'stock_par_cat':        stock_par_cat,
        'manque_total':         sum(b['manque'] for b in besoins_commande),
        'detail_clients':       detail_clients,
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
