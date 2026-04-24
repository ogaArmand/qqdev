"""Tâches Celery — Facturation automatique QUANTIS CI TELECOM."""
from celery import shared_task
from datetime import date
import logging
logger = logging.getLogger(__name__)


@shared_task(name='finance.generate_scheduled_invoices')
def generate_scheduled_invoices():
    """Exécutée chaque jour à 00h00 via Celery Beat."""
    from .billing_service import generer_factures
    today  = date.today()
    result = generer_factures(date_cible=today)
    logger.info(
        f"[Facturation] {today} — {result['crees']} créées, "
        f"{result['ignorees']} ignorées, {len(result['erreurs'])} erreurs. "
        f"Total: {result['montant_total']:,.0f} FCFA"
    )
    return result


@shared_task(name='finance.check_overdue_invoices')
def check_overdue_invoices():
    """Marque les factures dépassées + envoie relances."""
    from .models import FactureAbonnement
    from django.utils import timezone
    today = date.today()
    en_retard = FactureAbonnement.objects.filter(
        statut=FactureAbonnement.EMISE,
        date_echeance__lt=today,
    )
    count = en_retard.update(statut=FactureAbonnement.EN_RETARD)
    logger.info(f"[Relances] {count} factures marquées en retard.")
    return {'en_retard': count}


@shared_task(name='finance.send_pending_notifications')
def send_pending_notifications():
    from apps.notifications.models import Notification
    pending = Notification.objects.filter(envoye=False, actif=True)
    sent = 0
    for notif in pending:
        try:
            notif.envoyer()
            sent += 1
        except Exception as e:
            logger.error(f'Notification {notif.id}: {e}')
    return {'sent': sent}
