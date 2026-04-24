from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.db.models import Q
from django.contrib import messages
from .models import Client, EquipementClient, AutreEquipement, ContratClient


class ClientListView(LoginRequiredMixin, View):
    template_name = 'web/clients/list.html'

    def get(self, request):
        qs = Client.objects.select_related('commercial').all()

        # Filtres
        q       = request.GET.get('q', '')
        statut  = request.GET.get('statut', '')
        freq    = request.GET.get('frequence', '')
        ville   = request.GET.get('ville', '')

        if q:
            qs = qs.filter(
                Q(raison_sociale__icontains=q) |
                Q(reference__icontains=q) |
                Q(rep_nom__icontains=q) |
                Q(rep_prenom__icontains=q) |
                Q(tel_principal__icontains=q) |
                Q(email_pro__icontains=q) |
                Q(rccm__icontains=q) |
                Q(ncc__icontains=q)
            )
        if statut:
            qs = qs.filter(statut=statut)
        if ville:
            qs = qs.filter(siege_ville__icontains=ville)
        if freq:
            qs = qs.filter(contrats__frequence_facturation=freq,
                           contrats__statut='actif').distinct()

        return render(request, self.template_name, {
            'clients':   qs,
            'total':     qs.count(),
            'q':         q,
            'statut':    statut,
            'frequence': freq,
            'ville':     ville,
            'statut_choices':    Client.STATUT_CHOICES,
            'freq_choices':      ContratClient.FREQ_CHOICES,
        })


class ClientCreateView(LoginRequiredMixin, View):
    template_name = 'web/clients/form.html'

    def get(self, request):
        return render(request, self.template_name, self._context())

    def post(self, request):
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
            'offres': Offre.objects.filter(active=True),
            'freq_choices': ContratClient.FREQ_CHOICES,
            'steps': [('Identité juridique','fa-building'),('Coordonnées','fa-map'),('Équipements','fa-satellite-dish'),('Contrat','fa-file-contract')],
        }

    def _save_client(self, request):
        from django.db import transaction
        p = request.POST

        with transaction.atomic():
            # 1. Client
            client = Client.objects.create(
                type_client     = p.get('type_client', 'entreprise'),
                raison_sociale  = p['raison_sociale'],
                rccm            = p.get('rccm', ''),
                ncc             = p.get('ncc', ''),
                secteur_activite= p.get('secteur_activite', ''),
                rep_nom         = p.get('rep_nom', ''),
                rep_prenom      = p.get('rep_prenom', ''),
                rep_qualite     = p.get('rep_qualite', ''),
                rep_piece_type  = p.get('rep_piece_type', ''),
                rep_piece_num   = p.get('rep_piece_num', ''),
                rep_nationalite = p.get('rep_nationalite', "Ivoirien(ne)"),
                tel_principal   = p['tel_principal'],
                tel_secondaire  = p.get('tel_secondaire', ''),
                email_pro       = p['email_pro'],
                email_cc        = p.get('email_cc', ''),
                site_web        = p.get('site_web', ''),
                siege_pays      = p.get('siege_pays', "Côte d'Ivoire"),
                siege_ville     = p.get('siege_ville', ''),
                siege_quartier  = p.get('siege_quartier', ''),
                siege_rue       = p.get('siege_rue', ''),
                siege_immeuble  = p.get('siege_immeuble', ''),
                siege_gps       = p.get('siege_gps', ''),
                boite_postale   = p.get('bp', ''),
                ville_postale   = p.get('ville_postale', ''),
                adresse_postale = p.get('adresse_postale', ''),
                install_ville   = p.get('install_ville', ''),
                install_quartier= p.get('install_quartier', ''),
                install_adresse = p.get('install_adresse', ''),
                install_gps     = p.get('install_gps', ''),
                notes           = p.get('notes', ''),
                created_by      = request.user,
            )

            # 2. Équipement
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

            # 3. Autres équipements (listes)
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

            # 4. Contrat
            if p.get('offre_nom') and p.get('montant_ht') and p.get('date_debut'):
                from decimal import Decimal
                ContratClient.objects.create(
                    client                = client,
                    offre_nom             = p['offre_nom'],
                    montant_ht            = Decimal(p['montant_ht']),
                    date_debut            = p['date_debut'],
                    duree_mois            = int(p.get('duree_mois', 12)),
                    frequence_facturation = p.get('billing_frequency', 'mensuel'),
                    jour_facturation      = int(p.get('billing_day', 1)),
                    mode_paiement         = p.get('payment_method', 'virement'),
                    delai_paiement_jours  = int(p.get('payment_delay', '30').replace(' jours','').strip() or 30),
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
        client   = get_object_or_404(Client.objects.select_related(
            'equipement', 'commercial', 'created_by'), pk=pk)
        contrats = client.contrats.select_related('offre').all()
        from apps.incidents.models import Incident
        from apps.finance.models import FactureAbonnement
        incidents = Incident.objects.filter(client=client).order_by('-date_signalement')[:5]
        factures  = FactureAbonnement.objects.filter(
            contrat__client=client).order_by('-date_emission')[:10]
        return render(request, self.template_name, {
            'client':   client,
            'contrats': contrats,
            'incidents': incidents,
            'factures':  factures,
        })


class ClientUpdateView(LoginRequiredMixin, View):
    template_name = 'web/clients/form.html'

    def get(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        from apps.offres.models import Offre
        return render(request, self.template_name, {
            'client': client,
            'offres': Offre.objects.filter(active=True),
            'freq_choices': ContratClient.FREQ_CHOICES,
        })

    def post(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        p = request.POST
        for field in ['raison_sociale','rccm','ncc','secteur_activite','rep_nom','rep_prenom',
                      'rep_qualite','rep_piece_type','rep_piece_num','rep_nationalite',
                      'tel_principal','email_pro','email_cc','site_web',
                      'siege_ville','siege_quartier','siege_rue','siege_immeuble','siege_gps',
                      'boite_postale','adresse_postale','install_ville','install_adresse',
                      'install_gps','notes']:
            if p.get(field):
                setattr(client, field.replace('bp','boite_postale'), p[field])
        client.save()
        messages.success(request, 'Client mis à jour.')
        return redirect('web:client-detail', pk=client.pk)


class ContratCreateView(LoginRequiredMixin, View):
    template_name = 'web/clients/contrat_form.html'

    def get(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        from apps.offres.models import Offre
        return render(request, self.template_name, {
            'client': client,
            'offres': Offre.objects.filter(active=True),
            'freq_choices': ContratClient.FREQ_CHOICES,
        })

    def post(self, request, pk):
        from decimal import Decimal
        from django.utils.dateparse import parse_date
        from apps.offres.models import Offre

        client = get_object_or_404(Client, pk=pk)
        try:
            offre_nom = request.POST.get('offre_nom', '').strip()
            offre = Offre.objects.filter(nom=offre_nom, active=True).first() if offre_nom and offre_nom != 'CUSTOM' else None

            ContratClient.objects.create(
                client                = client,
                offre                 = offre,
                offre_nom             = 'Offre personnalisée' if offre_nom == 'CUSTOM' else offre_nom,
                montant_ht            = Decimal(request.POST['montant_ht']),
                date_debut            = parse_date(request.POST['date_debut']),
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


class ClientSearchAjax(LoginRequiredMixin, View):
    def get(self, request):
        q   = request.GET.get('q', '')
        res = Client.objects.filter(
            Q(raison_sociale__icontains=q) | Q(reference__icontains=q)
        ).values('id','reference','raison_sociale','email_pro')[:10]
        return JsonResponse({'results': list(res)})
