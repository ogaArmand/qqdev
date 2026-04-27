from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from .models import Installation, OrdreMission
from apps.accounts.models import User
from apps.accounts.permissions import check_permission, can


# ══════════════════════════════════════════════
# INSTALLATIONS
# ══════════════════════════════════════════════

OPERATIONS_PATCHES = {
    'InstallationListView.get':    ("check_permission(request.user, 'installations', 'read')", ),
    'InstallationCreateView.get':  ("check_permission(request.user, 'installations', 'write')", ),
    'InstallationCreateView.post': ("check_permission(request.user, 'installations', 'write')", ),
    'InstallationUpdateView.post': ("check_permission(request.user, 'installations', 'write')", ),
    'OrdreMissionListView.get':    ("check_permission(request.user, 'missions', 'read')", ),
    'OrdreMissionCreateView.get':  ("check_permission(request.user, 'missions', 'write')", ),
    'OrdreMissionCreateView.post': ("check_permission(request.user, 'missions', 'write')", ),
    'OrdreMissionUpdateView.post': ("check_permission(request.user, 'missions', 'write')", ),
    'OrdreMissionStatutView.post': ("check_permission(request.user, 'missions', 'write')", ),
}


class InstallationListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'installations', 'read')
        qs = Installation.objects.select_related('client', 'technicien').all()
        q  = request.GET.get('q', '')
        st = request.GET.get('statut', '')
        if q:  qs = qs.filter(Q(reference__icontains=q) | Q(client__raison_sociale__icontains=q))
        if st: qs = qs.filter(statut=st)
        return render(request, 'web/operations/install_list.html', {
            'installations': qs, 'statut_choices': Installation.STATUT_CHOICES,
            'q': q, 'statut_filter': st,
        })


class InstallationCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'installations', 'write')
        from apps.clients.models import Client
        clients = (
            Client.objects
            .filter(statut__in=['actif', 'prospect'])
            .prefetch_related('contrats__offre', 'sites')
            .order_by('raison_sociale')
        )
        # Payload JSON pour l'auto-fill JS
        clients_payload = []
        for client in clients:
            contrat  = client.contrat_actif or client.contrats.order_by('-created_at').first()
            offre_nom = ''
            montant_installation = ''
            if contrat:
                offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')
                if contrat.offre and contrat.offre.frais_install:
                    montant_installation = str(contrat.offre.frais_install)
            site_principal = client.sites.filter(principal=True).first()
            install_lat, install_lng = client.install_gps_coords
            sites = list(client.sites.values(
                'id', 'nom', 'ville', 'adresse', 'gps_lat', 'gps_lng', 'gps'
            ))
            clients_payload.append({
                'id':                  str(client.pk),
                'adresse_site':        (site_principal.adresse if site_principal else client.install_adresse) or '',
                'gps_lat':             float(site_principal.gps_lat) if site_principal and site_principal.gps_lat else (install_lat or ''),
                'gps_lng':             float(site_principal.gps_lng) if site_principal and site_principal.gps_lng else (install_lng or ''),
                'gps_site':            (site_principal.gps if site_principal else client.install_gps) or '',
                'offre_nom':           offre_nom,
                'montant_installation': montant_installation,
                'sites':               sites,
            })
        return render(request, 'web/operations/install_form.html', {
            'clients':          clients,
            'clients_payload':  clients_payload,
            'techniciens':      User.objects.filter(role=User.TECHNICIEN, is_active=True),
            'statut_choices':   Installation.STATUT_CHOICES,
        })

    def post(self, request):
        check_permission(request.user, 'installations', 'write')
        from apps.clients.models import Client
        p = request.POST
        try:
            client = get_object_or_404(
                Client.objects.prefetch_related('contrats__offre', 'sites'),
                pk=p['client']
            )
            contrat  = client.contrat_actif or client.contrats.order_by('-created_at').first()
            offre_nom = (p.get('offre_nom') or '').strip()
            if not offre_nom and contrat:
                offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')

            adresse_site = (p.get('adresse_site') or '').strip() or (client.install_adresse or '')
            gps_lat = (p.get('gps_lat') or '').strip() or ''
            gps_lng = (p.get('gps_lng') or '').strip() or ''
            gps_site = (p.get('gps_site') or '').strip() or (client.install_gps or '')

            # Récupérer le technicien — peut-il venir d'une autre fiche?
            technicien_id = p.get('technicien') or None

            inst = Installation.objects.create(
                client        = client,
                contrat       = contrat,
                offre_nom     = offre_nom,
                technicien_id = technicien_id,
                date_prevue   = p['date_prevue'],
                heure_prevue  = p.get('heure_prevue') or None,
                adresse_site  = adresse_site,
                gps_site      = gps_site,
                notes_tech    = p.get('notes_tech', ''),
                created_by    = request.user,
            )
            messages.success(request, f'Installation {inst.reference} créée.')
            return redirect('web:install-detail', pk=inst.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:install-list')


class InstallationDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        inst = get_object_or_404(
            Installation.objects.select_related('client', 'technicien', 'contrat'),
            pk=pk
        )
        return render(request, 'web/operations/install_detail.html', {'installation': inst})


class InstallationUpdateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'installations', 'write')
        inst = get_object_or_404(Installation, pk=pk)
        p    = request.POST
        inst.statut        = p.get('statut', inst.statut)
        inst.notes_tech    = p.get('notes_tech', inst.notes_tech)
        inst.date_realisee = p.get('date_realisee') or inst.date_realisee
        if p.get('technicien'):
            inst.technicien_id = p['technicien']
        inst.save()
        messages.success(request, 'Installation mise à jour.')
        return redirect('web:install-detail', pk=inst.pk)


