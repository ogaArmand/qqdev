from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from decimal import Decimal
from .models import Offre


class OffreListView(LoginRequiredMixin, View):
    def get(self, request):
        offres = Offre.objects.all()
        return render(request, 'web/offres/list.html', {'offres': offres})


class OffreCreateView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, 'web/offres/form.html', {'type_choices': Offre.TYPE_CHOICES})

    def post(self, request):
        p = request.POST
        try:
            Offre.objects.create(
                code=p['code'], nom=p['nom'], type_offre=p.get('type_offre','custom'),
                description=p.get('description',''), montant_ht=Decimal(p['montant_ht']),
                frais_install=Decimal(p.get('frais_install',0) or 0),
                debit_dl=p.get('debit_dl',''), debit_ul=p.get('debit_ul',''),
                latence=p.get('latence',''), technologie=p.get('technologie',''),
                sla_uptime=p.get('sla_uptime',''), created_by=request.user,
            )
            messages.success(request, 'Offre créée.')
            return redirect('web:offre-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return render(request, 'web/offres/form.html',
                          {'type_choices': Offre.TYPE_CHOICES, 'post': p})


class OffreDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        offre = get_object_or_404(Offre, pk=pk)
        return render(request, 'web/offres/detail.html', {'offre': offre})


class OffreUpdateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        offre = get_object_or_404(Offre, pk=pk)
        return render(request, 'web/offres/form.html',
                      {'offre': offre, 'type_choices': Offre.TYPE_CHOICES})

    def post(self, request, pk):
        offre = get_object_or_404(Offre, pk=pk)
        p = request.POST
        for f in ['nom','description','debit_dl','debit_ul','latence','technologie','sla_uptime']:
            setattr(offre, f, p.get(f, getattr(offre, f)))
        if p.get('montant_ht'):
            offre.montant_ht = Decimal(p['montant_ht'])
        offre.active = 'active' in p
        offre.save()
        messages.success(request, 'Offre mise à jour.')
        return redirect('web:offre-detail', pk=offre.pk)
