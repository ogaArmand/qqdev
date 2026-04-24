"""
QUANTIS CI TELECOM — Finance v2
- Tiers unifié : Client, Fournisseur, Employé, État
  → Clients et Fournisseurs créés ici ressortent automatiquement dans les Tiers
- Fournisseur : modèle dédié lié au Tiers comptable
- Grand Livre : mouvements par compte
- Balance Tiers : solde par tiers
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
        (ACTIF,'Actif immobilisé'),(PASSIF,'Passif externe'),(CAPITAUX,'Capitaux propres'),
        (PRODUIT,'Produit'),(CHARGE,'Charge'),(TRESORERIE,'Trésorerie'),
        (TIERS,'Tiers'),(PAIE,'Paie'),(FISCAL,'Fiscal/Social'),(AUTRE,'Autre'),
    ]
    DEBIT  = 'debit'
    CREDIT = 'credit'
    SOLDE_CHOICES = [(DEBIT,'Débiteur'),(CREDIT,'Créditeur')]

    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero          = models.CharField(max_length=20, unique=True, verbose_name='N° compte OHADA')
    nom             = models.CharField(max_length=200)
    type_compte     = models.CharField(max_length=15, choices=TYPE_CHOICES, default=AUTRE)
    solde_normal    = models.CharField(max_length=6, choices=SOLDE_CHOICES, default=DEBIT)
    compte_parent   = models.ForeignKey('self', on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name='sous_comptes')
    autorise_tiers  = models.BooleanField(default=False)
    actif           = models.BooleanField(default=True)
    class Meta:
        verbose_name = 'Compte comptable'
        ordering     = ['numero']
    def __str__(self): return f"{self.numero} — {self.nom}"


# ══════════════════════════════════════════════════════
# TIERS — Source unique de vérité
# Client, Fournisseur, Employé, État
# ══════════════════════════════════════════════════════

class Tiers(TimeStampedModel):
    """
    Tiers comptable unifié.
    - Les clients du module Clients ont un Tiers lié (créé automatiquement)
    - Les fournisseurs ont un modèle Fournisseur dédié + un Tiers lié
    - Les employés peuvent aussi être des tiers (paie)
    Un tiers peut être client ET fournisseur (cas rare).
    """
    CLIENT      = 'client'
    FOURNISSEUR = 'fournisseur'
    EMPLOYE     = 'employe'
    ETAT        = 'etat'
    AUTRE       = 'autre'
    TYPE_CHOICES = [
        (CLIENT,      'Client abonné'),
        (FOURNISSEUR, 'Fournisseur'),
        (EMPLOYE,     'Employé'),
        (ETAT,        'État / Administration'),
        (AUTRE,       'Autre'),
    ]

    id               = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type_tiers       = models.CharField(max_length=20, choices=TYPE_CHOICES, default=AUTRE)
    code             = models.CharField(max_length=30, unique=True, verbose_name='Code tiers')
    nom              = models.CharField(max_length=255)
    telephone        = models.CharField(max_length=30, blank=True)
    email            = models.EmailField(blank=True)
    adresse          = models.TextField(blank=True)
    num_contribuable = models.CharField(max_length=100, blank=True,
                                        verbose_name='N° Contribuable / NCC')
    rccm             = models.CharField(max_length=100, blank=True, verbose_name='RCCM')

    # Liens vers les modules métier
    client_lie       = models.OneToOneField(
        'clients.Client', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='tiers_comptable',
        verbose_name='Client lié (module Clients)')
    fournisseur_lie  = models.ForeignKey(
        'Fournisseur', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='tiers',
        verbose_name='Fournisseur lié')
    user_lie         = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='tiers_comptable',
        verbose_name='Utilisateur lié (employé)')

    # Références legacy
    ref_client       = models.CharField(max_length=20, blank=True,
                           help_text='Référence CLI-XXXX (auto-rempli)')
    actif            = models.BooleanField(default=True)

    class Meta:
        verbose_name        = 'Tiers'
        verbose_name_plural = 'Tiers'
        ordering            = ['type_tiers', 'nom']

    def __str__(self):
        return f"{self.code} — {self.nom}"

    def save(self, *args, **kwargs):
        if not self.code:
            prefix = {
                self.CLIENT:      'CLI',
                self.FOURNISSEUR: 'FRN',
                self.EMPLOYE:     'EMP',
                self.ETAT:        'ETA',
            }.get(self.type_tiers, 'TRS')
            count = Tiers.objects.filter(type_tiers=self.type_tiers).count() + 1
            self.code = f"{prefix}-{count:05d}"
        if self.client_lie and not self.ref_client:
            self.ref_client = self.client_lie.reference
        super().save(*args, **kwargs)

    @classmethod
    def creer_depuis_client(cls, client):
        """Crée ou récupère le Tiers comptable pour un client."""
        existing = cls.objects.filter(client_lie=client).first()
        if existing:
            return existing
        return cls.objects.create(
            type_tiers       = cls.CLIENT,
            nom              = client.raison_sociale,
            telephone        = str(client.tel_principal),
            email            = client.email_pro,
            adresse          = f"{client.siege_ville} — {client.siege_quartier}",
            num_contribuable = client.ncc,
            rccm             = client.rccm,
            client_lie       = client,
            ref_client       = client.reference,
        )

    @classmethod
    def creer_depuis_fournisseur(cls, fournisseur):
        """Crée ou récupère le Tiers comptable pour un fournisseur."""
        existing = cls.objects.filter(fournisseur_lie=fournisseur).first()
        if existing:
            return existing
        return cls.objects.create(
            type_tiers       = cls.FOURNISSEUR,
            nom              = fournisseur.raison_sociale,
            telephone        = fournisseur.telephone,
            email            = fournisseur.email,
            adresse          = fournisseur.adresse,
            num_contribuable = fournisseur.ncc,
            rccm             = fournisseur.rccm,
            fournisseur_lie  = fournisseur,
        )

    @property
    def solde_comptable(self):
        """Solde du tiers calculé depuis les lignes d'écritures."""
        from django.db.models import Sum
        from django.db.models.functions import Coalesce
        ZERO = Decimal('0.00')
        res = self.lignes_ecriture.filter(
            ecriture__statut=EcritureComptable.VALIDEE
        ).aggregate(
            total_d=Coalesce(Sum('debit'),  ZERO),
            total_c=Coalesce(Sum('credit'), ZERO),
        )
        return res['total_d'] - res['total_c']


