from django.contrib import admin
from django.utils.html import format_html
from .models import (ExerciceComptable, PeriodeComptable, Journal, Compte, Tiers,
                     EcritureComptable, LigneEcriture, FactureAbonnement,
                     CategorieDépense, Depense, BonCommande, LigneBonCommande)


@admin.register(ExerciceComptable)
class ExerciceAdmin(admin.ModelAdmin):
    list_display = ('code','nom','date_debut','date_fin','statut','actif')
    list_filter  = ('statut','actif')


@admin.register(PeriodeComptable)
class PeriodeAdmin(admin.ModelAdmin):
    list_display = ('nom','exercice','mois','annee','statut','actif')
    list_filter  = ('exercice','statut')


@admin.register(Journal)
class JournalAdmin(admin.ModelAdmin):
    list_display = ('code','nom','type_journal','prochaine_seq','actif')
    list_filter  = ('type_journal','actif')


@admin.register(Compte)
class CompteAdmin(admin.ModelAdmin):
    list_display  = ('numero','nom','type_compte','solde_normal','actif')
    list_filter   = ('type_compte','solde_normal','actif')
    search_fields = ('numero','nom')


@admin.register(Tiers)
class TiersAdmin(admin.ModelAdmin):
    list_display  = ('code','nom','type_tiers','email','ref_client','actif')
    list_filter   = ('type_tiers','actif')
    search_fields = ('code','nom','ref_client')


class LigneEcritureInline(admin.TabularInline):
    model  = LigneEcriture
    extra  = 2
    fields = ('compte','tiers','libelle','debit','credit','position')


@admin.register(EcritureComptable)
class EcritureAdmin(admin.ModelAdmin):
    list_display  = ('numero','date_ecriture','journal','libelle','statut','total_debit_fmt','equilibree')
    list_filter   = ('statut','journal')
    search_fields = ('numero','libelle','reference')
    readonly_fields = ('numero','created_at','updated_at')
    inlines = [LigneEcritureInline]

    @admin.display(description='Débit Total')
    def total_debit_fmt(self, obj):
        return f"{obj.total_debit:,.0f} FCFA"

    @admin.display(description='Équilibrée', boolean=True)
    def equilibree(self, obj): return obj.equilibree


@admin.register(FactureAbonnement)
class FactureAdmin(admin.ModelAdmin):
    list_display  = ('reference','contrat','offre_nom','libelle_periode','montant_ttc_fmt','statut','date_echeance')
    list_filter   = ('statut','annee_periode','genere_auto')
    search_fields = ('reference','contrat__client__raison_sociale','offre_nom')
    readonly_fields = ('reference','montant_tva','montant_ttc','created_at')

    @admin.display(description='Montant TTC')
    def montant_ttc_fmt(self, obj):
        color = 'green' if obj.statut=='payee' else ('red' if obj.statut=='en_retard' else 'black')
        return format_html('<strong style="color:{}">{:,.0f} FCFA</strong>', color, obj.montant_ttc)


@admin.register(Depense)
class DepenseAdmin(admin.ModelAdmin):
    list_display  = ('reference','libelle','categorie','montant','statut','date_depense')
    list_filter   = ('statut','categorie')
    search_fields = ('reference','libelle')
    readonly_fields = ('reference',)


class LignesBCInline(admin.TabularInline):
    model  = LigneBonCommande
    extra  = 2
    fields = ('designation','quantite','unite','prix_unitaire','compte','ordre')


@admin.register(BonCommande)
class BonCommandeAdmin(admin.ModelAdmin):
    list_display  = ('reference','fournisseur','date_commande','total_ttc_fmt','statut')
    list_filter   = ('statut',)
    search_fields = ('reference','fournisseur__nom')
    readonly_fields = ('reference','created_at','updated_at')
    inlines = [LignesBCInline]

    @admin.display(description='Total TTC')
    def total_ttc_fmt(self, obj): return f"{obj.total_ttc:,.0f} FCFA"
