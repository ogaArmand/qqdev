# ============================================================
# QUANTIS CI TELECOM — Création base de données PostgreSQL
# Script PowerShell pour Windows
# Usage : .\scripts\setup_db.ps1
# ============================================================

param(
    [switch]$Force   # Recréer la base sans confirmation
)

$ErrorActionPreference = "Stop"

# ── Couleurs ─────────────────────────────────────────────────
function ok   { param($msg) Write-Host "  [OK] $msg" -ForegroundColor Green }
function info { param($msg) Write-Host "  [...] $msg" -ForegroundColor Cyan }
function warn { param($msg) Write-Host "  [!] $msg"  -ForegroundColor Yellow }
function err  { param($msg) Write-Host "  [ERREUR] $msg" -ForegroundColor Red; exit 1 }
function sep  { Write-Host ("─" * 55) -ForegroundColor Blue }

sep
Write-Host "  QUANTIS CI TELECOM — Setup PostgreSQL" -ForegroundColor White
Write-Host "  Serenae Group | Abidjan, Côte d'Ivoire" -ForegroundColor Gray
sep
Write-Host ""

# ── Localisation du .env ──────────────────────────────────────
$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir
$EnvFile    = Join-Path $ProjectDir ".env"
$EnvExample = Join-Path $ProjectDir ".env.example"

if (-not (Test-Path $EnvFile)) {
    warn "Fichier .env introuvable."
    if (Test-Path $EnvExample) {
        Copy-Item $EnvExample $EnvFile
        warn "Fichier .env créé depuis .env.example"
        warn "ÉDITEZ-LE avec vos valeurs avant de continuer :"
        warn "  notepad $EnvFile"
        Write-Host ""
        $c = Read-Host "  Continuer avec les valeurs par défaut ? (o/N)"
        if ($c -notmatch "^[oO]$") { Write-Host "  Annulé."; exit 0 }
    } else {
        err ".env.example introuvable. Vérifiez le répertoire : $ProjectDir"
    }
}

# ── Lecture du .env ───────────────────────────────────────────
function Read-Env {
    param([string]$Key, [string]$Default)
    $line = Get-Content $EnvFile -ErrorAction SilentlyContinue |
            Where-Object { $_ -match "^\s*${Key}\s*=" } |
            Select-Object -First 1
    if ($line) {
        $val = ($line -split "=", 2)[1].Trim().Trim('"').Trim("'")
        if ($val) { return $val }
    }
    return $Default
}

$DB_NAME = Read-Env "DB_NAME"     "quantis_db"
$DB_USER = Read-Env "DB_USER"     "quantis_user"
$DB_PASS = Read-Env "DB_PASSWORD" "quantis_pass"
$DB_HOST = Read-Env "DB_HOST"     "localhost"
$DB_PORT = Read-Env "DB_PORT"     "5432"

info "Paramètres chargés depuis .env :"
Write-Host "     Base de données : $DB_NAME"   -ForegroundColor White
Write-Host "     Utilisateur     : $DB_USER"   -ForegroundColor White
Write-Host "     Hôte / Port     : ${DB_HOST}:${DB_PORT}" -ForegroundColor White
Write-Host "     Mot de passe    : (masqué)"   -ForegroundColor Gray
Write-Host ""

# ── Détection de psql ─────────────────────────────────────────
info "Recherche de psql..."

$psqlPaths = @(
    "C:\Program Files\PostgreSQL\17\bin\psql.exe",
    "C:\Program Files\PostgreSQL\16\bin\psql.exe",
    "C:\Program Files\PostgreSQL\15\bin\psql.exe",
    "C:\Program Files\PostgreSQL\14\bin\psql.exe",
    "C:\Program Files\PostgreSQL\13\bin\psql.exe",
    (Get-Command psql -ErrorAction SilentlyContinue)?.Source
)

$psql = $psqlPaths | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

if (-not $psql) {
    err "psql.exe introuvable.`n  Installez PostgreSQL depuis : https://www.postgresql.org/download/windows/`n  Puis ajoutez C:\Program Files\PostgreSQL\XX\bin au PATH."
}

ok "psql trouvé : $psql"
Write-Host ""

# ── Connexion superuser ───────────────────────────────────────
sep
info "Connexion au superuser PostgreSQL..."
Write-Host ""
Write-Host "  Le superuser par défaut est 'postgres'." -ForegroundColor Gray
Write-Host "  C'est le mot de passe choisi à l'installation de PostgreSQL." -ForegroundColor Gray
Write-Host ""

$pgSuPass = Read-Host "  Mot de passe du superuser 'postgres'" -AsSecureString
$pgSuPassPlain = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($pgSuPass)
)

# Test connexion superuser
$env:PGPASSWORD = $pgSuPassPlain
$test = & $psql -U postgres -h $DB_HOST -p $DB_PORT -tAc "SELECT 1;" 2>&1
if ($LASTEXITCODE -ne 0) {
    err "Connexion impossible en tant que 'postgres'.`n  Vérifiez le mot de passe ou que PostgreSQL est démarré.`n  Démarrer : Start-Service postgresql*  ou via pgAdmin."
}
ok "Connexion superuser établie"

# Fonction helper pour exécuter SQL en tant que superuser
function Invoke-PsqlSU {
    param([string]$Sql, [string]$Db = "postgres")
    $env:PGPASSWORD = $pgSuPassPlain
    $result = & $psql -U postgres -h $DB_HOST -p $DB_PORT -d $Db -tAc $Sql 2>&1
    return $result
}

# ── Utilisateur ───────────────────────────────────────────────
sep
info "Gestion de l'utilisateur '$DB_USER'..."

$userExists = Invoke-PsqlSU "SELECT 1 FROM pg_roles WHERE rolname='$DB_USER';"