# ══════════════════════════════════════════════════════
# FOURNISSEUR — Modèle dédié
# ══════════════════════════════════════════════════════

class Fournisseur(TimeStampedModel):
    """
    Fiche fournisseur complète.
    Crée automatiquement un Tiers comptable à la sauvegarde.
    """
    id               = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference        = models.CharField(max_length=20, unique=True, editable=False)
    raison_sociale   = models.CharField(max_length=255)
    rccm             = models.CharField(max_length=100, blank=True)
    ncc              = models.CharField(max_length=100, blank=True,
                                        verbose_name='N° Contribuable')
    secteur_activite = models.CharField(max_length=100, blank=True)

    # Contact principal
    contact_nom      = models.CharField(max_length=150, blank=True)
    telephone        = models.CharField(max_length=30, blank=True)
    email            = models.EmailField(blank=True)
    site_web         = models.URLField(blank=True)
    adresse          = models.TextField(blank=True)
    ville            = models.CharField(max_length=100, blank=True)
    pays             = models.CharField(max_length=60, default="Côte d'Ivoire")

    # Conditions commerciales
    delai_livraison_jours = models.PositiveSmallIntegerField(default=7,
                                verbose_name='Délai de livraison (jours)')
    conditions_paiement  = models.CharField(max_length=200, blank=True,
                                verbose_name='Conditions de paiement')
    devise               = models.CharField(max_length=10, default='XOF',
                                verbose_name='Devise (XOF, EUR, USD…)')
    remise_habituelle    = models.DecimalField(max_digits=5, decimal_places=2,
                                default=0, verbose_name='Remise habituelle (%)')

    # Catégories de produits fournis
    categories_fournitures = models.ManyToManyField(
        'stock.CategorieEquipement', blank=True,
        related_name='fournisseurs',
        verbose_name='Catégories d\'équipements fournis')

    actif      = models.BooleanField(default=True)
    notes      = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='fournisseurs_crees')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Fournisseur'
        verbose_name_plural = 'Fournisseurs'
        ordering            = ['raison_sociale']

    def __str__(self):
        return f"{self.reference} — {self.raison_sociale}"

    def save(self, *args, **kwargs):
        if not self.reference:
            count = Fournisseur.objects.count() + 1
            self.reference = f"FRN-{count:04d}"
        super().save(*args, **kwargs)
        # Créer/mettre à jour le Tiers comptable lié
        tiers_qs = Tiers.objects.filter(fournisseur_lie=self)
        if tiers_qs.exists():
            tiers_qs.update(
                nom=self.raison_sociale,
                telephone=self.telephone,
                email=self.email,
                adresse=self.adresse,
                num_contribuable=self.ncc,
                rccm=self.rccm,
            )
        else:
            Tiers.creer_depuis_fournisseur(self)

    @property
    def tiers_comptable(self):
        return Tiers.objects.filter(fournisseur_lie=self).first()

    @property
    def nb_commandes(self):
        return self.bons_commande.count()

    @property
    def montant_total_achats(self):
        from django.db.models import Sum
        return self.bons_commande.filter(
            statut=BonCommande.RECEPTIONNE
        ).aggregate(t=Sum('montant_ttc'))['t'] or Decimal('0.00')


