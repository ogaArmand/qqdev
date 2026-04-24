#!/bin/bash
# ============================================================
# QUANTIS CI TELECOM — Création base de données PostgreSQL
# À exécuter UNE SEULE FOIS avant : python manage.py migrate
# Usage : bash scripts/setup_db.sh
# ============================================================
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BLUE='\033[0;34m'; BOLD='\033[1m'; NC='\033[0m'

ok()   { echo -e "${GREEN}✓${NC} $1"; }
info() { echo -e "${BLUE}▸${NC} $1"; }
warn() { echo -e "${YELLOW}⚠${NC} $1"; }
err()  { echo -e "${RED}✗ ERREUR :${NC} $1"; exit 1; }
sep()  { echo -e "${BLUE}────────────────────────────────────────────${NC}"; }

sep
echo -e "${BOLD}  QUANTIS CI TELECOM — Setup PostgreSQL${NC}"
echo -e "  Serenae Group | Abidjan, Côte d'Ivoire"
sep
echo ""

# ── Chargement du .env ────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../.env"

if [ ! -f "$ENV_FILE" ]; then
    warn "Fichier .env introuvable dans : $(dirname $ENV_FILE)"
    warn "Création à partir de .env.example..."
    if [ -f "$SCRIPT_DIR/../.env.example" ]; then
        cp "$SCRIPT_DIR/../.env.example" "$ENV_FILE"
        warn "Fichier .env créé — ÉDITEZ-LE avant de continuer :"
        warn "  nano $(realpath $ENV_FILE)"
        echo ""
        read -p "  Continuer maintenant avec les valeurs par défaut ? (o/N) " c
        [[ "$c" =~ ^[oO]$ ]] || { echo "  Annulé."; exit 0; }
    else
        err ".env.example introuvable. Vérifiez le répertoire du projet."
    fi
fi

# Lecture du .env
env_get() {
    local key="$1" default="$2" val=""
    val=$(grep -E "^${key}\s*=" "$ENV_FILE" 2>/dev/null \
          | head -1 | cut -d'=' -f2- | tr -d '"' | tr -d "'" | xargs 2>/dev/null)
    echo "${val:-$default}"
}

DB_NAME=$(env_get "DB_NAME"     "quantis_db")
DB_USER=$(env_get "DB_USER"     "quantis_user")
DB_PASS=$(env_get "DB_PASSWORD" "quantis_pass")
DB_HOST=$(env_get "DB_HOST"     "localhost")
DB_PORT=$(env_get "DB_PORT"     "5432")

info "Paramètres chargés depuis .env :"
printf "   %-18s %s\n" "Base de données :" "${BOLD}$DB_NAME${NC}"
printf "   %-18s %s\n" "Utilisateur :"     "${BOLD}$DB_USER${NC}"
printf "   %-18s %s\n" "Hôte / Port :"     "${BOLD}$DB_HOST:$DB_PORT${NC}"
printf "   %-18s %s\n" "Mot de passe :"    "${BOLD}(masqué)${NC}"
echo ""

# ── Vérification PostgreSQL installé ─────────────────────────
if ! command -v psql &>/dev/null; then
    err "psql introuvable. Installez PostgreSQL :\n  sudo apt update && sudo apt install -y postgresql postgresql-client"
fi

# ── Détection de la commande sudo postgres ────────────────────
info "Détection du superutilisateur PostgreSQL..."

# Essai 1 : sudo -u postgres
if sudo -u postgres psql -c '\q' 2>/dev/null; then
    PSQL_SU="sudo -u postgres psql"
    ok "Accès via sudo -u postgres"

# Essai 2 : psql -U postgres direct (peer auth ou trust)
elif psql -U postgres -h "$DB_HOST" -p "$DB_PORT" -c '\q' 2>/dev/null; then
    PSQL_SU="psql -U postgres -h $DB_HOST -p $DB_PORT"
    ok "Accès direct en tant que postgres"

