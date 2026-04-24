from django.core.exceptions import PermissionDenied
from .models import Client


def get_client_for_user(user):
    if not getattr(user, 'is_authenticated', False):
        return None
    linked_client = getattr(user, 'client', None)
    if linked_client:
        return linked_client
    email = (getattr(user, 'email', '') or '').strip().lower()
    if not email:
        return None
    return Client.objects.filter(email_pro__iexact=email).first()


def ensure_user_can_access_client(user, client):
    if getattr(user, 'role', None) != 'client':
        return True
    linked = get_client_for_user(user)
    if not linked or str(linked.pk) != str(client.pk):
        raise PermissionDenied("Vous n'avez pas accès à ce client.")
    return True


def restrict_clients_queryset_for_user(user, queryset):
    if getattr(user, 'role', None) != 'client':
        return queryset
    linked = get_client_for_user(user)
    if not linked:
        return queryset.none()
    return queryset.filter(pk=linked.pk)
