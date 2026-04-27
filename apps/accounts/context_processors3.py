"""
QUANTIS CI TELECOM — Context Processors
Injecte les permissions et données de navigation dans tous les templates.
À enregistrer dans settings.py → TEMPLATES → context_processors
"""
from .permissions import UserPermissions


def permissions_context(request):
    """
    Injecte `habilitations` dans chaque template.
    Usage dans les templates :
        {% if habilitations.can_write_clients %}...{% endif %}
        {% if habilitations.is_admin %}...{% endif %}
    """
    if not request.user.is_authenticated:
        return {}
    return {
        'habilitations': UserPermissions(request.user),
    }


def navigation_context(request):
    """
    Injecte les compteurs de navigation (incidents critiques, clients actifs…)
    en respectant les droits de l'utilisateur connecté.
    """
    if not request.user.is_authenticated:
        return {}

    role = getattr(request.user, 'role', '')
    ctx  = {}

    try:
        if role == 'client':
            # Portail client : notifications non lues + incidents ouverts
            from apps.clients.access import get_client_for_user
            from apps.incidents.models import Incident
            from apps.notifications.models import Notification
            client = get_client_for_user(request.user)
            if client:
                ctx['nb_incidents_nav'] = Incident.objects.filter(
                    client=client,
                    statut__in=['nouveau', 'assigne', 'en_cours']
                ).count()
            # Notifications non lues — affiché sur la cloche
            ctx['nb_notifs'] = Notification.objects.filter(
                destinataire=request.user, lue=False
            ).count()
            return ctx

        # Personnel interne — compteurs selon le rôle
        from apps.incidents.models import Incident
        from apps.notifications.models import Notification

        # Notifications non lues (tous les rôles internes)
        ctx['nb_notifs'] = Notification.objects.filter(
            destinataire=request.user, lue=False
        ).count()

        # Incidents ouverts (rôles qui voient les incidents)
        if role in ('admin', 'superviseur', 'support', 'technicien', 'commercial'):
            qs_inc = Incident.objects.filter(
                statut__in=['nouveau', 'assigne', 'en_cours']
            )
            if role == 'technicien':
                qs_inc = qs_inc.filter(technicien=request.user)
            elif role == 'commercial':
                qs_inc = qs_inc.filter(client__commercial=request.user)
            ctx['nb_incidents_nav'] = qs_inc.count()

        # Clients actifs (rôles commerciaux)
        if role in ('admin', 'superviseur', 'commercial'):
            from apps.clients.models import Client
            qs_clients = Client.objects.filter(statut=Client.ACTIF)
            if role == 'commercial':
                qs_clients = qs_clients.filter(commercial=request.user)
            ctx['total_clients_nav'] = qs_clients.count()

        # BCs brouillons auto (alerte stock — comptable + admin)
        if role in ('admin', 'superviseur', 'comptable'):
            from apps.finance.models import BonCommande
            ctx['nb_bc_auto'] = BonCommande.objects.filter(
                statut='brouillon', genere_auto=True
            ).count()

    except Exception:
        pass  # Ne jamais faire planter la nav pour un compteur

    return ctx
