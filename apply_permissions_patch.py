"""
Script d'application des habilitations dans les vues existantes.
Lance depuis la racine du projet :
    python apply_permissions_patch.py
"""
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))

PATCHES = {
    'apps/clients/views.py': {
        'import': 'from apps.accounts.permissions import check_permission, can',
        'methods': {
            'ClientListView': {'get': 'clients/read'},
            'ClientCreateView': {'get': 'clients/write', 'post': 'clients/write'},
            'ClientDetailView': {'get': 'clients/read'},
            'ClientUpdateView': {'get': 'clients/write', 'post': 'clients/write'},
            'ContratCreateView': {'get': 'contrats/write', 'post': 'contrats/write'},
            'AvenantContratCreateView': {'post': 'contrats/write'},
            'SiteInstallationCreateView': {'post': 'clients/write'},
            'EchangeClientCreateView': {'post': 'clients/read'},
        }
    },
    'apps/operations/views.py': {
        'import': 'from apps.accounts.permissions import check_permission, can',
        'methods': {
            'InstallationListView': {'get': 'installations/read'},
            'InstallationCreateView': {'get': 'installations/write', 'post': 'installations/write'},
            'InstallationUpdateView': {'post': 'installations/write'},
            'OrdreMissionListView': {'get': 'missions/read'},
            'OrdreMissionCreateView': {'get': 'missions/write', 'post': 'missions/write'},
            'OrdreMissionUpdateView': {'post': 'missions/write'},
            'OrdreMissionStatutView': {'post': 'missions/write'},
        }
    },
    'apps/stock/views.py': {
        'import': 'from apps.accounts.permissions import check_permission, can',
        'methods': {
            'StockDashboardView': {'get': 'stock/read'},
            'EquipementListView': {'get': 'stock/read'},
            'EquipementCreateView': {'get': 'stock/write', 'post': 'stock/write'},
            'EquipementUpdateView': {'post': 'stock/write'},
            'MouvementCreateView': {'post': 'stock/write'},
            'ReservationCreateView': {'post': 'stock/write'},
            'StockInstallabiliteDashboardView': {'get': 'stock/read', 'post': 'stock/write'},
        }
    },
    'apps/incidents/views.py': {
        'import': 'from apps.accounts.permissions import check_permission, can, filter_incidents_for_role',
        'methods': {
            'IncidentListView': {'get': 'incidents/read'},
            'IncidentCreateView': {'get': 'incidents/write', 'post': 'incidents/write'},
            'IncidentStatutView': {'post': 'incidents/write'},
            'RapportEchangeView': {'get': 'incidents/write', 'post': 'incidents/write'},
        }
    },
    'apps/finance/views.py': {
        'import': 'from apps.accounts.permissions import check_permission, can, filter_factures_for_role',
        'methods': {
            'FinanceDashboardView': {'get': 'finance_lecture/read'},
            'FactureListView': {'get': 'finance_lecture/read'},
            'FactureDetailView': {'get': 'finance_lecture/read'},
            'FactureCreateView': {'get': 'finance_ecriture/write', 'post': 'finance_ecriture/write'},
            'FacturePublierView': {'post': 'finance_ecriture/write'},
            'FacturePayerView': {'post': 'finance_ecriture/write'},
            'GenererFacturesView': {'post': 'finance_ecriture/write'},
            'DepenseListView': {'get': 'finance_ecriture/read'},
            'DepenseCreateView': {'get': 'finance_ecriture/write', 'post': 'finance_ecriture/write'},
            'DepenseValiderView': {'post': 'finance_ecriture/write'},
            'BonCommandeListView': {'get': 'finance_ecriture/read'},
            'BonCommandeCreateView': {'get': 'finance_ecriture/write', 'post': 'finance_ecriture/write'},
            'BonCommandeStatutView': {'post': 'finance_ecriture/write'},
            'EcritureListView': {'get': 'comptabilite/read'},
            'CompteResultatView': {'get': 'comptabilite/read'},
            'BilanView': {'get': 'comptabilite/read'},
            'BalanceView': {'get': 'comptabilite/read'},
            'GrandLivreView': {'get': 'comptabilite/read'},
            'BalanceTiersView': {'get': 'comptabilite/read'},
            'BalanceClientsView': {'get': 'comptabilite/read'},
            'AgeCreancesView': {'get': 'comptabilite/read'},
            'GrandLivreTiersView': {'get': 'comptabilite/read'},
            'FournisseurListView': {'get': 'fournisseurs/read'},
            'FournisseurCreateView': {'get': 'fournisseurs/write', 'post': 'fournisseurs/write'},
            'FournisseurUpdateView': {'post': 'fournisseurs/write'},
            'TiersListView': {'get': 'tiers/read'},
        }
    },
}

