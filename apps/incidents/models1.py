"""
QUANTIS CI TELECOM — Incidents & Support
Le client peut signaler un incident via le portail
"""
import uuid
from django.db import models
from django.conf import settings


class Incident(models.Model):
    # Types
    PERTE_SIGNAL  = 'perte_signal'
    LENTEUR       = 'lenteur'
    EQUIPEMENT_HS = 'equipement_hs'
    LATENCE       = 'latence'
    COUPURE       = 'coupure'
    FACTURATION   = 'facturation'
    AUTRE         = 'autre'
    TYPE_CHOICES  = [
        (PERTE_SIGNAL,  'Perte de signal'),
        (LENTEUR,       'Lenteur / Débit insuffisant'),
        (EQUIPEMENT_HS, 'Équipement hors service'),
        (LATENCE,       'Latence élevée'),
        (COUPURE,       'Coupure totale'),
        (FACTURATION,   'Problème de facturation'),
        (AUTRE,         'Autre'),
    ]

    # Priorités
    CRITIQUE = 'critique'
    ELEVEE   = 'elevee'
    MOYENNE  = 'moyenne'
    FAIBLE   = 'faible'
    PRIORITE_CHOICES = [
        (CRITIQUE, 'Critique'),
        (ELEVEE,   'Élevée'),
        (MOYENNE,  'Moyenne'),
        (FAIBLE,   'Faible'),
    ]

    # Statuts
    NOUVEAU    = 'nouveau'
    ASSIGNE    = 'assigne'
    EN_COURS   = 'en_cours'
    EN_ATTENTE = 'en_attente'
    RESOLU     = 'resolu'
    FERME      = 'ferme'
    STATUT_CHOICES = [
        (NOUVEAU,    'Nouveau'),
        (ASSIGNE,    'Assigné'),
        (EN_COURS,   'En cours de traitement'),
        (EN_ATTENTE, 'En attente client'),
        (RESOLU,     'Résolu'),
        (FERME,      'Fermé'),
    ]

    # Canaux
    APPEL      = 'appel'
    EMAIL      = 'email'
    PORTAIL    = 'portail'
    VISITE     = 'visite'
    CANAL_CHOICES = [
        (APPEL,   'Appel téléphonique'),
        (EMAIL,   'Email'),
        (PORTAIL, 'Portail client'),
        (VISITE,  'Visite'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=25, unique=True, editable=False)
    client      = models.ForeignKey('clients.Client', on_delete=models.PROTECT,
                                    related_name='incidents')
    type_incident = models.CharField(max_length=30, choices=TYPE_CHOICES, default=AUTRE)
    priorite      = models.CharField(max_length=20, choices=PRIORITE_CHOICES, default=MOYENNE)
    statut        = models.CharField(max_length=20, choices=STATUT_CHOICES, default=NOUVEAU)
    canal         = models.CharField(max_length=20, choices=CANAL_CHOICES, default=PORTAIL)
    titre         = models.CharField(max_length=255)
    description   = models.TextField()
    technicien    = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='incidents_assignes',
        limit_choices_to={'role__in': ['technicien','support']})
    date_signalement = models.DateTimeField(auto_now_add=True)
    date_prise_charge= models.DateTimeField(null=True, blank=True)
    date_resolution  = models.DateTimeField(null=True, blank=True)
    delai_resolution_h = models.DecimalField(max_digits=6, decimal_places=1,
                                              null=True, blank=True,
                                              verbose_name='Délai résolution (h)')
    solution      = models.TextField(blank=True, verbose_name='Solution appliquée')
    satisfaction  = models.PositiveSmallIntegerField(null=True, blank=True,
                       verbose_name='Satisfaction client (1-5)')
    created_by    = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='incidents_crees')

    class Meta:
        verbose_name        = 'Incident'
        verbose_name_plural = 'Incidents'
        ordering            = ['-date_signalement']

    def __str__(self):
        return f"{self.reference} — {self.titre}"

    def save(self, *args, **kwargs):
        if not self.reference:
            count = Incident.objects.count() + 1
            from datetime import date
            self.reference = f"INC-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)

    @property
    def est_critique(self):
        return self.priorite == self.CRITIQUE

    @property
    def est_ouvert(self):
        return self.statut not in [self.RESOLU, self.FERME]


class CommentaireIncident(models.Model):
    """Journal des échanges sur un incident."""
    id        = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident  = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name='commentaires')
    auteur    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                  null=True, blank=True)
    texte     = models.TextField()
    interne   = models.BooleanField(default=False, verbose_name='Note interne (invisible client)')
    created_at= models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Commentaire {self.incident.reference}"
