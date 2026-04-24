"""
QUANTIS CI TELECOM — Stock Équipements v2
- Réservation d'équipement lors de la planification d'une installation
- Sortie de stock automatique au démarrage d'une mission
- Alerte seuil + proposition bon de commande en brouillon automatique
- Tableau de bord : clients installables vs stock disponible
"""
import uuid
from datetime import date
from django.db import models
from django.conf import settings


class CategorieEquipement(models.Model):
    VSAT       = 'vsat'
    STARLINK   = 'starlink'
    RESEAU     = 'reseau'
    ENERGIE    = 'energie'
    SECURITE   = 'securite'
    CABLAGE    = 'cablage'
    AUTRE      = 'autre'
    TYPE_CHOICES = [
        (VSAT,     'VSAT / Satellite'),
        (STARLINK, 'Starlink / LEO'),
        (RESEAU,   'Réseau & Routage'),
        (ENERGIE,  'Énergie & Alimentation'),
        (SECURITE, 'Sécurité & Chiffrement'),
        (CABLAGE,  'Câblage & Accessoires'),
        (AUTRE,    'Autre'),
    ]

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nom          = models.CharField(max_length=150)
    type_tech    = models.CharField(max_length=20, choices=TYPE_CHOICES, default=AUTRE)
    description  = models.TextField(blank=True)
    stock_alerte = models.PositiveIntegerField(default=3,
                       verbose_name='Seuil d\'alerte stock faible')
    # Quantité minimale à commander quand le seuil est atteint
    quantite_min_commande = models.PositiveIntegerField(default=5,
                       verbose_name='Quantité minimale à commander')
    active       = models.BooleanField(default=True)
    ordre        = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name        = 'Catégorie équipement'
        verbose_name_plural = 'Catégories équipements'
        ordering            = ['ordre', 'nom']

    def __str__(self):
        return self.nom

    @property
    def stock_disponible(self):
        return self.equipements.filter(statut=Equipement.DISPONIBLE).count()

    @property
    def stock_reserve(self):
        return self.equipements.filter(statut=Equipement.RESERVE).count()

    @property
    def stock_effectif(self):
        """Disponible - réservé = réellement libre."""
        return self.equipements.filter(statut=Equipement.DISPONIBLE).count()

    @property
    def stock_faible(self):
        return self.stock_disponible <= self.stock_alerte

    def verifier_et_proposer_bc(self):
        """
        Si le stock disponible est en-dessous du seuil d'alerte,
        créer un bon de commande brouillon si aucun n'existe déjà.
        """
        if not self.stock_faible:
            return None
        from apps.finance.models import BonCommande, LigneBonCommande
        bc_existant = BonCommande.objects.filter(
            statut=BonCommande.BROUILLON,
            lignes__designation__icontains=self.nom,
        ).first()
        if bc_existant:
            return bc_existant
        # Trouver le fournisseur habituel (depuis l'historique des équipements)
        from apps.finance.models import Tiers
        fournisseur_habituel = Tiers.objects.filter(
            type_tiers=Tiers.FOURNISSEUR, actif=True
        ).first()
        if not fournisseur_habituel:
            return None  # Pas de fournisseur — à créer manuellement
        bc = BonCommande.objects.create(
            titre           = f"[AUTO] Réapprovisionnement {self.nom}",
            fournisseur     = fournisseur_habituel,
            statut          = BonCommande.BROUILLON,
            notes           = (
                f"Proposition automatique — Seuil d'alerte atteint pour : {self.nom}\n"
                f"Stock actuel : {self.stock_disponible} / Seuil : {self.stock_alerte}"
            ),
        )
        LigneBonCommande.objects.create(
            bon_commande = bc,
            designation  = self.nom,
            quantite     = self.quantite_min_commande,
            prix_unitaire_ht = 0,
        )
        return bc


