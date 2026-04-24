from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from django.contrib import messages
from django.utils import timezone
from decimal import Decimal
from .models import Incident, CommentaireIncident
from apps.accounts.models import User


class IncidentListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = Incident.objects.select_related('client','technicien').all()
        q   = request.GET.get('q','')
        st  = request.GET.get('statut','')
        pr  = request.GET.get('priorite','')
        tp  = request.GET.get('type','')
        if q:  qs = qs.filter(Q(reference__icontains=q)|Q(titre__icontains=q)|Q(client__raison_sociale__icontains=q))
        if st: qs = qs.filter(statut=st)
        if pr: qs = qs.filter(priorite=pr)
        if tp: qs = qs.filter(type_incident=tp)
        ouverts   = qs.filter(statut__in=[Incident.NOUVEAU,Incident.ASSIGNE,Incident.EN_COURS]).count()
        critiques = qs.filter(priorite=Incident.CRITIQUE, statut__in=[Incident.NOUVEAU,Incident.ASSIGNE,Incident.EN_COURS]).count()
        return render(request, 'web/incidents/list.html', {
            'incidents': qs, 'ouverts': ouverts, 'critiques': critiques,
            'statut_choices':   Incident.STATUT_CHOICES,
            'priorite_choices': Incident.PRIORITE_CHOICES,
            'type_choices':     Incident.TYPE_CHOICES,
            'q': q, 'statut_filter': st, 'priorite_filter': pr,
        })


class IncidentCreateView(LoginRequiredMixin, View):
    def get(self, request):
        from apps.clients.models import Client
        return render(request, 'web/incidents/form.html', {
            'clients':          Client.objects.filter(statut='actif'),
            'techniciens':      User.objects.filter(role__in=[User.TECHNICIEN,User.SUPPORT], is_active=True),
            'type_choices':     Incident.TYPE_CHOICES,
            'priorite_choices': Incident.PRIORITE_CHOICES,
            'canal_choices':    Incident.CANAL_CHOICES,
        })

    def post(self, request):
        p = request.POST
        try:
            inc = Incident.objects.create(
                client_id     = p['client'],
                type_incident = p.get('type_incident', Incident.AUTRE),
                priorite      = p.get('priorite', Incident.MOYENNE),
                canal         = p.get('canal', Incident.APPEL),
                titre         = p['titre'],
                description   = p['description'],
                technicien_id = p.get('technicien') or None,
                statut        = Incident.ASSIGNE if p.get('technicien') else Incident.NOUVEAU,
                created_by    = request.user,
            )
            if inc.technicien:
                inc.date_prise_charge = timezone.now()
                inc.save(update_fields=['date_prise_charge'])
            messages.success(request, f'Incident {inc.reference} créé.')
            return redirect('web:incident-detail', pk=inc.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:incident-list')


class IncidentDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        inc = get_object_or_404(Incident.objects.select_related(
            'client','technicien','created_by'), pk=pk)
        commentaires = inc.commentaires.select_related('auteur').all()
        techniciens  = User.objects.filter(role__in=[User.TECHNICIEN,User.SUPPORT], is_active=True)
        return render(request, 'web/incidents/detail.html', {
            'incident': inc, 'commentaires': commentaires,
            'techniciens': techniciens,
            'statut_choices': Incident.STATUT_CHOICES,
        })


class IncidentStatutView(LoginRequiredMixin, View):
    def post(self, request, pk):
        inc = get_object_or_404(Incident, pk=pk)
        p   = request.POST
        nouveau_statut = p.get('statut')
        if nouveau_statut in [s for s,_ in Incident.STATUT_CHOICES]:
            inc.statut = nouveau_statut
            if nouveau_statut == Incident.EN_COURS and not inc.date_prise_charge:
                inc.date_prise_charge = timezone.now()
            if nouveau_statut in [Incident.RESOLU, Incident.FERME]:
                inc.date_resolution = timezone.now()
                if inc.date_prise_charge:
                    delta = (timezone.now() - inc.date_prise_charge).total_seconds() / 3600
                    inc.delai_resolution_h = Decimal(str(round(delta, 1)))
                if p.get('solution'):
                    inc.solution = p['solution']
            if p.get('technicien'):
                inc.technicien_id = p['technicien']
                if not inc.date_prise_charge:
                    inc.date_prise_charge = timezone.now()
            inc.save()
            messages.success(request, 'Incident mis à jour.')
        return redirect('web:incident-detail', pk=inc.pk)


class CommentaireCreateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        inc = get_object_or_404(Incident, pk=pk)
        texte = request.POST.get('texte','').strip()
        if texte:
            CommentaireIncident.objects.create(
                incident=inc, auteur=request.user,
                texte=texte,
                interne='interne' in request.POST,
            )
            messages.success(request, 'Commentaire ajouté.')
        return redirect('web:incident-detail', pk=inc.pk)


class SignalerIncidentView(View):
    """Vue publique — portail client."""
    template_name = 'web/incidents/signaler.html'

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        from apps.clients.models import Client
        p = request.POST
        ref = p.get('client_ref','').strip()
        try:
            client = Client.objects.get(reference__iexact=ref, statut='actif')
            inc = Incident.objects.create(
                client        = client,
                type_incident = p.get('type_incident', Incident.AUTRE),
                priorite      = Incident.MOYENNE,
                canal         = Incident.PORTAIL,
                titre         = p['titre'],
                description   = p['description'],
                statut        = Incident.NOUVEAU,
            )
            return render(request, self.template_name, {
                'success': True, 'reference': inc.reference
            })
        except Client.DoesNotExist:
            return render(request, self.template_name, {
                'error': 'Référence client introuvable. Vérifiez et réessayez.'
            })
