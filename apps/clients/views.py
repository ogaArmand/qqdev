from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.contrib import messages
from .models import Client, EquipementClient, AutreEquipement, ContratClient, \
    SiteInstallation, AvenantContrat, EchangeClient
from .access import get_client_for_user, ensure_user_can_access_client, \
    restrict_clients_queryset_for_user
from apps.accounts.permissions import check_permission, can
restrict_clients_queryset_for_user


# ══════════════════════════════════════════════
# CLIENTS
# ══════════════════════════════════════════════


CLIENTS_PATCHES = {
    'ClientListView.get':      ("check_permission(request.user, 'clients', 'read')", ),
    'ClientCreateView.get':    ("check_permission(request.user, 'clients', 'write')", ),
    'ClientCreateView.post':   ("check_permission(request.user, 'clients', 'write')", ),
    'ClientDetailView.get':    ("check_permission(request.user, 'clients', 'read')", ),
    'ClientUpdateView.get':    ("check_permission(request.user, 'clients', 'write')", ),
    'ClientUpdateView.post':   ("check_permission(request.user, 'clients', 'write')", ),
    'ContratCreateView.get':   ("check_permission(request.user, 'contrats', 'write')", ),
    'ContratCreateView.post':  ("check_permission(request.user, 'contrats', 'write')", ),
    'AvenantContratCreateView.post': ("check_permission(request.user, 'contrats', 'write')", ),
    'SiteInstallationCreateView.post': ("check_permission(request.user, 'clients', 'write')", ),
    'EchangeClientCreateView.post': ("check_permission(request.user, 'clients', 'read')", ),
}

class ClientListView(LoginRequiredMixin, View):
    template_name = 'web/clients/list.html'

    def get(self, request):
        check_permission(request.user, 'clients', 'read')
        qs = restrict_clients_queryset_for_user(
            request.user,
            Client.objects.select_related('commercial').all()
        )
        q      = request.GET.get('q', '')
        statut = request.GET.get('statut', '')
        freq   = request.GET.get('frequence', '')
        ville  = request.GET.get('ville', '')

        if q:
            qs = qs.filter(
                Q(raison_sociale__icontains=q) | Q(reference__icontains=q) |
                Q(rep_nom__icontains=q) | Q(rep_prenom__icontains=q) |
                Q(tel_principal__icontains=q) | Q(email_pro__icontains=q) |
                Q(rccm__icontains=q) | Q(ncc__icontains=q)
            )
        if statut:
            qs = qs.filter(statut=statut)
        if ville:
            qs = qs.filter(siege_ville__icontains=ville)
        if freq:
            qs = qs.filter(
                contrats__frequence_facturation=freq,
                contrats__statut='actif'
            ).distinct()

        return render(request, self.template_name, {
            'clients':        qs,
            'total':          qs.count(),
            'q':              q,
            'statut':         statut,
            'frequence':      freq,
            'ville':          ville,
            'statut_choices': Client.STATUT_CHOICES,
            'freq_choices':   ContratClient.FREQ_CHOICES,
        })


