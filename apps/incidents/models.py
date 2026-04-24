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

    # Sources du problème (NOUVEAU)
    SOURCE_CLIENT      = 'client'
    SOURCE_RESEAU      = 'reseau'
    SOURCE_EQUIPEMENT  = 'equipement'
    SOURCE_SATELLITE   = 'satellite'
    SOURCE_ALIMENTATION= 'alimentation'
    SOURCE_CONFIG      = 'configuration'
    SOURCE_EXTERNE     = 'externe'
    SOURCE_INCONNUE    = 'inconnue'
    SOURCE_CHOICES = [
        (SOURCE_CLIENT,      'Erreur / action client'),
        (SOURCE_RESEAU,      'Réseau / backbone'),
        (SOURCE_EQUIPEMENT,  'Défaut équipement'),
        (SOURCE_SATELLITE,   'Problème satellite'),
        (SOURCE_ALIMENTATION,'Coupure alimentation'),
        (SOURCE_CONFIG,      'Erreur de configuration'),
        (SOURCE_EXTERNE,     'Facteur externe (météo, force majeure)'),
        (SOURCE_INCONNUE,    'Source inconnue'),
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
    SMS        = 'sms'
    CANAL_CHOICES = [
        (APPEL,   'Appel téléphonique'),
        (EMAIL,   'Email'),
        (PORTAIL, 'Portail client'),
        (VISITE,  'Visite'),
        (SMS,     'SMS'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=25, unique=True, editable=False)
    client      = models.ForeignKey('clients.Client', on_delete=models.PROTECT,
                                    related_name='incidents')
    type_incident = models.CharField(max_length=30, choices=TYPE_CHOICES, default=AUTRE)
    source_probleme = models.CharField(max_length=20, choices=SOURCE_CHOICES,
                                       default=SOURCE_INCONNUE,
                                       verbose_name='Source du problème')
    priorite      = models.CharField(max_length=20, choices=PRIORITE_CHOICES, default=MOYENNE)
    statut        = models.CharField(max_length=20, choices=STATUT_CHOICES, default=NOUVEAU)
    canal         = models.CharField(max_length=20, choices=CANAL_CHOICES, default=PORTAIL)
    titre         = models.CharField(max_length=255)
    description   = models.TextField()

    # ── Techniciens ──────────────────────────────────────────────────
    technicien    = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='incidents_assignes',
        limit_choices_to={'role__in': ['technicien', 'support']},
        verbose_name='Technicien interne')

    # Technicien / Structure externe (NOUVEAU)
    technicien_externe      = models.BooleanField(default=False,
                                                   verbose_name='Intervention externe')
    nom_technicien_externe  = models.CharField(max_length=150, blank=True,
                                               verbose_name='Nom technicien / structure externe')
    contact_externe         = models.CharField(max_length=100, blank=True,
                                               verbose_name='Contact externe')

    # ── Dates & délais ───────────────────────────────────────────────
    date_signalement  = models.DateTimeField(auto_now_add=True)
    date_prise_charge = models.DateTimeField(null=True, blank=True)
    date_resolution   = models.DateTimeField(null=True, blank=True)
    delai_resolution_h = models.DecimalField(max_digits=6, decimal_places=1,
                                              null=True, blank=True,
                                              verbose_name='Délai résolution (h)')

    # ── Solution & satisfaction ───────────────────────────────────────
    solution      = models.TextField(blank=True, verbose_name='Solution appliquée')
    satisfaction  = models.PositiveSmallIntegerField(null=True, blank=True,
                       verbose_name='Satisfaction client (1-5)')

    # ── Notifications ────────────────────────────────────────────────
    notif_ouverture_envoyee  = models.BooleanField(default=False,
                                                    verbose_name='Notification ouverture envoyée')
    notif_resolution_envoyee = models.BooleanField(default=False,
                                                    verbose_name='Notification résolution envoyée')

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

    def envoyer_notification_ouverture(self):
        """Envoie une notification SMS/email au client à l'ouverture du ticket."""
        if self.notif_ouverture_envoyee:
            return
        client = self.client
        message = (
            f"[QUANTIS CI] Votre incident {self.reference} a été enregistré. "
            f"Objet : {self.titre}. Nous traitons votre demande dans les plus brefs délais."
        )
        # Email
        if client.email_pro:
            try:
                from django.core.mail import send_mail
                from django.conf import settings as dj_settings
                send_mail(
                    subject=f"Ticket {self.reference} ouvert — QUANTIS CI TELECOM",
                    message=message,
                    from_email=getattr(dj_settings, 'DEFAULT_FROM_EMAIL', 'noreply@quantis-ci.com'),
                    recipient_list=[client.email_pro],
                    fail_silently=True,
                )
            except Exception:
                pass
        # SMS via Twilio / autre provider configuré dans settings
        try:
            from django.conf import settings as dj_settings
            sms_backend = getattr(dj_settings, 'SMS_BACKEND', None)
            if sms_backend and str(client.tel_principal):
                _envoyer_sms(str(client.tel_principal), message)
        except Exception:
            pass
        Incident.objects.filter(pk=self.pk).update(notif_ouverture_envoyee=True)


def _envoyer_sms(telephone: str, message: str):
    """
    Point d'extension SMS. Implémentez selon votre provider.
    Exemples : Twilio, Infobip, Africa's Talking, etc.
    """
    from django.conf import settings as dj_settings
    # Exemple Twilio :
    # from twilio.rest import Client as TwilioClient
    # client = TwilioClient(settings.TWILIO_SID, settings.TWILIO_TOKEN)
    # client.messages.create(to=telephone, from_=settings.TWILIO_FROM, body=message)
    pass


class CommentaireIncident(models.Model):
    """Journal des échanges internes sur un incident."""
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


class RapportEchange(models.Model):
    """Rapport formel des échanges liés à un incident (pour archivage / PDF)."""
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident    = models.OneToOneField(Incident, on_delete=models.CASCADE,
                                       related_name='rapport_echange')
    redacteur   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rapports_rediges')
    date_rapport = models.DateField()
    resume       = models.TextField(verbose_name='Résumé de l\'incident')
    chronologie  = models.TextField(verbose_name='Chronologie des échanges')
    cause_racine = models.TextField(blank=True, verbose_name='Cause racine identifiée')
    actions_correctives = models.TextField(blank=True)
    recommandations     = models.TextField(blank=True)
    valide      = models.BooleanField(default=False, verbose_name='Rapport validé')
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Rapport d\'échange incident'
        verbose_name_plural = 'Rapports d\'échanges incidents'

    def __str__(self):
        return f"Rapport — {self.incident.reference}"
