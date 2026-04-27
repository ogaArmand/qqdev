from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from .models import Installation, OrdreMission
from apps.accounts.models import User


def build_mission_clients_payload(clients):
    payload = []
    for client in clients:
        installation = client.installations.order_by('-date_prevue', '-created_at').first()
        contrat = client.contrat_actif or client.contrats.order_by('-created_at').first()
        offre_nom = ''
        if installation and installation.offre_nom:
            offre_nom = installation.offre_nom
        elif contrat:
            offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')
        payload.append({
            'id': str(client.pk),
            'adresse_intervention': (installation.adresse_site if installation and installation.adresse_site else client.install_adresse) or '',
            'gps_intervention': (installation.gps_site if installation and installation.gps_site else client.install_gps) or '',
            'installation_id': str(installation.pk) if installation else '',
            'installation_reference': installation.reference if installation else '',
            'offre_nom': offre_nom,
        })
    return payload


class InstallationListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = Installation.objects.select_related('client','technicien').all()
        q  = request.GET.get('q','')
        st = request.GET.get('statut','')
        if q:  qs = qs.filter(Q(reference__icontains=q)|Q(client__raison_sociale__icontains=q))
        if st: qs = qs.filter(statut=st)
        return render(request, 'web/operations/install_list.html', {
            'installations': qs, 'statut_choices': Installation.STATUT_CHOICES,
            'q': q, 'statut_filter': st,
        })