class ClientCreateView(LoginRequiredMixin, View):
    template_name = 'web/clients/form.html'

    def get(self, request):
        check_permission(request.user, 'clients', 'write')
        return render(request, self.template_name, self._context())

    def post(self, request):
        check_permission(request.user, 'clients', 'write')
        try:
            client = self._save_client(request)
            messages.success(request, f"Client {client.reference} enregistré avec succès.")
            return redirect('web:client-detail', pk=client.pk)
        except Exception as e:
            messages.error(request, f"Erreur : {e}")
            return render(request, self.template_name,
                          {**self._context(), 'post': request.POST})

    def _context(self):
        from apps.offres.models import Offre
        return {
            'offres':       Offre.objects.filter(active=True),
            'freq_choices': ContratClient.FREQ_CHOICES,
            'steps': [
                ('Identité juridique', 'fa-building'),
                ('Coordonnées & GPS', 'fa-map'),
                ('Équipements', 'fa-satellite-dish'),
                ('Contrat & Facturation', 'fa-file-contract'),
            ],
        }

    def _save_client(self, request):
        from django.db import transaction
        from django.utils.dateparse import parse_date
        from decimal import Decimal
        from apps.offres.models import Offre
        p = request.POST

        with transaction.atomic():
            # ── 1. Données GPS ────────────────────────────────────
            siege_lat = p.get('siege_gps_lat', '').strip() or None
            siege_lng = p.get('siege_gps_lng', '').strip() or None
            install_lat = p.get('install_gps_lat', '').strip() or None
            install_lng = p.get('install_gps_lng', '').strip() or None

            # ── 2. Créer le client ───────────────────────────────
            client = Client.objects.create(
                type_client      = p.get('type_client', 'entreprise'),
                raison_sociale   = p['raison_sociale'],
                rccm             = p.get('rccm', ''),
                ncc              = p.get('ncc', ''),
                secteur_activite = p.get('secteur_activite', ''),
                rep_nom          = p.get('rep_nom', ''),
                rep_prenom       = p.get('rep_prenom', ''),
                rep_qualite      = p.get('rep_qualite', ''),
                rep_piece_type   = p.get('rep_piece_type', ''),
                rep_piece_num    = p.get('rep_piece_num', ''),
                rep_nationalite  = p.get('rep_nationalite', 'Ivoirien(ne)'),
                tel_principal    = p['tel_principal'],
                tel_secondaire   = p.get('tel_secondaire', ''),
                email_pro        = p['email_pro'],
                email_cc         = p.get('email_cc', ''),
                site_web         = p.get('site_web', ''),
                siege_pays       = p.get('siege_pays', "Côte d'Ivoire"),
                siege_ville      = p.get('siege_ville', ''),
                siege_quartier   = p.get('siege_quartier', ''),
                siege_rue        = p.get('siege_rue', ''),
                siege_immeuble   = p.get('siege_immeuble', ''),
                siege_gps_lat    = Decimal(siege_lat) if siege_lat else None,
                siege_gps_lng    = Decimal(siege_lng) if siege_lng else None,
                siege_gps        = p.get('siege_gps', ''),
                boite_postale    = p.get('bp', ''),
                ville_postale    = p.get('ville_postale', ''),
                adresse_postale  = p.get('adresse_postale', ''),
                install_ville    = p.get('install_ville', ''),
                install_quartier = p.get('install_quartier', ''),
                install_adresse  = p.get('install_adresse', ''),
                install_gps_lat  = Decimal(install_lat) if install_lat else None,
                install_gps_lng  = Decimal(install_lng) if install_lng else None,
                install_gps      = p.get('install_gps', ''),
                notes            = p.get('notes', ''),
                created_by       = request.user,
            )

            # ── 3. Site d'installation principal (nouveau modèle) ─
            if p.get('install_ville') or install_lat:
                SiteInstallation.objects.create(
                    client    = client,
                    nom       = 'Site principal',
                    ville     = p.get('install_ville', ''),
                    quartier  = p.get('install_quartier', ''),
                    adresse   = p.get('install_adresse', ''),
                    gps_lat   = Decimal(install_lat) if install_lat else None,
                    gps_lng   = Decimal(install_lng) if install_lng else None,
                    gps       = p.get('install_gps', ''),
                    principal = True,
                )

            # ── 4. Équipement ────────────────────────────────────
            equip = EquipementClient.objects.create(
                client          = client,
                modem_type      = p.get('modem_type', ''),
                modem_autre     = p.get('modem_autre', ''),
                modem_modele    = p.get('modem_modele', ''),
                modem_serial    = p.get('modem_serial', ''),
                modem_mac       = p.get('modem_mac', ''),
                bande_frequence = p.get('modem_bande', ''),
                satellite       = p.get('satellite', ''),
                antenne_type    = p.get('antenne_type', ''),
                antenne_serial  = p.get('antenne_serial', ''),
                debit_dl        = p.get('debit_dl') or None,
                debit_ul        = p.get('debit_ul') or None,
                ip_publique     = p.get('ip_publique') or None,
                ip_type         = p.get('ip_type', ''),
            )

            # ── 5. Autres équipements ───────────────────────────
            noms    = request.POST.getlist('equip_nom[]')
            modeles = request.POST.getlist('equip_modele[]')
            serials = request.POST.getlist('equip_serial[]')
            for i, nom in enumerate(noms):
                if nom.strip():
                    AutreEquipement.objects.create(
                        equipement_client=equip,
                        designation=nom,
                        marque=modeles[i] if i < len(modeles) else '',
                        numero_serie=serials[i] if i < len(serials) else '',
                        ordre=i,
                    )

            # ── 6. Contrat ──────────────────────────────────────
            if p.get('offre_nom') and p.get('montant_ht') and p.get('date_debut'):
                offre_nom = p.get('offre_nom', '').strip()
                offre = Offre.objects.filter(nom=offre_nom, active=True).first() \
                    if offre_nom and offre_nom != 'CUSTOM' else None

                # BUG FIX : parse_date explicite ici
                date_debut_str = p.get('date_debut', '')
                date_debut_obj = parse_date(date_debut_str) if date_debut_str else None

                if date_debut_obj:
                    ContratClient.objects.create(
                        client                = client,
                        offre                 = offre,
                        offre_nom             = p.get('custom_offre_nom', '').strip()
                                                if offre_nom == 'CUSTOM' else offre_nom,
                        montant_ht            = Decimal(p['montant_ht']),
                        date_debut            = date_debut_obj,
                        duree_mois            = int(p.get('duree_mois', 12)),
                        frequence_facturation = p.get('billing_frequency', 'mensuel'),
                        jour_facturation      = int(p.get('billing_day', 1)),
                        mode_paiement         = p.get('payment_method', 'virement'),
                        delai_paiement_jours  = int(
                            p.get('payment_delay', '30').replace(' jours', '').strip() or 30
                        ),
                        envoi_email_auto      = p.get('auto_send_email', 'Oui').startswith('Oui'),
                        statut                = 'actif',
                        created_by            = request.user,
                    )
                    client.statut = Client.ACTIF
                    client.save(update_fields=['statut'])

        return client


