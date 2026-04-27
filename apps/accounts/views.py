from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from apps.clients.access import get_client_for_user
from .models import User
from .permissions import check_permission, can


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['full_name'] = user.full_name
        token['role']      = user.role
        token['email']     = user.email
        return token


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


# ══════════════════════════════════════════════════════
# AUTH
# ══════════════════════════════════════════════════════

class LoginView(View):
    template_name = 'web/auth/login.html'

    def get(self, request):
        if request.user.is_authenticated:
            return redirect(
                'web:client-portal' if getattr(request.user, 'role', None) == 'client'
                else 'web:dashboard'
            )
        return render(request, self.template_name)

    def post(self, request):
        email    = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        user     = authenticate(request, username=email, password=password)
        if user is not None:
            if user.is_active:
                login(request, user)
                default_url = 'web:client-portal' if user.role == 'client' else 'web:dashboard'
                return redirect(request.GET.get('next', default_url))
            return render(request, self.template_name, {'error': 'Compte désactivé.'})
        return render(request, self.template_name, {'error': 'Email ou mot de passe incorrect.'})


def logout_view(request):
    logout(request)
    return redirect('web:login')


class ProfileView(LoginRequiredMixin, View):
    template_name = 'web/auth/profile.html'

    def get(self, request):
        return render(request, self.template_name, {'user': request.user})

    def post(self, request):
        user = request.user
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name  = request.POST.get('last_name',  user.last_name)
        if request.POST.get('phone'):
            user.phone = request.POST.get('phone')
        if request.FILES.get('avatar'):
            user.avatar = request.FILES['avatar']
        if request.POST.get('new_password'):
            if user.check_password(request.POST.get('current_password', '')):
                user.set_password(request.POST['new_password'])
                messages.success(request, 'Mot de passe mis à jour.')
            else:
                return render(request, self.template_name, {
                    'user': user, 'error': 'Mot de passe actuel incorrect.'
                })
        user.save()
        messages.success(request, 'Profil mis à jour.')
        return render(request, self.template_name, {'user': user})


# ══════════════════════════════════════════════════════
# GESTION DES UTILISATEURS — ADMIN UNIQUEMENT
# ══════════════════════════════════════════════════════

class UserListView(LoginRequiredMixin, View):
    """Liste de tous les utilisateurs — ADMIN uniquement."""
    def get(self, request):
        check_permission(request.user, 'admin_systeme', 'read')
        users = User.objects.select_related('client').order_by('role', 'last_name')
        q    = request.GET.get('q', '')
        role = request.GET.get('role', '')
        if q:
            from django.db.models import Q
            users = users.filter(
                Q(first_name__icontains=q) | Q(last_name__icontains=q) |
                Q(email__icontains=q)
            )
        if role:
            users = users.filter(role=role)
        return render(request, 'web/auth/user_list.html', {
            'users':        users,
            'role_choices': User.ROLE_CHOICES,
            'q':            q,
            'role_filter':  role,
        })


class UserCreateView(LoginRequiredMixin, View):
    """Créer un utilisateur interne — ADMIN uniquement."""
    def get(self, request):
        check_permission(request.user, 'admin_systeme', 'write')
        return render(request, 'web/auth/user_form.html', {
            'role_choices': [r for r in User.ROLE_CHOICES if r[0] != User.CLIENT],
            'action':       'create',
        })

    def post(self, request):
        check_permission(request.user, 'admin_systeme', 'write')
        p = request.POST
        email = p.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Un utilisateur existe déjà avec cet email.')
            return render(request, 'web/auth/user_form.html', {
                'role_choices': [r for r in User.ROLE_CHOICES if r[0] != User.CLIENT],
                'action': 'create', 'post': p,
            })
        pwd = p.get('password', '')
        if len(pwd) < 8:
            messages.error(request, 'Le mot de passe doit contenir au moins 8 caractères.')
            return render(request, 'web/auth/user_form.html', {
                'role_choices': [r for r in User.ROLE_CHOICES if r[0] != User.CLIENT],
                'action': 'create', 'post': p,
            })
        user = User.objects.create_user(
            email      = email,
            password   = pwd,
            first_name = p.get('first_name', ''),
            last_name  = p.get('last_name', ''),
            role       = p.get('role', User.COMMERCIAL),
            is_active  = True,
            is_staff   = p.get('role') == User.ADMIN,
        )
        messages.success(request, f'Utilisateur {user.full_name} créé.')
        return redirect('web:user-list')


