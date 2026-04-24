from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from .models import Notification


class NotificationListView(LoginRequiredMixin, View):
    def get(self, request):
        notifs = Notification.objects.filter(destinataire=request.user).order_by('-created_at')
        return render(request, 'web/notifications/list.html', {'notifications': notifs})


class MarquerLueView(LoginRequiredMixin, View):
    def post(self, request, pk):
        n = get_object_or_404(Notification, pk=pk, destinataire=request.user)
        n.lue = True; n.save(update_fields=['lue'])
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'ok': True})
        return redirect('web:notifications-list')


class ToutLireView(LoginRequiredMixin, View):
    def post(self, request):
        Notification.objects.filter(destinataire=request.user, lue=False).update(lue=True)
        return redirect('web:notifications-list')


class CompteurAjax(LoginRequiredMixin, View):
    def get(self, request):
        count = Notification.objects.filter(destinataire=request.user, lue=False).count()
        return JsonResponse({'count': count})