# ══════════════════════════════════════════════
# ORDRES DE MISSION
# ══════════════════════════════════════════════

class OrdreMissionListView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'missions', 'read')
        qs = OrdreMission.objects.select_related('client', 'technicien').all()
        q  = request.GET.get('q', '')
        st = request.GET.get('statut', '')
        tp = request.GET.get('type', '')
        if q:  qs = qs.filter(Q(reference__icontains=q) | Q(client__raison_sociale__icontains=q))
        if st: qs = qs.filter(statut=st)
        if tp: qs = qs.filter(type_mission=tp)
        return render(request, 'web/operations/mission_list.html', {
            'missions': qs, 'statut_choices': OrdreMission.STATUT_CHOICES,
            'type_choices': OrdreMission.TYPE_CHOICES,
            'q': q, 'statut_filter': st, 'type_filter': tp,
        })


class OrdreMissionCreateView(LoginRequiredMixin, View):
    def get(self, request):
        check_permission(request.user, 'missions', 'write')
        from apps.clients.models import Client
        clients = (
            Client.objects
            .filter(statut='actif')
            .prefetch_related('installations__technicien', 'contrats__offre', 'sites')
            .order_by('raison_sociale')
        )
        # Payload JSON pour l'auto-fill JS
        clients_payload = []
        for client in clients:
            installation = (
                client.installations
                .select_related('technicien')
                .filter(statut='terminee')
                .order_by('-date_prevue', '-created_at')
                .first()
                or
                client.installations
                .select_related('technicien')
                .order_by('-date_prevue', '-created_at')
                .first()
            )
            contrat   = client.contrat_actif or client.contrats.order_by('-created_at').first()
            offre_nom = ''
            if installation and installation.offre_nom:
                offre_nom = installation.offre_nom
            elif contrat:
                offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')

            install_lat, install_lng = client.install_gps_coords
            sites = list(client.sites.values(
                'id', 'nom', 'ville', 'adresse', 'gps_lat', 'gps_lng', 'gps'
            ))

            clients_payload.append({
                'id':                   str(client.pk),
                # Adresse intervention — priorité : site GPS > install > client
                'adresse_intervention': (
                    installation.adresse_site if installation and installation.adresse_site
                    else client.install_adresse
                ) or '',
                'gps_lat':              (
                    installation.gps_site.split(',')[0].strip()
                    if installation and installation.gps_site and ',' in installation.gps_site
                    else (str(install_lat) if install_lat else '')
                ),
                'gps_lng':              (
                    installation.gps_site.split(',')[1].strip()
                    if installation and installation.gps_site and ',' in installation.gps_site
                    else (str(install_lng) if install_lng else '')
                ),
                'gps_intervention':     (
                    installation.gps_site if installation and installation.gps_site
                    else client.install_gps
                ) or '',
                'installation_id':      str(installation.pk) if installation else '',
                'installation_ref':     installation.reference if installation else '',
                'offre_nom':            offre_nom,
                # TECHNICIEN AUTO depuis l'installation
                'technicien_id':        str(installation.technicien.pk) if installation and installation.technicien else '',
                'technicien_nom':       installation.technicien.full_name if installation and installation.technicien else '',
                'sites':                sites,
            })

        from apps.incidents.models import Incident
        return render(request, 'web/operations/mission_form.html', {
            'clients':          clients,
            'clients_payload':  clients_payload,
            'techniciens':      User.objects.filter(role=User.TECHNICIEN, is_active=True),
            'type_choices':     OrdreMission.TYPE_CHOICES,
            'priorite_choices': OrdreMission.PRIORITE_CHOICES,
            'incidents_ouverts': Incident.objects.filter(
                statut__in=['nouveau', 'assigne', 'en_cours']
            ).select_related('client').order_by('-date_signalement'),
        })

    def post(self, request):
        check_permission(request.user, 'missions', 'write')
        from apps.clients.models import Client
        from apps.incidents.models import Incident
        p = request.POST
        try:
            client = get_object_or_404(Client, pk=p['client'])
            installation_id = p.get('installation') or None
            incident_id     = p.get('incident') or None

            # Si aucun technicien sélectionné mais installation liée, reprendre le sien
            technicien_id = p.get('technicien') or None
            if not technicien_id and installation_id:
                try:
                    inst = Installation.objects.get(pk=installation_id)
                    if inst.technicien:
                        technicien_id = str(inst.technicien.pk)
                except Installation.DoesNotExist:
                    pass

            mission = OrdreMission.objects.create(
                type_mission             = p.get('type_mission', OrdreMission.INSTALLATION),
                priorite                 = p.get('priorite', OrdreMission.NORMAL),
                client                   = client,
                installation_id          = installation_id,
                incident_id              = incident_id,
                technicien_id            = technicien_id,
                date_prevue              = p['date_prevue'],
                heure_prevue             = p.get('heure_prevue') or None,
                adresse_intervention     = p.get('adresse_intervention', ''),
                gps_intervention         = p.get('gps_intervention', ''),
                equipements_necessaires  = p.get('equipements_necessaires', ''),
                instructions             = p.get('instructions', ''),
                statut                   = OrdreMission.ASSIGNE if technicien_id else OrdreMission.NOUVEAU,
                created_by               = request.user,
            )
            messages.success(request, f'Ordre de mission {mission.reference} créé.')
            return redirect('web:mission-detail', pk=mission.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:mission-list')


class OrdreMissionDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        mission = get_object_or_404(
            OrdreMission.objects.select_related(
                'client', 'technicien', 'installation', 'incident', 'created_by'
            ),
            pk=pk
        )
        return render(request, 'web/operations/mission_detail.html', {
            'mission': mission,
            'statut_choices': OrdreMission.STATUT_CHOICES,
            'techniciens': User.objects.filter(role=User.TECHNICIEN, is_active=True),
        })


class OrdreMissionUpdateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        mission = get_object_or_404(OrdreMission, pk=pk)
        from apps.clients.models import Client
        from apps.incidents.models import Incident
        clients = Client.objects.filter(statut='actif').order_by('raison_sociale')
        return render(request, 'web/operations/mission_form.html', {
            'mission':          mission,
            'clients':          clients,
            'clients_payload':  [],
            'techniciens':      User.objects.filter(role=User.TECHNICIEN, is_active=True),
            'type_choices':     OrdreMission.TYPE_CHOICES,
            'priorite_choices': OrdreMission.PRIORITE_CHOICES,
            'incidents_ouverts': Incident.objects.filter(
                statut__in=['nouveau', 'assigne', 'en_cours']
            ).select_related('client'),
        })

    def post(self, request, pk):
        check_permission(request.user, 'missions', 'write')
        mission = get_object_or_404(OrdreMission, pk=pk)
        p = request.POST
        mission.type_mission            = p.get('type_mission', mission.type_mission)
        mission.priorite                = p.get('priorite', mission.priorite)
        mission.date_prevue             = p.get('date_prevue', mission.date_prevue)
        mission.heure_prevue            = p.get('heure_prevue') or mission.heure_prevue
        mission.adresse_intervention    = p.get('adresse_intervention', mission.adresse_intervention)
        mission.gps_intervention        = p.get('gps_intervention', mission.gps_intervention)
        mission.equipements_necessaires = p.get('equipements_necessaires', mission.equipements_necessaires)
        mission.instructions            = p.get('instructions', mission.instructions)
        mission.rapport_terrain         = p.get('rapport_terrain', mission.rapport_terrain)
        if p.get('technicien'):
            mission.technicien_id = p['technicien']
        if p.get('date_realisee'):
            mission.date_realisee = p['date_realisee']
        mission.save()
        messages.success(request, 'Ordre de mission mis à jour.')
        return redirect('web:mission-detail', pk=mission.pk)


class OrdreMissionStatutView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'missions', 'write')
        mission = get_object_or_404(OrdreMission, pk=pk)
        nouveau_statut = request.POST.get('statut')
        if nouveau_statut in [s for s, _ in OrdreMission.STATUT_CHOICES]:
            mission.statut = nouveau_statut
            if nouveau_statut == OrdreMission.TERMINE:
                from datetime import date
                mission.date_realisee = date.today()
            mission.save(update_fields=['statut', 'date_realisee', 'updated_at'])
            messages.success(request, 'Statut mis à jour.')
        return redirect('web:mission-detail', pk=mission.pk)


