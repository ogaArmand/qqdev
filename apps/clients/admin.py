from django.contrib import admin
from .models import Client, EquipementClient, AutreEquipement, ContratClient


class EquipementInline(admin.StackedInline):
    model  = EquipementClient
    extra  = 0
    classes = ('collapse',)


class AutreEquipementInline(admin.TabularInline):
    model = AutreEquipement
    extra = 1


class ContratInline(admin.TabularInline):
    model  = ContratClient
    extra  = 0
    fields = ('reference','offre_nom','frequence_facturation','montant_ht','statut','prochaine_facture')
    readonly_fields = ('reference','prochaine_facture')


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display  = ('reference','raison_sociale','type_client','tel_principal','email_pro','statut','created_at')
    list_filter   = ('type_client','statut','siege_ville')
    search_fields = ('reference','raison_sociale','rccm','ncc','rep_nom','rep_prenom','email_pro')
    readonly_fields = ('reference','created_at','updated_at')
    inlines  = [EquipementInline, ContratInline]
    fieldsets = (
        ('Identité',         {'fields': ('reference','type_client','statut','raison_sociale','rccm','ncc','secteur_activite')}),
        ('Représentant légal',{'fields': ('rep_nom','rep_prenom','rep_qualite','rep_piece_type','rep_piece_num','rep_nationalite')}),
        ('Coordonnées',       {'fields': ('tel_principal','tel_secondaire','email_pro','email_cc','site_web')}),
        ('Siège social',      {'fields': ('siege_pays','siege_ville','siege_quartier','siege_rue','siege_immeuble','siege_gps')}),
        ('Adresse postale',   {'fields': ('boite_postale','ville_postale','adresse_postale'), 'classes': ('collapse',)}),
        ('Site installation', {'fields': ('install_ville','install_quartier','install_adresse','install_gps'), 'classes': ('collapse',)}),
        ('Suivi',             {'fields': ('commercial','notes','created_by','created_at','updated_at'), 'classes': ('collapse',)}),
    )


@admin.register(ContratClient)
class ContratAdmin(admin.ModelAdmin):
    list_display  = ('reference','client','offre_nom','frequence_facturation','montant_ht','statut','prochaine_facture')
    list_filter   = ('statut','frequence_facturation')
    search_fields = ('reference','client__raison_sociale','offre_nom')
    readonly_fields = ('reference','created_at','updated_at','prochaine_facture','derniere_facture')
