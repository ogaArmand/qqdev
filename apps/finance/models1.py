"""
QUANTIS CI TELECOM — Finance
Plan comptable OHADA, facturation automatique, dépenses, bons de commande
"""
import uuid
from decimal import Decimal
from datetime import date
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError


# ══════════════════════════════════════════════════════
# COMPTABILITÉ — PLAN, JOURNAUX, ÉCRITURES
# ══════════════════════════════════════════════════════

class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True


class ExerciceComptable(TimeStampedModel):
    DRAFT  = 'draft'
    OUVERT = 'ouvert'
    CLOS   = 'clos'
    STATUT_CHOICES = [(DRAFT,'Brouillon'),(OUVERT,'Ouvert'),(CLOS,'Clôturé')]
    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code       = models.CharField(max_length=20, unique=True)
    nom        = models.CharField(max_length=100)
    date_debut = models.DateField()
    date_fin   = models.DateField()
    statut     = models.CharField(max_length=10, choices=STATUT_CHOICES, default=DRAFT)
    actif      = models.BooleanField(default=True)
    class Meta:
        verbose_name = 'Exercice comptable'
        ordering     = ['-date_debut']
    def __str__(self): return self.nom


class PeriodeComptable(TimeStampedModel):
    DRAFT  = 'draft'
    OUVERT = 'ouvert'
    CLOS   = 'clos'
    STATUT_CHOICES = [(DRAFT,'Brouillon'),(OUVERT,'Ouverte'),(CLOS,'Clôturée')]
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exercice     = models.ForeignKey(ExerciceComptable, on_delete=models.CASCADE, related_name='periodes')
    code         = models.CharField(max_length=20)
    nom          = models.CharField(max_length=100)
    date_debut   = models.DateField()
    date_fin     = models.DateField()
    mois         = models.PositiveSmallIntegerField(null=True, blank=True)
    annee        = models.PositiveSmallIntegerField()
    statut       = models.CharField(max_length=10, choices=STATUT_CHOICES, default=DRAFT)
    actif        = models.BooleanField(default=True)
    class Meta:
        verbose_name    = 'Période comptable'
        ordering        = ['-date_debut']
        unique_together = [('exercice','code')]
    def __str__(self): return self.nom


class Journal(TimeStampedModel):
    VENTE   = 'vente'
    ACHAT   = 'achat'
    OD      = 'od'
    BANQUE  = 'banque'
    CAISSE  = 'caisse'
    PAIE    = 'paie'
    TYPE_CHOICES = [
        (VENTE,'Vente/Abonnements'),(ACHAT,'Achat'),(OD,'Opérations diverses'),
        (BANQUE,'Banque'),(CAISSE,'Caisse'),(PAIE,'Paie'),
    ]
    id               = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code             = models.CharField(max_length=10, unique=True)
    nom              = models.CharField(max_length=100)
    type_journal     = models.CharField(max_length=10, choices=TYPE_CHOICES)
    prefixe_sequence = models.CharField(max_length=20, blank=True)
    prochaine_seq    = models.PositiveIntegerField(default=1)
    actif            = models.BooleanField(default=True)
    class Meta:
        verbose_name = 'Journal'
        ordering     = ['code']
    def __str__(self): return f"{self.code} — {self.nom}"
    def generer_numero(self):
        prefix = self.prefixe_sequence or self.code
        numero = f"{prefix}-{self.prochaine_seq:06d}"
        self.prochaine_seq += 1
        self.save(update_fields=['prochaine_seq','updated_at'])
        return numero