# Essai 3 : demander le mot de passe superuser
else
    warn "Connexion automatique impossible."
    read -sp "  Mot de passe du superuser PostgreSQL (postgres) : " PG_SU_PASS
    echo ""
    if PGPASSWORD="$PG_SU_PASS" psql -U postgres -h "$DB_HOST" -p "$DB_PORT" -c '\q' 2>/dev/null; then
        PSQL_SU="PGPASSWORD=$PG_SU_PASS psql -U postgres -h $DB_HOST -p $DB_PORT"
        ok "Connexion superuser établie"
    else
        err "Connexion PostgreSQL échouée.\n  Vérifiez que PostgreSQL est démarré :\n    sudo systemctl start postgresql"
    fi
fi

run_su() { eval "$PSQL_SU $*"; }

# ── Utilisateur ───────────────────────────────────────────────
sep
info "Gestion de l'utilisateur '$DB_USER'..."

USER_EXISTS=$(run_su "-tAc \"SELECT 1 FROM pg_roles WHERE rolname='$DB_USER';\"" 2>/dev/null || echo "")

if [ "$USER_EXISTS" = "1" ]; then
    warn "L'utilisateur '$DB_USER' existe déjà."
    read -p "  Mettre à jour son mot de passe ? (o/N) : " upd
    if [[ "$upd" =~ ^[oO]$ ]]; then
        run_su "-c \"ALTER USER $DB_USER WITH PASSWORD '$DB_PASS';\"" \
            && ok "Mot de passe mis à jour" \
            || err "Échec mise à jour mot de passe"
    else
        ok "Utilisateur conservé (mot de passe inchangé)"
    fi
else
    run_su "-c \"CREATE USER $DB_USER WITH PASSWORD '$DB_PASS' LOGIN;\"" \
        && ok "Utilisateur '$DB_USER' créé" \
        || err "Impossible de créer l'utilisateur '$DB_USER'"
fi

# ── Base de données ───────────────────────────────────────────
sep
info "Gestion de la base '$DB_NAME'..."

DB_EXISTS=$(run_su "-tAc \"SELECT 1 FROM pg_database WHERE datname='$DB_NAME';\"" 2>/dev/null || echo "")

if [ "$DB_EXISTS" = "1" ]; then
    warn "La base '$DB_NAME' existe déjà."
    read -p "  Supprimer et recréer ? TOUTES les données seront perdues (o/N) : " rec
    if [[ "$rec" =~ ^[oO]$ ]]; then
        info "Fermeture des connexions actives..."
        run_su "-c \"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='$DB_NAME' AND pid <> pg_backend_pid();\"" \
            >/dev/null 2>&1 || true
        run_su "-c \"DROP DATABASE $DB_NAME;\"" \
            && ok "Base '$DB_NAME' supprimée" \
            || err "Impossible de supprimer la base (connexions actives ?)"
        CREATE_DB=true
    else
        ok "Base conservée — passage aux permissions"
        CREATE_DB=false
    fi
else
    CREATE_DB=true
fi

if [ "$CREATE_DB" = true ]; then
    info "Création de la base '$DB_NAME' (encodage UTF-8)..."

    # Essai avec locale fr_CI.UTF-8 (Côte d'Ivoire)
    run_su "-c \"CREATE DATABASE $DB_NAME
        WITH OWNER = $DB_USER
        ENCODING = 'UTF8'
        LC_COLLATE = 'fr_CI.UTF-8'
        LC_CTYPE = 'fr_CI.UTF-8'
        TEMPLATE = template0;\"" 2>/dev/null \
    && ok "Base créée (locale fr_CI.UTF-8)" \
    || {
        # Fallback : locale fr_FR.UTF-8
        warn "Locale fr_CI.UTF-8 indisponible, essai fr_FR.UTF-8..."
        run_su "-c \"CREATE DATABASE $DB_NAME
            WITH OWNER = $DB_USER
            ENCODING = 'UTF8'
            LC_COLLATE = 'fr_FR.UTF-8'
            LC_CTYPE = 'fr_FR.UTF-8'
            TEMPLATE = template0;\"" 2>/dev/null \
        && ok "Base créée (locale fr_FR.UTF-8)" \
        || {
            # Fallback final : C.UTF-8
            warn "Fallback sur locale C.UTF-8..."
            run_su "-c \"CREATE DATABASE $DB_NAME
                WITH OWNER = $DB_USER
                ENCODING = 'UTF8'
                TEMPLATE = template0;\"" \
            && ok "Base créée (locale par défaut)" \
            || err "Impossible de créer la base '$DB_NAME'"
        }
    }
