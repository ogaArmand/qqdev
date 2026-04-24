from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q, Count
from django.contrib import messages
from .models import CategorieEquipement, Equipement, MouvementStock


class StockDashboardView(LoginRequiredMixin, View):
    def get(self, request):
        cats  = CategorieEquipement.objects.filter(active=True)
        total = Equipement.objects.count()
        dispo = Equipement.objects.filter(statut=Equipement.DISPONIBLE).count()
        deployes = Equipement.objects.filter(statut=Equipement.DEPLOYE).count()
        sav   = Equipement.objects.filter(statut=Equipement.SAV).count()
        alertes = [c for c in cats if c.stock_faible]
        derniers_mvts = MouvementStock.objects.select_related(
            'equipement','client','realise_par').order_by('-date_mouvement')[:15]
        return render(request, 'web/stock/dashboard.html', {
            'categories': cats, 'total': total, 'disponibles': dispo,
            'deployes': deployes, 'sav': sav,
            'alertes': alertes, 'mouvements': derniers_mvts,
        })


class EquipementListView(LoginRequiredMixin, View):
    def get(self, request):
        qs  = Equipement.objects.select_related('categorie','client').all()
        q   = request.GET.get('q','')
        cat = request.GET.get('categorie','')
        st  = request.GET.get('statut','')
        if q:
            qs = qs.filter(
                Q(reference__icontains=q)|Q(designation__icontains=q)|
                Q(numero_serie__icontains=q)|Q(marque__icontains=q))
        if cat:
            qs = qs.filter(categorie_id=cat)
        if st:
            qs = qs.filter(statut=st)
        return render(request, 'web/stock/list.html', {
            'equipements': qs, 'categories': CategorieEquipement.objects.all(),
            'statut_choices': Equipement.STATUT_CHOICES,
            'q': q, 'cat_filter': cat, 'statut_filter': st,
        })


class EquipementCreateView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, 'web/stock/form.html', {
            'categories': CategorieEquipement.objects.filter(active=True),
            'statut_choices': Equipement.STATUT_CHOICES,
        })

    def post(self, request):
        from decimal import Decimal
        p = request.POST
        try:
            Equipement.objects.create(
                categorie_id   = p['categorie'],
                designation    = p['designation'],
                marque         = p.get('marque',''),
                modele         = p.get('modele',''),
                numero_serie   = p.get('numero_serie') or None,
                statut         = p.get('statut', Equipement.DISPONIBLE),
                emplacement    = p.get('emplacement',''),
                date_achat     = p.get('date_achat') or None,
                prix_achat_ht  = Decimal(p['prix_achat_ht']) if p.get('prix_achat_ht') else None,
                fournisseur    = p.get('fournisseur',''),
                date_fin_garantie = p.get('date_fin_garantie') or None,
                notes          = p.get('notes',''),
                created_by     = request.user,
            )
            messages.success(request, 'Équipement enregistré.')
            return redirect('web:stock-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return render(request, 'web/stock/form.html', {
                'categories': CategorieEquipement.objects.filter(active=True),
                'statut_choices': Equipement.STATUT_CHOICES, 'post': p,
            })


class EquipementDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        eq = get_object_or_404(Equipement.objects.select_related('categorie','client'), pk=pk)
        return render(request, 'web/stock/detail.html', {
            'equipement': eq,
            'mouvements': eq.mouvements.select_related('client','realise_par').all(),
        })


class EquipementUpdateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        eq = get_object_or_404(Equipement, pk=pk)
        return render(request, 'web/stock/form.html', {
            'equipement': eq,
            'categories': CategorieEquipement.objects.filter(active=True),
            'statut_choices': Equipement.STATUT_CHOICES,
        })

    def post(self, request, pk):
        eq = get_object_or_404(Equipement, pk=pk)
        p  = request.POST
        for f in ['designation','marque','modele','statut','emplacement','notes','fournisseur']:
            setattr(eq, f, p.get(f, getattr(eq, f)))
        eq.save()
        messages.success(request, 'Équipement mis à jour.')
        return redirect('web:stock-detail', pk=eq.pk)


class MouvementCreateView(LoginRequiredMixin, View):
    def post(self, request):
        from datetime import date as dt
        p = request.POST
        eq = get_object_or_404(Equipement, pk=p['equipement'])
        mvt = MouvementStock.objects.create(
            equipement     = eq,
            type_mouvement = p['type_mouvement'],
            date_mouvement = p.get('date_mouvement') or dt.today(),
            client_id      = p.get('client') or None,
            motif          = p.get('motif',''),
            notes          = p.get('notes',''),
            realise_par    = request.user,
        )
        # MAJ statut équipement
        mapping = {
            MouvementStock.SORTIE:     Equipement.DEPLOYE,
            MouvementStock.RETOUR_SAV: Equipement.SAV,
            MouvementStock.ENTREE:     Equipement.DISPONIBLE,
        }
        if mvt.type_mouvement in mapping:
            eq.statut = mapping[mvt.type_mouvement]
            if mvt.type_mouvement == MouvementStock.SORTIE and mvt.client:
                eq.client = mvt.client
            elif mvt.type_mouvement == MouvementStock.ENTREE:
                eq.client = None
            eq.save(update_fields=['statut','client','updated_at'])
        messages.success(request, 'Mouvement enregistré.')
        return redirect('web:stock-detail', pk=eq.pk)
