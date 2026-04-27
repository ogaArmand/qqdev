from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q, Count
from django.http import JsonResponse
from django.contrib import messages
from .models import CategorieEquipement, Equipement, MouvementStock, ReservationEquipement
from apps.accounts.permissions import check_permission, can


STOCK_PATCHES = {
    'StockDashboardView.get':     ("check_permission(request.user, 'stock', 'read')", ),
    'EquipementListView.get':     ("check_permission(request.user, 'stock', 'read')", ),
    'EquipementCreateView.get':   ("check_permission(request.user, 'stock', 'write')", ),
    'EquipementCreateView.post':  ("check_permission(request.user, 'stock', 'write')", ),
    'EquipementUpdateView.post':  ("check_permission(request.user, 'stock', 'write')", ),
    'MouvementCreateView.post':   ("check_permission(request.user, 'stock', 'write')", ),
    'ReservationCreateView.post': ("check_permission(request.user, 'stock', 'write')", ),
    'StockInstallabiliteDashboardView.get':  ("check_permission(request.user, 'stock', 'read')", ),
    'StockInstallabiliteDashboardView.post': ("check_permission(request.user, 'stock', 'write')", ),
}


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
            'equipement', 'client', 'realise_par').order_by('-date_mouvement')[:15]
        reservations_actives = ReservationEquipement.objects.filter(
            statut__in=[ReservationEquipement.EN_ATTENTE, ReservationEquipement.CONFIRMEE]
        ).select_related('client', 'installation', 'equipement').order_by('-created_at')[:10]

        # ── Analyse installabilité ──────────────────────────────
        analyse = _analyser_installabilite()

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
        })


def _analyser_installabilite():
    """
    En fonction du portefeuille clients en attente d'installation
    et du stock disponible, calcule :
    - Combien de clients peuvent être installés maintenant
    - Quels équipements manquent pour installer tous les clients
    """
    from apps.operations.models import Installation
    from apps.clients.models import Client

    # Clients avec installation planifiée / en cours
    installations_en_attente = Installation.objects.filter(
        statut__in=['planifiee', 'en_cours']
    ).select_related('client').prefetch_related('equipements')

    nb_en_attente = installations_en_attente.count()

    # Stock disponible par catégorie
    stock_par_cat = {}
    for cat in CategorieEquipement.objects.filter(active=True):
        stock_par_cat[str(cat.pk)] = {
            'nom': cat.nom,
            'disponible': cat.stock_disponible,
            'alerte': cat.stock_alerte,
            'besoin': 0,
            'manque': 0,
        }

    # Calculer les besoins (1 équipement par catégorie par installation)
    for inst in installations_en_attente:
        for eq in inst.equipements.all():
            cid = str(eq.categorie_id)
            if cid in stock_par_cat:
                stock_par_cat[cid]['besoin'] += 1

    # Calculer les manques
    besoins_commande = []
    clients_installables = nb_en_attente  # optimiste, on va déduire
    for cid, data in stock_par_cat.items():
        if data['besoin'] > 0:
            manque = max(0, data['besoin'] - data['disponible'])
            data['manque'] = manque
            if manque > 0:
                besoins_commande.append({
                    'categorie': data['nom'],
                    'disponible': data['disponible'],
                    'besoin': data['besoin'],
                    'manque': manque,
                })
                # Réduire le nombre installable selon le stock dispo
                if data['disponible'] == 0:
                    clients_installables = 0
                else:
                    clients_installables = min(clients_installables, data['disponible'])

    return {
        'nb_en_attente':       nb_en_attente,
        'clients_installables': clients_installables,
        'besoins_commande':    besoins_commande,
        'stock_par_cat':       [v for v in stock_par_cat.values() if v['besoin'] > 0],
    }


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
            'equipements':   qs,
            'categories':    CategorieEquipement.objects.all(),
            'statut_choices': Equipement.STATUT_CHOICES,
            'q': q, 'cat_filter': cat, 'statut_filter': st,
        })


class EquipementCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'stock', 'write')
        from apps.finance.models import Tiers
        return render(request, 'web/stock/form.html', {
            'categories':    CategorieEquipement.objects.filter(active=True),
            'statut_choices': Equipement.STATUT_CHOICES,
            'fournisseurs':  Tiers.objects.filter(type_tiers='fournisseur', actif=True),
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
                fournisseur_tiers_id = p.get('fournisseur_tiers') or None,
                fournisseur       = p.get('fournisseur', ''),
                date_fin_garantie = p.get('date_fin_garantie') or None,
                notes             = p.get('notes', ''),
                created_by        = request.user,
            )
            messages.success(request, 'Équipement enregistré.')
            return redirect('web:stock-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            from apps.finance.models import Tiers
            return render(request, 'web/stock/form.html', {
                'categories':    CategorieEquipement.objects.filter(active=True),
                'statut_choices': Equipement.STATUT_CHOICES,
                'fournisseurs':  Tiers.objects.filter(type_tiers='fournisseur', actif=True),
                'post': p,
            })


class EquipementDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        eq = get_object_or_404(
            Equipement.objects.select_related('categorie', 'client', 'fournisseur_tiers'),
            pk=pk)
        return render(request, 'web/stock/detail.html', {
            'equipement': eq,
            'mouvements': eq.mouvements.select_related('client', 'realise_par').all(),
            'reservations': eq.reservations.select_related('client', 'installation').all(),
        })


class EquipementUpdateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        from apps.finance.models import Tiers
        eq = get_object_or_404(Equipement, pk=pk)
        return render(request, 'web/stock/form.html', {
            'equipement':    eq,
            'categories':    CategorieEquipement.objects.filter(active=True),
            'statut_choices': Equipement.STATUT_CHOICES,
            'fournisseurs':  Tiers.objects.filter(type_tiers='fournisseur', actif=True),
        })

    def post(self, request, pk):
        check_permission(request.user, 'stock', 'write')
        eq = get_object_or_404(Equipement, pk=pk)
        p  = request.POST
        for f in ['designation', 'marque', 'modele', 'statut', 'emplacement', 'notes', 'fournisseur']:
            setattr(eq, f, p.get(f, getattr(eq, f)))
        if p.get('fournisseur_tiers'):
            eq.fournisseur_tiers_id = p['fournisseur_tiers']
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
        # Le save() du mouvement gère la MAJ statut équipement
        messages.success(request, 'Mouvement enregistré.')
        return redirect('web:stock-detail', pk=eq.pk)


class ReservationListView(LoginRequiredMixin, View):
    """Liste de toutes les réservations actives."""
    def get(self, request):
        qs = ReservationEquipement.objects.select_related(
            'equipement', 'client', 'installation'
        ).filter(statut__in=[ReservationEquipement.EN_ATTENTE, ReservationEquipement.CONFIRMEE])
        return render(request, 'web/stock/reservations.html', {'reservations': qs})


class ReservationCreateView(LoginRequiredMixin, View):
    """
    Créer une réservation manuelle ou depuis l'installation.
    La réservation automatique est déclenchée depuis operations/views.py.
    """
    def post(self, request):
        check_permission(request.user, 'stock', 'write')
        from apps.operations.models import Installation
        from apps.clients.models import Client
        p = request.POST
        equip_id    = p.get('equipement')
        install_id  = p.get('installation')
        client_id   = p.get('client')
        try:
            equipement   = Equipement.objects.get(pk=equip_id, statut=Equipement.DISPONIBLE)
            installation = Installation.objects.get(pk=install_id)
            client       = Client.objects.get(pk=client_id)
            reservation  = ReservationEquipement.objects.create(
                equipement=equipement, installation=installation,
                client=client, cree_par=request.user, notes=p.get('notes', ''),
            )
            reservation.confirmer()  # Passe l'équipement en RESERVE
            messages.success(request, f'Équipement {equipement.reference} réservé pour {client.raison_sociale}.')
        except Equipement.DoesNotExist:
            messages.error(request, 'Équipement non disponible ou introuvable.')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
        return redirect('web:stock-dashboard')


class ReservationAnnulerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        reservation = get_object_or_404(ReservationEquipement, pk=pk)
        reservation.annuler()
        messages.success(request, 'Réservation annulée. Équipement remis en disponible.')
        return redirect('web:stock-dashboard')


class DeclenchemntSortieStockMissionView(LoginRequiredMixin, View):
    """
    Déclenche la sortie de stock pour toutes les réservations confirmées
    liées à une mission (appelé quand la mission passe en EN_COURS).
    """
    def post(self, request, mission_pk):
        from apps.operations.models import OrdreMission
        mission = get_object_or_404(OrdreMission, pk=mission_pk)
        if not mission.installation:
            messages.warning(request, 'Cette mission n\'est pas liée à une installation.')
            return redirect('web:mission-detail', pk=mission_pk)

        reservations = ReservationEquipement.objects.filter(
            installation=mission.installation,
            statut__in=[ReservationEquipement.EN_ATTENTE, ReservationEquipement.CONFIRMEE]
        )
        nb_sorties = 0
        for res in reservations:
            res.consommer(mission=mission, realise_par=request.user)
            nb_sorties += 1

        if nb_sorties:
            messages.success(request,
                f'{nb_sorties} sortie(s) de stock effectuée(s) automatiquement.')
        else:
            messages.info(request, 'Aucune réservation active pour cette installation.')
        return redirect('web:mission-detail', pk=mission_pk)


class StockInstallabiliteDashboardView(LoginRequiredMixin, View):
    """
    Tableau de bord : combien de clients peut-on installer ?
    Quels équipements commander pour les installer tous ?
    """
    def get(self, request):
        check_permission(request.user, 'stock', 'read')
        analyse = _analyser_installabilite()
        cats    = CategorieEquipement.objects.filter(active=True)
        alertes = [c for c in cats if c.stock_faible]
        return render(request, 'web/stock/installabilite.html', {
            'analyse': analyse,
            'alertes': alertes,
        })

    def post(self, request):
        """Génère les BCs brouillons pour tous les équipements manquants."""
        check_permission(request.user, 'stock', 'write')
        cats_crees = []
        for cat in CategorieEquipement.objects.filter(active=True):
            if cat.stock_faible:
                bc = cat.verifier_et_proposer_bc()
                if bc:
                    cats_crees.append(f"{cat.nom} → BC {bc.reference}")
        if cats_crees:
            messages.success(request,
                f"Bons de commande brouillons créés : {', '.join(cats_crees)}")
        else:
            messages.info(request, 'Aucun bon de commande à créer.')
        return redirect('web:stock-installabilite')