fi

# ── Permissions ───────────────────────────────────────────────
sep
info "Attribution des permissions..."

run_su "-c \"GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;\"" \
    && ok "GRANT ALL PRIVILEGES sur la base '$DB_NAME'"

run_su "-d $DB_NAME -c \"GRANT ALL ON SCHEMA public TO $DB_USER;\"" 2>/dev/null \
    && ok "GRANT ALL sur schema public" \
    || warn "GRANT schema public ignoré (PG < 15, non requis)"

run_su "-d $DB_NAME -c \"ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT ALL ON TABLES TO $DB_USER;\"" 2>/dev/null \
    && ok "Privilèges par défaut sur les futures tables" \
    || warn "ALTER DEFAULT PRIVILEGES ignoré"

# ── Extensions PostgreSQL ─────────────────────────────────────
sep
info "Activation des extensions..."

for ext in "pg_trgm" "unaccent" "uuid-ossp"; do
    run_su "-d $DB_NAME -c \"CREATE EXTENSION IF NOT EXISTS \\\"$ext\\\";\"" 2>/dev/null \
        && ok "Extension : $ext" \
        || warn "Extension $ext non disponible (optionnelle)"
done

# ── Test de connexion final ───────────────────────────────────
sep
info "Test de connexion avec '$DB_USER'..."

if PGPASSWORD="$DB_PASS" psql \
    -U "$DB_USER" \
    -h "$DB_HOST" \
    -p "$DB_PORT" \
    -d "$DB_NAME" \
    -c "SELECT version();" 2>/dev/null | grep -q "PostgreSQL"; then
    ok "Connexion réussie : $DB_USER @ $DB_HOST:$DB_PORT / $DB_NAME"
else
    echo ""
    warn "Test de connexion échoué. Causes possibles :"
    echo ""
    echo "  1. pg_hba.conf non configuré pour l'auth md5/scram."
    echo "     Ajoutez cette ligne dans pg_hba.conf :"
    echo "     (généralement : /etc/postgresql/*/main/pg_hba.conf)"
    echo ""
    echo -e "     ${BOLD}host  $DB_NAME  $DB_USER  127.0.0.1/32  scram-sha-256${NC}"
    echo -e "     ${BOLD}host  $DB_NAME  $DB_USER  ::1/128       scram-sha-256${NC}"
    echo ""
    echo "     Puis rechargez PostgreSQL :"
    echo -e "     ${BOLD}sudo systemctl reload postgresql${NC}"
    echo ""
    echo "  2. Mot de passe incorrect dans .env"
fi

# ── Résumé ────────────────────────────────────────────────────
sep
echo -e "${GREEN}${BOLD}  ✓ Base de données prête pour QUANTIS CI TELECOM${NC}"
sep
echo ""
echo "  Résumé :"
echo "   Base    : $DB_NAME"
echo "   User    : $DB_USER"
echo "   Hôte    : $DB_HOST:$DB_PORT"
echo ""
echo "  Prochaines étapes :"
echo ""
echo -e "  ${BOLD}1.${NC} pip install -r requirements.txt"
echo -e "  ${BOLD}2.${NC} python manage.py migrate"
echo -e "  ${BOLD}3.${NC} python manage.py createsuperuser"
echo -e "  ${BOLD}4.${NC} python manage.py runserver"
echo ""
sep
