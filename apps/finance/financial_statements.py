"""
QUANTIS CI TELECOM — États financiers v2 (OHADA)
Nouveaux états :
  - Grand Livre : détail des mouvements par compte
  - Balance Tiers : solde de chaque tiers (clients/fournisseurs)
  - Balance Auxiliaire : balance clients / balance fournisseurs
  - Âge des créances : créances par tranche de jours
"""
from decimal import Decimal
from datetime import date
from django.db.models import Sum, Q, OuterRef, Subquery
from django.db.models.functions import Coalesce
from .models import (
    LigneEcriture, EcritureComptable, Compte, FactureAbonnement, Tiers
)

ZERO = Decimal('0.00')


def _solde_signe(type_compte, solde_normal, debit, credit):
    debit  = debit  or ZERO
    credit = credit or ZERO
    return (debit - credit) if solde_normal == Compte.DEBIT else (credit - debit)


def _qs_base(periode=None, exercice=None, date_debut=None, date_fin=None):
    qs = LigneEcriture.objects.select_related(
        'ecriture', 'ecriture__periode', 'compte', 'tiers'
    ).filter(ecriture__statut=EcritureComptable.VALIDEE)
    if periode:
        qs = qs.filter(ecriture__periode=periode)
    elif exercice:
        qs = qs.filter(ecriture__periode__exercice=exercice)
    if date_debut:
        qs = qs.filter(ecriture__date_ecriture__gte=date_debut)
    if date_fin:
        qs = qs.filter(ecriture__date_ecriture__lte=date_fin)
    return qs


def _grouper(qs):
    return (
        qs.values('compte_id', 'compte__numero', 'compte__nom',
                  'compte__type_compte', 'compte__solde_normal')
        .annotate(
            total_debit  = Coalesce(Sum('debit'),  ZERO),
            total_credit = Coalesce(Sum('credit'), ZERO),
        ).order_by('compte__numero')
    )


# ── TABLEAU DE BORD ──────────────────────────────────────────

def build_tableau_bord(periode=None, exercice=None):
    qs      = _qs_base(periode=periode, exercice=exercice)
    groupes = _grouper(qs)

    ca = ZERO; charges = ZERO; tresorerie = ZERO; creances = ZERO; dettes = ZERO
    lignes_ca = []; lignes_charges = []; lignes_tres = []
    lignes_creances = []; lignes_dettes = []

    for r in groupes:
        tc  = r['compte__type_compte']
        sn  = r['compte__solde_normal']
        sol = _solde_signe(tc, sn, r['total_debit'], r['total_credit'])
        if sol == ZERO:
            continue
        ligne = {'numero': r['compte__numero'], 'nom': r['compte__nom'], 'solde': sol}
        if tc == Compte.PRODUIT:
            ca += sol; lignes_ca.append(ligne)
        elif tc == Compte.CHARGE:
            charges += sol; lignes_charges.append(ligne)
        elif tc in [Compte.PAIE, Compte.FISCAL] and sn == Compte.DEBIT:
            charges += sol; lignes_charges.append(ligne)
        elif tc == Compte.TRESORERIE:
            tresorerie += sol; lignes_tres.append(ligne)
        elif tc == Compte.TIERS:
            if sn == Compte.DEBIT:
                creances += sol; lignes_creances.append(ligne)
            else:
                dettes += sol; lignes_dettes.append(ligne)

    fqs = FactureAbonnement.objects.all()
    if periode:
        fqs = fqs.filter(mois_periode=periode.mois, annee_periode=periode.annee)
    elif exercice:
        fqs = fqs.filter(annee_periode=exercice.date_debut.year)

    total_facture  = fqs.aggregate(t=Sum('montant_ttc'))['t'] or ZERO
    total_encaisse = fqs.filter(statut=FactureAbonnement.PAYEE).aggregate(
        t=Sum('montant_ttc'))['t'] or ZERO
    nb_retard      = fqs.filter(statut=FactureAbonnement.EN_RETARD).count()

    return {
        'ca': ca, 'charges': charges, 'resultat_net': ca - charges,
        'tresorerie': tresorerie, 'creances': creances, 'dettes': dettes,
        'lignes_ca': lignes_ca[:6], 'lignes_charges': lignes_charges[:6],
        'lignes_tres': lignes_tres[:5], 'lignes_creances': lignes_creances[:5],
        'lignes_dettes': lignes_dettes[:5],
        'total_facture': total_facture,
        'total_encaisse': total_encaisse,
        'taux_recouvrement': round(
            float(total_encaisse / total_facture * 100), 1) if total_facture else 0,
        'nb_retard': nb_retard,
    }