class Compte(TimeStampedModel):
    ACTIF      = 'actif'
    PASSIF     = 'passif'
    CAPITAUX   = 'capitaux'
    PRODUIT    = 'produit'
    CHARGE     = 'charge'
    TRESORERIE = 'tresorerie'
    TIERS      = 'tiers'
    PAIE       = 'paie'
    FISCAL     = 'fiscal'
    AUTRE      = 'autre'
    TYPE_CHOICES = [
        (ACTIF,'Actif'),(PASSIF,'Passif'),(CAPITAUX,'Capitaux propres'),
        (PRODUIT,'Produit'),(CHARGE,'Charge'),(TRESORERIE,'Trésorerie'),
        (TIERS,'Tiers'),(PAIE,'Paie'),(FISCAL,'Fiscal/Social'),(AUTRE,'Autre'),
    ]
    DEBIT  = 'debit'
    CREDIT = 'credit'
    SOLDE_CHOICES = [(DEBIT,'Débiteur'),(CREDIT,'Créditeur')]
    id                  = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero              = models.CharField(max_length=20, unique=True)
    nom                 = models.CharField(max_length=255)
    type_compte         = models.CharField(max_length=15, choices=TYPE_CHOICES, default=AUTRE)
    parent              = models.ForeignKey('self', on_delete=models.SET_NULL,
                                             null=True, blank=True, related_name='enfants')
    solde_normal        = models.CharField(max_length=10, choices=SOLDE_CHOICES, default=DEBIT)
    autorise_auxiliaire = models.BooleanField(default=False)
    autorise_tiers      = models.BooleanField(default=False)
    rapprochable        = models.BooleanField(default=False)
    actif               = models.BooleanField(default=True)
    class Meta:
        verbose_name = 'Compte comptable'
        ordering     = ['numero']
    def __str__(self): return f"{self.numero} — {self.nom}"


class Tiers(TimeStampedModel):
    CLIENT      = 'client'
    FOURNISSEUR = 'fournisseur'
    EMPLOYE     = 'employe'
    ETAT        = 'etat'
    AUTRE       = 'autre'
    TYPE_CHOICES = [
        (CLIENT,'Client abonné'),(FOURNISSEUR,'Fournisseur'),
        (EMPLOYE,'Employé'),(ETAT,'État/Administration'),(AUTRE,'Autre'),
    ]
    id               = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type_tiers       = models.CharField(max_length=20, choices=TYPE_CHOICES, default=AUTRE)
    code             = models.CharField(max_length=30, unique=True)
    nom              = models.CharField(max_length=255)
    telephone        = models.CharField(max_length=30, blank=True)
    email            = models.EmailField(blank=True)
    adresse          = models.TextField(blank=True)
    num_contribuable = models.CharField(max_length=100, blank=True)
    ref_client       = models.CharField(max_length=20, blank=True,
                           help_text='Référence CLI-XXXX du module clients')
    actif            = models.BooleanField(default=True)
    class Meta:
        verbose_name = 'Tiers'
        ordering     = ['nom']
    def __str__(self): return f"{self.code} — {self.nom}"


class EcritureComptable(TimeStampedModel):
    BROUILLON = 'brouillon'
    VALIDEE   = 'validee'
    ANNULEE   = 'annulee'
    STATUT_CHOICES = [(BROUILLON,'Brouillon'),(VALIDEE,'Validée'),(ANNULEE,'Annulée')]
    id             = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    journal        = models.ForeignKey(Journal, on_delete=models.PROTECT, related_name='ecritures')
    periode        = models.ForeignKey(PeriodeComptable, on_delete=models.PROTECT, related_name='ecritures')
    numero         = models.CharField(max_length=30, unique=True, blank=True)
    date_ecriture  = models.DateField()
    reference      = models.CharField(max_length=100, blank=True)
    libelle        = models.CharField(max_length=255)
    statut         = models.CharField(max_length=15, choices=STATUT_CHOICES, default=BROUILLON)
    module_source  = models.CharField(max_length=50, blank=True)
    id_source      = models.CharField(max_length=100, blank=True)
    cree_par       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name='ecritures_creees')
    valide_par     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name='ecritures_validees')
    valide_le      = models.DateTimeField(null=True, blank=True)
    class Meta:
        verbose_name = 'Écriture comptable'
        ordering     = ['-date_ecriture','-created_at']
    def __str__(self): return f"{self.numero} — {self.libelle}"
    @property
    def total_debit(self):
        from django.db.models import Sum
        return self.lignes.aggregate(t=Sum('debit'))['t'] or Decimal('0.00')
    @property
    def total_credit(self):
        from django.db.models import Sum
        return self.lignes.aggregate(t=Sum('credit'))['t'] or Decimal('0.00')
    @property
    def equilibree(self): return self.total_debit == self.total_credit
    def save(self, *args, **kwargs):
        if not self.numero and self.journal_id:
            self.numero = self.journal.generer_numero()
        super().save(*args, **kwargs)