class OrdreMissionPrintView(LoginRequiredMixin, View):
    def get(self, request, pk):
        mission = get_object_or_404(
            OrdreMission.objects.select_related(
                'client', 'technicien', 'installation', 'incident'
            ),
            pk=pk
        )
        return render(request, 'web/operations/mission_print.html', {'mission': mission})


# ══════════════════════════════════════════════
# AJAX
# ══════════════════════════════════════════════

class ClientInstallationDataView(LoginRequiredMixin, View):
    """Données d'un client pour le formulaire d'installation (AJAX)."""
    def get(self, request, pk):
        from apps.clients.models import Client
        client = get_object_or_404(Client.objects.prefetch_related('contrats__offre', 'sites'), pk=pk)
        contrat  = client.contrat_actif or client.contrats.order_by('-created_at').first()
        offre_nom = ''
        montant_installation = ''
        if contrat:
            offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')
            if contrat.offre and contrat.offre.frais_install:
                montant_installation = str(contrat.offre.frais_install)
        site_principal = client.sites.filter(principal=True).first()
        install_lat, install_lng = client.install_gps_coords
        sites = list(client.sites.values('id', 'nom', 'ville', 'adresse', 'gps_lat', 'gps_lng', 'gps'))
        return JsonResponse({
            'adresse_site':         (site_principal.adresse if site_principal else client.install_adresse) or '',
            'gps_lat':              float(site_principal.gps_lat) if site_principal and site_principal.gps_lat else (install_lat or ''),
            'gps_lng':              float(site_principal.gps_lng) if site_principal and site_principal.gps_lng else (install_lng or ''),
            'gps_site':             (site_principal.gps if site_principal else client.install_gps) or '',
            'offre_nom':            offre_nom,
            'montant_installation': montant_installation,
            'sites':                sites,
        })