# ── COMPTE DE RÉSULTAT ────────────────────────────────────────

def build_compte_resultat(periode=None, exercice=None):
    qs = _qs_base(periode=periode, exercice=exercice)
    groupes = _grouper(qs)
    produits = []; charges = []; total_prod = ZERO; total_charges = ZERO
    for r in groupes:
        tc = r['compte__type_compte']; sn = r['compte__solde_normal']
        sol = _solde_signe(tc, sn, r['total_debit'], r['total_credit'])
        d = {'numero': r['compte__numero'], 'nom': r['compte__nom'], 'solde': sol}
        if tc == Compte.PRODUIT:
            produits.append(d); total_prod += sol
        elif tc == Compte.CHARGE:
            charges.append(d); total_charges += sol
        elif tc in [Compte.PAIE, Compte.FISCAL] and sn == Compte.DEBIT:
            charges.append(d); total_charges += sol
    return {
        'produits': total_prod, 'charges': total_charges,
        'resultat_net': total_prod - total_charges,
        'lignes_produits': produits, 'lignes_charges': charges,
    }


# ── BILAN ─────────────────────────────────────────────────────

def build_bilan(periode=None, exercice=None):
    qs = _qs_base(periode=periode, exercice=exercice)
    groupes = _grouper(qs)
    actifs = []; passifs = []; capitaux = []
    ta = ZERO; tp = ZERO; tc_ = ZERO
    for r in groupes:
        tc = r['compte__type_compte']; sn = r['compte__solde_normal']
        sol = _solde_signe(tc, sn, r['total_debit'], r['total_credit'])
        if sol == ZERO:
            continue
        d = {'numero': r['compte__numero'], 'nom': r['compte__nom'], 'solde': sol}
        if tc in [Compte.ACTIF, Compte.TRESORERIE]:
            actifs.append(d); ta += sol
        elif tc == Compte.PASSIF:
            passifs.append(d); tp += sol
        elif tc == Compte.CAPITAUX:
            capitaux.append(d); tc_ += sol
        elif tc in [Compte.TIERS, Compte.PAIE, Compte.FISCAL]:
            if sn == Compte.DEBIT:
                actifs.append(d); ta += sol
            else:
                passifs.append(d); tp += sol
    cr = build_compte_resultat(periode=periode, exercice=exercice)
    if cr['resultat_net'] != ZERO:
        capitaux.append({'numero': '', 'nom': "Résultat de l'exercice",
                         'solde': cr['resultat_net']})
        tc_ += cr['resultat_net']
    total_passif = tp + tc_
    return {
        'actifs': actifs, 'passifs': passifs, 'capitaux': capitaux,
        'total_actif': ta, 'total_passif': tp, 'total_capitaux': tc_,
        'total_passif_general': total_passif,
        'equilibre': ta == total_passif,
    }


# ── BALANCE GÉNÉRALE ─────────────────────────────────────────

def build_balance(periode_id=None, date_debut=None, date_fin=None):
    qs = LigneEcriture.objects.select_related('ecriture', 'compte').filter(
        ecriture__statut=EcritureComptable.VALIDEE)
    if periode_id:
        qs = qs.filter(ecriture__periode_id=periode_id)
    if date_debut:
        qs = qs.filter(ecriture__date_ecriture__gte=date_debut)
    if date_fin:
        qs = qs.filter(ecriture__date_ecriture__lte=date_fin)
    groupes = _grouper(qs)
    lignes = []; td = ZERO; tc = ZERO
    for r in groupes:
        d = r['total_debit'] or ZERO
        c = r['total_credit'] or ZERO
        sol = d - c
        lignes.append({
            'numero':       r['compte__numero'],
            'nom':          r['compte__nom'],
            'type':         r['compte__type_compte'],
            'total_debit':  d,
            'total_credit': c,
            'solde_debit':  sol if sol >= 0 else ZERO,
            'solde_credit': abs(sol) if sol < 0 else ZERO,
        })
        td += d; tc += c
    return {
        'lignes':       lignes,
        'total_debit':  td,
        'total_credit': tc,
        'equilibre':    td == tc,
    }


