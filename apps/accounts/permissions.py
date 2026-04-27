"""
QUANTIS CI TELECOM — Habilitations (permissions)
=================================================
Matrice rôle × module × action.

Usage dans les vues :
    from apps.accounts.permissions import require_role, can

    # Comme décorateur de méthode dans une View
    @require_role('admin', 'superviseur')
    def post(self, request): ...

    # Test inline
    if not can(request.user, 'clients', 'write'):
        raise PermissionDenied

    # Mixin pour class-based views
    class MyView(RoleRequiredMixin, View):
        allowed_roles = ('admin', 'superviseur', 'commercial')
"""
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from functools import wraps

# ══════════════════════════════════════════════════════════════════
# MATRICE DES PERMISSIONS
# Format : { module: { action: [rôles autorisés] } }
#
# Modules : clients, contrats, prospects, offres,
#           operations, stock, incidents,
#           finance_lecture, finance_ecriture,
#           comptabilite, fournisseurs, tiers,
#           admin_systeme, portail_client
#
# Actions : read, write, delete
# ══════════════════════════════════════════════════════════════════

PERMISSIONS = {

    # ── Clients ────────────────────────────────────────────────────
    # COMMERCIAL : voit tous les clients, crée prospects, ne CRÉE/MODIFIE pas les clients
    # TECHNICIEN : lecture seule (adresse + offre pour ses missions)
    # SUPPORT    : lecture seule
    'clients': {
        'read':   ['admin', 'superviseur', 'commercial', 'support', 'technicien', 'comptable'],
        'write':  ['admin'],          # Créer/modifier un client = ADMIN uniquement
        'delete': ['admin'],
    },

    # ── Contrats ────────────────────────────────────────────────────
    'contrats': {
        'read':   ['admin', 'superviseur', 'commercial', 'comptable', 'support'],
        'write':  ['admin'],          # Créer/modifier un contrat = ADMIN uniquement
        'delete': ['admin'],
    },

    # ── Prospects ──────────────────────────────────────────────────
    'prospects': {
        'read':   ['admin', 'superviseur', 'commercial', 'support'],
        'write':  ['admin', 'superviseur', 'commercial'],
        'delete': ['admin', 'superviseur'],
    },

    # ── Offres & Tarifs ────────────────────────────────────────────
    'offres': {
        'read':   ['admin', 'superviseur', 'commercial', 'comptable', 'support', 'technicien'],
        'write':  ['admin', 'superviseur'],
        'delete': ['admin'],
    },

    # ── Comptes clients portail ────────────────────────────────────
    'comptes_clients': {
        'read':   ['admin', 'superviseur', 'commercial'],
        'write':  ['admin', 'superviseur'],
        'delete': ['admin'],
    },

    # ── Opérations (Installations) ────────────────────────────────
    # TECHNICIEN : voit et met à jour SES installations
    # COMMERCIAL : lecture pour savoir ce qui est installé chez son client
    'installations': {
        'read':   ['admin', 'superviseur', 'commercial', 'technicien', 'support'],
        'write':  ['admin', 'superviseur', 'technicien'],
        'delete': ['admin', 'superviseur'],
    },

    # ── Ordres de Mission ──────────────────────────────────────────
    # TECHNICIEN : voit et met à jour SES missions
    'missions': {
        'read':   ['admin', 'superviseur', 'commercial', 'technicien', 'support'],
        'write':  ['admin', 'superviseur', 'technicien'],
        'delete': ['admin', 'superviseur'],
    },

    # ── Stock ──────────────────────────────────────────────────────
    # TECHNICIEN : lecture (équipements dispo) + sortie de stock en mission
    'stock': {
        'read':   ['admin', 'superviseur', 'technicien', 'comptable', 'support'],
        'write':  ['admin', 'superviseur', 'technicien'],
        'delete': ['admin', 'superviseur'],
    },

    # ── Incidents ─────────────────────────────────────────────────
    # SUPPORT + TECHNICIEN : créer + gérer les incidents
    # COMMERCIAL : lecture pour ses clients
    'incidents': {
        'read':   ['admin', 'superviseur', 'commercial', 'technicien', 'support', 'comptable', 'client'],
        'write':  ['admin', 'superviseur', 'technicien', 'support', 'client'],  # client peut créer un incident
        'delete': ['admin', 'superviseur'],
    },

    # ── Finance — lecture (factures) ──────────────────────────────
    # COMMERCIAL : uniquement les factures de ses clients portefeuille
    'finance_lecture': {
        'read':   ['admin', 'superviseur', 'comptable', 'commercial', 'client'],  # client voit ses factures
        'write':  [],
        'delete': [],
    },

    # ── Finance — écriture (créer factures, dépenses, BCs) ────────
    'finance_ecriture': {
        'read':   ['admin', 'superviseur', 'comptable'],
        'write':  ['admin', 'superviseur', 'comptable'],
        'delete': ['admin', 'superviseur'],
    },

    # ── Comptabilité (écritures, grand livre, balance) ────────────
    'comptabilite': {
        'read':   ['admin', 'superviseur', 'comptable'],
        'write':  ['admin', 'comptable'],
        'delete': ['admin'],
    },

    # ── Fournisseurs ──────────────────────────────────────────────
    'fournisseurs': {
        'read':   ['admin', 'superviseur', 'comptable'],
        'write':  ['admin', 'superviseur', 'comptable'],
        'delete': ['admin'],
    },

    # ── Tiers comptables ──────────────────────────────────────────
    'tiers': {
        'read':   ['admin', 'superviseur', 'comptable'],
        'write':  ['admin', 'comptable'],
        'delete': ['admin'],
    },

    # ── Notifications ─────────────────────────────────────────────
    'notifications': {
        'read':   ['admin', 'superviseur', 'commercial', 'technicien', 'support', 'comptable'],
        'write':  ['admin', 'superviseur'],
        'delete': ['admin'],
    },

    # ── Administration système ────────────────────────────────────
    'admin_systeme': {
        'read':   ['admin'],
        'write':  ['admin'],
        'delete': ['admin'],
    },

    # ── Portail client ────────────────────────────────────────────
    'portail_client': {
        'read':   ['client'],
        'write':  ['client'],
        'delete': [],
    },
}