# ══════════════════════════════════════════════════════
# ÉCRITURES COMPTABLES
# ══════════════════════════════════════════════════════

class EcritureComptable(TimeStampedModel):
    BROUILLON = 'brouillon'
    VALIDEE   = 'validee'
    ANNULEE   = 'annulee'
    STATUT_CHOICES = [(BROUILLON,'Brouillon'),(VALIDEE,'Validée'),(ANNULEE,'Annulée')]
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero       = models.CharField(max_length=30, unique=True, editable=False)
    journal      = models.ForeignKey(Journal, on_delete=models.PROTECT, related_name='ecritures')
    periode      = models.ForeignKey(PeriodeComptable, on_delete=models.PROTECT,
                                     related_name='ecritures')
    date_ecriture= models.DateField()
    libelle      = models.CharField(max_length=255)
    piece_ref    = models.CharField(max_length=100, blank=True,
                                    verbose_name='Référence pièce justificative')
    statut       = models.CharField(max_length=10, choices=STATUT_CHOICES, default=BROUILLON)
    cree_par     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name='ecritures_creees')
    class Meta:
        verbose_name = 'Écriture comptable'
        ordering     = ['-date_ecriture','-created_at']
    def __str__(self): return f"{self.numero} — {self.libelle}"
    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = self.journal.generer_numero()
        super().save(*args, **kwargs)
    def valider(self):
        self.statut = self.VALIDEE
        self.save(update_fields=['statut','updated_at'])


class LigneEcriture(models.Model):
    id                = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ecriture          = models.ForeignKey(EcritureComptable, on_delete=models.CASCADE,
                                          related_name='lignes')
    compte            = models.ForeignKey(Compte, on_delete=models.PROTECT, related_name='lignes')
    tiers             = models.ForeignKey(Tiers, on_delete=models.SET_NULL,
                                          null=True, blank=True, related_name='lignes_ecriture')
    libelle           = models.CharField(max_length=255, blank=True)
    debit             = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0.00'))
    credit            = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0.00'))
    class Meta:
        verbose_name = 'Ligne d\'écriture'
    def __str__(self):
        return f"{self.compte.numero} D:{self.debit} C:{self.credit}"