class ClientDetailView(LoginRequiredMixin, View):
    template_name = 'web/clients/detail.html'

    def get(self, request, pk):
        check_permission(request.user, 'clients', 'read')
        client = get_object_or_404(
            Client.objects.select_related('equipement', 'commercial', 'created_by'),
            pk=pk
        )
        ensure_user_can_access_client(request.user, client)
        contrats  = client.contrats.select_related('offre').all()
        sites     = client.sites.all()
        echanges  = client.echanges.select_related('agent', 'incident').all()[:10]
        from apps.incidents.models import Incident
        from apps.finance.models import FactureAbonnement
        incidents = Incident.objects.filter(client=client).order_by('-date_signalement')[:5]
        factures  = FactureAbonnement.objects.filter(
            contrat__client=client).order_by('-date_emission')[:10]
        return render(request, self.template_name, {
            'client':   client,
            'contrats': contrats,
            'sites':    sites,
            'echanges': echanges,
            'incidents': incidents,
            'factures':  factures,
            'echange_type_choices': EchangeClient.TYPE_CHOICES,
            'echange_resultat_choices': EchangeClient.RESULTAT_CHOICES,
        })


class ClientUpdateView(LoginRequiredMixin, View):
    template_name = 'web/clients/form.html'

    def get(self, request, pk):
        check_permission(request.user, 'clients', 'write')
        client = get_object_or_404(Client, pk=pk)
        ensure_user_can_access_client(request.user, client)
        from apps.offres.models import Offre
        contrat = client.contrats.select_related('offre').order_by('-created_at').first()
        return render(request, self.template_name, {
            'client':       client,
            'contrat':      contrat,
            'offres':       Offre.objects.filter(active=True),
            'freq_choices': ContratClient.FREQ_CHOICES,
            'steps': [
                ('Identité juridique', 'fa-building'),
                ('Coordonnées & GPS', 'fa-map'),
                ('Équipements', 'fa-satellite-dish'),
                ('Contrat & Facturation', 'fa-file-contract'),
            ],
        })

    def post(self, request, pk):
        check_permission(request.user, 'clients', 'write')
        from decimal import Decimal
        from django.utils.dateparse import parse_date
        from apps.offres.models import Offre

        client = get_object_or_404(Client, pk=pk)
        ensure_user_can_access_client(request.user, client)
        if request.user.role == 'client':
            raise PermissionDenied("Modification non autorisée depuis le portail client.")

        p = request.POST
        siege_lat   = p.get('siege_gps_lat', '').strip() or None
        siege_lng   = p.get('siege_gps_lng', '').strip() or None
        install_lat = p.get('install_gps_lat', '').strip() or None
        install_lng = p.get('install_gps_lng', '').strip() or None

        field_map = {
            'type_client': 'type_client',
            'raison_sociale': 'raison_sociale', 'rccm': 'rccm', 'ncc': 'ncc',
            'secteur_activite': 'secteur_activite', 'rep_nom': 'rep_nom', 'rep_prenom': 'rep_prenom',
            'rep_qualite': 'rep_qualite', 'rep_piece_type': 'rep_piece_type',
            'rep_piece_num': 'rep_piece_num', 'rep_nationalite': 'rep_nationalite',
            'tel_principal': 'tel_principal', 'tel_secondaire': 'tel_secondaire',
            'email_pro': 'email_pro', 'email_cc': 'email_cc', 'site_web': 'site_web',
            'siege_ville': 'siege_ville', 'siege_quartier': 'siege_quartier',
            'siege_rue': 'siege_rue', 'siege_immeuble': 'siege_immeuble',
            'bp': 'boite_postale', 'ville_postale': 'ville_postale',
            'adresse_postale': 'adresse_postale', 'install_ville': 'install_ville',
            'install_quartier': 'install_quartier', 'install_adresse': 'install_adresse',
            'notes': 'notes',
        }
        for form_field, model_field in field_map.items():
            val = p.get(form_field)
            if val is not None:
                setattr(client, model_field, val)

        # GPS
        if siege_lat:
            client.siege_gps_lat = Decimal(siege_lat)
        if siege_lng:
            client.siege_gps_lng = Decimal(siege_lng)
        if install_lat:
            client.install_gps_lat = Decimal(install_lat)
        if install_lng:
            client.install_gps_lng = Decimal(install_lng)
        # Texte GPS legacy
        if p.get('siege_gps'):
            client.siege_gps = p.get('siege_gps')
        if p.get('install_gps'):
            client.install_gps = p.get('install_gps')

        client.save()

        # Équipement
        equip = getattr(client, 'equipement', None)
        if equip:
            equip_fields = {
                'modem_type': 'modem_type', 'modem_autre': 'modem_autre',
                'modem_modele': 'modem_modele', 'modem_serial': 'modem_serial',
                'modem_mac': 'modem_mac', 'modem_bande': 'bande_frequence',
                'satellite': 'satellite', 'antenne_type': 'antenne_type',
                'antenne_serial': 'antenne_serial', 'debit_dl': 'debit_dl',
                'debit_ul': 'debit_ul', 'ip_publique': 'ip_publique', 'ip_type': 'ip_type',
            }
            for form_field, model_field in equip_fields.items():
                raw = p.get(form_field, '')
                setattr(equip, model_field,
                        raw or None if model_field in ['debit_dl', 'debit_ul', 'ip_publique']
                        else raw)
            equip.save()

        # Contrat
        contrat    = client.contrats.order_by('-created_at').first()
        offre_nom  = p.get('offre_nom', '').strip()
        montant_ht = p.get('montant_ht', '').strip()
        date_debut = p.get('date_debut', '').strip()
        if contrat and (offre_nom or montant_ht or date_debut):
            offre = Offre.objects.filter(nom=offre_nom, active=True).first() \
                if offre_nom and offre_nom != 'CUSTOM' else None
            contrat.offre     = offre
            contrat.offre_nom = (p.get('custom_offre_nom', '').strip()
                                 if offre_nom == 'CUSTOM'
                                 else offre_nom or contrat.offre_nom)
            if montant_ht:
                contrat.montant_ht = Decimal(montant_ht)
            parsed = parse_date(date_debut) if date_debut else contrat.date_debut
            contrat.date_debut            = parsed
            contrat.duree_mois            = int(p.get('duree_mois', contrat.duree_mois or 12))
            contrat.frequence_facturation = p.get('billing_frequency', contrat.frequence_facturation)
            contrat.jour_facturation      = int(p.get('billing_day', contrat.jour_facturation or 1))
            contrat.mode_paiement         = p.get('payment_method', contrat.mode_paiement)
            contrat.delai_paiement_jours  = int(
                (p.get('payment_delay', str(contrat.delai_paiement_jours)))
                .replace(' jours', '').strip() or contrat.delai_paiement_jours
            )
            if contrat.date_debut:
                contrat.prochaine_facture = contrat._calc_prochaine_date(contrat.date_debut)
            contrat.save()

        messages.success(request, 'Client mis à jour.')
        return redirect('web:client-detail', pk=client.pk)