# ── GRAND LIVRE ───────────────────────────────────────────────

def build_grand_livre(compte_id=None, numero_debut=None, numero_fin=None,
                      date_debut=None, date_fin=None, periode_id=None):
    """
    Grand livre : détail de tous les mouvements, ligne par ligne, par compte.
    Retourne un dict par compte avec ses lignes d'écritures.
    """
    qs = LigneEcriture.objects.select_related(
        'ecriture', 'ecriture__journal', 'compte', 'tiers'
    ).filter(ecriture__statut=EcritureComptable.VALIDEE)

    if compte_id:
        qs = qs.filter(compte_id=compte_id)
    if numero_debut:
        qs = qs.filter(compte__numero__gte=numero_debut)
    if numero_fin:
        qs = qs.filter(compte__numero__lte=numero_fin)
    if periode_id:
        qs = qs.filter(ecriture__periode_id=periode_id)
    if date_debut:
        qs = qs.filter(ecriture__date_ecriture__gte=date_debut)
    if date_fin:
        qs = qs.filter(ecriture__date_ecriture__lte=date_fin)

    qs = qs.order_by('compte__numero', 'ecriture__date_ecriture', 'ecriture__numero')

    # Grouper par compte
    comptes_dict = {}
    for ligne in qs:
        cid = ligne.compte_id
        if cid not in comptes_dict:
            comptes_dict[cid] = {
                'numero':   ligne.compte.numero,
                'nom':      ligne.compte.nom,
                'type':     ligne.compte.type_compte,
                'solde_normal': ligne.compte.solde_normal,
                'lignes':   [],
                'total_debit':  ZERO,
                'total_credit': ZERO,
            }
        solde_cumul = (
            comptes_dict[cid]['total_debit'] - comptes_dict[cid]['total_credit']
        ) + ligne.debit - ligne.credit

        comptes_dict[cid]['lignes'].append({
            'date':       ligne.ecriture.date_ecriture,
            'journal':    ligne.ecriture.journal.code,
            'numero':     ligne.ecriture.numero,
            'piece':      ligne.ecriture.piece_ref,
            'libelle':    ligne.libelle or ligne.ecriture.libelle,
            'tiers':      str(ligne.tiers) if ligne.tiers else '',
            'debit':      ligne.debit,
            'credit':     ligne.credit,
            'solde_cumul': solde_cumul,
        })
        comptes_dict[cid]['total_debit']  += ligne.debit
        comptes_dict[cid]['total_credit'] += ligne.credit

    return sorted(comptes_dict.values(), key=lambda x: x['numero'])


# ── BALANCE TIERS ─────────────────────────────────────────────