# ══════════════════════════════════════════════════════
# FACTURATION ABONNEMENT
# ══════════════════════════════════════════════════════

class FactureAbonnement(TimeStampedModel):
    BROUILLON = 'brouillon'
    EMISE     = 'emise'
    PAYEE     = 'payee'
    EN_RETARD = 'en_retard'
    ANNULEE   = 'annulee'
    STATUT_CHOICES = [
        (BROUILLON,'Brouillon — non visible client'),
        (EMISE,    'Émise — visible client'),
        (PAYEE,    'Payée'),
        (EN_RETARD,'En retard'),
        (ANNULEE,  'Annulée'),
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
    taux_tva        = models.DecimalField(max_digits=5, decimal_places=2,
                                           default=Decimal('18.00'))
    montant_tva     = models.DecimalField(max_digits=14, decimal_places=2,
                                           default=Decimal('0.00'))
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
    @property
    def est_visible_client(self):
        return self.statut in [self.EMISE, self.PAYEE, self.EN_RETARD]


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
        verbose_name        = 'Catégorie dépense'
        verbose_name_plural = 'Catégories dépenses'
        ordering            = ['ordre','nom']
    def __str__(self): return self.nom


class Depense(TimeStampedModel):
    BROUILLON = 'brouillon'
    VALIDEE   = 'validee'
    ANNULEE   = 'annulee'
    STATUT_CHOICES = [(BROUILLON,'Brouillon'),(VALIDEE,'Validée'),(ANNULEE,'Annulée')]
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference    = models.CharField(max_length=30, unique=True, editable=False)
    date_depense = models.DateField()
    categorie    = models.ForeignKey(CategorieDépense, on_delete=models.PROTECT,
                                     related_name='depenses')
    libelle      = models.CharField(max_length=255)
    montant_ht   = models.DecimalField(max_digits=14, decimal_places=2)
    taux_tva     = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))
    montant_ttc  = models.DecimalField(max_digits=14, decimal_places=2)
    statut       = models.CharField(max_length=15, choices=STATUT_CHOICES, default=BROUILLON)
    # Fournisseur lié — soit le Tiers comptable, soit le modèle Fournisseur
    fournisseur  = models.ForeignKey(Tiers, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='depenses',
                                     limit_choices_to={'type_tiers': 'fournisseur'})
    fournisseur_obj = models.ForeignKey(Fournisseur, on_delete=models.SET_NULL,
                                         null=True, blank=True,
                                         related_name='depenses',
                                         verbose_name='Fournisseur (fiche dédiée)')
    notes        = models.TextField(blank=True)
    pieces_jointes = models.FileField(upload_to='depenses/', null=True, blank=True)
    ecriture     = models.ForeignKey(EcritureComptable, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name='depenses')
    cree_par     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name='depenses_creees')
    class Meta:
        verbose_name = 'Dépense'
        ordering     = ['-date_depense']
    def __str__(self): return f"{self.reference} — {self.libelle}"
    def save(self, *args, **kwargs):
        if not self.reference:
            count = Depense.objects.count() + 1
            self.reference = f"DEP-{date.today().year}-{count:04d}"
        self.montant_ttc = self.montant_ht * (1 + self.taux_tva / 100)
        super().save(*args, **kwargs)


# ══════════════════════════════════════════════════════
# BONS DE COMMANDE
# ══════════════════════════════════════════════════════