class ContratCreateView(LoginRequiredMixin, View):
    template_name = 'web/clients/contrat_form.html'

    def get(self, request, pk):
        check_permission(request.user, 'contrats', 'write')
        client = get_object_or_404(Client, pk=pk)
        ensure_user_can_access_client(request.user, client)
        from apps.offres.models import Offre
        contrat = client.contrats.select_related('offre').order_by('-created_at').first()
        return render(request, self.template_name, {
            'client':       client,
            'contrat':      contrat,
            'offres':       Offre.objects.filter(active=True),
            'freq_choices': ContratClient.FREQ_CHOICES,
        })

    def post(self, request, pk):
        check_permission(request.user, 'contrats', 'write')
        from decimal import Decimal
        from django.utils.dateparse import parse_date
        from apps.offres.models import Offre

        client = get_object_or_404(Client, pk=pk)
        ensure_user_can_access_client(request.user, client)
        if request.user.role == 'client':
            raise PermissionDenied("Création de contrat non autorisée.")
        try:
            offre_nom  = request.POST.get('offre_nom', '').strip()
            offre      = Offre.objects.filter(nom=offre_nom, active=True).first() \
                if offre_nom and offre_nom != 'CUSTOM' else None
            date_debut_str = request.POST.get('date_debut', '')
            date_debut_obj = parse_date(date_debut_str)  # BUG FIX : toujours parser

            ContratClient.objects.create(
                client                = client,
                offre                 = offre,
                offre_nom             = request.POST.get('custom_offre_nom', '').strip()
                                        if offre_nom == 'CUSTOM' else offre_nom,
                montant_ht            = Decimal(request.POST['montant_ht']),
                date_debut            = date_debut_obj,
                duree_mois            = int(request.POST.get('duree_mois', 12)),
                frequence_facturation = request.POST.get('frequence_facturation', 'mensuel'),
                jour_facturation      = int(request.POST.get('jour_facturation', 1)),
                mode_paiement         = request.POST.get('mode_paiement', 'virement'),
                delai_paiement_jours  = int(request.POST.get('delai_paiement_jours', 30)),
                statut                = 'actif',
                created_by            = request.user,
            )
            if client.statut == Client.PROSPECT:
                client.statut = Client.ACTIF
                client.save(update_fields=['statut'])
            messages.success(request, 'Contrat créé.')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
        return redirect('web:client-detail', pk=client.pk)


