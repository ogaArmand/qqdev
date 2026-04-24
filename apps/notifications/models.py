import uuid
from django.db import models
from django.conf import settings


class Notification(models.Model):
    INFO     = 'info'
    SUCCES   = 'succes'
    WARNING  = 'warning'
    DANGER   = 'danger'
    TYPE_CHOICES = [(INFO,'Info'),(SUCCES,'Succès'),(WARNING,'Avertissement'),(DANGER,'Critique')]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    destinataire= models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                     related_name='notifications')
    type_notif  = models.CharField(max_length=10, choices=TYPE_CHOICES, default=INFO)
    titre       = models.CharField(max_length=200)
    message     = models.TextField()
    lien        = models.CharField(max_length=300, blank=True)
    lue         = models.BooleanField(default=False)
    envoye      = models.BooleanField(default=False)
    actif       = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering     = ['-created_at']
        verbose_name = 'Notification'

    def __str__(self): return f"{self.titre} → {self.destinataire}"

    def envoyer(self):
        self.envoye = True
        self.save(update_fields=['envoye'])


def notifier(destinataire, titre, message, type_notif='info', lien=''):
    return Notification.objects.create(
        destinataire=destinataire, titre=titre, message=message,
        type_notif=type_notif, lien=lien,
    )
