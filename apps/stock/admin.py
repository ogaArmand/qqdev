from django.contrib import admin
from .models import CategorieEquipement, Equipement, MouvementStock

class MouvementInline(admin.TabularInline):
    model  = MouvementStock
    extra  = 0
    fields = ('type_mouvement','date_mouvement','client','motif','realise_par')
    readonly_fields = ('created_at',)

@admin.register(CategorieEquipement)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ('nom','type_tech','stock_disponible','stock_alerte','active')
    list_filter  = ('type_tech','active')

@admin.register(Equipement)
class EquipementAdmin(admin.ModelAdmin):
    list_display  = ('reference','designation','marque','modele','categorie','statut','client','created_at')
    list_filter   = ('statut','categorie')
    search_fields = ('reference','designation','numero_serie','marque','modele')
    readonly_fields = ('reference','created_at','updated_at')
    inlines = [MouvementInline]

@admin.register(MouvementStock)
class MouvementAdmin(admin.ModelAdmin):
    list_display = ('equipement','type_mouvement','date_mouvement','client','realise_par')
    list_filter  = ('type_mouvement',)
