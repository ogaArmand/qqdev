"""
QUANTIS CI TELECOM — Stock Équipements v2
Nouvelles fonctionnalités :
  - quantite_min_commande sur CategorieEquipement
  - verifier_et_proposer_bc() : BC brouillon auto quand seuil atteint
  - ReservationEquipement : réservation à la création d'installation
  - MouvementStock.save() : met à jour statut équipement + vérifie seuil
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
    def stock_faible(self):
        return self.stock_disponible <= self.stock_alerte

    def verifier_et_proposer_bc(self):
        """
        Si le stock descend sous le seuil, créer un BC brouillon automatiquement
        si aucun BC brouillon pour cette catégorie n'existe déjà.
        Retourne le BC créé ou existant, ou None si pas de fournisseur.
        """
        if not self.stock_faible:
            return None

        from apps.finance.models import BonCommande, LigneBonCommande
        # Ne pas créer si un BC brouillon auto existe déjà pour cette catégorie
        bc_existant = BonCommande.objects.filter(
            statut=BonCommande.BROUILLON,
            genere_auto=True,
            lignes__designation__icontains=self.nom,
        ).first()
        if bc_existant:
            return bc_existant

        bc = BonCommande.objects.create(
            titre       = f"[AUTO] Réapprovisionnement — {self.nom}",
            statut      = BonCommande.BROUILLON,
            genere_auto = True,
            notes       = (
                f"Proposition automatique — seuil d'alerte atteint.\n"
                f"Catégorie : {self.nom}\n"
                f"Stock actuel : {self.stock_disponible} unité(s) / Seuil : {self.stock_alerte}"
            ),
        )
        LigneBonCommande.objects.create(
            bon_commande     = bc,
            designation      = self.nom,
            quantite         = self.quantite_min_commande,
            prix_unitaire_ht = 0,
        )
        # Notifier les admins / comptables
        try:
            from apps.notifications.models import notifier
            from apps.accounts.models import User
            from django.urls import reverse
            admins = User.objects.filter(
                role__in=['admin', 'superviseur', 'comptable'], is_active=True
            )
            for u in admins:
                notifier(
                    destinataire = u,
                    titre        = f"⚠ Stock faible — {self.nom}",
                    message      = (
                        f"Le stock de « {self.nom} » est passé sous le seuil d'alerte "
                        f"({self.stock_disponible} restant(s)). "
                        f"Un bon de commande brouillon {bc.reference} a été créé automatiquement."
                    ),
                    type_notif   = 'warning',
                    lien         = reverse('web:bc-detail', kwargs={'pk': bc.pk}),
                )
        except Exception:
            pass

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
    numero_imei = models.CharField(max_length=50,  blank=True)
    mac_address = models.CharField(max_length=50,  blank=True)
    statut      = models.CharField(max_length=20, choices=STATUT_CHOICES, default=DISPONIBLE)

    # Localisation
    client      = models.ForeignKey(
        'clients.Client', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='equipements_deployes')
    emplacement = models.CharField(max_length=200, blank=True,
                                   verbose_name='Emplacement / Entrepôt')

    # Achat
    date_achat      = models.DateField(null=True, blank=True)
    prix_achat_ht   = models.DecimalField(max_digits=14, decimal_places=2,
                                           null=True, blank=True)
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
    Réservation d'équipement lors de la planification d'une installation.
    Créée automatiquement quand une Installation est enregistrée.
    Consommée (sortie de stock) au démarrage de la mission ou manuellement.
    """
    EN_ATTENTE = 'en_attente'
    CONFIRMEE  = 'confirmee'
    CONSOMMEE  = 'consommee'
    ANNULEE    = 'annulee'
    STATUT_CHOICES = [
        (EN_ATTENTE, 'En attente de confirmation'),
        (CONFIRMEE,  'Confirmée'),
        (CONSOMMEE,  'Consommée — sortie de stock effectuée'),
        (ANNULEE,    'Annulée'),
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
    statut       = models.CharField(max_length=20, choices=STATUT_CHOICES,
                                    default=EN_ATTENTE)
    date_reservation  = models.DateField(auto_now_add=True)
    date_utilisation  = models.DateField(null=True, blank=True)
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
        """Passe l'équipement en RESERVE."""
        self.equipement.statut = Equipement.RESERVE
        self.equipement.client = self.client
        self.equipement.save(update_fields=['statut', 'client', 'updated_at'])
        self.statut = self.CONFIRMEE
        self.save(update_fields=['statut'])

    def consommer(self, mission=None, realise_par=None):
        """
        Sortie de stock effective : RESERVE → DEPLOYE.
        Crée un MouvementStock SORTIE et vérifie le seuil.
        """
        self.equipement.statut = Equipement.DEPLOYE
        self.equipement.client = self.client
        self.equipement.save(update_fields=['statut', 'client', 'updated_at'])

        MouvementStock.objects.create(
            equipement     = self.equipement,
            type_mouvement = MouvementStock.SORTIE,
            date_mouvement = date.today(),
            client         = self.client,
            ordre_mission  = mission,
            motif          = f"Déploiement — {self.installation.reference}",
            realise_par    = realise_par,
        )
        self.statut           = self.CONSOMMEE
        self.date_utilisation = date.today()
        self.save(update_fields=['statut', 'date_utilisation'])

        # Vérifier seuil après la sortie
        self.equipement.categorie.verifier_et_proposer_bc()

    def annuler(self):
        """Libère la réservation → équipement redevient DISPONIBLE."""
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
        eq = self.equipement
        if self.type_mouvement == self.SORTIE:
            eq.statut = Equipement.DEPLOYE
            if self.client:
                eq.client = self.client
            eq.save(update_fields=['statut', 'client', 'updated_at'])
            # Vérifier seuil
            eq.categorie.verifier_et_proposer_bc()
        elif self.type_mouvement == self.RETOUR_SAV:
            eq.statut = Equipement.SAV
            eq.save(update_fields=['statut', 'updated_at'])
        elif self.type_mouvement == self.ENTREE:
            eq.statut = Equipement.DISPONIBLE
            eq.client = None
            eq.save(update_fields=['statut', 'client', 'updated_at'])
