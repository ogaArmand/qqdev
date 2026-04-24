from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers
from apps.clients.access import get_client_for_user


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
