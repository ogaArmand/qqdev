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
    siege_gps_lat   = models.DecimalField(max_digits=11, decimal_places=8,
                                          null=True, blank=True, verbose_name='Latitude siège')
    siege_gps_lng   = models.DecimalField(max_digits=11, decimal_places=8,
                                          null=True, blank=True, verbose_name='Longitude siège')
    # Champ legacy pour compatibilité
    siege_gps       = models.CharField(max_length=80, blank=True,
                                       verbose_name='Coordonnées GPS siège (texte)')

    # ── Adresse postale (ARTCI) ──────────────────────────────────────
    boite_postale   = models.CharField(max_length=80, blank=True, verbose_name='Boîte postale')
    ville_postale   = models.CharField(max_length=100, blank=True)
    adresse_postale = models.TextField(blank=True, verbose_name='Adresse postale complète')

    # ── Site d'installation principal (legacy — voir SiteInstallation) ──
    install_ville    = models.CharField(max_length=100, blank=True, verbose_name="Ville d'installation")
    install_quartier = models.CharField(max_length=150, blank=True)
    install_adresse  = models.TextField(blank=True, verbose_name="Adresse du site d'installation")
    install_gps_lat  = models.DecimalField(max_digits=11, decimal_places=8,
                                           null=True, blank=True, verbose_name='Latitude site install.')
    install_gps_lng  = models.DecimalField(max_digits=11, decimal_places=8,
                                           null=True, blank=True, verbose_name='Longitude site install.')
    install_gps      = models.CharField(max_length=80, blank=True,
                                        verbose_name="GPS site d'installation (texte)")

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
        # Synchroniser le champ texte GPS depuis lat/lng
        if self.siege_gps_lat and self.siege_gps_lng:
            self.siege_gps = f"{self.siege_gps_lat},{self.siege_gps_lng}"
        if self.install_gps_lat and self.install_gps_lng:
            self.install_gps = f"{self.install_gps_lat},{self.install_gps_lng}"
        super().save(*args, **kwargs)

    @property
    def nom_representant(self):
        return f"{self.rep_prenom} {self.rep_nom}".strip()

    @property
    def contrat_actif(self):
        return self.contrats.filter(statut='actif').first()

    @property
    def siege_gps_coords(self):
        """Retourne (lat, lng) si disponibles."""
        if self.siege_gps_lat and self.siege_gps_lng:
            return float(self.siege_gps_lat), float(self.siege_gps_lng)
        if self.siege_gps:
            parts = self.siege_gps.replace(' ', '').split(',')
            if len(parts) == 2:
                try:
                    return float(parts[0]), float(parts[1])
                except ValueError:
                    pass
        return None, None

    @property
    def install_gps_coords(self):
        """Retourne (lat, lng) si disponibles."""
        if self.install_gps_lat and self.install_gps_lng:
            return float(self.install_gps_lat), float(self.install_gps_lng)
        if self.install_gps:
            parts = self.install_gps.replace(' ', '').split(',')
            if len(parts) == 2:
                try:
                    return float(parts[0]), float(parts[1])
                except ValueError:
                    pass
        return None, None


