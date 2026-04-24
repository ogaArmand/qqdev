from django.contrib import admin
from .models import Notification
@admin.register(Notification)
class NotifAdmin(admin.ModelAdmin):
    list_display = ('titre','destinataire','type_notif','lue','envoye','created_at')
    list_filter  = ('type_notif','lue','envoye')
