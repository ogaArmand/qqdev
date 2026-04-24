from django.contrib import admin
from .models import Offre

@admin.register(Offre)
class OffreAdmin(admin.ModelAdmin):
    list_display  = ('code','nom','type_offre','montant_ht','tva_taux','active','ordre')
    list_filter   = ('type_offre','active')
    search_fields = ('code','nom')
    list_editable = ('active','ordre')
    readonly_fields = ('created_at','updated_at')
