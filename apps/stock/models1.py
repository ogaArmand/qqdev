"""
QUANTIS CI TELECOM — Stock Équipements
Inventaire par technologie, mouvements entrées/sorties, SAV
"""
import uuid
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
        return self.equipements.filter(
            statut=Equipement.DISPONIBLE).count()

    @property
    def stock_faible(self):
        return self.stock_disponible <= self.stock_alerte


class Equipement(models.Model):
    DISPONIBLE = 'disponible'
    DEPLOYE    = 'deploye'
    SAV        = 'sav'
    HORS_SERVICE = 'hors_service'
    RESERVE    = 'reserve'
    STATUT_CHOICES = [
        (DISPONIBLE,   'Disponible en stock'),
        (DEPLOYE,      'Déployé chez client'),
        (SAV,          'En maintenance / SAV'),
        (HORS_SERVICE, 'Hors service'),
        (RESERVE,      'Réservé'),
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
        null=True, blank=True, related_name='mouvements_equipements',
        verbose_name='Client destination')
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
