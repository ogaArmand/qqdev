from django.contrib import admin
from .models import Installation, OrdreMission

@admin.register(Installation)
class InstallationAdmin(admin.ModelAdmin):
    list_display  = ('reference','client','offre_nom','technicien','date_prevue','statut')
    list_filter   = ('statut',)
    search_fields = ('reference','client__raison_sociale')
    readonly_fields = ('reference','created_at','updated_at')

@admin.register(OrdreMission)
class OrdreMissionAdmin(admin.ModelAdmin):
    list_display  = ('reference','type_mission','client','technicien','date_prevue','priorite','statut')
    list_filter   = ('type_mission','priorite','statut')
    search_fields = ('reference','client__raison_sociale')
    readonly_fields = ('reference','created_at','updated_at')