CHECK_MARKER = '# __PERM_INJECTED__'


def inject_check(content, view_name, http_method, module, action):
    """
    Cherche `def {http_method}(self, request` dans la classe {view_name}
    et insère check_permission en première ligne si pas déjà présent.
    """
    check_line = f"        check_permission(request.user, '{module}', '{action}')\n"

    # Trouver la classe
    class_match = re.search(rf'\nclass {view_name}\(', content)
    if not class_match:
        print(f"  ⚠ Classe {view_name} non trouvée")
        return content

    # À partir de la classe, trouver la méthode
    class_start = class_match.start()
    # Trouver la prochaine classe pour délimiter la recherche
    next_class = re.search(r'\nclass \w+\(', content[class_start + 1:])
    class_end = class_start + 1 + next_class.start() if next_class else len(content)
    class_body = content[class_start:class_end]

    method_pattern = rf'    def {http_method}\(self, request'
    method_match = re.search(method_pattern, class_body)
    if not method_match:
        print(f"  ⚠ Méthode {http_method} non trouvée dans {view_name}")
        return content

    # Trouver la première ligne de code après la signature de la méthode
    abs_method_start = class_start + method_match.start()
    # Trouver la fin de la signature (peut être sur plusieurs lignes à cause des args)
    sig_end = content.find('\n', abs_method_start)
    # Chercher la première ligne de corps (après la signature et les éventuelles lignes de docstring)
    body_start = sig_end + 1
    # Trouver la première ligne de code réel (ignorer les lignes vides et les docstrings)
    lines = content[body_start:body_start + 400].split('\n')
    insert_pos = body_start
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == '' or stripped.startswith('#'):
            insert_pos += len(line) + 1
            continue
        if stripped.startswith('"""') or stripped.startswith("'''"):
            # Passer la docstring
            insert_pos += len(line) + 1
            continue
        break

    # Vérifier si déjà présent
    if CHECK_MARKER in content[abs_method_start:abs_method_start + 500]:
        print(f"  ✓ {view_name}.{http_method} déjà patché")
        return content
    if f"check_permission(request.user, '{module}'" in content[abs_method_start:abs_method_start + 400]:
        print(f"  ✓ {view_name}.{http_method} déjà patché (check existant)")
        return content

    # Insérer
    content = content[:insert_pos] + check_line + content[insert_pos:]
    print(f"  ✓ {view_name}.{http_method} → check '{module}'/'{action}'")
    return content


def patch_file(filepath, config):
    full_path = os.path.join(BASE, filepath)
    if not os.path.exists(full_path):
        print(f"\n⚠ Fichier non trouvé : {filepath}")
        return

    print(f"\n── Patch : {filepath} ──")
    with open(full_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Ajouter l'import si absent
    imp = config['import']
    if imp not in content:
        # Insérer après les imports existants (première ligne non-import)
        lines = content.split('\n')
        last_import_idx = 0
        for i, line in enumerate(lines):
            if line.startswith('from ') or line.startswith('import '):
                last_import_idx = i
        lines.insert(last_import_idx + 1, imp)
        content = '\n'.join(lines)
        print(f"  ✓ Import ajouté")

    # Appliquer les patches de méthodes
    for view_name, methods in config['methods'].items():
        for http_method, permission in methods.items():
            module, action = permission.split('/')
            content = inject_check(content, view_name, http_method, module, action)

    with open(full_path, 'w', encoding='utf-8') as f:
        f.write(content)


if __name__ == '__main__':
    print("=== Application des habilitations QUANTIS CI TELECOM ===\n")
    for filepath, config in PATCHES.items():
        patch_file(filepath, config)
    print("\n=== Terminé. Redémarrez le serveur Django. ===")
