from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from decimal import Decimal
from .models import Incident, CommentaireIncident, RapportEchange
from apps.accounts.models import User
from apps.clients.access import get_client_for_user


class IncidentListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = Incident.objects.select_related('client','technicien').all()
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(client=client) if client else qs.none()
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
        clients = Client.objects.filter(statut='actif')
        if getattr(request.user, 'role', None) == 'client':
            linked = get_client_for_user(request.user)
            clients = clients.filter(pk=linked.pk) if linked else clients.none()
        return render(request, 'web/incidents/form.html', {
            'clients':          clients,
            'techniciens':      User.objects.filter(role__in=[User.TECHNICIEN,User.SUPPORT], is_active=True),
            'type_choices':     Incident.TYPE_CHOICES,
            'priorite_choices': Incident.PRIORITE_CHOICES,
            'canal_choices':    Incident.CANAL_CHOICES,
        })

    def post(self, request):
        p = request.POST
        try:
            client_id = p['client']
            if getattr(request.user, 'role', None) == 'client':
                linked = get_client_for_user(request.user)
                if not linked or str(linked.pk) != str(client_id):
                    raise PermissionDenied("Client non autorisé.")
            inc = Incident.objects.create(
                client_id     = client_id,
                type_incident = p.get('type_incident', Incident.AUTRE),
                priorite      = p.get('priorite', Incident.MOYENNE),
                canal         = Incident.PORTAIL if getattr(request.user, 'role', None) == 'client' else p.get('canal', Incident.APPEL),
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
        base_qs = Incident.objects.select_related('client','technicien','created_by')
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            base_qs = base_qs.filter(client=client) if client else base_qs.none()
        inc = get_object_or_404(base_qs, pk=pk)
        commentaires = inc.commentaires.select_related('auteur').all()
        techniciens  = User.objects.filter(role__in=[User.TECHNICIEN,User.SUPPORT], is_active=True) if request.user.role != 'client' else User.objects.none()
        is_client = getattr(request.user, 'role', None) == 'client'
        # Filtrer les notes internes pour le client
        if is_client:
            commentaires = commentaires.filter(interne=False)
        return render(request, 'web/incidents/detail.html', {
            'incident':       inc,
            'commentaires':   commentaires,
            'techniciens':    techniciens,
            'statut_choices': Incident.STATUT_CHOICES,
            'source_choices': Incident.SOURCE_CHOICES,
            'is_client':      is_client,
        })


class IncidentStatutView(LoginRequiredMixin, View):
    def post(self, request, pk):
        qs = Incident.objects.all()
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(client=client) if client else qs.none()
        inc = get_object_or_404(qs, pk=pk)
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied("Modification du statut non autorisée depuis le portail client.")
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
        qs = Incident.objects.all()
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(client=client) if client else qs.none()
        inc = get_object_or_404(qs, pk=pk)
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


class RapportEchangeView(LoginRequiredMixin, View):
    """Créer ou modifier le rapport d'échange d'un incident."""
    def get(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        inc     = get_object_or_404(Incident, pk=pk)
        rapport = getattr(inc, 'rapport_echange', None)
        return render(request, 'web/incidents/rapport_form.html', {
            'incident': inc, 'rapport': rapport,
        })

    def post(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied
        inc = get_object_or_404(Incident, pk=pk)
        p   = request.POST
        rapport, _ = RapportEchange.objects.get_or_create(
            incident=inc,
            defaults={'redacteur': request.user, 'date_rapport': p.get('date_rapport')},
        )
        rapport.date_rapport        = p.get('date_rapport', rapport.date_rapport)
        rapport.resume              = p.get('resume', '')
        rapport.chronologie         = p.get('chronologie', '')
        rapport.cause_racine        = p.get('cause_racine', '')
        rapport.actions_correctives = p.get('actions_correctives', '')
        rapport.recommandations     = p.get('recommandations', '')
        rapport.valide              = p.get('valide') == 'on'
        rapport.save()
        messages.success(request, "Rapport d'échange enregistré.")
        return redirect('web:incident-detail', pk=inc.pk)
