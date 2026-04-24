"""
QUANTIS CI TELECOM — Opérations
Installations + Ordres de Mission
"""
import uuid
from django.db import models
from django.conf import settings


class Installation(models.Model):
    PLANIFIEE  = 'planifiee'
    EN_COURS   = 'en_cours'
    TERMINEE   = 'terminee'
    ANNULEE    = 'annulee'
    STATUT_CHOICES = [
        (PLANIFIEE, 'Planifiée'),
        (EN_COURS,  'En cours'),
        (TERMINEE,  'Terminée'),
        (ANNULEE,   'Annulée'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=20, unique=True, editable=False)
    client      = models.ForeignKey('clients.Client', on_delete=models.PROTECT,
                                    related_name='installations')
    contrat     = models.ForeignKey('clients.ContratClient', on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name='installations')
    offre_nom   = models.CharField(max_length=150)
    technicien  = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='installations_assignees',
        limit_choices_to={'role': 'technicien'})
    date_prevue    = models.DateField()
    heure_prevue   = models.TimeField(null=True, blank=True)
    date_realisee  = models.DateField(null=True, blank=True)
    statut         = models.CharField(max_length=20, choices=STATUT_CHOICES, default=PLANIFIEE)
    adresse_site   = models.TextField(blank=True)
    gps_site       = models.CharField(max_length=80, blank=True)
    # Équipements posés
    equipements    = models.ManyToManyField('stock.Equipement', blank=True,
                                             related_name='installations')
    notes_tech     = models.TextField(blank=True, verbose_name='Notes technicien')
    pv_installation= models.FileField(upload_to='pvs/', null=True, blank=True,
                                       verbose_name='PV d\'installation (PDF)')
    created_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='installations_creees')
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Installation'
        verbose_name_plural = 'Installations'
        ordering            = ['-date_prevue']

    def __str__(self):
        return f"{self.reference} — {self.client.raison_sociale}"

    def save(self, *args, **kwargs):
        if not self.reference:
            count = Installation.objects.count() + 1
            self.reference = f"INST-{count:04d}"
        super().save(*args, **kwargs)


class OrdreMission(models.Model):
    INSTALLATION  = 'installation'
    MAINTENANCE   = 'maintenance'
    DEPANNAGE     = 'depannage'
    AUDIT         = 'audit'
    RETRAIT       = 'retrait'
    TYPE_CHOICES  = [
        (INSTALLATION, 'Installation'),
        (MAINTENANCE,  'Maintenance préventive'),
        (DEPANNAGE,    'Dépannage / SAV'),
        (AUDIT,        'Audit technique'),
        (RETRAIT,      'Retrait équipement'),
    ]

    URGENT   = 'urgent'
    CRITIQUE = 'critique'
    NORMAL   = 'normal'
    PLANIFIE = 'planifie'
    PRIORITE_CHOICES = [
        (CRITIQUE, 'Critique'),
        (URGENT,   'Urgent'),
        (NORMAL,   'Normal'),
        (PLANIFIE, 'Planifié'),
    ]

    NOUVEAU    = 'nouveau'
    ASSIGNE    = 'assigne'
    EN_COURS   = 'en_cours'
    TERMINE    = 'termine'
    ANNULE     = 'annule'
    STATUT_CHOICES = [
        (NOUVEAU,  'Nouveau'),
        (ASSIGNE,  'Assigné'),
        (EN_COURS, 'En cours'),
        (TERMINE,  'Terminé'),
        (ANNULE,   'Annulé'),
    ]

    id            = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference     = models.CharField(max_length=25, unique=True, editable=False)
    type_mission  = models.CharField(max_length=20, choices=TYPE_CHOICES, default=INSTALLATION)
    priorite      = models.CharField(max_length=20, choices=PRIORITE_CHOICES, default=NORMAL)
    statut        = models.CharField(max_length=20, choices=STATUT_CHOICES, default=NOUVEAU)
    client        = models.ForeignKey('clients.Client', on_delete=models.PROTECT,
                                      related_name='ordres_mission')
    installation  = models.ForeignKey(Installation, on_delete=models.SET_NULL,
                                      null=True, blank=True, related_name='ordres_mission')
    incident      = models.ForeignKey('incidents.Incident', on_delete=models.SET_NULL,
                                      null=True, blank=True, related_name='ordres_mission')
    technicien    = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ordres_assignes',
        limit_choices_to={'role': 'technicien'})
    date_prevue   = models.DateField()
    heure_prevue  = models.TimeField(null=True, blank=True)
    date_realisee = models.DateField(null=True, blank=True)
    adresse_intervention = models.TextField()
    gps_intervention     = models.CharField(max_length=80, blank=True)
    equipements_necessaires = models.TextField(blank=True,
        verbose_name='Équipements à emporter')
    instructions  = models.TextField(blank=True, verbose_name='Instructions technicien')
    rapport_terrain = models.TextField(blank=True, verbose_name='Rapport terrain')
    signature_client = models.ImageField(upload_to='signatures_client/', null=True, blank=True)
    pv_mission    = models.FileField(upload_to='pvs_mission/', null=True, blank=True)
    created_by    = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ordres_crees')
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Ordre de mission'
        verbose_name_plural = 'Ordres de mission'
        ordering            = ['-date_prevue', '-created_at']

    def __str__(self):
        return f"{self.reference} — {self.client.raison_sociale} ({self.get_type_mission_display()})"

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = OrdreMission.objects.count() + 1
            self.reference = f"OM-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)
