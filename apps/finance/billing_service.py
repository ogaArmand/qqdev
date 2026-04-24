"""Service de génération automatique des factures d'abonnement."""
from decimal import Decimal
from datetime import date, timedelta
from django.db import transaction
import logging
logger = logging.getLogger(__name__)


def generer_factures(date_cible: date = None, frequences=None, dry_run=False):
    from apps.clients.models import ContratClient
    from .models import FactureAbonnement, Tiers

    if date_cible is None:
        date_cible = date.today()

    qs = ContratClient.objects.filter(
        statut='actif',
        prochaine_facture__lte=date_cible,
    ).select_related('client')

    if frequences:
        qs = qs.filter(frequence_facturation__in=frequences)

    crees = 0; ignorees = 0; erreurs = []; montant_total = Decimal('0.00')

    for contrat in qs:
        try:
            # Vérif doublon
            existe = FactureAbonnement.objects.filter(
                contrat=contrat,
                mois_periode=date_cible.month,
                annee_periode=date_cible.year,
            ).exists()
            if existe:
                ignorees += 1
                continue

            if dry_run:
                crees += 1
                montant_total += contrat.montant_periode_ttc
                continue

            with transaction.atomic():
                echeance = date_cible + timedelta(days=contrat.delai_paiement_jours)

                # Récupérer ou créer le tiers comptable
                tiers = None
                try:
                    tiers = Tiers.objects.get(ref_client=contrat.client.reference)
                except Tiers.DoesNotExist:
                    tiers = Tiers.objects.create(
                        type_tiers  = Tiers.CLIENT,
                        code        = contrat.client.reference,
                        nom         = contrat.client.raison_sociale,
                        email       = contrat.client.email_pro,
                        telephone   = str(contrat.client.tel_principal),
                        ref_client  = contrat.client.reference,
                    )

                facture = FactureAbonnement.objects.create(
                    contrat         = contrat,
                    tiers           = tiers,
                    libelle_periode = contrat.libelle_periode(),
                    mois_periode    = date_cible.month,
                    annee_periode   = date_cible.year,
                    offre_nom       = contrat.offre_nom,
                    montant_ht      = contrat.montant_periode,
                    taux_tva        = contrat.tva_taux,
                    date_emission   = date_cible,
                    date_echeance   = echeance,
                    mode_paiement   = contrat.mode_paiement,
                    statut          = FactureAbonnement.EMISE,
                    genere_auto     = True,
                )

                # Avancer le cycle
                contrat.avancer_cycle()
                crees += 1
                montant_total += facture.montant_ttc

                # Email auto
                if contrat.envoi_email_auto:
                    _envoyer_email_facture(facture)

                # Comptabilisation auto
                if contrat.comptabilisation_auto:
                    _comptabiliser_facture(facture)

        except Exception as e:
            logger.error(f'Erreur contrat {contrat.reference}: {e}')
            erreurs.append({'contrat': contrat.reference, 'client': str(contrat.client), 'erreur': str(e)})

    return {'crees': crees, 'ignorees': ignorees, 'erreurs': erreurs,
            'montant_total': montant_total, 'dry_run': dry_run, 'date_cible': str(date_cible)}


def _envoyer_email_facture(facture):
    from django.core.mail import send_mail
    if not facture.tiers or not facture.tiers.email:
        return
    try:
        send_mail(
            subject     = f"Facture {facture.reference} — QUANTIS CI TELECOM",
            message     = (
                f"Bonjour,\n\nVeuillez trouver ci-joint votre facture {facture.reference} "
                f"pour la période {facture.libelle_periode}.\n"
                f"Montant TTC : {facture.montant_ttc:,.0f} FCFA\n"
                f"Échéance : {facture.date_echeance.strftime('%d/%m/%Y')}\n\n"
                f"QUANTIS CI TELECOM — Serenae Group"
            ),
            from_email  = 'facturation@quantis-ci.com',
            recipient_list = [facture.tiers.email],
            fail_silently = True,
        )
    except Exception as e:
        logger.error(f'Email facture {facture.reference}: {e}')


def _comptabiliser_facture(facture):
    """411 Client (débit) / 701 Abonnements (crédit) / 441 TVA collectée (crédit)."""
    from .models import EcritureComptable, LigneEcriture, Journal, PeriodeComptable, Compte
    from decimal import Decimal
    try:
        journal  = Journal.objects.get(code='VT')
        periode  = PeriodeComptable.objects.filter(
            mois=facture.date_emission.month,
            annee=facture.date_emission.year,
            statut__in=['ouvert','draft'],
        ).first()
        if not periode:
            return

        c411 = Compte.objects.filter(numero__startswith='411').first()
        c701 = Compte.objects.filter(numero='701').first()
        c441 = Compte.objects.filter(numero='441').first()
        if not all([c411, c701, c441]):
            return

        ecriture = EcritureComptable.objects.create(
            journal       = journal,
            periode       = periode,
            date_ecriture = facture.date_emission,
            reference     = facture.reference,
            libelle       = f"Fact. {facture.offre_nom} — {facture.tiers.nom if facture.tiers else ''} — {facture.libelle_periode}",
            statut        = EcritureComptable.VALIDEE,
            module_source = 'facture_abonnement',
            id_source     = str(facture.pk),
        )
        LigneEcriture.objects.bulk_create([
            LigneEcriture(ecriture=ecriture, compte=c411, tiers=facture.tiers,
                          libelle=f"Fact. {facture.reference}",
                          debit=facture.montant_ttc, credit=Decimal('0.00'), position=1),
            LigneEcriture(ecriture=ecriture, compte=c701,
                          libelle=f"Abonnement {facture.offre_nom} — {facture.libelle_periode}",
                          debit=Decimal('0.00'), credit=facture.montant_ht, position=2),
            LigneEcriture(ecriture=ecriture, compte=c441,
                          libelle=f"TVA {facture.taux_tva}% — {facture.reference}",
                          debit=Decimal('0.00'), credit=facture.montant_tva, position=3),
        ])
        facture.ecriture = ecriture
        facture.save(update_fields=['ecriture'])
    except Exception as e:
        logger.error(f'Comptabilisation facture {facture.reference}: {e}')
