"""
Commande Django : initialisation comptabilité QUANTIS CI TELECOM
Usage : python manage.py init_comptabilite [--annee 2025]

Crée :
  - Exercice comptable de l'année
  - 12 périodes mensuelles
  - Journaux (Vente, Achat, Banque, Caisse, OD, Paie)
  - Plan de comptes OHADA simplifié (opérateur télécom Côte d'Ivoire)
"""
from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = 'Initialise l\'exercice comptable, les journaux et le plan de comptes OHADA'

    def add_arguments(self, parser):
        parser.add_argument('--annee', type=int, default=date.today().year,
                            help='Année de l\'exercice (défaut: année courante)')
        parser.add_argument('--force', action='store_true',
                            help='Réinitialiser même si les données existent déjà')

    def handle(self, *args, **options):
        annee = options['annee']
        force = options['force']

        self.stdout.write(self.style.MIGRATE_HEADING(
            f'\n=== Initialisation comptabilité QUANTIS CI TELECOM — {annee} ===\n'
        ))

        with transaction.atomic():
            exercice = self._creer_exercice(annee, force)
            self._creer_periodes(exercice, annee, force)
            self._creer_journaux(force)
            self._creer_plan_comptes(force)

        self.stdout.write(self.style.SUCCESS(
            f'\n✓ Initialisation terminée. Vous pouvez maintenant saisir des écritures.'
        ))
        self.stdout.write(
            '  → Admin Django : /admin/finance/ pour gérer les comptes et journaux'
        )

    def _creer_exercice(self, annee, force):
        from apps.finance.models import ExerciceComptable
        code = str(annee)
        if ExerciceComptable.objects.filter(code=code).exists() and not force:
            ex = ExerciceComptable.objects.get(code=code)
            self.stdout.write(f'  Exercice {annee} : déjà existant ({ex.nom})')
            return ex

        ex, created = ExerciceComptable.objects.update_or_create(
            code=code,
            defaults={
                'nom':        f'Exercice {annee}',
                'date_debut': date(annee, 1, 1),
                'date_fin':   date(annee, 12, 31),
                'statut':     'ouvert',
                'actif':      True,
            }
        )
        self.stdout.write(
            self.style.SUCCESS(f'  ✓ Exercice {annee} {"créé" if created else "mis à jour"}')
        )
        return ex

    def _creer_periodes(self, exercice, annee, force):
        from apps.finance.models import PeriodeComptable
        import calendar

        MOIS = ['Janvier','Février','Mars','Avril','Mai','Juin',
                'Juillet','Août','Septembre','Octobre','Novembre','Décembre']

        today = date.today()
        nb = 0
        for mois in range(1, 13):
            code = f"{annee}-{mois:02d}"
            if PeriodeComptable.objects.filter(code=code, exercice=exercice).exists() and not force:
                continue
            _, dernier_jour = calendar.monthrange(annee, mois)
            # Période ouverte si c'est le mois courant ou passé, draft si futur
            statut = 'ouvert' if (annee < today.year or (annee == today.year and mois <= today.month)) else 'draft'
            PeriodeComptable.objects.update_or_create(
                code=code, exercice=exercice,
                defaults={
                    'nom':        f"{MOIS[mois-1]} {annee}",
                    'date_debut': date(annee, mois, 1),
                    'date_fin':   date(annee, mois, dernier_jour),
                    'mois':       mois,
                    'annee':      annee,
                    'statut':     statut,
                    'actif':      True,
                }
            )
            nb += 1
        self.stdout.write(self.style.SUCCESS(f'  ✓ {nb} période(s) mensuelle(s) créée(s)'))

    def _creer_journaux(self, force):
        from apps.finance.models import Journal
        journaux = [
            ('VTE', 'Journal des ventes / Abonnements',  'vente',  'FAC'),
            ('ACH', 'Journal des achats',                'achat',  'ACH'),
            ('BNQ', 'Journal de banque',                 'banque', 'BNQ'),
            ('CAI', 'Journal de caisse',                 'caisse', 'CAI'),
            ('OD',  'Journal des opérations diverses',   'od',     'OD'),
            ('PAI', 'Journal de paie',                   'paie',   'PAI'),
        ]
        nb = 0
        for code, nom, type_j, prefixe in journaux:
            if Journal.objects.filter(code=code).exists() and not force:
                continue
            Journal.objects.update_or_create(
                code=code,
                defaults={'nom': nom, 'type_journal': type_j,
                          'prefixe_sequence': prefixe, 'actif': True}
            )
            nb += 1
        self.stdout.write(self.style.SUCCESS(f'  ✓ {nb} journal/journaux créé(s)'))

    def _creer_plan_comptes(self, force):
        from apps.finance.models import Compte
        # Plan de comptes OHADA — opérateur télécom / satellite Côte d'Ivoire
        # Format : (numero, nom, type_compte, solde_normal, autorise_tiers)
        comptes = [
            # ── CLASSE 1 : Capitaux ──────────────────────────────────────
            ('101000', 'Capital social',                           'capitaux', 'credit', False),
            ('106000', 'Réserves',                                 'capitaux', 'credit', False),
            ('120000', 'Résultat net de l\'exercice',              'capitaux', 'credit', False),

            # ── CLASSE 2 : Actifs immobilisés ────────────────────────────
            ('218100', 'Matériel informatique et équipements',     'actif',    'debit',  False),
            ('218200', 'Antennes et équipements satellite',        'actif',    'debit',  False),
            ('218300', 'Mobilier et agencements',                  'actif',    'debit',  False),
            ('280000', 'Amortissements équipements',               'actif',    'credit', False),

            # ── CLASSE 3 : Stocks ─────────────────────────────────────────
            ('370000', 'Stock équipements clients (modems, antennes)', 'actif', 'debit', False),

            # ── CLASSE 4 : Tiers ─────────────────────────────────────────
            ('401000', 'Fournisseurs',                             'tiers',    'credit', True),
            ('401100', 'Fournisseurs équipements satellite',       'tiers',    'credit', True),
            ('401200', 'Fournisseurs services & maintenance',      'tiers',    'credit', True),
            ('404000', 'Fournisseurs d\'immobilisations',          'tiers',    'credit', True),
            ('411000', 'Clients abonnés',                          'tiers',    'debit',  True),
            ('411100', 'Clients VSAT Standard',                    'tiers',    'debit',  True),
            ('411200', 'Clients VSAT Pro',                         'tiers',    'debit',  True),
            ('411300', 'Clients Starlink Entreprise',              'tiers',    'debit',  True),
            ('419000', 'Clients — avances reçues',                 'tiers',    'credit', True),
            ('421000', 'Personnel — rémunérations dues',           'paie',     'credit', True),
            ('431000', 'CNPS — Cotisations sociales',              'fiscal',   'credit', False),
            ('441000', 'État — Impôts et taxes',                   'fiscal',   'credit', False),
            ('443000', 'État — TVA collectée',                     'fiscal',   'credit', False),
            ('445000', 'État — TVA déductible',                    'fiscal',   'debit',  False),
            ('447000', 'État — Autres impôts et taxes',            'fiscal',   'credit', False),

            # ── CLASSE 5 : Trésorerie ─────────────────────────────────────
            ('521000', 'Banque principale — Compte courant',       'tresorerie', 'debit', False),
            ('521100', 'Banque — Compte épargne',                  'tresorerie', 'debit', False),
            ('571000', 'Caisse principale',                        'tresorerie', 'debit', False),
            ('575000', 'Mobile Money — Orange Money',              'tresorerie', 'debit', False),
            ('575100', 'Mobile Money — Wave',                      'tresorerie', 'debit', False),
            ('575200', 'Mobile Money — MTN MoMo',                  'tresorerie', 'debit', False),

            # ── CLASSE 6 : Charges ────────────────────────────────────────
            ('601000', 'Achats équipements et fournitures',        'charge',   'debit',  False),
            ('606000', 'Achats de services et fournitures',        'charge',   'debit',  False),
            ('611000', 'Loyers et charges locatives',              'charge',   'debit',  False),
            ('612000', 'Redevances et locations',                  'charge',   'debit',  False),
            ('614000', 'Primes d\'assurance',                      'charge',   'debit',  False),
            ('616000', 'Études, recherches et documentation',      'charge',   'debit',  False),
            ('621000', 'Personnel externe / Prestataires',         'charge',   'debit',  False),
            ('622000', 'Rémunérations d\'intermédiaires',          'charge',   'debit',  False),
            ('623000', 'Publicité, publications, relations publiques', 'charge', 'debit', False),
            ('624000', 'Transports et déplacements',               'charge',   'debit',  False),
            ('625000', 'Frais de télécommunications',              'charge',   'debit',  False),
            ('626000', 'Frais bancaires et financiers',            'charge',   'debit',  False),
            ('627000', 'Frais de maintenance et SAV',              'charge',   'debit',  False),
            ('631000', 'Rémunérations du personnel',               'paie',     'debit',  False),
            ('632000', 'Charges sociales patronales — CNPS',       'paie',     'debit',  False),
            ('641000', 'Impôts et taxes directs',                  'fiscal',   'debit',  False),
            ('651000', 'Pertes sur créances irrécouvrables',       'charge',   'debit',  False),
            ('671000', 'Charges exceptionnelles',                  'charge',   'debit',  False),
            ('681000', 'Dotations aux amortissements',             'charge',   'debit',  False),

            # ── CLASSE 7 : Produits ───────────────────────────────────────
            ('701000', 'Abonnements satellite VSAT',               'produit',  'credit', False),
            ('701100', 'Abonnements VSAT Standard',                'produit',  'credit', False),
            ('701200', 'Abonnements VSAT Pro',                     'produit',  'credit', False),
            ('701300', 'Abonnements Starlink Entreprise',          'produit',  'credit', False),
            ('706000', 'Prestations de services',                  'produit',  'credit', False),
            ('706100', 'Frais d\'installation et mise en service', 'produit',  'credit', False),
            ('706200', 'Maintenance et support technique',         'produit',  'credit', False),
            ('706300', 'Formation et assistance',                  'produit',  'credit', False),
            ('707000', 'Ventes d\'équipements',                    'produit',  'credit', False),
            ('771000', 'Produits financiers',                      'produit',  'credit', False),
            ('781000', 'Reprises sur amortissements',              'produit',  'credit', False),
        ]

        nb = 0
        for numero, nom, type_c, solde, tiers in comptes:
            if Compte.objects.filter(numero=numero).exists() and not force:
                continue
            Compte.objects.update_or_create(
                numero=numero,
                defaults={
                    'nom':           nom,
                    'type_compte':   type_c,
                    'solde_normal':  solde,
                    'autorise_tiers': tiers,
                    'actif':         True,
                }
            )
            nb += 1
        self.stdout.write(self.style.SUCCESS(
            f'  ✓ {nb} compte(s) OHADA créé(s) ({len(comptes)} au total dans le plan)'
        ))