class UserUpdateView(LoginRequiredMixin, View):
    """Modifier un utilisateur — ADMIN uniquement, ou l'utilisateur lui-même (champs limités)."""
    def get(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        # Admin peut tout modifier, l'utilisateur ne peut modifier que son propre profil
        if request.user.pk != target.pk:
            check_permission(request.user, 'admin_systeme', 'write')
        return render(request, 'web/auth/user_form.html', {
            'user_obj':     target,
            'role_choices': [r for r in User.ROLE_CHOICES if r[0] != User.CLIENT],
            'action':       'update',
            'can_change_role': can(request.user, 'admin_systeme', 'write'),
        })

    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        if request.user.pk != target.pk:
            check_permission(request.user, 'admin_systeme', 'write')
        p = request.POST
        target.first_name = p.get('first_name', target.first_name)
        target.last_name  = p.get('last_name', target.last_name)
        # Changement de rôle réservé à l'admin
        if can(request.user, 'admin_systeme', 'write') and p.get('role'):
            target.role     = p['role']
            target.is_staff = p['role'] == User.ADMIN
        # Activer/désactiver — admin uniquement
        if can(request.user, 'admin_systeme', 'write'):
            target.is_active = p.get('is_active') == 'on'
        # Nouveau mot de passe
        if p.get('new_password'):
            if can(request.user, 'admin_systeme', 'write') or \
               request.user.check_password(p.get('current_password', '')):
                if len(p['new_password']) >= 8:
                    target.set_password(p['new_password'])
                else:
                    messages.error(request, 'Mot de passe trop court (8 caractères minimum).')
                    return redirect('web:user-update', pk=pk)
            else:
                messages.error(request, 'Mot de passe actuel incorrect.')
                return redirect('web:user-update', pk=pk)
        target.save()
        messages.success(request, f'Utilisateur {target.full_name} mis à jour.')
        return redirect('web:user-list' if can(request.user, 'admin_systeme', 'write') else 'web:profil')


class UserToggleActiveView(LoginRequiredMixin, View):
    """Activer / Désactiver un compte — ADMIN uniquement."""
    def post(self, request, pk):
        check_permission(request.user, 'admin_systeme', 'write')
        target = get_object_or_404(User, pk=pk)
        if target.pk == request.user.pk:
            messages.error(request, 'Vous ne pouvez pas désactiver votre propre compte.')
            return redirect('web:user-list')
        target.is_active = not target.is_active
        target.save(update_fields=['is_active'])
        action = 'activé' if target.is_active else 'désactivé'
        messages.success(request, f'Compte de {target.full_name} {action}.')
        return redirect('web:user-list')


# ══════════════════════════════════════════════════════
# COMPTE PORTAIL CLIENT
# ══════════════════════════════════════════════════════

class ClientAccountCreateView(LoginRequiredMixin, View):
    template_name = 'web/auth/client_account_form.html'

    def get(self, request):
        check_permission(request.user, 'comptes_clients', 'write')
        from apps.clients.models import Client
        clients = Client.objects.filter(
            portal_user__isnull=True, statut='actif'
        ).order_by('raison_sociale')
        selected_client = None
        client_id = (request.GET.get('client') or '').strip()
        if client_id:
            selected_client = clients.filter(pk=client_id).first()
        return render(request, self.template_name, {
            'clients': clients,
            'selected_client': selected_client,
        })

    def post(self, request):
        check_permission(request.user, 'comptes_clients', 'write')
        from apps.clients.models import Client
        client_id        = (request.POST.get('client_id') or '').strip()
        email            = (request.POST.get('email') or '').strip().lower()
        password         = request.POST.get('password') or ''
        password_confirm = request.POST.get('password_confirm') or ''
        available        = Client.objects.filter(portal_user__isnull=True, statut='actif')
        selected_client  = available.filter(pk=client_id).first()
        if not selected_client:
            messages.error(request, 'Veuillez sélectionner un client valide.')
            return render(request, self.template_name, {'clients': available})
        if not email:
            email = (selected_client.email_pro or '').strip().lower()
        if not email:
            messages.error(request, "Ce client n'a pas d'email exploitable.")
            return render(request, self.template_name, {
                'clients': available, 'selected_client': selected_client
            })
        if password != password_confirm:
            messages.error(request, 'Les mots de passe ne correspondent pas.')
            return render(request, self.template_name, {
                'clients': available, 'selected_client': selected_client
            })
        if len(password) < 8:
            messages.error(request, 'Mot de passe trop court (8 caractères minimum).')
            return render(request, self.template_name, {
                'clients': available, 'selected_client': selected_client
            })
        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Un utilisateur existe déjà avec cet email.')
            return render(request, self.template_name, {
                'clients': available, 'selected_client': selected_client
            })
        User.objects.create_user(
            email      = email,
            password   = password,
            first_name = selected_client.rep_prenom or selected_client.raison_sociale,
            last_name  = selected_client.rep_nom   or selected_client.reference,
            phone      = selected_client.tel_principal,
            role       = User.CLIENT,
            client     = selected_client,
            is_active  = True,
        )
        messages.success(request, f'Compte portail créé pour {selected_client.raison_sociale}.')
        return redirect('web:client-detail', pk=selected_client.pk)
