import uuid
from django.db import models
from django.conf import settings


class Offre(models.Model):
    VSAT_STD  = 'vsat_standard'
    VSAT_PRO  = 'vsat_pro'
    STARLINK  = 'starlink'
    FIBRE_SEC = 'fibre_securisee'
    CUSTOM    = 'custom'
    TYPE_CHOICES = [
        (VSAT_STD,  'VSAT Standard'),
        (VSAT_PRO,  'VSAT Pro'),
        (STARLINK,  'Starlink Entreprise'),
        (FIBRE_SEC, 'Fibre Sécurisée'),
        (CUSTOM,    'Offre personnalisée'),
    ]

    id             = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code           = models.CharField(max_length=30, unique=True)
    nom            = models.CharField(max_length=150, verbose_name='Nom de l\'offre')
    type_offre     = models.CharField(max_length=30, choices=TYPE_CHOICES, default=CUSTOM)
    description    = models.TextField(blank=True)
    montant_ht     = models.DecimalField(max_digits=14, decimal_places=2,
                                         verbose_name='Tarif mensuel HT (FCFA)')
    frais_install  = models.DecimalField(max_digits=14, decimal_places=2,
                                         default=0, verbose_name='Frais d\'installation HT')
    tva_taux       = models.DecimalField(max_digits=5, decimal_places=2, default=18)
    debit_dl       = models.CharField(max_length=50, blank=True, verbose_name='Débit descendant')
    debit_ul       = models.CharField(max_length=50, blank=True, verbose_name='Débit montant')
    latence        = models.CharField(max_length=50, blank=True)
    technologie    = models.CharField(max_length=100, blank=True)
    sla_uptime     = models.CharField(max_length=20, blank=True, verbose_name='SLA Uptime')
    caracteristiques = models.JSONField(default=list, blank=True,
                                        verbose_name='Caractéristiques (liste)')
    active         = models.BooleanField(default=True)
    ordre          = models.PositiveSmallIntegerField(default=0)
    created_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='offres_creees')
    created_at     = models.DateTimeField(auto_now_add=True)
    updated_at     = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Offre'
        verbose_name_plural = 'Offres & Tarifs'
        ordering            = ['ordre', 'nom']

    def __str__(self):
        return f"{self.code} — {self.nom}"

    @property
    def montant_ttc(self):
        return self.montant_ht * (1 + self.tva_taux / 100)

    @property
    def nb_clients_actifs(self):
        from apps.clients.models import ContratClient
        return ContratClient.objects.filter(
            offre=self, statut='actif').count()
