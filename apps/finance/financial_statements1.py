"""Services états financiers — identique à Comitas, adapté QUANTIS CI TELECOM."""
from decimal import Decimal
from django.db.models import Sum
from django.db.models.functions import Coalesce
from .models import LigneEcriture, EcritureComptable, Compte, FactureAbonnement

ZERO = Decimal('0.00')


def _solde_signe(type_compte, solde_normal, debit, credit):
    debit  = debit  or ZERO
    credit = credit or ZERO
    return (debit - credit) if solde_normal == Compte.DEBIT else (credit - debit)


def _qs_base(periode=None, exercice=None):
    qs = LigneEcriture.objects.select_related(
        'ecriture','ecriture__periode','compte'
    ).filter(ecriture__statut=EcritureComptable.VALIDEE)
    if periode:
        qs = qs.filter(ecriture__periode=periode)
    elif exercice:
        qs = qs.filter(ecriture__periode__exercice=exercice)
    return qs


def _grouper(qs):
    return (
        qs.values('compte_id','compte__numero','compte__nom',
                  'compte__type_compte','compte__solde_normal')
        .annotate(
            total_debit  = Coalesce(Sum('debit'),  ZERO),
            total_credit = Coalesce(Sum('credit'), ZERO),
        ).order_by('compte__numero')
    )


def build_tableau_bord(periode=None, exercice=None):
    qs      = _qs_base(periode=periode, exercice=exercice)
    groupes = _grouper(qs)

    ca=ZERO; charges=ZERO; tresorerie=ZERO; creances=ZERO; dettes=ZERO
    lignes_ca=[]; lignes_charges=[]; lignes_tres=[]; lignes_creances=[]; lignes_dettes=[]

    for r in groupes:
        tc  = r['compte__type_compte']
        sn  = r['compte__solde_normal']
        sol = _solde_signe(tc, sn, r['total_debit'], r['total_credit'])
        if sol == ZERO: continue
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

    # KPIs spécifiques télécom
    fqs = FactureAbonnement.objects.all()
    if periode:
        fqs = fqs.filter(mois_periode=periode.mois, annee_periode=periode.annee)
    elif exercice:
        fqs = fqs.filter(annee_periode=exercice.date_debut.year)

    total_facture = fqs.aggregate(t=Sum('montant_ttc'))['t'] or ZERO
    total_encaisse = fqs.filter(statut=FactureAbonnement.PAYEE).aggregate(t=Sum('montant_ttc'))['t'] or ZERO
    nb_retard = fqs.filter(statut=FactureAbonnement.EN_RETARD).count()

    return {
        'ca': ca, 'charges': charges, 'resultat_net': ca - charges,
        'tresorerie': tresorerie, 'creances': creances, 'dettes': dettes,
        'lignes_ca': lignes_ca[:6], 'lignes_charges': lignes_charges[:6],
        'lignes_tres': lignes_tres[:5], 'lignes_creances': lignes_creances[:5],
        'lignes_dettes': lignes_dettes[:5],
        # KPIs télécom
        'total_facture': total_facture,
        'total_encaisse': total_encaisse,
        'taux_recouvrement': round(float(total_encaisse/total_facture*100), 1) if total_facture else 0,
        'nb_retard': nb_retard,
    }


def build_compte_resultat(periode=None, exercice=None):
    qs = _qs_base(periode=periode, exercice=exercice)
    groupes = _grouper(qs)
    produits=[]; charges=[]; total_prod=ZERO; total_charges=ZERO
    for r in groupes:
        tc=r['compte__type_compte']; sn=r['compte__solde_normal']
        sol = _solde_signe(tc, sn, r['total_debit'], r['total_credit'])
        d   = {'numero':r['compte__numero'],'nom':r['compte__nom'],'solde':sol}
        if tc == Compte.PRODUIT:
            produits.append(d); total_prod += sol
        elif tc == Compte.CHARGE:
            charges.append(d); total_charges += sol
        elif tc in [Compte.PAIE,Compte.FISCAL] and sn == Compte.DEBIT:
            charges.append(d); total_charges += sol
    return {
        'produits':total_prod,'charges':total_charges,
        'resultat_net':total_prod-total_charges,
        'lignes_produits':produits,'lignes_charges':charges,
    }


def build_bilan(periode=None, exercice=None):
    qs=_qs_base(periode=periode,exercice=exercice); groupes=_grouper(qs)
    actifs=[]; passifs=[]; capitaux=[]
    ta=ZERO; tp=ZERO; tc_=ZERO
    for r in groupes:
        tc=r['compte__type_compte']; sn=r['compte__solde_normal']
        sol=_solde_signe(tc,sn,r['total_debit'],r['total_credit'])
        if sol==ZERO: continue
        d={'numero':r['compte__numero'],'nom':r['compte__nom'],'solde':sol}
        if tc in [Compte.ACTIF,Compte.TRESORERIE]: actifs.append(d);ta+=sol
        elif tc==Compte.PASSIF: passifs.append(d);tp+=sol
        elif tc==Compte.CAPITAUX: capitaux.append(d);tc_+=sol
        elif tc in [Compte.TIERS,Compte.PAIE,Compte.FISCAL]:
            if sn==Compte.DEBIT: actifs.append(d);ta+=sol
            else: passifs.append(d);tp+=sol
    cr=build_compte_resultat(periode=periode,exercice=exercice)
    if cr['resultat_net']!=ZERO:
        capitaux.append({'numero':'','nom':"Résultat de l'exercice",'solde':cr['resultat_net']})
        tc_+=cr['resultat_net']
    total_passif=tp+tc_
    return {'actifs':actifs,'passifs':passifs,'capitaux':capitaux,
            'total_actif':ta,'total_passif':tp,'total_capitaux':tc_,
            'total_passif_general':total_passif,'equilibre':ta==total_passif}


def build_balance(periode_id=None, date_debut=None, date_fin=None):
    qs=LigneEcriture.objects.select_related('ecriture','compte').filter(
        ecriture__statut=EcritureComptable.VALIDEE)
    if periode_id: qs=qs.filter(ecriture__periode_id=periode_id)
    if date_debut: qs=qs.filter(ecriture__date_ecriture__gte=date_debut)
    if date_fin:   qs=qs.filter(ecriture__date_ecriture__lte=date_fin)
    groupes=_grouper(qs)
    lignes=[]; td=ZERO; tc=ZERO
    for r in groupes:
        d=r['total_debit'] or ZERO; c=r['total_credit'] or ZERO; sol=d-c
        lignes.append({
            'numero':r['compte__numero'],'nom':r['compte__nom'],
            'type':r['compte__type_compte'],'total_debit':d,'total_credit':c,
            'solde_debit':sol if sol>=0 else ZERO,
            'solde_credit':abs(sol) if sol<0 else ZERO,
        })
        td+=d; tc+=c
    return {'lignes':lignes,'total_debit':td,'total_credit':tc,'equilibre':td==tc}
