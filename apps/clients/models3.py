"""
QUANTIS CI TELECOM — Module Clients
Identification conforme aux exigences ARTCI
"""
import uuid
from datetime import date
from dateutil.relativedelta import relativedelta
from django.db import models
from django.conf import settings
from django.utils.dateparse import parse_date
from phonenumber_field.modelfields import PhoneNumberField


class Client(models.Model):
    """Fiche client complète — exigences ARTCI."""

    ENTREPRISE  = 'entreprise'
    INSTITUTION = 'institution'
    PARTICULIER = 'particulier'
    TYPE_CHOICES = [
        (ENTREPRISE,  'Entreprise / Société'),
        (INSTITUTION, 'Institution Publique'),
        (PARTICULIER, 'Particulier'),
    ]

    ACTIF     = 'actif'
    SUSPENDU  = 'suspendu'
    RESILIER  = 'resilie'
    PROSPECT  = 'prospect'
    STATUT_CHOICES = [
        (ACTIF,    'Actif'),
        (SUSPENDU, 'Suspendu'),
        (RESILIER, 'Résilié'),
        (PROSPECT, 'Prospect'),
    ]

    # ── Identifiant ─────────────────────────────────────────────────
    id        = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=20, unique=True, editable=False,
                                 verbose_name='Référence client')
    type_client = models.CharField(max_length=20, choices=TYPE_CHOICES, default=ENTREPRISE)
    statut      = models.CharField(max_length=20, choices=STATUT_CHOICES, default=PROSPECT)

    # ── Identité juridique (ARTCI) ───────────────────────────────────
    raison_sociale = models.CharField(max_length=255, verbose_name='Raison sociale')
    rccm           = models.CharField(max_length=100, blank=True,
                                      verbose_name='RCCM (Registre du Commerce et du Crédit Mobilier)')
    ncc            = models.CharField(max_length=100, blank=True,
                                      verbose_name='NCC (N° Compte Contribuable DGI)')
    secteur_activite = models.CharField(max_length=100, blank=True)

    # ── Représentant légal (ARTCI) ───────────────────────────────────
    rep_nom         = models.CharField(max_length=100, verbose_name='Nom du représentant légal')
    rep_prenom      = models.CharField(max_length=100, verbose_name='Prénom(s) du représentant légal')
    rep_qualite     = models.CharField(max_length=100, blank=True, verbose_name='Qualité / Fonction')
    rep_piece_type  = models.CharField(max_length=50,  blank=True, verbose_name="Type de pièce d'identité")
    rep_piece_num   = models.CharField(max_length=80,  blank=True, verbose_name="N° pièce d'identité")
    rep_nationalite = models.CharField(max_length=60,  blank=True, default='Ivoirien(ne)')

    # ── Coordonnées (ARTCI) ──────────────────────────────────────────
    tel_principal  = PhoneNumberField(region='CI', verbose_name='Téléphone principal')
    tel_secondaire = PhoneNumberField(region='CI', blank=True, verbose_name='Téléphone secondaire')
    email_pro      = models.EmailField(verbose_name='Email professionnel')
    email_cc       = models.EmailField(blank=True, verbose_name='Email secondaire / CC')
    site_web       = models.URLField(blank=True)

    # ── Siège social (ARTCI) ─────────────────────────────────────────
    siege_pays      = models.CharField(max_length=60, default="Côte d'Ivoire")
    siege_ville     = models.CharField(max_length=100, verbose_name='Ville / Commune siège')
    siege_quartier  = models.CharField(max_length=150, blank=True)
    siege_rue       = models.CharField(max_length=200, blank=True)
    siege_immeuble  = models.CharField(max_length=200, blank=True)
    siege_gps       = models.CharField(max_length=80,  blank=True, verbose_name='Coordonnées GPS siège')

    # ── Adresse postale (ARTCI) ──────────────────────────────────────
    boite_postale   = models.CharField(max_length=80, blank=True, verbose_name='Boîte postale')
    ville_postale   = models.CharField(max_length=100, blank=True)
    adresse_postale = models.TextField(blank=True, verbose_name='Adresse postale complète')

    # ── Site d'installation ──────────────────────────────────────────
    install_ville    = models.CharField(max_length=100, blank=True, verbose_name="Ville d'installation")
    install_quartier = models.CharField(max_length=150, blank=True)
    install_adresse  = models.TextField(blank=True, verbose_name="Adresse du site d'installation")
    install_gps      = models.CharField(max_length=80, blank=True, verbose_name="GPS site d'installation")

    # ── Suivi commercial ─────────────────────────────────────────────
    commercial = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='clients_portefeuille',
        limit_choices_to={'role': 'commercial'},
    )
    notes   = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='clients_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Client'
        verbose_name_plural = 'Clients'
        ordering            = ['raison_sociale']

    def __str__(self):
        return f"{self.reference} — {self.raison_sociale}"

    def save(self, *args, **kwargs):
        if not self.reference:
            count = Client.objects.count() + 1
            self.reference = f"CLI-{count:04d}"
        super().save(*args, **kwargs)

    @property
    def nom_representant(self):
        return f"{self.rep_prenom} {self.rep_nom}".strip()

    @property
    def contrat_actif(self):
        return self.contrats.filter(statut='actif').first()


