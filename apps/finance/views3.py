from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.db.models import Q, Sum
from decimal import Decimal
from datetime import date
from .models import (FactureAbonnement, Depense, CategorieDépense,
                     BonCommande, LigneBonCommande, EcritureComptable,
                     Tiers, PeriodeComptable, ExerciceComptable)
from .financial_statements import (build_tableau_bord, build_compte_resultat,
                                    build_bilan, build_balance)
from apps.clients.access import get_client_for_user


class FinanceDashboardView(LoginRequiredMixin, View):
    def get(self, request):
        exercices = ExerciceComptable.objects.filter(actif=True).order_by('-date_debut')
        periodes  = PeriodeComptable.objects.filter(actif=True).order_by('-date_debut')
        periode   = None; exercice = None
        if request.GET.get('periode'):
            periode = get_object_or_404(PeriodeComptable, pk=request.GET['periode'])
        elif request.GET.get('exercice'):
            exercice = get_object_or_404(ExerciceComptable, pk=request.GET['exercice'])
        else:
            today = date.today()
            periode = PeriodeComptable.objects.filter(mois=today.month, annee=today.year, actif=True).first()
        dashboard = build_tableau_bord(periode=periode, exercice=exercice)
        retard    = FactureAbonnement.objects.filter(
            statut__in=[FactureAbonnement.EMISE, FactureAbonnement.EN_RETARD]
        ).select_related('contrat__client').order_by('date_echeance')[:10]
        states = [
            ('web:compte-resultat','fa-solid fa-chart-area','Compte de Résultat','Produits et charges'),
            ('web:bilan','fa-solid fa-scale-balanced','Bilan','Actif / Passif'),
            ('web:balance','fa-solid fa-table-list','Balance Générale','Comptes soldés'),
        ]
        return render(request, 'web/finance/dashboard.html', {
            'dashboard': dashboard, 'exercices': exercices, 'periodes': periodes,
            'periode_sel': periode, 'exercice_sel': exercice, 'retard': retard, 'states': states,
        })


class FactureListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = FactureAbonnement.objects.select_related('contrat__client').order_by('-date_emission')
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(contrat__client=client) if client else qs.none()
        st = request.GET.get('statut',''); q = request.GET.get('q','')
        an = request.GET.get('annee','')
        if st: qs = qs.filter(statut=st)
        if q:  qs = qs.filter(Q(reference__icontains=q)|Q(contrat__client__raison_sociale__icontains=q))
        if an: qs = qs.filter(annee_periode=an)
        # Zipper statuts avec leur comptage pour accès facile dans le template
        statut_with_counts = [
            (s, l, FactureAbonnement.objects.filter(statut=s).count())
            for s, l in FactureAbonnement.STATUT_CHOICES
        ]
        return render(request, 'web/finance/facture_list.html', {
            'factures': qs,
            'statut_choices': FactureAbonnement.STATUT_CHOICES,
            'statut_with_counts': statut_with_counts,
            'statut_filter': st, 'q': q,
        })


class FactureCreateView(LoginRequiredMixin, View):
    def get(self, request):
        from apps.clients.models import ContratClient
        return render(request, 'web/finance/facture_form.html', {
            'contrats': ContratClient.objects.filter(statut='actif').select_related('client'),
            'paiement_choices': FactureAbonnement.PAIEMENT_CHOICES,
        })

    def post(self, request):
        from apps.clients.models import ContratClient
        p = request.POST
        try:
            contrat = get_object_or_404(ContratClient, pk=p['contrat'])
            FactureAbonnement.objects.create(
                contrat         = contrat,
                libelle_periode = p.get('libelle_periode',''),
                mois_periode    = int(p.get('mois_periode', date.today().month)),
                annee_periode   = int(p.get('annee_periode', date.today().year)),
                offre_nom       = contrat.offre_nom,
                montant_ht      = Decimal(p['montant_ht']),
                date_emission   = p['date_emission'],
                date_echeance   = p['date_echeance'],
                mode_paiement   = p.get('mode_paiement','virement'),
                statut          = FactureAbonnement.EMISE,
                genere_auto     = False,
                cree_par        = request.user,
            )
            messages.success(request, 'Facture créée.')
            return redirect('web:facture-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:facture-create')


class FactureDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        qs = FactureAbonnement.objects.select_related('contrat__client','tiers','ecriture')
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(contrat__client=client) if client else qs.none()
        f = get_object_or_404(qs, pk=pk)
        return render(request, 'web/finance/facture_detail.html', {'facture': f})


class FacturePayerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied("Validation de paiement réservée au personnel interne.")
        qs = FactureAbonnement.objects.all()
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(contrat__client=client) if client else qs.none()
        f = get_object_or_404(qs, pk=pk)
        f.statut = FactureAbonnement.PAYEE
        f.date_paiement = timezone.now()
        if request.POST.get('mode_paiement'):
            f.mode_paiement = request.POST['mode_paiement']
        f.save()
        messages.success(request, f'Facture {f.reference} marquée comme payée.')
        return redirect('web:facture-detail', pk=f.pk)


class FacturePrintView(LoginRequiredMixin, View):
    def get(self, request, pk):
        qs = FactureAbonnement.objects.select_related('contrat__client','tiers')
        if getattr(request.user, 'role', None) == 'client':
            client = get_client_for_user(request.user)
            qs = qs.filter(contrat__client=client) if client else qs.none()
        f = get_object_or_404(qs, pk=pk)
        html = render(request, 'web/finance/facture_print.html', {'facture': f})
        try:
            from weasyprint import HTML
            pdf  = HTML(string=html.content.decode('utf-8')).write_pdf()
            resp = HttpResponse(pdf, content_type='application/pdf')
            resp['Content-Disposition'] = f'inline; filename="{f.reference}.pdf"'
            return resp
        except ImportError:
            return html


class GenererFacturesView(LoginRequiredMixin, View):
    def post(self, request):
        from .billing_service import generer_factures
        p         = request.POST
        date_str  = p.get('date_cible')
        dry_run   = p.get('dry_run') == 'true'
        frequences= p.getlist('frequences') or None
        if date_str:
            from datetime import datetime
            date_cible = datetime.strptime(date_str, '%Y-%m-%d').date()
        else:
            date_cible = date.today()
        result = generer_factures(date_cible=date_cible, frequences=frequences, dry_run=dry_run)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse(result)
        messages.success(request, f"{result['crees']} factures générées — {result['montant_total']:,.0f} FCFA")
        return redirect('web:facture-list')


class DepenseListView(LoginRequiredMixin, View):
    def get(self, request):
        qs  = Depense.objects.select_related('categorie','fournisseur').order_by('-date_depense')
        st  = request.GET.get('statut',''); cat = request.GET.get('categorie','')
        q   = request.GET.get('q','')
        if st:  qs = qs.filter(statut=st)
        if cat: qs = qs.filter(categorie_id=cat)
        if q:   qs = qs.filter(Q(reference__icontains=q)|Q(libelle__icontains=q))
        total = qs.aggregate(t=Sum('montant'))['t'] or 0
        return render(request, 'web/finance/depense_list.html', {
            'depenses': qs, 'total': total,
            'categories': CategorieDépense.objects.filter(actif=True),
            'statut_choices': Depense.STATUT_CHOICES,
            'statut_filter': st, 'cat_filter': cat, 'q': q,
        })


class DepenseCreateView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, 'web/finance/depense_form.html', {
            'categories':    CategorieDépense.objects.filter(actif=True),
            'fournisseurs':  Tiers.objects.filter(type_tiers='fournisseur', actif=True),
            'paiement_choices': Depense.PAIEMENT_CHOICES,
        })

    def post(self, request):
        p = request.POST
        try:
            dep = Depense.objects.create(
                categorie_id   = p.get('categorie') or None,
                fournisseur_id = p.get('fournisseur') or None,
                libelle        = p['libelle'],
                description    = p.get('description',''),
                montant        = Decimal(p['montant']),
                mode_paiement  = p.get('mode_paiement','especes'),
                date_depense   = p['date_depense'],
                notes          = p.get('notes',''),
                cree_par       = request.user,
            )
            if request.FILES.get('justificatif'):
                dep.justificatif = request.FILES['justificatif']
                dep.save(update_fields=['justificatif'])
            messages.success(request, f'Dépense {dep.reference} enregistrée.')
            return redirect('web:depense-list')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:depense-create')


class DepenseDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        dep = get_object_or_404(Depense.objects.select_related('categorie','fournisseur'), pk=pk)
        return render(request, 'web/finance/depense_detail.html', {'depense': dep})


class DepenseValiderView(LoginRequiredMixin, View):
    def post(self, request, pk):
        dep = get_object_or_404(Depense, pk=pk)
        dep.statut     = Depense.VALIDEE
        dep.valide_par = request.user
        dep.save()
        messages.success(request, 'Dépense validée.')
        return redirect('web:depense-detail', pk=dep.pk)


class BonCommandeListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = BonCommande.objects.select_related('fournisseur').order_by('-date_commande')
        st = request.GET.get('statut','')
        if st: qs = qs.filter(statut=st)
        counts = {s: BonCommande.objects.filter(statut=s).count()
                  for s, _ in BonCommande.STATUT_CHOICES}
        return render(request, 'web/finance/bc_list.html', {
            'bons': qs, 'statut_choices': BonCommande.STATUT_CHOICES,
            'counts': counts, 'statut_filter': st,
        })


class BonCommandeCreateView(LoginRequiredMixin, View):
    def get(self, request):
        from .models import Compte
        return render(request, 'web/finance/bc_form.html', {
            'fournisseurs': Tiers.objects.filter(type_tiers='fournisseur', actif=True),
            'comptes_charge': Compte.objects.filter(numero__startswith='6', actif=True),
            'paiement_choices': BonCommande.PAIEMENT_CHOICES,
        })

    def post(self, request):
        from .models import Compte
        p = request.POST
        try:
            bc = BonCommande.objects.create(
                fournisseur_id      = p['fournisseur'],
                date_commande       = p['date_commande'],
                date_livraison_prev = p.get('date_livraison_prev') or None,
                taux_tva            = Decimal(p.get('taux_tva','18')),
                remise              = Decimal(p.get('remise','0') or 0),
                mode_paiement       = p.get('mode_paiement','virement'),
                conditions_paiement = p.get('conditions_paiement',''),
                objet               = p.get('objet',''),
                notes               = p.get('notes',''),
                cree_par            = request.user,
            )
            desigs = p.getlist('ligne_designation')
            qtys   = p.getlist('ligne_quantite')
            prix   = p.getlist('ligne_prix')
            unites = p.getlist('ligne_unite')
            cpts   = p.getlist('ligne_compte')
            for i, d in enumerate(desigs):
                if d.strip():
                    LigneBonCommande.objects.create(
                        bon_commande  = bc,
                        designation   = d,
                        quantite      = Decimal(qtys[i] or '1'),
                        prix_unitaire = Decimal(prix[i] or '0'),
                        unite         = unites[i] if i < len(unites) else 'unité',
                        compte_id     = cpts[i] if i < len(cpts) and cpts[i] else None,
                        ordre         = i,
                    )
            messages.success(request, f'Bon de commande {bc.reference} créé.')
            return redirect('web:bc-detail', pk=bc.pk)
        except Exception as e:
            messages.error(request, f'Erreur : {e}')
            return redirect('web:bc-create')


class BonCommandeDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        bc = get_object_or_404(BonCommande.objects.prefetch_related('lignes').select_related('fournisseur'), pk=pk)
        return render(request, 'web/finance/bc_detail.html', {'bc': bc})


class BonCommandeStatutView(LoginRequiredMixin, View):
    def post(self, request, pk):
        bc  = get_object_or_404(BonCommande, pk=pk)
        nst = request.POST.get('statut')
        if nst in [s for s,_ in BonCommande.STATUT_CHOICES]:
            bc.statut = nst
            if nst == BonCommande.APPROUVE:
                bc.approuve_par = request.user; bc.approuve_le = timezone.now()
            elif nst == BonCommande.RECEPTIONNE:
                bc.receptionne_par = request.user; bc.receptionne_le = timezone.now()
            elif nst == BonCommande.PAYE:
                bc.paye_le = timezone.now()
            bc.save()
            messages.success(request, 'Statut mis à jour.')
        return redirect('web:bc-detail', pk=bc.pk)


class BonCommandePrintView(LoginRequiredMixin, View):
    def get(self, request, pk):
        bc   = get_object_or_404(BonCommande.objects.prefetch_related('lignes').select_related('fournisseur'), pk=pk)
        html = render(request, 'web/finance/bc_print.html', {'bc': bc})
        try:
            from weasyprint import HTML
            pdf  = HTML(string=html.content.decode()).write_pdf()
            resp = HttpResponse(pdf, content_type='application/pdf')
            resp['Content-Disposition'] = f'inline; filename="{bc.reference}.pdf"'
            return resp
        except ImportError:
            return html


class EcritureListView(LoginRequiredMixin, View):
    def get(self, request):
        from .models import Journal as J
        qs = EcritureComptable.objects.select_related('journal','periode').order_by('-date_ecriture')
        jf = request.GET.get('journal',''); sf = request.GET.get('statut','')
        if jf: qs = qs.filter(journal_id=jf)
        if sf: qs = qs.filter(statut=sf)
        return render(request, 'web/finance/ecriture_list.html', {
            'ecritures': qs, 'journaux': J.objects.filter(actif=True),
            'statut_choices': EcritureComptable.STATUT_CHOICES,
            'journal_filter': jf, 'statut_filter': sf,
        })


