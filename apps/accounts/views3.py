from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers
from apps.clients.access import get_client_for_user
from .models import User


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


class LoginView(View):
    template_name = 'web/auth/login.html'

    def get(self, request):
        if request.user.is_authenticated:
            return redirect('web:client-portal' if getattr(request.user, 'role', None) == 'client' else 'web:dashboard')
        return render(request, self.template_name)

    def post(self, request):
        email    = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        user     = authenticate(request, username=email, password=password)

        if user is not None:
            if user.is_active:
                login(request, user)
                default_url = 'web:client-portal' if user.role == 'client' else 'web:dashboard'
                next_url = request.GET.get('next', default_url)
                return redirect(next_url)
            else:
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
            else:
                return render(request, self.template_name, {
                    'user': user, 'error': 'Mot de passe actuel incorrect.'
                })
        user.save()
        return render(request, self.template_name, {'user': user, 'success': 'Profil mis à jour.'})


class ClientAccountCreateView(LoginRequiredMixin, View):
    template_name = 'web/auth/client_account_form.html'

    def get(self, request):
        if getattr(request.user, 'role', None) == 'client':
            return redirect('web:client-portal')
        from apps.clients.models import Client
        clients = Client.objects.filter(portal_user__isnull=True).order_by('raison_sociale')
        selected_client = None
        client_id = (request.GET.get('client') or '').strip()
        if client_id:
            selected_client = clients.filter(pk=client_id).first()
        return render(request, self.template_name, {
            'clients': clients,
            'selected_client': selected_client,
        })

    def post(self, request):
        if getattr(request.user, 'role', None) == 'client':
            return redirect('web:client-portal')
        from apps.clients.models import Client

        client_id = (request.POST.get('client_id') or '').strip()
        email = (request.POST.get('email') or '').strip().lower()
        password = request.POST.get('password') or ''
        password_confirm = request.POST.get('password_confirm') or ''

        available_clients = Client.objects.filter(portal_user__isnull=True).order_by('raison_sociale')
        selected_client = available_clients.filter(pk=client_id).first()

        if not selected_client:
            messages.error(request, "Veuillez sélectionner un client valide.")
            return render(request, self.template_name, {
                'clients': available_clients,
                'selected_client': None,
                'form_data': request.POST,
            })

        if not email:
            email = (selected_client.email_pro or '').strip().lower()

        if not email:
            messages.error(request, "Ce client n'a pas d'email professionnel exploitable pour le compte portail.")
            return render(request, self.template_name, {
                'clients': available_clients,
                'selected_client': selected_client,
                'form_data': request.POST,
            })

        if password != password_confirm:
            messages.error(request, "Les mots de passe ne correspondent pas.")
            return render(request, self.template_name, {
                'clients': available_clients,
                'selected_client': selected_client,
                'form_data': request.POST,
            })

        if len(password) < 8:
            messages.error(request, "Le mot de passe doit contenir au moins 8 caractères.")
            return render(request, self.template_name, {
                'clients': available_clients,
                'selected_client': selected_client,
                'form_data': request.POST,
            })

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Un utilisateur existe déjà avec cet email.")
            return render(request, self.template_name, {
                'clients': available_clients,
                'selected_client': selected_client,
                'form_data': request.POST,
            })

        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=selected_client.rep_prenom or selected_client.raison_sociale,
            last_name=selected_client.rep_nom or selected_client.reference,
            phone=selected_client.tel_principal,
            role=User.CLIENT,
            client=selected_client,
            is_active=True,
        )
        messages.success(request, f"Compte portail créé pour {selected_client.raison_sociale}.")
        return redirect('web:client-detail', pk=selected_client.pk)
