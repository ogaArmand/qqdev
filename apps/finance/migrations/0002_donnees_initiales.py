"""
Migration données initiales QUANTIS CI TELECOM
Plan comptable OHADA + Journaux + Exercice 2026 + Catégories dépenses
"""
from django.db import migrations
from datetime import date
import calendar


COMPTES = [
    ('211',    'Terrains',                             'actif',      'debit',  False, False),
    ('232',    'Équipements et matériels',              'actif',      'debit',  False, False),
    ('232100', 'Antennes VSAT',                        'actif',      'debit',  False, False),
    ('232200', 'Modems satellite',                     'actif',      'debit',  False, False),
    ('232300', 'Terminaux Starlink',                   'actif',      'debit',  False, False),
    ('310',    'Stocks équipements',                   'actif',      'debit',  False, False),
    ('411',    'Clients — Abonnés',                    'tiers',      'debit',  True,  True),
    ('401',    'Fournisseurs',                         'tiers',      'credit', True,  True),
    ('441',    'État — TVA collectée',                 'fiscal',     'credit', False, False),
    ('442',    'État — TVA déductible',                'fiscal',     'debit',  False, False),
    ('521',    'Banque principale — SGBCI',            'tresorerie', 'debit',  False, False),
    ('530',    'Caisse',                               'tresorerie', 'debit',  False, False),
    ('580',    'Mobile Money / Wave',                  'tresorerie', 'debit',  False, False),
    ('101',    'Capital social',                       'capitaux',   'credit', False, False),
    ('701',    'Abonnements VSAT Standard',            'produit',    'credit', False, False),
    ('702',    'Abonnements VSAT Pro',                 'produit',    'credit', False, False),
    ('703',    'Abonnements Starlink Entreprise',      'produit',    'credit', False, False),
    ('705',    "Frais d'installation",                 'produit',    'credit', False, False),
    ('601',    'Capacité satellite — Intelsat',        'charge',     'debit',  False, False),
    ('603',    'Abonnement Starlink / SpaceX',         'charge',     'debit',  False, False),
    ('611',    'Loyers et charges locatives',          'charge',     'debit',  False, False),
    ('618',    'Frais télécommunications',             'charge',     'debit',  False, False),
    ('621',    'Rémunérations personnel',              'paie',       'debit',  False, False),
    ('681',    'Dotations amortissements',             'charge',     'debit',  False, False),
]

JOURNAUX = [
    ('VT',  'Journal des ventes / Abonnements', 'vente',  'VT-'),
    ('AC',  'Journal des achats',               'achat',  'AC-'),
    ('OD',  'Journal opérations diverses',      'od',     'OD-'),
    ('BQ',  'Banque SGBCI',                     'banque', 'BQ-'),
    ('CA',  'Caisse',                           'caisse', 'CA-'),
    ('MM',  'Mobile Money / Wave',              'banque', 'MM-'),
    ('PA',  'Journal de paie',                  'paie',   'PA-'),
]

CATEGORIES_DEPENSES = [
    ('Capacité Satellite',      '#7D1128', 1),
    ('Équipements & Matériels', '#0a0f2e', 2),
    ('Frais de Personnel',      '#1a2448', 3),
    ('Loyers & Charges',        '#4a5278', 4),
    ('Transport & Logistique',  '#2e3555', 5),
    ('Télécommunications',      '#3a8de8', 6),
    ('Entretien & Réparations', '#e8933a', 7),
    ('Impôts & Taxes',          '#e84040', 8),
    ('Frais Divers',            '#8b92b4', 9),
]


def create_donnees(apps, schema_editor):
    Compte            = apps.get_model('finance', 'Compte')
    Journal           = apps.get_model('finance', 'Journal')
    ExerciceComptable = apps.get_model('finance', 'ExerciceComptable')
    PeriodeComptable  = apps.get_model('finance', 'PeriodeComptable')
    CategorieDépense  = apps.get_model('finance', 'CategorieDépense')

    for numero, nom, tc, sn, at, aa in COMPTES:
        Compte.objects.get_or_create(numero=numero, defaults={
            'nom': nom, 'type_compte': tc, 'solde_normal': sn,
            'autorise_tiers': at, 'autorise_auxiliaire': aa, 'actif': True,
        })

    for code, nom, tp, prefix in JOURNAUX:
        Journal.objects.get_or_create(code=code, defaults={
            'nom': nom, 'type_journal': tp,
            'prefixe_sequence': prefix, 'prochaine_seq': 1, 'actif': True,
        })

    ex, _ = ExerciceComptable.objects.get_or_create(code='EX-2026', defaults={
        'nom': 'Exercice 2026',
        'date_debut': date(2026, 1, 1),
        'date_fin':   date(2026, 12, 31),
        'statut': 'ouvert', 'actif': True,
    })
    mois_noms = ['Janvier','Février','Mars','Avril','Mai','Juin',
                 'Juillet','Août','Septembre','Octobre','Novembre','Décembre']
    for m, nom_m in enumerate(mois_noms, 1):
        dernier = calendar.monthrange(2026, m)[1]
        PeriodeComptable.objects.get_or_create(exercice=ex, code=f'2026-{m:02d}', defaults={
            'nom': f'{nom_m} 2026',
            'date_debut': date(2026, m, 1),
            'date_fin':   date(2026, m, dernier),
            'mois': m, 'annee': 2026,
            'statut': 'ouvert' if m <= 4 else 'draft',
            'actif': True,
        })

    for nom, couleur, ordre in CATEGORIES_DEPENSES:
        CategorieDépense.objects.get_or_create(nom=nom, defaults={
            'couleur': couleur, 'ordre': ordre, 'actif': True,
        })


class Migration(migrations.Migration):
    dependencies = [
        ('finance', '0001_initial'),
    ]
    operations = [
        migrations.RunPython(create_donnees, migrations.RunPython.noop),
    ]