if ($userExists -eq "1") {
    warn "L'utilisateur '$DB_USER' existe déjà."
    $upd = Read-Host "  Mettre à jour son mot de passe ? (o/N)"
    if ($upd -match "^[oO]$") {
        Invoke-PsqlSU "ALTER USER $DB_USER WITH PASSWORD '$DB_PASS';" | Out-Null
        ok "Mot de passe mis à jour"
    } else {
        ok "Utilisateur conservé (mot de passe inchangé)"
    }
} else {
    Invoke-PsqlSU "CREATE USER $DB_USER WITH PASSWORD '$DB_PASS' LOGIN;" | Out-Null
    ok "Utilisateur '$DB_USER' créé avec succès"
}

# ── Base de données ───────────────────────────────────────────
sep
info "Gestion de la base de données '$DB_NAME'..."

$dbExists = Invoke-PsqlSU "SELECT 1 FROM pg_database WHERE datname='$DB_NAME';"

$createDb = $true

if ($dbExists -eq "1") {
    warn "La base '$DB_NAME' existe déjà."
    if ($Force) {
        $recreate = "o"
    } else {
        $recreate = Read-Host "  Supprimer et recréer ? (PERTE DE DONNÉES) (o/N)"
    }
    if ($recreate -match "^[oO]$") {
        info "Fermeture des connexions actives sur '$DB_NAME'..."
        Invoke-PsqlSU "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='$DB_NAME' AND pid <> pg_backend_pid();" | Out-Null
        Start-Sleep -Seconds 1
        Invoke-PsqlSU "DROP DATABASE $DB_NAME;" | Out-Null
        ok "Base '$DB_NAME' supprimée"
    } else {
        ok "Base conservée — passage aux permissions"
        $createDb = $false
    }
}

if ($createDb) {
    info "Création de la base '$DB_NAME' (UTF-8)..."

    # Essai 1 : locale française
    $env:PGPASSWORD = $pgSuPassPlain
    $result = & $psql -U postgres -h $DB_HOST -p $DB_PORT -tAc `
        "CREATE DATABASE $DB_NAME WITH OWNER = $DB_USER ENCODING = 'UTF8' TEMPLATE = template0;" 2>&1

    if ($LASTEXITCODE -eq 0) {
        ok "Base '$DB_NAME' créée (UTF-8)"
    } else {
        err "Impossible de créer la base '$DB_NAME'.`n  Détail : $result"
    }
}

# ── Permissions ───────────────────────────────────────────────
sep
info "Attribution des permissions..."

Invoke-PsqlSU "GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;" | Out-Null
ok "GRANT ALL PRIVILEGES sur '$DB_NAME' → '$DB_USER'"

Invoke-PsqlSU "GRANT ALL ON SCHEMA public TO $DB_USER;" -Db $DB_NAME 2>$null | Out-Null
ok "GRANT ALL sur schema public"

Invoke-PsqlSU "ALTER DATABASE $DB_NAME OWNER TO $DB_USER;" | Out-Null
ok "Owner confirmé : $DB_USER"

# ── Extensions ────────────────────────────────────────────────
sep
info "Activation des extensions PostgreSQL..."

foreach ($ext in @("pg_trgm", "unaccent", "uuid-ossp")) {
    $env:PGPASSWORD = $pgSuPassPlain
    $r = & $psql -U postgres -h $DB_HOST -p $DB_PORT -d $DB_NAME `
         -c "CREATE EXTENSION IF NOT EXISTS `"$ext`";" 2>&1
    if ($LASTEXITCODE -eq 0) {
        ok "Extension : $ext"
    } else {
        warn "Extension $ext non disponible (optionnelle)"
    }
}

# ── Test connexion final ──────────────────────────────────────
sep
info "Test de connexion avec '$DB_USER'..."

$env:PGPASSWORD = $DB_PASS
$testUser = & $psql -U $DB_USER -h $DB_HOST -p $DB_PORT -d $DB_NAME `
    -tAc "SELECT 'connexion_ok';" 2>&1

if ($testUser -match "connexion_ok") {
    ok "Connexion réussie : $DB_USER @ ${DB_HOST}:${DB_PORT} / $DB_NAME"
} else {
    Write-Host ""
    warn "Test de connexion échoué. Vérifiez pg_hba.conf :"
    Write-Host "  Fichier : C:\Program Files\PostgreSQL\XX\data\pg_hba.conf" -ForegroundColor Gray
    Write-Host "  Ajoutez (ou vérifiez) :"                                    -ForegroundColor Gray
    Write-Host "    host  $DB_NAME  $DB_USER  127.0.0.1/32  scram-sha-256"   -ForegroundColor Yellow
    Write-Host "  Puis redémarrez PostgreSQL :"                               -ForegroundColor Gray
    Write-Host "    Restart-Service postgresql*"                               -ForegroundColor Yellow
}

# ── Résumé final ──────────────────────────────────────────────
$env:PGPASSWORD = ""
sep
Write-Host "  Base de données prête pour QUANTIS CI TELECOM" -ForegroundColor Green
sep
Write-Host ""
Write-Host "  Récapitulatif :"          -ForegroundColor White
Write-Host "   Base     : $DB_NAME"     -ForegroundColor White
Write-Host "   User     : $DB_USER"     -ForegroundColor White
Write-Host "   Hôte     : ${DB_HOST}:${DB_PORT}" -ForegroundColor White
Write-Host ""
Write-Host "  Prochaines étapes :"      -ForegroundColor White
Write-Host ""
Write-Host "   1.  python manage.py migrate"         -ForegroundColor Cyan
Write-Host "   2.  python manage.py createsuperuser" -ForegroundColor Cyan
Write-Host "   3.  python manage.py runserver"       -ForegroundColor Cyan
Write-Host ""
sep