class EquipementClient(models.Model):
    """Équipements déployés chez un client — requis ARTCI."""

    MODEM_CHOICES = [
        ('idirect_x7',       'iDirect X7'),
        ('idirect_evo',      'iDirect Evolution e8350'),
        ('hughes_ht2000w',   'Hughes HT2000W'),
        ('hughes_ht1000',    'Hughes HT1000'),
        ('comtech_ef',       'Comtech EF Data'),
        ('skywan',           'SkyWAN iSky'),
        ('gilat_skyedge',    'Gilat SkyEdge'),
        ('starlink_gen2',    'Starlink Terminal Gen 2'),
        ('starlink_gen3',    'Starlink Terminal Gen 3 (Flat HP)'),
        ('autre',            'Autre'),
    ]

    BANDE_CHOICES = [
        ('ku',  'Ku-band'),
        ('ka',  'Ka-band'),
        ('c',   'C-band'),
        ('leo', 'LEO (Starlink)'),
    ]

    SATELLITE_CHOICES = [
        ('intelsat_is37e', 'Intelsat IS-37e'),
        ('intelsat_is33e', 'Intelsat IS-33e'),
        ('eutelsat_w3c',   'Eutelsat W3C'),
        ('ses5',           'SES-5'),
        ('starlink',       'Starlink (LEO)'),
        ('autre',          'Autre'),
    ]

    IP_TYPE_CHOICES = [
        ('dynamique',         'Dynamique'),
        ('statique_dediee',   'Statique dédiée'),
        ('statique_partagee', 'Statique partagée'),
    ]

    id     = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.OneToOneField(Client, on_delete=models.CASCADE,
                                  related_name='equipement')

    # ── Modem (ARTCI) ────────────────────────────────────────────────
    modem_type      = models.CharField(max_length=30, choices=MODEM_CHOICES, blank=True)
    modem_autre     = models.CharField(max_length=150, blank=True)
    modem_modele    = models.CharField(max_length=150, blank=True)
    modem_serial    = models.CharField(max_length=100, blank=True, verbose_name='N° de série modem')
    modem_mac       = models.CharField(max_length=50, blank=True, verbose_name='Adresse MAC')
    bande_frequence = models.CharField(max_length=10, choices=BANDE_CHOICES, blank=True)
    satellite       = models.CharField(max_length=30, choices=SATELLITE_CHOICES, blank=True)

    # ── Antenne ──────────────────────────────────────────────────────
    antenne_type   = models.CharField(max_length=100, blank=True)
    antenne_serial = models.CharField(max_length=100, blank=True)

    # ── Paramètres réseau ────────────────────────────────────────────
    debit_dl   = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True,
                                     verbose_name='Débit descendant (Mbps)')
    debit_ul   = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True,
                                     verbose_name='Débit montant (Mbps)')
    ip_publique = models.GenericIPAddressField(null=True, blank=True, verbose_name='Adresse IP publique')
    ip_type     = models.CharField(max_length=25, choices=IP_TYPE_CHOICES, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Équipement client'
        verbose_name_plural = 'Équipements clients'

    def __str__(self):
        return f"Équipement — {self.client.raison_sociale}"

    def get_modem_display_label(self):
        if self.modem_type == 'autre':
            return self.modem_autre
        return dict(self.MODEM_CHOICES).get(self.modem_type, self.modem_type)


class AutreEquipement(models.Model):
    """Ligne d'équipement supplémentaire (Routeur, Switch, UPS…)"""
    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    equipement_client = models.ForeignKey(EquipementClient, on_delete=models.CASCADE,
                                          related_name='autres_equipements')
    designation = models.CharField(max_length=200, verbose_name='Désignation')
    marque      = models.CharField(max_length=100, blank=True)
    modele      = models.CharField(max_length=100, blank=True)
    numero_serie= models.CharField(max_length=100, blank=True)
    ordre       = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['ordre', 'id']

    def __str__(self):
        return self.designation


class ContratClient(models.Model):
    """Contrat d'abonnement avec configuration facturation automatique."""

    DRAFT      = 'draft'
    ACTIF      = 'actif'
    SUSPENDU   = 'suspendu'
    RESILIER   = 'resilie'
    STATUT_CHOICES = [
        (DRAFT,    'Brouillon'),
        (ACTIF,    'Actif'),
        (SUSPENDU, 'Suspendu'),
        (RESILIER, 'Résilié'),
    ]

    MENSUEL    = 'mensuel'
    BIMENSUEL  = 'bimensuel'
    TRIMESTRIEL= 'trimestriel'
    SEMESTRIEL = 'semestriel'
    ANNUEL     = 'annuel'
    FREQ_CHOICES = [
        (MENSUEL,     'Mensuel'),
        (BIMENSUEL,   'Bimensuel (2 mois)'),
        (TRIMESTRIEL, 'Trimestriel (3 mois)'),
        (SEMESTRIEL,  'Semestriel (6 mois)'),
        (ANNUEL,      'Annuel (12 mois)'),
    ]

    FREQ_MONTHS = {
        MENSUEL: 1, BIMENSUEL: 2, TRIMESTRIEL: 3,
        SEMESTRIEL: 6, ANNUEL: 12,
    }

    PAIEMENT_CHOICES = [
        ('virement',      'Virement bancaire'),
        ('cheque',        'Chèque'),
        ('mobile_money',  'Mobile Money'),
        ('wave',          'Wave'),
        ('especes',       'Espèces'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=20, unique=True, editable=False)
    client      = models.ForeignKey(Client, on_delete=models.PROTECT, related_name='contrats')
    offre       = models.ForeignKey('offres.Offre', on_delete=models.PROTECT,
                                    related_name='contrats', null=True, blank=True)
    offre_nom   = models.CharField(max_length=100, verbose_name='Nom de l\'offre souscrite')
    montant_ht  = models.DecimalField(max_digits=14, decimal_places=2,
                                      verbose_name='Montant HT mensuel de base')
    tva_taux    = models.DecimalField(max_digits=5, decimal_places=2, default=18)
    statut      = models.CharField(max_length=20, choices=STATUT_CHOICES, default=DRAFT)
    date_debut  = models.DateField(verbose_name='Date de début')
    date_fin    = models.DateField(null=True, blank=True, verbose_name='Date de fin')
    duree_mois  = models.PositiveSmallIntegerField(default=12, verbose_name='Durée (mois)')

    # ── Facturation automatique ──────────────────────────────────────
    frequence_facturation = models.CharField(
        max_length=20, choices=FREQ_CHOICES, default=MENSUEL)
    jour_facturation      = models.PositiveSmallIntegerField(
        default=1, help_text='Jour du mois (0 = dernier jour)')
    mode_paiement         = models.CharField(max_length=20, choices=PAIEMENT_CHOICES, default='virement')
    delai_paiement_jours  = models.PositiveSmallIntegerField(default=30)
    envoi_email_auto      = models.BooleanField(default=True)
    comptabilisation_auto = models.BooleanField(default=True)

    # ── Suivi génération ─────────────────────────────────────────────
    derniere_facture      = models.DateField(null=True, blank=True)
    prochaine_facture     = models.DateField(null=True, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='contrats_crees')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Contrat client'
        verbose_name_plural = 'Contrats clients'
        ordering            = ['-created_at']

    def __str__(self):
        return f"{self.reference} — {self.client.raison_sociale} ({self.get_frequence_facturation_display()})"

    def save(self, *args, **kwargs):
        if isinstance(self.date_debut, str):
            self.date_debut = parse_date(self.date_debut)
        if isinstance(self.date_fin, str):
            self.date_fin = parse_date(self.date_fin)

        if self.date_debut and not self.date_fin and self.duree_mois:
            self.date_fin = self.date_debut + relativedelta(months=self.duree_mois) - relativedelta(days=1)

        if not self.reference:
            count = ContratClient.objects.count() + 1
            self.reference = f"CTR-{date.today().year}-{count:04d}"
        if not self.prochaine_facture and self.date_debut:
            self.prochaine_facture = self._calc_prochaine_date(self.date_debut)
        super().save(*args, **kwargs)

    @property
    def montant_ttc(self):
        from decimal import Decimal
        return self.montant_ht * (1 + self.tva_taux / 100)

    @property
    def montant_periode(self):
        """Montant réel facturé selon la fréquence."""
        return self.montant_ht * self.FREQ_MONTHS[self.frequence_facturation]

    @property
    def montant_periode_ttc(self):
        from decimal import Decimal
        return self.montant_periode * (1 + self.tva_taux / 100)

    def _calc_prochaine_date(self, depuis: date) -> date:
        mois  = self.FREQ_MONTHS[self.frequence_facturation]
        suivant = depuis + relativedelta(months=mois)
        if self.jour_facturation == 0:
            return (suivant.replace(day=1) + relativedelta(months=1)) - relativedelta(days=1)
        try:
            return suivant.replace(day=self.jour_facturation)
        except ValueError:
            return (suivant.replace(day=1) + relativedelta(months=1)) - relativedelta(days=1)

    def avancer_cycle(self):
        self.derniere_facture  = date.today()
        self.prochaine_facture = self._calc_prochaine_date(self.derniere_facture)
        self.save(update_fields=['derniere_facture', 'prochaine_facture', 'updated_at'])

    def libelle_periode(self) -> str:
        mois = self.FREQ_MONTHS[self.frequence_facturation]
        today = date.today()
        noms  = ['Janvier','Février','Mars','Avril','Mai','Juin',
                 'Juillet','Août','Septembre','Octobre','Novembre','Décembre']
        if mois == 1:
            return f"{noms[today.month-1]} {today.year}"
        fin = today + relativedelta(months=mois) - relativedelta(days=1)
        return f"{noms[today.month-1]} – {noms[fin.month-1]} {fin.year}"