class LigneEcriture(models.Model):
    id                = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ecriture          = models.ForeignKey(EcritureComptable, on_delete=models.CASCADE, related_name='lignes')
    compte            = models.ForeignKey(Compte, on_delete=models.PROTECT, related_name='lignes')
    tiers             = models.ForeignKey(Tiers, on_delete=models.SET_NULL,
                                           null=True, blank=True, related_name='lignes')
    libelle           = models.CharField(max_length=255, blank=True)
    debit             = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    credit            = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    position          = models.PositiveIntegerField(default=1)
    class Meta:
        ordering = ['position','id']
    def clean(self):
        if self.debit < 0 or self.credit < 0:
            raise ValidationError('Les montants doivent être positifs.')
        if self.debit > 0 and self.credit > 0:
            raise ValidationError('Une ligne ne peut pas avoir débit ET crédit.')
        if self.debit == 0 and self.credit == 0:
            raise ValidationError('Une ligne doit avoir un débit ou un crédit.')


# ══════════════════════════════════════════════════════
# FACTURATION ABONNEMENTS
# ══════════════════════════════════════════════════════

class FactureAbonnement(TimeStampedModel):
    BROUILLON = 'brouillon'
    EMISE     = 'emise'
    PAYEE     = 'payee'
    EN_RETARD = 'en_retard'
    ANNULEE   = 'annulee'
    STATUT_CHOICES = [
        (BROUILLON,'Brouillon'),(EMISE,'Émise'),
        (PAYEE,'Payée'),(EN_RETARD,'En retard'),(ANNULEE,'Annulée'),
    ]
    PAIEMENT_CHOICES = [
        ('virement','Virement bancaire'),('cheque','Chèque'),
        ('mobile_money','Mobile Money'),('wave','Wave'),('especes','Espèces'),
    ]
    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference       = models.CharField(max_length=30, unique=True, editable=False)
    contrat         = models.ForeignKey('clients.ContratClient', on_delete=models.PROTECT,
                                         related_name='factures')
    tiers           = models.ForeignKey(Tiers, on_delete=models.SET_NULL,
                                         null=True, blank=True, related_name='factures')
    libelle_periode = models.CharField(max_length=100)
    mois_periode    = models.PositiveSmallIntegerField()
    annee_periode   = models.PositiveSmallIntegerField()
    offre_nom       = models.CharField(max_length=150)
    montant_ht      = models.DecimalField(max_digits=14, decimal_places=2)
    taux_tva        = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))
    montant_tva     = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    montant_ttc     = models.DecimalField(max_digits=14, decimal_places=2)
    statut          = models.CharField(max_length=15, choices=STATUT_CHOICES, default=BROUILLON)
    mode_paiement   = models.CharField(max_length=20, choices=PAIEMENT_CHOICES, blank=True)
    date_emission   = models.DateField()
    date_echeance   = models.DateField()
    date_paiement   = models.DateTimeField(null=True, blank=True)
    notes           = models.TextField(blank=True)
    pdf             = models.FileField(upload_to='factures/', null=True, blank=True)
    ecriture        = models.ForeignKey(EcritureComptable, on_delete=models.SET_NULL,
                                         null=True, blank=True, related_name='factures')
    genere_auto     = models.BooleanField(default=True)
    cree_par        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                         null=True, blank=True, related_name='factures_creees')
    class Meta:
        verbose_name = 'Facture d\'abonnement'
        ordering     = ['-date_emission']
    def __str__(self): return f"{self.reference} — {self.contrat.client.raison_sociale}"
    def save(self, *args, **kwargs):
        if not self.reference:
            count = FactureAbonnement.objects.count() + 1
            self.reference = f"FAC-{date.today().year}-{count:04d}"
        self.montant_tva = self.montant_ht * self.taux_tva / 100
        self.montant_ttc = self.montant_ht + self.montant_tva
        super().save(*args, **kwargs)
    @property
    def jours_retard(self):
        if self.statut != self.PAYEE and self.date_echeance < date.today():
            return (date.today() - self.date_echeance).days
        return 0