class Equipement(models.Model):
    DISPONIBLE   = 'disponible'
    DEPLOYE      = 'deploye'
    SAV          = 'sav'
    HORS_SERVICE = 'hors_service'
    RESERVE      = 'reserve'
    STATUT_CHOICES = [
        (DISPONIBLE,   'Disponible en stock'),
        (DEPLOYE,      'Déployé chez client'),
        (SAV,          'En maintenance / SAV'),
        (HORS_SERVICE, 'Hors service'),
        (RESERVE,      'Réservé — installation planifiée'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=30, unique=True, editable=False)
    categorie   = models.ForeignKey(CategorieEquipement, on_delete=models.PROTECT,
                                    related_name='equipements')
    designation = models.CharField(max_length=200, verbose_name='Désignation')
    marque      = models.CharField(max_length=100, blank=True)
    modele      = models.CharField(max_length=100, blank=True)
    numero_serie= models.CharField(max_length=100, blank=True, unique=True, null=True)
    numero_imei = models.CharField(max_length=50, blank=True)
    mac_address = models.CharField(max_length=50, blank=True)
    statut      = models.CharField(max_length=20, choices=STATUT_CHOICES, default=DISPONIBLE)

    # Localisation
    client      = models.ForeignKey(
        'clients.Client', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='equipements_deployes')
    emplacement = models.CharField(max_length=200, blank=True,
                                   verbose_name='Emplacement / Entrepôt')

    # Achat & fournisseur (lié au modèle Tiers)
    date_achat      = models.DateField(null=True, blank=True)
    prix_achat_ht   = models.DecimalField(max_digits=14, decimal_places=2,
                                           null=True, blank=True)
    fournisseur_tiers = models.ForeignKey(
        'finance.Tiers', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='equipements_fournis',
        limit_choices_to={'type_tiers': 'fournisseur'},
        verbose_name='Fournisseur (Tiers)')
    # Champ legacy texte pour la compatibilité
    fournisseur     = models.CharField(max_length=150, blank=True)
    bon_commande_ref= models.CharField(max_length=50, blank=True)

    # Garantie
    date_fin_garantie = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='equipements_crees')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Équipement'
        verbose_name_plural = 'Équipements'
        ordering            = ['categorie', 'designation']

    def __str__(self):
        return f"{self.reference} — {self.designation}"

    def save(self, *args, **kwargs):
        if not self.reference:
            count = Equipement.objects.count() + 1
            self.reference = f"EQP-{count:05d}"
        super().save(*args, **kwargs)