class ClientMissionDataView(LoginRequiredMixin, View):
    """Données d'un client pour le formulaire d'ordre de mission (AJAX)."""
    def get(self, request, pk):
        from apps.clients.models import Client
        client = get_object_or_404(
            Client.objects.prefetch_related('installations__technicien', 'contrats__offre', 'sites'),
            pk=pk
        )
        installation = (
            client.installations.select_related('technicien')
            .filter(statut='terminee').order_by('-date_prevue', '-created_at').first()
            or
            client.installations.select_related('technicien')
            .order_by('-date_prevue', '-created_at').first()
        )
        contrat   = client.contrat_actif or client.contrats.order_by('-created_at').first()
        offre_nom = ''
        if installation and installation.offre_nom:
            offre_nom = installation.offre_nom
        elif contrat:
            offre_nom = contrat.offre_nom or (contrat.offre.nom if contrat.offre else '')
        install_lat, install_lng = client.install_gps_coords
        sites = list(client.sites.values('id', 'nom', 'ville', 'adresse', 'gps_lat', 'gps_lng', 'gps'))
        return JsonResponse({
            'adresse_intervention': (
                installation.adresse_site if installation and installation.adresse_site
                else client.install_adresse
            ) or '',
            'gps_lat':              (
                installation.gps_site.split(',')[0].strip()
                if installation and installation.gps_site and ',' in installation.gps_site
                else (str(install_lat) if install_lat else '')
            ),
            'gps_lng':              (
                installation.gps_site.split(',')[1].strip()
                if installation and installation.gps_site and ',' in installation.gps_site
                else (str(install_lng) if install_lng else '')
            ),
            'gps_intervention':     (
                installation.gps_site if installation and installation.gps_site
                else client.install_gps
            ) or '',
            'installation_id':      str(installation.pk) if installation else '',
            'installation_ref':     installation.reference if installation else '',
            'offre_nom':            offre_nom,
            'technicien_id':        str(installation.technicien.pk) if installation and installation.technicien else '',
            'technicien_nom':       installation.technicien.full_name if installation and installation.technicien else '',
            'sites':                sites,
        })