class CompteResultatView(LoginRequiredMixin, View):
    def get(self, request):
        exercices=ExerciceComptable.objects.filter(actif=True).order_by('-date_debut')
        periodes=PeriodeComptable.objects.filter(actif=True).order_by('-date_debut')
        per=None; exc=None
        if request.GET.get('periode'): per=get_object_or_404(PeriodeComptable,pk=request.GET['periode'])
        elif request.GET.get('exercice'): exc=get_object_or_404(ExerciceComptable,pk=request.GET['exercice'])
        cr = build_compte_resultat(periode=per, exercice=exc)
        return render(request,'web/finance/compte_resultat.html',
                      {'cr':cr,'exercices':exercices,'periodes':periodes,'periode_sel':per,'exercice_sel':exc})


class BilanView(LoginRequiredMixin, View):
    def get(self, request):
        exercices=ExerciceComptable.objects.filter(actif=True).order_by('-date_debut')
        periodes=PeriodeComptable.objects.filter(actif=True).order_by('-date_debut')
        per=None; exc=None
        if request.GET.get('periode'): per=get_object_or_404(PeriodeComptable,pk=request.GET['periode'])
        elif request.GET.get('exercice'): exc=get_object_or_404(ExerciceComptable,pk=request.GET['exercice'])
        bilan=build_bilan(periode=per,exercice=exc)
        return render(request,'web/finance/bilan.html',
                      {'bilan':bilan,'exercices':exercices,'periodes':periodes,'periode_sel':per,'exercice_sel':exc})


class BalanceView(LoginRequiredMixin, View):
    def get(self, request):
        periodes=PeriodeComptable.objects.filter(actif=True).order_by('-date_debut')
        pid=request.GET.get('periode')
        balance=build_balance(periode_id=pid) if pid else None
        return render(request,'web/finance/balance.html',
                      {'balance':balance,'periodes':periodes,'periode_id':pid})




from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from apps.finance.models import FactureAbonnement


class FacturePublierView(LoginRequiredMixin, View):
    """
    Bouton "Publier" :
    Passe la facture de BROUILLON → EMISE.
    La facture devient alors visible dans le portail client.
    Réservé au personnel interne.
    """
    def post(self, request, pk):
        if getattr(request.user, 'role', None) == 'client':
            raise PermissionDenied("Action non autorisée depuis le portail client.")

        facture = get_object_or_404(FactureAbonnement, pk=pk)

        if facture.statut != FactureAbonnement.BROUILLON:
            messages.warning(
                request,
                f"La facture {facture.reference} n'est pas en brouillon "
                f"(statut actuel : {facture.get_statut_display()}). Aucune modification."
            )
            return redirect('web:facture-detail', pk=facture.pk)

        facture.statut = FactureAbonnement.EMISE
        facture.save(update_fields=['statut', 'updated_at'])

        # Notifier le client par email si configuré
        try:
            client = facture.contrat.client
            if client.email_pro and facture.contrat.envoi_email_auto:
                from django.core.mail import send_mail
                from django.conf import settings
                montant_ttc = f"{facture.montant_ttc:,.0f}".replace(',', ' ')
                send_mail(
                    subject=f"Votre facture {facture.reference} est disponible — QUANTIS CI TELECOM",
                    message=(
                        f"Bonjour,\n\n"
                        f"Votre facture {facture.reference} pour la période {facture.libelle_periode} "
                        f"est maintenant disponible sur votre espace client.\n\n"
                        f"Montant TTC : {montant_ttc} FCFA\n"
                        f"Date d'échéance : {facture.date_echeance.strftime('%d/%m/%Y')}\n\n"
                        f"Connectez-vous sur votre portail pour la consulter et la payer.\n\n"
                        f"Cordialement,\nQUANTIS CI TELECOM"
                    ),
                    from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@quantis-ci.com'),
                    recipient_list=[client.email_pro] + (
                        [client.email_cc] if client.email_cc else []
                    ),
                    fail_silently=True,
                )
        except Exception:
            pass  # Ne pas bloquer si l'email échoue

        messages.success(
            request,
            f"Facture {facture.reference} publiée. Elle est maintenant visible par le client."
        )
        return redirect('web:facture-detail', pk=facture.pk)