def build_balance_tiers(type_tiers=None, date_debut=None, date_fin=None):
    """
    Balance tiers : solde débit/crédit pour chaque tiers.
    Permet de voir les créances clients et dettes fournisseurs.
    """
    qs = LigneEcriture.objects.select_related('tiers', 'ecriture').filter(
        ecriture__statut=EcritureComptable.VALIDEE,
        tiers__isnull=False,
    )
    if type_tiers:
        qs = qs.filter(tiers__type_tiers=type_tiers)
    if date_debut:
        qs = qs.filter(ecriture__date_ecriture__gte=date_debut)
    if date_fin:
        qs = qs.filter(ecriture__date_ecriture__lte=date_fin)

    groupes = (
        qs.values('tiers_id', 'tiers__code', 'tiers__nom', 'tiers__type_tiers')
        .annotate(
            total_debit  = Coalesce(Sum('debit'),  ZERO),
            total_credit = Coalesce(Sum('credit'), ZERO),
        ).order_by('tiers__type_tiers', 'tiers__nom')
    )

    lignes = []; td = ZERO; tc = ZERO; tsd = ZERO; tsc = ZERO
    for r in groupes:
        d   = r['total_debit']  or ZERO
        c   = r['total_credit'] or ZERO
        sol = d - c
        lignes.append({
            'code':          r['tiers__code'],
            'nom':           r['tiers__nom'],
            'type':          r['tiers__type_tiers'],
            'total_debit':   d,
            'total_credit':  c,
            'solde_debit':   sol if sol >= 0 else ZERO,
            'solde_credit':  abs(sol) if sol < 0 else ZERO,
        })
        td  += d; tc  += c
        if sol >= 0: tsd += sol
        else:        tsc += abs(sol)

    return {
        'lignes':        lignes,
        'total_debit':   td,
        'total_credit':  tc,
        'solde_debiteur':  tsd,
        'solde_crediteur': tsc,
        'equilibre':     td == tc,
    }


# ── BALANCE AUXILIAIRE CLIENTS ────────────────────────────────

def build_balance_clients(date_debut=None, date_fin=None):
    """
    Balance auxiliaire clients :
    Reprend les factures pour calculer les soldes par client.
    Plus précis que la balance tiers si les écritures ne sont pas toutes saisies.
    """
    from apps.clients.models import Client
    from django.db.models import Sum, Count

    fqs = FactureAbonnement.objects.select_related('contrat__client')
    if date_debut:
        fqs = fqs.filter(date_emission__gte=date_debut)
    if date_fin:
        fqs = fqs.filter(date_emission__lte=date_fin)

    # Regrouper par client
    from collections import defaultdict
    clients_data = defaultdict(lambda: {
        'client': None, 'facture': ZERO, 'encaisse': ZERO,
        'retard': ZERO, 'nb_factures': 0
    })

    for fac in fqs.filter(statut__in=[
        FactureAbonnement.EMISE, FactureAbonnement.PAYEE,
        FactureAbonnement.EN_RETARD
    ]):
        cid = str(fac.contrat.client_id)
        clients_data[cid]['client'] = fac.contrat.client
        clients_data[cid]['facture'] += fac.montant_ttc
        clients_data[cid]['nb_factures'] += 1
        if fac.statut == FactureAbonnement.PAYEE:
            clients_data[cid]['encaisse'] += fac.montant_ttc
        elif fac.statut == FactureAbonnement.EN_RETARD:
            clients_data[cid]['retard'] += fac.montant_ttc

    lignes = []
    total_facture = ZERO; total_encaisse = ZERO; total_solde = ZERO; total_retard = ZERO
    for cid, data in sorted(clients_data.items(),
                            key=lambda x: x[1]['client'].raison_sociale if x[1]['client'] else ''):
        solde = data['facture'] - data['encaisse']
        lignes.append({
            'client':       data['client'],
            'reference':    data['client'].reference if data['client'] else '',
            'nom':          data['client'].raison_sociale if data['client'] else '',
            'nb_factures':  data['nb_factures'],
            'total_facture': data['facture'],
            'total_encaisse': data['encaisse'],
            'solde':        solde,
            'retard':       data['retard'],
        })
        total_facture  += data['facture']
        total_encaisse += data['encaisse']
        total_solde    += solde
        total_retard   += data['retard']

    return {
        'lignes':          lignes,
        'total_facture':   total_facture,
        'total_encaisse':  total_encaisse,
        'total_solde':     total_solde,
        'total_retard':    total_retard,
        'taux_recouvrement': round(
            float(total_encaisse / total_facture * 100), 1) if total_facture else 0,
    }


# ── ÂGE DES CRÉANCES ─────────────────────────────────────────

