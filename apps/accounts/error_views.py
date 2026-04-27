"""
apps/accounts/error_views.py
Handler d'erreur 403 personnalisé — affiche la page Accès refusé avec contexte.
"""
from django.shortcuts import render


def handler403(request, exception=None):
    return render(request, 'web/403.html', {
        'exception': str(exception) if exception else None,
    }, status=403)