class ReservationEquipement(models.Model):
    """
    Réservation d'un équipement pour une installation planifiée.
    Créée automatiquement lors de la création d'une Installation.
    Libérée (→ DEPLOYE) au démarrage de la mission.
    """
    EN_ATTENTE = 'en_attente'
    CONFIRMEE  = 'confirmee'
    ANNULEE    = 'annulee'
    CONSOMMEE  = 'consommee'  # Mission démarrée → stock sorti
    STATUT_CHOICES = [
        (EN_ATTENTE, 'En attente'),
        (CONFIRMEE,  'Confirmée'),
        (ANNULEE,    'Annulée'),
        (CONSOMMEE,  'Consommée (sortie de stock effectuée)'),
    ]

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    equipement   = models.ForeignKey(Equipement, on_delete=models.PROTECT,
                                     related_name='reservations')
    installation = models.ForeignKey(
        'operations.Installation', on_delete=models.CASCADE,
        related_name='reservations_equipements')
    client       = models.ForeignKey(
        'clients.Client', on_delete=models.PROTECT,
        related_name='reservations_equipements')
    statut       = models.CharField(max_length=20, choices=STATUT_CHOICES, default=EN_ATTENTE)
    date_reservation = models.DateField(auto_now_add=True)
    date_utilisation = models.DateField(null=True, blank=True)
    notes        = models.TextField(blank=True)
    cree_par     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='reservations_creees')
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Réservation équipement'
        verbose_name_plural = 'Réservations équipements'
        ordering            = ['-created_at']

    def __str__(self):
        return f"Réservation {self.equipement.reference} → {self.client.raison_sociale}"

    def confirmer(self):
        """Confirme la réservation et passe l'équipement en RESERVE."""
        self.equipement.statut = Equipement.RESERVE
        self.equipement.client = self.client
        self.equipement.save(update_fields=['statut', 'client', 'updated_at'])
        self.statut = self.CONFIRMEE
        self.save(update_fields=['statut'])

    def consommer(self, mission=None, realise_par=None):
        """
        Déploiement réel : passe l'équipement en DEPLOYE
        et crée un MouvementStock de SORTIE.
        """
        self.equipement.statut = Equipement.DEPLOYE
        self.equipement.client = self.client
        self.equipement.save(update_fields=['statut', 'client', 'updated_at'])
        mvt = MouvementStock.objects.create(
            equipement     = self.equipement,
            type_mouvement = MouvementStock.SORTIE,
            date_mouvement = date.today(),
            client         = self.client,
            ordre_mission  = mission,
            motif          = f"Déploiement installation — {self.installation.reference}",
            realise_par    = realise_par,
        )
        self.statut          = self.CONSOMMEE
        self.date_utilisation = date.today()
        self.save(update_fields=['statut', 'date_utilisation'])
        # Vérifier seuil après sortie
        self.equipement.categorie.verifier_et_proposer_bc()
        return mvt

    def annuler(self):
        """Libère la réservation et rend l'équipement disponible."""
        if self.equipement.statut == Equipement.RESERVE:
            self.equipement.statut = Equipement.DISPONIBLE
            self.equipement.client = None
            self.equipement.save(update_fields=['statut', 'client', 'updated_at'])
        self.statut = self.ANNULEE
        self.save(update_fields=['statut'])


class MouvementStock(models.Model):
    ENTREE        = 'entree'
    SORTIE        = 'sortie'
    RETOUR_SAV    = 'retour_sav'
    TRANSFERT     = 'transfert'
    INVENTAIRE    = 'inventaire'
    TYPE_CHOICES = [
        (ENTREE,     'Entrée en stock'),
        (SORTIE,     'Sortie (déploiement)'),
        (RETOUR_SAV, 'Retour SAV'),
        (TRANSFERT,  'Transfert'),
        (INVENTAIRE, 'Ajustement inventaire'),
    ]

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    equipement   = models.ForeignKey(Equipement, on_delete=models.PROTECT,
                                     related_name='mouvements')
    type_mouvement = models.CharField(max_length=20, choices=TYPE_CHOICES)
    date_mouvement = models.DateField()
    client        = models.ForeignKey(
        'clients.Client', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mouvements_equipements')
    ordre_mission = models.ForeignKey(
        'operations.OrdreMission', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mouvements_stock')
    motif         = models.CharField(max_length=255, blank=True)
    notes         = models.TextField(blank=True)
    realise_par   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mouvements_realises')
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Mouvement de stock'
        verbose_name_plural = 'Mouvements de stock'
        ordering            = ['-date_mouvement', '-created_at']

    def __str__(self):
        return f"{self.get_type_mouvement_display()} — {self.equipement.reference}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Mettre à jour le statut de l'équipement automatiquement
        mapping = {
            self.SORTIE:     Equipement.DEPLOYE,
            self.RETOUR_SAV: Equipement.SAV,
            self.ENTREE:     Equipement.DISPONIBLE,
        }
        if self.type_mouvement in mapping:
            eq = self.equipement
            eq.statut = mapping[self.type_mouvement]
            if self.type_mouvement == self.SORTIE and self.client:
                eq.client = self.client
            elif self.type_mouvement == self.ENTREE:
                eq.client = None
            eq.save(update_fields=['statut', 'client', 'updated_at'])
            # Vérifier seuil si c'est une sortie
            if self.type_mouvement == self.SORTIE:
                eq.categorie.verifier_et_proposer_bc()