# ══════════════════════════════════════════════════════
# DÉPENSES
# ══════════════════════════════════════════════════════

class CategorieDépense(models.Model):
    id    = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nom   = models.CharField(max_length=100)
    couleur = models.CharField(max_length=7, default='#7D1128')
    compte= models.ForeignKey(Compte, on_delete=models.SET_NULL, null=True, blank=True)
    ordre = models.PositiveSmallIntegerField(default=0)
    actif = models.BooleanField(default=True)
    class Meta:
        verbose_name = 'Catégorie dépense'
        ordering     = ['ordre','nom']
    def __str__(self): return self.nom


class Depense(TimeStampedModel):
    BROUILLON = 'brouillon'
    VALIDEE   = 'validee'
    PAYEE     = 'payee'
    ANNULEE   = 'annulee'
    STATUT_CHOICES = [
        (BROUILLON,'Brouillon'),(VALIDEE,'Validée'),(PAYEE,'Payée'),(ANNULEE,'Annulée'),
    ]
    PAIEMENT_CHOICES = [
        ('virement','Virement'),('especes','Espèces'),
        ('mobile_money','Mobile Money'),('wave','Wave'),('cheque','Chèque'),
    ]
    id             = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference      = models.CharField(max_length=25, unique=True, editable=False)
    categorie      = models.ForeignKey(CategorieDépense, on_delete=models.PROTECT,
                                        related_name='depenses', null=True, blank=True)
    fournisseur    = models.ForeignKey(Tiers, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='depenses', limit_choices_to={'type_tiers':'fournisseur'})
    libelle        = models.CharField(max_length=200)
    description    = models.TextField(blank=True)
    montant        = models.DecimalField(max_digits=12, decimal_places=2)
    statut         = models.CharField(max_length=15, choices=STATUT_CHOICES, default=BROUILLON)
    mode_paiement  = models.CharField(max_length=20, choices=PAIEMENT_CHOICES, default='especes')
    date_depense   = models.DateField()
    paye_le        = models.DateTimeField(null=True, blank=True)
    justificatif   = models.FileField(upload_to='depenses/justificatifs/', null=True, blank=True)
    notes          = models.TextField(blank=True)
    ecriture       = models.ForeignKey(EcritureComptable, on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name='depenses')
    cree_par       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name='depenses_creees')
    valide_par     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name='depenses_validees')
    class Meta:
        verbose_name = 'Dépense'
        ordering     = ['-date_depense','-created_at']
    def __str__(self): return f"{self.reference} — {self.libelle}"
    def save(self, *args, **kwargs):
        if not self.reference:
            count = Depense.objects.count() + 1
            self.reference = f"DEP-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)


# ══════════════════════════════════════════════════════
# BONS DE COMMANDE
# ══════════════════════════════════════════════════════