# ══════════════════════════════════════════════════════════════════
# FONCTIONS UTILITAIRES
# ══════════════════════════════════════════════════════════════════

def get_role(user) -> str:
    """Retourne le rôle de l'utilisateur en toute sécurité."""
    return getattr(user, 'role', '') or ''


def can(user, module: str, action: str = 'read') -> bool:
    """
    Teste si un utilisateur a la permission d'effectuer une action sur un module.

    Exemples :
        can(request.user, 'clients', 'read')   → True pour commercial
        can(request.user, 'clients', 'write')  → False pour commercial
        can(request.user, 'finance_ecriture', 'write') → True pour comptable
    """
    if not getattr(user, 'is_authenticated', False):
        return False
    role = get_role(user)
    if role == 'admin':
        return True  # Admin peut tout faire
    module_perms = PERMISSIONS.get(module, {})
    allowed = module_perms.get(action, [])
    return role in allowed


def require_permission(module: str, action: str = 'read'):
    """
    Décorateur pour les méthodes de vues (get, post…).
    Lève PermissionDenied si l'accès est refusé.

    Usage :
        class MyView(LoginRequiredMixin, View):
            @require_permission('clients', 'write')
            def post(self, request):
                ...
    """
    def decorator(func):
        @wraps(func)
        def wrapper(self, request, *args, **kwargs):
            if not can(request.user, module, action):
                raise PermissionDenied(
                    f"Accès refusé — votre rôle "
                    f"({request.user.get_role_display()}) "
                    f"ne permet pas cette action."
                )
            return func(self, request, *args, **kwargs)
        return wrapper
    return decorator