class SiteInstallation(models.Model):
    """
    Site d'installation — un client peut avoir plusieurs sites.
    Remplace les champs install_* de la fiche client pour les nouveaux sites.
    """
    ACTIF    = 'actif'
    INACTIF  = 'inactif'
    STATUT_CHOICES = [
        (ACTIF,   'Actif'),
        (INACTIF, 'Inactif'),
    ]

    id        = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client    = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='sites')
    nom       = models.CharField(max_length=150, verbose_name='Nom du site', default='Site principal')
    ville     = models.CharField(max_length=100)
    quartier  = models.CharField(max_length=150, blank=True)
    adresse   = models.TextField(blank=True)
    gps_lat   = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    gps_lng   = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    gps       = models.CharField(max_length=80, blank=True, verbose_name='GPS (texte)')
    statut    = models.CharField(max_length=10, choices=STATUT_CHOICES, default=ACTIF)
    principal = models.BooleanField(default=False, verbose_name='Site principal')
    notes     = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = "Site d'installation"
        verbose_name_plural = "Sites d'installation"
        ordering            = ['-principal', 'nom']

    def __str__(self):
        return f"{self.nom} — {self.client.raison_sociale}"

    def save(self, *args, **kwargs):
        if self.gps_lat and self.gps_lng:
            self.gps = f"{self.gps_lat},{self.gps_lng}"
        super().save(*args, **kwargs)

    @property
    def gps_coords(self):
        if self.gps_lat and self.gps_lng:
            return float(self.gps_lat), float(self.gps_lng)
        if self.gps:
            parts = self.gps.replace(' ', '').split(',')
            if len(parts) == 2:
                try:
                    return float(parts[0]), float(parts[1])
                except ValueError:
                    pass
        return None, None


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
        # ── CORRECTION BUG : s'assurer que date_debut est bien un objet date ──
        if isinstance(self.date_debut, str) and self.date_debut:
            self.date_debut = parse_date(self.date_debut)
        if isinstance(self.date_fin, str) and self.date_fin:
            self.date_fin = parse_date(self.date_fin)

        # Calculer date_fin seulement si date_debut est un objet date valide
        if self.date_debut and not self.date_fin and self.duree_mois:
            if isinstance(self.date_debut, date):
                self.date_fin = self.date_debut + relativedelta(months=int(self.duree_mois)) - relativedelta(days=1)

        if not self.reference:
            count = ContratClient.objects.count() + 1
            self.reference = f"CTR-{date.today().year}-{count:04d}"

        if not self.prochaine_facture and self.date_debut and isinstance(self.date_debut, date):
            self.prochaine_facture = self._calc_prochaine_date(self.date_debut)

        super().save(*args, **kwargs)

        # Mettre à jour le statut du client si le contrat est actif
        if self.statut == self.ACTIF and self.client.statut == Client.PROSPECT:
            Client.objects.filter(pk=self.client_id).update(statut=Client.ACTIF)

    @property
    def montant_ttc(self):
        from decimal import Decimal
        return self.montant_ht * (1 + self.tva_taux / Decimal('100'))

    @property
    def montant_periode(self):
        """Montant réel facturé selon la fréquence."""
        return self.montant_ht * self.FREQ_MONTHS.get(self.frequence_facturation, 1)

    @property
    def montant_periode_ttc(self):
        from decimal import Decimal
        return self.montant_periode * (1 + self.tva_taux / Decimal('100'))

    def _calc_prochaine_date(self, depuis: date) -> date:
        mois    = self.FREQ_MONTHS.get(self.frequence_facturation, 1)
        suivant = depuis + relativedelta(months=int(mois))
        if self.jour_facturation == 0:
            return (suivant.replace(day=1) + relativedelta(months=1)) - relativedelta(days=1)
        try:
            return suivant.replace(day=int(self.jour_facturation))
        except ValueError:
            return (suivant.replace(day=1) + relativedelta(months=1)) - relativedelta(days=1)

    def avancer_cycle(self):
        self.derniere_facture  = date.today()
        self.prochaine_facture = self._calc_prochaine_date(self.derniere_facture)
        self.save(update_fields=['derniere_facture', 'prochaine_facture', 'updated_at'])

    def libelle_periode(self) -> str:
        mois  = self.FREQ_MONTHS.get(self.frequence_facturation, 1)
        today = date.today()
        noms  = ['Janvier','Février','Mars','Avril','Mai','Juin',
                 'Juillet','Août','Septembre','Octobre','Novembre','Décembre']
        if mois == 1:
            return f"{noms[today.month - 1]} {today.year}"
        # CORRECTION : calculer la date de fin correctement (date réelle, pas relativedelta)
        fin = today + relativedelta(months=int(mois)) - relativedelta(days=1)
        return f"{noms[today.month - 1]} – {noms[fin.month - 1]} {fin.year}"