# ══════════════════════════════════════════════
# AVENANT CONTRAT
# ══════════════════════════════════════════════

class AvenantContratCreateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        contrat = get_object_or_404(ContratClient, pk=pk)
        ensure_user_can_access_client(request.user, contrat.client)
        return render(request, 'web/clients/avenant_form.html', {'contrat': contrat})

    def post(self, request, pk):
        check_permission(request.user, 'contrats', 'write')
        from django.utils.dateparse import parse_date
        from decimal import Decimal
        contrat = get_object_or_404(ContratClient, pk=pk)
        ensure_user_can_access_client(request.user, contrat.client)
        if request.user.role == 'client':
            raise PermissionDenied
        p = request.POST
        avenant = AvenantContrat.objects.create(
            contrat              = contrat,
            titre                = p['titre'],
            description          = p.get('description', ''),
            date_effet           = parse_date(p['date_effet']),
            nouveau_montant_ht   = Decimal(p['nouveau_montant_ht']) if p.get('nouveau_montant_ht') else None,
            nouvelle_duree_mois  = int(p['nouvelle_duree_mois']) if p.get('nouvelle_duree_mois') else None,
            nouvelle_offre_nom   = p.get('nouvelle_offre_nom', ''),
            created_by           = request.user,
        )
        if request.FILES.get('document'):
            avenant.document = request.FILES['document']
            avenant.save(update_fields=['document'])
        messages.success(request, f'Avenant {avenant.reference} créé.')
        return redirect('web:client-detail', pk=contrat.client.pk)


class AvenantAppliquerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        avenant = get_object_or_404(AvenantContrat, pk=pk)
        ensure_user_can_access_client(request.user, avenant.contrat.client)
        if request.user.role == 'client':
            raise PermissionDenied
        avenant.appliquer()
        messages.success(request, 'Avenant appliqué au contrat.')
        return redirect('web:client-detail', pk=avenant.contrat.client.pk)


# ══════════════════════════════════════════════
# SITE D'INSTALLATION
# ══════════════════════════════════════════════