def check_permission(user, module: str, action: str = 'read'):
    """
    Lève PermissionDenied si l'accès est refusé.
    À appeler directement dans le corps d'une méthode de vue.
    """
    if not can(user, module, action):
        raise PermissionDenied(
            f"Accès refusé — votre rôle "
            f"({user.get_role_display() if hasattr(user, 'get_role_display') else user.role}) "
            f"ne permet pas cette action."
        )


# ══════════════════════════════════════════════════════════════════
# MIXINS POUR CLASS-BASED VIEWS
# ══════════════════════════════════════════════════════════════════

class PermissionMixin(LoginRequiredMixin):
    """
    Mixin de base pour les vues avec contrôle d'accès par rôle.
    À combiner avec les mixins spécifiques ci-dessous.

    Attributs à définir dans la sous-classe :
        permission_module  : str  — module concerné (ex: 'clients')
        permission_action  : str  — action (ex: 'read', 'write')
    """
    permission_module: str = ''
    permission_action: str = 'read'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.permission_module and not can(request.user, self.permission_module, self.permission_action):
            raise PermissionDenied(
                f"Votre rôle ({request.user.get_role_display()}) "
                f"ne permet pas d'accéder à cette section."
            )
        return super().dispatch(request, *args, **kwargs)


# Mixins prêts à l'emploi par module

class ClientReadMixin(PermissionMixin):
    permission_module = 'clients'
    permission_action = 'read'

class ClientWriteMixin(PermissionMixin):
    permission_module = 'clients'
    permission_action = 'write'

class ContratWriteMixin(PermissionMixin):
    permission_module = 'contrats'
    permission_action = 'write'

class FinanceLectureMixin(PermissionMixin):
    permission_module = 'finance_lecture'
    permission_action = 'read'

class FinanceEcritureMixin(PermissionMixin):
    permission_module = 'finance_ecriture'
    permission_action = 'write'

class ComptabiliteMixin(PermissionMixin):
    permission_module = 'comptabilite'
    permission_action = 'read'

class StockMixin(PermissionMixin):
    permission_module = 'stock'
    permission_action = 'read'

class OperationsMixin(PermissionMixin):
    permission_module = 'missions'
    permission_action = 'read'

class IncidentsMixin(PermissionMixin):
    permission_module = 'incidents'
    permission_action = 'read'

class AdminSystemeMixin(PermissionMixin):
    permission_module = 'admin_systeme'
    permission_action = 'read'


# ══════════════════════════════════════════════════════════════════
# HELPERS TEMPLATE — à utiliser dans les templates via context
# ══════════════════════════════════════════════════════════════════

