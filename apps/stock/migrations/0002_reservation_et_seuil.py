"""
Migration — QUANTIS CI TELECOM
Ajoute ReservationEquipement et quantite_min_commande sur CategorieEquipement.
"""
import uuid
import django.db.models.deletion
import django.conf
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('stock', '0001_initial'),
        ('operations', '0001_initial'),
        ('clients', '0001_initial'),
        migrations.swappable_dependency(django.conf.settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Nouveau champ sur CategorieEquipement
        migrations.AddField(
            model_name='categorieequipement',
            name='quantite_min_commande',
            field=models.PositiveIntegerField(
                default=5, verbose_name='Quantité minimale à commander'),
        ),

        # Nouveau modèle ReservationEquipement
        migrations.CreateModel(
            name='ReservationEquipement',
            fields=[
                ('id', models.UUIDField(
                    primary_key=True, default=uuid.uuid4, editable=False)),
                ('statut', models.CharField(
                    max_length=20, default='en_attente',
                    choices=[
                        ('en_attente', 'En attente de confirmation'),
                        ('confirmee',  'Confirmée'),
                        ('consommee',  'Consommée — sortie de stock effectuée'),
                        ('annulee',    'Annulée'),
                    ])),
                ('date_reservation',  models.DateField(auto_now_add=True)),
                ('date_utilisation',  models.DateField(null=True, blank=True)),
                ('notes',             models.TextField(blank=True)),
                ('created_at',        models.DateTimeField(auto_now_add=True)),
                ('equipement', models.ForeignKey(
                    to='stock.Equipement',
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='reservations')),
                ('installation', models.ForeignKey(
                    to='operations.Installation',
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='reservations_equipements')),
                ('client', models.ForeignKey(
                    to='clients.Client',
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='reservations_equipements')),
                ('cree_par', models.ForeignKey(
                    to=django.conf.settings.AUTH_USER_MODEL,
                    on_delete=django.db.models.deletion.SET_NULL,
                    null=True, blank=True,
                    related_name='reservations_creees')),
            ],
            options={
                'verbose_name':        'Réservation équipement',
                'verbose_name_plural': 'Réservations équipements',
                'ordering':            ['-created_at'],
            },
        ),
    ]