class SiteInstallationCreateView(LoginRequiredMixin, View):
    def get(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        ensure_user_can_access_client(request.user, client)
        return render(request, 'web/clients/site_form.html', {'client': client})

    def post(self, request, pk):
        check_permission(request.user, 'clients', 'write')
        from decimal import Decimal
        client = get_object_or_404(Client, pk=pk)
        ensure_user_can_access_client(request.user, client)
        if request.user.role == 'client':
            raise PermissionDenied
        p = request.POST
        gps_lat = p.get('gps_lat', '').strip() or None
        gps_lng = p.get('gps_lng', '').strip() or None
        site = SiteInstallation.objects.create(
            client   = client,
            nom      = p.get('nom', 'Site'),
            ville    = p.get('ville', ''),
            quartier = p.get('quartier', ''),
            adresse  = p.get('adresse', ''),
            gps_lat  = Decimal(gps_lat) if gps_lat else None,
            gps_lng  = Decimal(gps_lng) if gps_lng else None,
            gps      = p.get('gps', ''),
            notes    = p.get('notes', ''),
        )
        messages.success(request, f'Site "{site.nom}" ajouté.')
        return redirect('web:client-detail', pk=client.pk)


# ══════════════════════════════════════════════
# ÉCHANGE CLIENT (CRM)
# ══════════════════════════════════════════════

class EchangeClientCreateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        check_permission(request.user, 'clients', 'read')
        client = get_object_or_404(Client, pk=pk)
        ensure_user_can_access_client(request.user, client)
        if request.user.role == 'client':
            raise PermissionDenied
        p = request.POST
        from apps.incidents.models import Incident
        incident_id = p.get('incident') or None
        incident = None
        if incident_id:
            try:
                incident = Incident.objects.get(pk=incident_id, client=client)
            except Incident.DoesNotExist:
                pass
        EchangeClient.objects.create(
            client        = client,
            incident      = incident,
            type_echange  = p.get('type_echange', EchangeClient.APPEL_ENTRANT),
            date_echange  = p['date_echange'],
            duree_min     = int(p['duree_min']) if p.get('duree_min') else None,
            objet         = p.get('objet', ''),
            compte_rendu  = p.get('compte_rendu', ''),
            resultat      = p.get('resultat', EchangeClient.NEUTRE),
            actions_a_faire = p.get('actions_a_faire', ''),
            date_suivi    = p.get('date_suivi') or None,
            interlocuteur = p.get('interlocuteur', ''),
            agent         = request.user,
        )
        messages.success(request, 'Échange enregistré.')
        return redirect('web:client-detail', pk=client.pk)


# ══════════════════════════════════════════════
# AJAX
# ══════════════════════════════════════════════

class ClientSearchAjax(LoginRequiredMixin, View):
    def get(self, request):
        q   = request.GET.get('q', '')
        res = restrict_clients_queryset_for_user(
            request.user,
            Client.objects.filter(
                Q(raison_sociale__icontains=q) | Q(reference__icontains=q)
            )
        ).values('id', 'reference', 'raison_sociale', 'email_pro')[:10]
        return JsonResponse({'results': list(res)})


class ClientInfosAjax(LoginRequiredMixin, View):
    """Retourne les infos utiles d'un client pour l'auto-fill des formulaires."""
    def get(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        contrat = client.contrat_actif or client.contrats.order_by('-created_at').first()
        site_principal = client.sites.filter(principal=True).first()
        sites = list(client.sites.values(
            'id', 'nom', 'ville', 'adresse', 'gps_lat', 'gps_lng', 'gps', 'statut'
        ))
        siege_lat, siege_lng = client.siege_gps_coords
        install_lat, install_lng = client.install_gps_coords
        return JsonResponse({
            'id':             str(client.pk),
            'reference':      client.reference,
            'raison_sociale': client.raison_sociale,
            'email_pro':      client.email_pro,
            'tel_principal':  str(client.tel_principal),
            # Siège
            'siege_ville':    client.siege_ville,
            'siege_adresse':  f"{client.siege_rue} {client.siege_quartier}".strip(),
            'siege_lat':      siege_lat,
            'siege_lng':      siege_lng,
            # Site d'installation principal
            'install_ville':   site_principal.ville if site_principal else client.install_ville,
            'install_adresse': site_principal.adresse if site_principal else client.install_adresse,
            'install_lat':     float(site_principal.gps_lat) if site_principal and site_principal.gps_lat else install_lat,
            'install_lng':     float(site_principal.gps_lng) if site_principal and site_principal.gps_lng else install_lng,
            'install_gps':     site_principal.gps if site_principal else client.install_gps,
            # Contrat / Offre
            'offre_nom':      (contrat.offre.nom if contrat and contrat.offre else contrat.offre_nom) if contrat else '',
            'montant_ht':     str(contrat.montant_ht) if contrat else '',
            'contrat_ref':    contrat.reference if contrat else '',
            # Sites
            'sites':          sites,
        })