class AvenantContrat(models.Model):
    """Avenant à un contrat existant."""
    STATUT_CHOICES = [
        ('en_cours',  'En cours de rédaction'),
        ('signe',     'Signé'),
        ('annule',    'Annulé'),
    ]

    id        = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contrat   = models.ForeignKey(ContratClient, on_delete=models.CASCADE, related_name='avenants')
    reference = models.CharField(max_length=30, unique=True, editable=False)
    titre     = models.CharField(max_length=200)
    description = models.TextField()
    # Modifications apportées
    nouveau_montant_ht  = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    nouvelle_duree_mois = models.PositiveSmallIntegerField(null=True, blank=True)
    nouvelle_offre_nom  = models.CharField(max_length=100, blank=True)
    date_effet = models.DateField(verbose_name="Date d'entrée en vigueur")
    statut     = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_cours')
    document   = models.FileField(upload_to='avenants/', null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='avenants_crees')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Avenant contrat'
        verbose_name_plural = 'Avenants contrats'
        ordering            = ['-created_at']

    def __str__(self):
        return f"{self.reference} — {self.titre}"

    def save(self, *args, **kwargs):
        if not self.reference:
            count = AvenantContrat.objects.count() + 1
            self.reference = f"AVN-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)

    def appliquer(self):
        """Applique les modifications de l'avenant au contrat."""
        contrat = self.contrat
        if self.nouveau_montant_ht:
            contrat.montant_ht = self.nouveau_montant_ht
        if self.nouvelle_duree_mois:
            contrat.duree_mois = self.nouvelle_duree_mois
        if self.nouvelle_offre_nom:
            contrat.offre_nom = self.nouvelle_offre_nom
        contrat.save(update_fields=['montant_ht', 'duree_mois', 'offre_nom', 'updated_at'])
        self.statut = 'signe'
        self.save(update_fields=['statut'])


class EchangeClient(models.Model):
    """
    CRM basique — suivi des échanges avec le client.
    Chaque échange peut être lié à un incident ou à une opportunité commerciale.
    """
    APPEL_ENTRANT  = 'appel_entrant'
    APPEL_SORTANT  = 'appel_sortant'
    EMAIL_ENTRANT  = 'email_entrant'
    EMAIL_SORTANT  = 'email_sortant'
    REUNION        = 'reunion'
    VISITE         = 'visite'
    SMS            = 'sms'
    AUTRE          = 'autre'
    TYPE_CHOICES = [
        (APPEL_ENTRANT,  'Appel entrant'),
        (APPEL_SORTANT,  'Appel sortant'),
        (EMAIL_ENTRANT,  'Email entrant'),
        (EMAIL_SORTANT,  'Email sortant'),
        (REUNION,        'Réunion'),
        (VISITE,         'Visite sur site'),
        (SMS,            'SMS'),
        (AUTRE,          'Autre'),
    ]

    POSITIF  = 'positif'
    NEUTRE   = 'neutre'
    NEGATIF  = 'negatif'
    RESULTAT_CHOICES = [
        (POSITIF, 'Positif'),
        (NEUTRE,  'Neutre'),
        (NEGATIF, 'Négatif'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client      = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='echanges')
    incident    = models.ForeignKey('incidents.Incident', on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name='echanges',
                                    verbose_name='Incident lié')
    type_echange = models.CharField(max_length=20, choices=TYPE_CHOICES, default=APPEL_ENTRANT)
    date_echange = models.DateTimeField()
    duree_min    = models.PositiveSmallIntegerField(null=True, blank=True,
                                                    verbose_name='Durée (minutes)')
    objet        = models.CharField(max_length=255, verbose_name='Objet / Sujet')
    compte_rendu = models.TextField(verbose_name='Compte rendu')
    resultat     = models.CharField(max_length=20, choices=RESULTAT_CHOICES, default=NEUTRE)
    actions_a_faire = models.TextField(blank=True, verbose_name='Actions à faire')
    date_suivi   = models.DateField(null=True, blank=True, verbose_name='Date de suivi prévu')
    interlocuteur = models.CharField(max_length=150, blank=True,
                                     verbose_name='Interlocuteur côté client')
    agent        = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='echanges_clients',
        verbose_name='Agent QUANTIS')
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Échange client'
        verbose_name_plural = 'Échanges clients'
        ordering            = ['-date_echange']

    def __str__(self):
        return f"{self.get_type_echange_display()} — {self.client.raison_sociale} — {self.objet[:50]}"