def build_age_creances():
    """
    Analyse de l'âge des créances clients impayées.
    Tranches : <30j / 30-60j / 60-90j / >90j
    """
    today = date.today()
    fqs = FactureAbonnement.objects.filter(
        statut__in=[FactureAbonnement.EMISE, FactureAbonnement.EN_RETARD]
    ).select_related('contrat__client')

    tranches = {
        'moins_30': {'label': '< 30 jours', 'lignes': [], 'total': ZERO},
        'de_30_60': {'label': '30 – 60 jours', 'lignes': [], 'total': ZERO},
        'de_60_90': {'label': '60 – 90 jours', 'lignes': [], 'total': ZERO},
        'plus_90':  {'label': '> 90 jours', 'lignes': [], 'total': ZERO},
    }
    total_creances = ZERO

    for fac in fqs:
        retard = (today - fac.date_echeance).days
        ligne = {
            'reference': fac.reference,
            'client':    fac.contrat.client.raison_sociale,
            'date_echeance': fac.date_echeance,
            'montant':   fac.montant_ttc,
            'retard_jours': max(0, retard),
        }
        if retard < 30:
            tranches['moins_30']['lignes'].append(ligne)
            tranches['moins_30']['total'] += fac.montant_ttc
        elif retard < 60:
            tranches['de_30_60']['lignes'].append(ligne)
            tranches['de_30_60']['total'] += fac.montant_ttc
        elif retard < 90:
            tranches['de_60_90']['lignes'].append(ligne)
            tranches['de_60_90']['total'] += fac.montant_ttc
        else:
            tranches['plus_90']['lignes'].append(ligne)
            tranches['plus_90']['total'] += fac.montant_ttc
        total_creances += fac.montant_ttc

    return {'tranches': tranches, 'total': total_creances}



def build_grand_livre_tiers(type_tiers=None, tiers_code=None,
                             date_debut=None, date_fin=None):
    """
    Grand Livre Tiers : détail des mouvements ligne par ligne, regroupé par tiers.
    Indispensable pour le suivi des créances clients et dettes fournisseurs.
    """
    from .models import LigneEcriture, EcritureComptable, Tiers
    from decimal import Decimal
    ZERO = Decimal("0.00")

    qs = LigneEcriture.objects.select_related(
        "ecriture", "ecriture__journal", "compte", "tiers"
    ).filter(
        ecriture__statut=EcritureComptable.VALIDEE,
        tiers__isnull=False,
    )

    if type_tiers:
        qs = qs.filter(tiers__type_tiers=type_tiers)
    if tiers_code:
        qs = qs.filter(tiers__code=tiers_code)
    if date_debut:
        qs = qs.filter(ecriture__date_ecriture__gte=date_debut)
    if date_fin:
        qs = qs.filter(ecriture__date_ecriture__lte=date_fin)

    qs = qs.order_by("tiers__type_tiers", "tiers__nom",
                     "ecriture__date_ecriture", "ecriture__numero")

    tiers_dict = {}
    for ligne in qs:
        tid = ligne.tiers_id
        if tid not in tiers_dict:
            tiers_dict[tid] = {
                "code":         ligne.tiers.code,
                "nom":          ligne.tiers.nom,
                "type":         ligne.tiers.type_tiers,
                "lignes":       [],
                "total_debit":  ZERO,
                "total_credit": ZERO,
                "solde":        ZERO,
            }
        solde_cumul = tiers_dict[tid]["total_debit"] - tiers_dict[tid]["total_credit"] + ligne.debit - ligne.credit
        tiers_dict[tid]["lignes"].append({
            "date":          ligne.ecriture.date_ecriture,
            "journal":       ligne.ecriture.journal.code,
            "numero":        ligne.ecriture.numero,
            "piece":         ligne.ecriture.piece_ref,
            "compte_numero": ligne.compte.numero,
            "libelle":       ligne.libelle or ligne.ecriture.libelle,
            "debit":         ligne.debit,
            "credit":        ligne.credit,
            "solde_cumul":   solde_cumul,
        })
        tiers_dict[tid]["total_debit"]  += ligne.debit
        tiers_dict[tid]["total_credit"] += ligne.credit

    # Calculer le solde final de chaque tiers
    result = []
    for t in tiers_dict.values():
        t["solde"] = t["total_debit"] - t["total_credit"]
        result.append(t)

    return sorted(result, key=lambda x: (x["type"], x["nom"]))