class InstallationCreateView(LoginRequiredMixin, View):
    def get(self, request):
        from apps.clients.models import Client
        clients = Client.objects.filter(statut__in=['actif','prospect']).prefetch_related('contrats__offre').order_by('raison_sociale')
        clients_payload = []
        for client in clients:
            contrat = client.contrat_actif or client.contrats.order_by('-created_at').first()
            offre_nom = ''
            if contrat:
                offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')
            clients_payload.append({
                'id': str(client.pk),
                'adresse_site': client.install_adresse or '',
                'gps_site': client.install_gps or '',
                'offre_nom': offre_nom,
            })
        return render(request, 'web/operations/install_form.html', {
            'clients':     clients,
            'clients_payload': clients_payload,
            'techniciens': User.objects.filter(role=User.TECHNICIEN, is_active=True),
            'statut_choices': Installation.STATUT_CHOICES,
        })

    def post(self, request):
        from apps.clients.models import Client
        p = request.POST
        try:
            client = get_object_or_404(Client.objects.prefetch_related('contrats__offre'), pk=p['client'])
            contrat = client.contrat_actif or client.contrats.order_by('-created_at').first()
            offre_nom = (p.get('offre_nom') or '').strip()
            if not offre_nom and contrat:
                offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')

            adresse_site = (p.get('adresse_site') or '').strip() or (client.install_adresse or '')
            gps_site = (p.get('gps_site') or '').strip() or (client.install_gps or '')

            inst = Installation.objects.create(
                client=client,
                contrat=contrat,
                offre_nom=offre_nom,
                technicien_id = p.get('technicien') or None,
                date_prevue   = p['date_prevue'],
                heure_prevue  = p.get('heure_prevue') or None,
                adresse_site  = adresse_site,
                gps_site      = gps_site,
                notes_tech    = p.get('notes_tech',''),
                created_by    = request.user,
            )

            # ── Réservation automatique des équipements du client ────────
            nb_reservations = _reserver_equipements_client(inst, request.user)
            if nb_reservations:
                messages.info(request,
                    f'{nb_reservations} équipement(s) réservé(s) automatiquement '
                    f'pour cette installation.')

            messages.success(request, f'Installation {inst.reference} créée.')
            return redirect('web:install-detail', pk=inst.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:install-list')


class InstallationDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        inst = get_object_or_404(Installation.objects.select_related(
            'client','technicien','contrat'), pk=pk)
        return render(request, 'web/operations/install_detail.html', {'installation': inst})


class InstallationUpdateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        inst = get_object_or_404(Installation, pk=pk)
        p    = request.POST
        inst.statut        = p.get('statut', inst.statut)
        inst.notes_tech    = p.get('notes_tech', inst.notes_tech)
        inst.date_realisee = p.get('date_realisee') or inst.date_realisee
        inst.save()
        messages.success(request, 'Installation mise à jour.')
        return redirect('web:install-detail', pk=inst.pk)


class OrdreMissionListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = OrdreMission.objects.select_related('client','technicien').all()
        q  = request.GET.get('q','')
        st = request.GET.get('statut','')
        pr = request.GET.get('priorite','')
        if q:  qs = qs.filter(Q(reference__icontains=q)|Q(client__raison_sociale__icontains=q))
        if st: qs = qs.filter(statut=st)
        if pr: qs = qs.filter(priorite=pr)
        return render(request, 'web/operations/mission_list.html', {
            'missions': qs,
            'statut_choices':   OrdreMission.STATUT_CHOICES,
            'priorite_choices': OrdreMission.PRIORITE_CHOICES,
            'type_choices':     OrdreMission.TYPE_CHOICES,
            'q': q, 'statut_filter': st, 'priorite_filter': pr,
        })


class OrdreMissionCreateView(LoginRequiredMixin, View):
    def get(self, request):
        from apps.clients.models import Client
        clients = Client.objects.filter(statut='actif').prefetch_related('contrats__offre', 'installations').order_by('raison_sociale')
        clients_payload = build_mission_clients_payload(clients)
        return render(request, 'web/operations/mission_form.html', {
            'clients':          clients,
            'clients_payload':  clients_payload,
            'techniciens':      User.objects.filter(role=User.TECHNICIEN, is_active=True),
            'type_choices':     OrdreMission.TYPE_CHOICES,
            'priorite_choices': OrdreMission.PRIORITE_CHOICES,
        })

    def post(self, request):
        from apps.clients.models import Client
        p = request.POST
        try:
            client = get_object_or_404(Client.objects.prefetch_related('installations', 'contrats__offre'), pk=p['client'])
            installation = client.installations.order_by('-date_prevue', '-created_at').first()
            adresse_intervention = (p.get('adresse_intervention') or '').strip()
            gps_intervention = (p.get('gps_intervention') or '').strip()
            if not adresse_intervention:
                adresse_intervention = (installation.adresse_site if installation and installation.adresse_site else client.install_adresse) or ''
            if not gps_intervention:
                gps_intervention = (installation.gps_site if installation and installation.gps_site else client.install_gps) or ''

            om = OrdreMission.objects.create(
                type_mission  = p.get('type_mission', OrdreMission.INSTALLATION),
                priorite      = p.get('priorite', OrdreMission.NORMAL),
                client=client,
                installation=installation,
                technicien_id = p.get('technicien') or None,
                date_prevue   = p['date_prevue'],
                heure_prevue  = p.get('heure_prevue') or None,
                adresse_intervention = adresse_intervention,
                gps_intervention     = gps_intervention,
                equipements_necessaires = p.get('equipements_necessaires',''),
                instructions  = p.get('instructions',''),
                created_by    = request.user,
                statut        = OrdreMission.ASSIGNE if p.get('technicien') else OrdreMission.NOUVEAU,
            )
            messages.success(request, f'Ordre de mission {om.reference} créé.')
            return redirect('web:mission-detail', pk=om.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:mission-list')


class OrdreMissionDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        om = get_object_or_404(OrdreMission.objects.select_related(
            'client','technicien','installation','incident'), pk=pk)
        return render(request, 'web/operations/mission_detail.html', {'mission': om})


class OrdreMissionUpdateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        om = get_object_or_404(OrdreMission, pk=pk)
        from apps.clients.models import Client
        clients = Client.objects.filter(statut='actif').prefetch_related('contrats__offre', 'installations').order_by('raison_sociale')
        clients_payload = build_mission_clients_payload(clients)
        return render(request, 'web/operations/mission_form.html', {
            'mission':          om,
            'clients':          clients,
            'clients_payload':  clients_payload,
            'techniciens':      User.objects.filter(role=User.TECHNICIEN, is_active=True),
            'type_choices':     OrdreMission.TYPE_CHOICES,
            'priorite_choices': OrdreMission.PRIORITE_CHOICES,
        })

    def post(self, request, pk):
        om = get_object_or_404(OrdreMission, pk=pk)
        p  = request.POST
        om.rapport_terrain = p.get('rapport_terrain', om.rapport_terrain)
        om.notes_tech = p.get('notes_tech', '')
        if p.get('date_realisee'):
            om.date_realisee = p['date_realisee']
        om.save()
        messages.success(request, 'Mission mise à jour.')
        return redirect('web:mission-detail', pk=om.pk)


class OrdreMissionStatutView(LoginRequiredMixin, View):
    def post(self, request, pk):
        om = get_object_or_404(OrdreMission, pk=pk)
        nouveau = request.POST.get('statut')
        valides = [s for s, _ in OrdreMission.STATUT_CHOICES]
        if nouveau in valides:
            om.statut = nouveau
            if nouveau == OrdreMission.TERMINE:
                from datetime import date
                om.date_realisee = om.date_realisee or date.today()
            om.save()
            messages.success(request, 'Statut mis à jour.')
        return redirect('web:mission-detail', pk=om.pk)


class OrdreMissionPrintView(LoginRequiredMixin, View):
    """Génère le PDF de l'ordre de mission via WeasyPrint."""
    def get(self, request, pk):
        om = get_object_or_404(OrdreMission.objects.select_related(
            'client','technicien','installation'), pk=pk)
        html = render(request, 'web/operations/mission_print.html', {'mission': om})
        try:
            from weasyprint import HTML
            pdf  = HTML(string=html.content.decode('utf-8')).write_pdf()
            resp = HttpResponse(pdf, content_type='application/pdf')
            resp['Content-Disposition'] = f'inline; filename="OM-{om.reference}.pdf"'
            return resp
        except ImportError:
            return html


class ClientInstallationDataView(LoginRequiredMixin, View):
    def get(self, request, pk):
        from apps.clients.models import Client
        client = get_object_or_404(Client.objects.prefetch_related('contrats__offre'), pk=pk)
        contrat = client.contrat_actif or client.contrats.order_by('-created_at').first()
        offre_nom = ''
        if contrat:
            offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')
        return JsonResponse({
            'client_id': str(client.pk),
            'offre_nom': offre_nom,
            'adresse_site': client.install_adresse or '',
            'gps_site': client.install_gps or '',
            'contrat_id': str(contrat.pk) if contrat else '',
        })


class ClientMissionDataView(LoginRequiredMixin, View):
    def get(self, request, pk):
        from apps.clients.models import Client
        client = get_object_or_404(Client.objects.prefetch_related('contrats__offre', 'installations'), pk=pk)
        installation = client.installations.order_by('-date_prevue', '-created_at').first()
        contrat = client.contrat_actif or client.contrats.order_by('-created_at').first()
        offre_nom = ''
        if installation and installation.offre_nom:
            offre_nom = installation.offre_nom
        elif contrat:
            offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')
        return JsonResponse({
            'client_id': str(client.pk),
            'adresse_intervention': (installation.adresse_site if installation and installation.adresse_site else client.install_adresse) or '',
            'gps_intervention': (installation.gps_site if installation and installation.gps_site else client.install_gps) or '',
            'installation_id': str(installation.pk) if installation else '',
            'installation_reference': installation.reference if installation else '',
            'offre_nom': offre_nom,
        })

# ══════════════════════════════════════════════
# HELPERS STOCK
# ══════════════════════════════════════════════

def _reserver_equipements_client(installation, cree_par):
    """
    À la création d'une installation, réserver automatiquement
    les équipements disponibles correspondant à l'offre/équipement du client.
    Logique :
      - Récupérer la catégorie principale via l'offre (VSAT, Starlink…)
      - Prendre le premier équipement DISPONIBLE de cette catégorie
      - Créer une ReservationEquipement et passer l'équipement en RESERVE
    Retourne le nombre de réservations créées.
    """
    from apps.stock.models import Equipement, ReservationEquipement, CategorieEquipement

    client = installation.client
    nb = 0

    # Déterminer la catégorie depuis l'offre ou l'équipement du client
    categorie = None
    offre_nom = (installation.offre_nom or '').lower()

    if 'starlink' in offre_nom:
        categorie = CategorieEquipement.objects.filter(
            type_tech=CategorieEquipement.STARLINK, active=True).first()
    elif any(k in offre_nom for k in ['vsat', 'satellite', 'ku', 'ka', 'c-band']):
        categorie = CategorieEquipement.objects.filter(
            type_tech=CategorieEquipement.VSAT, active=True).first()

    # Fallback : regarder l'équipement déjà assigné au client
    if not categorie and hasattr(client, 'equipement'):
        equip_client = getattr(client, 'equipement', None)
        if equip_client:
            if equip_client.modem_type and 'starlink' in equip_client.modem_type:
                categorie = CategorieEquipement.objects.filter(
                    type_tech=CategorieEquipement.STARLINK, active=True).first()
            else:
                categorie = CategorieEquipement.objects.filter(
                    type_tech=CategorieEquipement.VSAT, active=True).first()

    if categorie:
        # Prendre le premier équipement disponible
        equip = Equipement.objects.filter(
            categorie=categorie,
            statut=Equipement.DISPONIBLE
        ).first()

        if equip:
            reservation = ReservationEquipement.objects.create(
                equipement   = equip,
                installation = installation,
                client       = client,
                cree_par     = cree_par,
                notes        = f"Réservation automatique — Installation {installation.reference}",
            )
            reservation.confirmer()  # Passe l'équipement en RESERVE
            nb += 1
        else:
            # Stock insuffisant → proposer un BC
            categorie.verifier_et_proposer_bc()

    return nb