class BonCommande(TimeStampedModel):
    BROUILLON   = 'brouillon'
    APPROUVE    = 'approuve'
    COMMANDE    = 'commande'
    RECEPTIONNE = 'receptionne'
    FACTURE     = 'facture'
    PAYE        = 'paye'
    ANNULE      = 'annule'
    STATUT_CHOICES = [
        (BROUILLON,'Brouillon'),(APPROUVE,'Approuvé'),(COMMANDE,'Commandé'),
        (RECEPTIONNE,'Réceptionné'),(FACTURE,'Facturé'),(PAYE,'Payé'),(ANNULE,'Annulé'),
    ]
    PAIEMENT_CHOICES = [
        ('virement','Virement'),('cheque','Chèque'),
        ('mobile_money','Mobile Money'),('especes','Espèces'),
    ]
    id                 = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference          = models.CharField(max_length=30, unique=True, editable=False)
    fournisseur        = models.ForeignKey(Tiers, on_delete=models.PROTECT,
                                            related_name='bons_commande',
                                            limit_choices_to={'type_tiers':'fournisseur'})
    statut             = models.CharField(max_length=15, choices=STATUT_CHOICES, default=BROUILLON)
    date_commande      = models.DateField()
    date_livraison_prev= models.DateField(null=True, blank=True)
    date_livraison_reel= models.DateField(null=True, blank=True)
    taux_tva           = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('18.00'))
    remise             = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    mode_paiement      = models.CharField(max_length=20, choices=PAIEMENT_CHOICES, default='virement')
    conditions_paiement= models.CharField(max_length=100, blank=True)
    objet              = models.TextField(blank=True)
    notes              = models.TextField(blank=True)
    notes_internes     = models.TextField(blank=True)
    cree_par           = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                            null=True, blank=True, related_name='bons_commande_crees')
    approuve_par       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                            null=True, blank=True, related_name='bons_commande_approuves')
    approuve_le        = models.DateTimeField(null=True, blank=True)
    receptionne_par    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                            null=True, blank=True, related_name='bons_commande_recept')
    receptionne_le     = models.DateTimeField(null=True, blank=True)
    paye_le            = models.DateTimeField(null=True, blank=True)
    ecriture_reception = models.ForeignKey(EcritureComptable, on_delete=models.SET_NULL,
                                            null=True, blank=True, related_name='bons_commande_recept')
    ecriture_paiement  = models.ForeignKey(EcritureComptable, on_delete=models.SET_NULL,
                                            null=True, blank=True, related_name='bons_commande_paie')
    pdf                = models.FileField(upload_to='bons_commande/', null=True, blank=True)
    class Meta:
        verbose_name = 'Bon de commande'
        ordering     = ['-date_commande','-created_at']
    def __str__(self): return f"{self.reference} — {self.fournisseur.nom}"
    def save(self, *args, **kwargs):
        if not self.reference:
            count = BonCommande.objects.count() + 1
            self.reference = f"BC-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)
    @property
    def sous_total(self):
        return sum(l.total for l in self.lignes.all())
    @property
    def montant_tva(self):
        return round(Decimal(str(self.sous_total)) * self.taux_tva / 100, 2)
    @property
    def total_ttc(self):
        return round(Decimal(str(self.sous_total)) + self.montant_tva - self.remise, 2)
    @property
    def total_ht(self):
        return round(Decimal(str(self.sous_total)) - self.remise, 2)
    @property
    def reception_comptabilisee(self): return self.ecriture_reception_id is not None
    @property
    def paiement_comptabilise(self): return self.ecriture_paiement_id is not None


class LigneBonCommande(models.Model):
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bon_commande = models.ForeignKey(BonCommande, on_delete=models.CASCADE, related_name='lignes')
    designation  = models.CharField(max_length=300)
    reference    = models.CharField(max_length=100, blank=True)
    quantite     = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('1.000'))
    unite        = models.CharField(max_length=20, blank=True, default='unité')
    prix_unitaire= models.DecimalField(max_digits=12, decimal_places=2)
    compte       = models.ForeignKey(Compte, on_delete=models.SET_NULL, null=True, blank=True,
                                      limit_choices_to={'numero__startswith':'6'})
    ordre        = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ['ordre','id']
    @property
    def total(self):
        return float(self.quantite) * float(self.prix_unitaire)