class BonCommande(TimeStampedModel):
    BROUILLON    = 'brouillon'
    ENVOYE       = 'envoye'
    CONFIRME     = 'confirme'
    COMMANDE     = 'commande'
    EN_LIVRAISON = 'en_livraison'
    RECEPTIONNE  = 'receptionne'
    ANNULE       = 'annule'
    STATUT_CHOICES = [
        (BROUILLON,    'Brouillon'),
        (ENVOYE,       'Envoyé fournisseur'),
        (CONFIRME,     'Confirmé fournisseur'),
        (COMMANDE,     'Commandé'),
        (EN_LIVRAISON, 'En cours de livraison'),
        (RECEPTIONNE,  'Réceptionné'),
        (ANNULE,       'Annulé'),
    ]

    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference       = models.CharField(max_length=30, unique=True, editable=False)
    titre           = models.CharField(max_length=200, blank=True)
    # Fournisseur : soit Tiers, soit Fournisseur dédié
    fournisseur     = models.ForeignKey(Tiers, on_delete=models.PROTECT,
                                         related_name='bons_commande',
                                         limit_choices_to={'type_tiers': 'fournisseur'},
                                         null=True, blank=True)
    fournisseur_obj = models.ForeignKey(Fournisseur, on_delete=models.PROTECT,
                                         related_name='bons_commande',
                                         null=True, blank=True,
                                         verbose_name='Fournisseur (fiche dédiée)')
    statut          = models.CharField(max_length=20, choices=STATUT_CHOICES, default=BROUILLON)
    date_commande   = models.DateField(null=True, blank=True)
    date_livraison_prevue = models.DateField(null=True, blank=True)
    date_reception  = models.DateField(null=True, blank=True)
    montant_ht      = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0.00'))
    taux_tva        = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))
    montant_ttc     = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0.00'))
    notes           = models.TextField(blank=True)
    genere_auto     = models.BooleanField(default=False,
                         verbose_name='Généré automatiquement (alerte seuil stock)')
    ecriture_reception = models.ForeignKey(EcritureComptable, on_delete=models.SET_NULL,
                                            null=True, blank=True, related_name='bons_reception')
    ecriture_paiement  = models.ForeignKey(EcritureComptable, on_delete=models.SET_NULL,
                                            null=True, blank=True, related_name='bons_paiement')
    cree_par        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                         null=True, blank=True, related_name='bons_crees')
    class Meta:
        verbose_name        = 'Bon de commande'
        verbose_name_plural = 'Bons de commande'
        ordering            = ['-created_at']
    def __str__(self):
        frn = self.fournisseur_obj or self.fournisseur
        return f"{self.reference} — {frn}"
    def save(self, *args, **kwargs):
        if not self.reference:
            count = BonCommande.objects.count() + 1
            self.reference = f"BC-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)


class LigneBonCommande(models.Model):
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bon_commande = models.ForeignKey(BonCommande, on_delete=models.CASCADE, related_name='lignes')
    designation  = models.CharField(max_length=255)
    reference_fournisseur = models.CharField(max_length=100, blank=True)
    quantite     = models.PositiveIntegerField(default=1)
    unite        = models.CharField(max_length=20, default='unité')
    prix_unitaire_ht = models.DecimalField(max_digits=14, decimal_places=2,
                                            default=Decimal('0.00'))
    taux_tva     = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))
    categorie    = models.ForeignKey('stock.CategorieEquipement', on_delete=models.SET_NULL,
                                      null=True, blank=True,
                                      verbose_name='Catégorie équipement liée')
    compte       = models.ForeignKey(Compte, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='lignes_commande')
    recu         = models.BooleanField(default=False, verbose_name='Réceptionné')
    quantite_recue = models.PositiveIntegerField(default=0)
    class Meta:
        verbose_name = 'Ligne bon de commande'
        ordering     = ['id']
    def __str__(self): return f"{self.designation} x{self.quantite}"
    @property
    def montant_ht(self): return self.prix_unitaire_ht * self.quantite
    @property
    def montant_ttc(self): return self.montant_ht * (1 + self.taux_tva / 100)
