from django.contrib import admin
from .models import Incident, CommentaireIncident

class CommentaireInline(admin.TabularInline):
    model  = CommentaireIncident
    extra  = 1
    fields = ('auteur','texte','interne','created_at')
    readonly_fields = ('created_at',)

@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display  = ('reference','client','type_incident','priorite','statut','technicien','date_signalement')
    list_filter   = ('priorite','statut','type_incident','canal')
    search_fields = ('reference','titre','client__raison_sociale')
    readonly_fields = ('reference','date_signalement','date_prise_charge','date_resolution')
    inlines = [CommentaireInline]