class UserPermissions:
    """
    Objet passé au contexte template pour tester les permissions.
    Usage dans les templates :
        {% if perms_obj.can_write_clients %}...{% endif %}
        {% if perms_obj.can_read_finance %}...{% endif %}
    """
    def __init__(self, user):
        self._user = user

    def _can(self, module, action='read'):
        return can(self._user, module, action)

    # ── Clients ────────────────────────────────────────────────────
    @property
    def can_read_clients(self):        return self._can('clients', 'read')
    @property
    def can_write_clients(self):       return self._can('clients', 'write')

    # ── Contrats ───────────────────────────────────────────────────
    @property
    def can_write_contrats(self):      return self._can('contrats', 'write')

    # ── Prospects & Offres ─────────────────────────────────────────
    @property
    def can_write_prospects(self):     return self._can('prospects', 'write')
    @property
    def can_write_offres(self):        return self._can('offres', 'write')

    # ── Opérations ─────────────────────────────────────────────────
    @property
    def can_read_operations(self):     return self._can('missions', 'read')
    @property
    def can_write_operations(self):    return self._can('missions', 'write')
    @property
    def can_read_stock(self):          return self._can('stock', 'read')
    @property
    def can_write_stock(self):         return self._can('stock', 'write')

    # ── Incidents ──────────────────────────────────────────────────
    @property
    def can_read_incidents(self):      return self._can('incidents', 'read')
    @property
    def can_write_incidents(self):     return self._can('incidents', 'write')

    # ── Finance ────────────────────────────────────────────────────
    @property
    def can_read_finance(self):        return self._can('finance_lecture', 'read')
    @property
    def can_write_finance(self):       return self._can('finance_ecriture', 'write')
    @property
    def can_read_comptabilite(self):   return self._can('comptabilite', 'read')
    @property
    def can_write_comptabilite(self):  return self._can('comptabilite', 'write')
    @property
    def can_read_fournisseurs(self):   return self._can('fournisseurs', 'read')
    @property
    def can_read_tiers(self):          return self._can('tiers', 'read')

    # ── Raccourcis rôle ────────────────────────────────────────────
    @property
    def is_admin(self):       return get_role(self._user) == 'admin'
    @property
    def is_superviseur(self): return get_role(self._user) in ('admin', 'superviseur')
    @property
    def is_commercial(self):  return get_role(self._user) == 'commercial'
    @property
    def is_technicien(self):  return get_role(self._user) == 'technicien'
    @property
    def is_comptable(self):   return get_role(self._user) == 'comptable'
    @property
    def is_support(self):     return get_role(self._user) == 'support'
    @property
    def is_client(self):      return get_role(self._user) == 'client'
    @property
    def is_staff_member(self):return get_role(self._user) != 'client'


# ══════════════════════════════════════════════════════════════════
# FILTRE QUERYSET PAR RÔLE
# ══════════════════════════════════════════════════════════════════

def filter_clients_for_role(user, queryset):
    """
    Filtre le queryset clients selon le rôle :
    - COMMERCIAL : seulement son portefeuille
    - TECHNICIEN : seulement les clients avec une installation/mission le concernant
    - SUPPORT    : tous (lecture)
    - Autres     : tous
    """
    role = get_role(user)
    if role == 'client':
        from apps.clients.access import get_client_for_user
        linked = get_client_for_user(user)
        return queryset.filter(pk=linked.pk) if linked else queryset.none()
    if role == 'commercial':
        return queryset.filter(commercial=user)
    if role == 'technicien':
        # Technicien voit les clients dont il a une installation ou mission
        from django.db.models import Q
        return queryset.filter(
            Q(installations__technicien=user) |
            Q(ordres_mission__technicien=user)
        ).distinct()
    return queryset


def filter_factures_for_role(user, queryset):
    """
    COMMERCIAL : factures de ses clients portefeuille uniquement.
    Autres rôles autorisés : toutes.
    """
    role = get_role(user)
    if role == 'client':
        from apps.clients.access import get_client_for_user
        linked = get_client_for_user(user)
        if linked:
            return queryset.filter(
                contrat__client=linked,
                statut__in=['emise', 'payee', 'en_retard']
            )
        return queryset.none()
    if role == 'commercial':
        return queryset.filter(contrat__client__commercial=user)
    return queryset


def filter_missions_for_role(user, queryset):
    """
    TECHNICIEN : uniquement ses missions assignées.
    Autres rôles autorisés : toutes.
    """
    role = get_role(user)
    if role == 'technicien':
        return queryset.filter(technicien=user)
    return queryset


def filter_incidents_for_role(user, queryset):
    """
    TECHNICIEN : incidents qui lui sont assignés.
    COMMERCIAL : incidents de ses clients.
    CLIENT     : ses incidents.
    """
    role = get_role(user)
    if role == 'client':
        from apps.clients.access import get_client_for_user
        linked = get_client_for_user(user)
        return queryset.filter(client=linked) if linked else queryset.none()
    if role == 'technicien':
        return queryset.filter(technicien=user)
    if role == 'commercial':
        return queryset.filter(client__commercial=user)
    return queryset
