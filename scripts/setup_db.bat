@echo off
:: ============================================================
:: QUANTIS CI TELECOM — Création base de données PostgreSQL
:: Script Batch Windows — Double-clic ou exécution directe
:: Usage : scripts\setup_db.bat
:: ============================================================

chcp 65001 >nul 2>&1
setlocal EnableDelayedExpansion

echo.
echo  ────────────────────────────────────────────────────
echo   QUANTIS CI TELECOM — Setup PostgreSQL
echo   Serenae Group ^| Abidjan, Cote d'Ivoire
echo  ────────────────────────────────────────────────────
echo.

:: ── Répertoire du projet ──────────────────────────────────────
set "SCRIPT_DIR=%~dp0"
set "PROJECT_DIR=%SCRIPT_DIR%.."
set "ENV_FILE=%PROJECT_DIR%\.env"
set "ENV_EXAMPLE=%PROJECT_DIR%\.env.example"

:: ── Vérification / création du .env ──────────────────────────
if not exist "%ENV_FILE%" (
    echo  [!] Fichier .env introuvable.
    if exist "%ENV_EXAMPLE%" (
        copy "%ENV_EXAMPLE%" "%ENV_FILE%" >nul
        echo  [!] Fichier .env cree depuis .env.example
        echo  [!] Editez-le avec vos valeurs : notepad "%ENV_FILE%"
        echo.
        set /p CONTINUE="  Continuer avec les valeurs par defaut ? (o/N) : "
        if /i not "!CONTINUE!"=="o" ( echo  Annule. & pause & exit /b 0 )
    ) else (
        echo  [ERREUR] .env.example introuvable.
        pause & exit /b 1
    )
)

:: ── Lecture du .env ───────────────────────────────────────────
set "DB_NAME=quantis_db"
set "DB_USER=quantis_user"
set "DB_PASS=quantis_pass"
set "DB_HOST=localhost"
set "DB_PORT=5432"

for /f "usebackq tokens=1,* delims==" %%A in ("%ENV_FILE%") do (
    set "KEY=%%A"
    set "VAL=%%B"
    :: Supprimer les espaces en début
    for /f "tokens=* delims= " %%C in ("!KEY!") do set "KEY=%%C"
    for /f "tokens=* delims= " %%C in ("!VAL!") do set "VAL=%%C"
    if "!KEY!"=="DB_NAME"     set "DB_NAME=!VAL!"
    if "!KEY!"=="DB_USER"     set "DB_USER=!VAL!"
    if "!KEY!"=="DB_PASSWORD" set "DB_PASS=!VAL!"
    if "!KEY!"=="DB_HOST"     set "DB_HOST=!VAL!"
    if "!KEY!"=="DB_PORT"     set "DB_PORT=!VAL!"
)

echo  Parametres charges depuis .env :
echo    Base de donnees : %DB_NAME%
echo    Utilisateur     : %DB_USER%
echo    Hote / Port     : %DB_HOST%:%DB_PORT%
echo    Mot de passe    : (masque)
echo.

:: ── Détection de psql.exe ─────────────────────────────────────
echo  [...] Recherche de psql.exe...

set "PSQL="
for %%V in (17 16 15 14 13 12) do (
    if exist "C:\Program Files\PostgreSQL\%%V\bin\psql.exe" (
        if "!PSQL!"=="" set "PSQL=C:\Program Files\PostgreSQL\%%V\bin\psql.exe"
    )
)

:: Essai via PATH
if "!PSQL!"=="" (
    where psql >nul 2>&1
    if !errorlevel!==0 (
        for /f "delims=" %%P in ('where psql') do set "PSQL=%%P"
    )
)

if "!PSQL!"=="" (
    echo.
    echo  [ERREUR] psql.exe introuvable.
    echo.
    echo  Installez PostgreSQL : https://www.postgresql.org/download/windows/
    echo  Ou ajoutez le bin au PATH :
    echo    C:\Program Files\PostgreSQL\16\bin
    echo.
    pause & exit /b 1
)

echo  [OK] psql trouve : !PSQL!
echo.

:: ── Mot de passe superuser ────────────────────────────────────
echo  ────────────────────────────────────────────────────
echo  Connexion au superuser PostgreSQL (utilisateur : postgres)
echo  C'est le mot de passe saisi lors de l'installation de PostgreSQL.
echo  ────────────────────────────────────────────────────
echo.
set /p "PG_SU_PASS=  Mot de passe postgres : "
echo.

:: Test connexion superuser
set "PGPASSWORD=!PG_SU_PASS!"
"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -tAc "SELECT 1;" >nul 2>&1
if errorlevel 1 (
    echo.
    echo  [ERREUR] Connexion impossible en tant que postgres.
    echo.
    echo  Causes possibles :
    echo    - Mot de passe incorrect
    echo    - PostgreSQL non demarré ^(cherchez "Services" dans Windows^)
    echo    - pg_hba.conf configuré en peer auth
    echo.
    pause & exit /b 1
)
echo  [OK] Connexion superuser etablie
echo.

:: ── Création / mise à jour de l'utilisateur ───────────────────
echo  ────────────────────────────────────────────────────
echo  Gestion de l'utilisateur '%DB_USER%'...
echo  ────────────────────────────────────────────────────

set "PGPASSWORD=!PG_SU_PASS!"
for /f %%R in ('"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -tAc "SELECT 1 FROM pg_roles WHERE rolname=''%DB_USER%'';"') do set "USER_EXISTS=%%R"

if "!USER_EXISTS!"=="1" (
    echo  [!] L'utilisateur '%DB_USER%' existe deja.
    set /p "UPD=  Mettre a jour son mot de passe ? (o/N) : "
    if /i "!UPD!"=="o" (
        "!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -c "ALTER USER %DB_USER% WITH PASSWORD '%DB_PASS%';" >nul 2>&1
        echo  [OK] Mot de passe mis a jour
    ) else (
        echo  [OK] Utilisateur conserve
    )
) else (
    "!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -c "CREATE USER %DB_USER% WITH PASSWORD '%DB_PASS%' LOGIN;" >nul 2>&1
    if errorlevel 1 (
        echo  [ERREUR] Impossible de creer l'utilisateur '%DB_USER%'
        pause & exit /b 1
    )
    echo  [OK] Utilisateur '%DB_USER%' cree
)
echo.

:: ── Création de la base ───────────────────────────────────────
echo  ────────────────────────────────────────────────────
echo  Gestion de la base '%DB_NAME%'...
echo  ────────────────────────────────────────────────────

set "DB_EXISTS="
for /f %%R in ('"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -tAc "SELECT 1 FROM pg_database WHERE datname=''%DB_NAME%'';"') do set "DB_EXISTS=%%R"

set "CREATE_DB=1"

if "!DB_EXISTS!"=="1" (
    echo  [!] La base '%DB_NAME%' existe deja.
    set /p "REC=  Supprimer et recreer ? ATTENTION : perte de donnees (o/N) : "
    if /i "!REC!"=="o" (
        echo  [...] Fermeture des connexions actives...
        "!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='%DB_NAME%' AND pid <> pg_backend_pid();" >nul 2>&1
        timeout /t 1 >nul
        "!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -c "DROP DATABASE %DB_NAME%;" >nul 2>&1
        echo  [OK] Base '%DB_NAME%' supprimee
    ) else (
        echo  [OK] Base conservee — passage aux permissions
        set "CREATE_DB=0"
    )
)

if "!CREATE_DB!"=="1" (
    echo  [...] Creation de la base '%DB_NAME%' ^(UTF-8^)...
    "!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -c "CREATE DATABASE %DB_NAME% WITH OWNER = %DB_USER% ENCODING = 'UTF8' TEMPLATE = template0;" >nul 2>&1
    if errorlevel 1 (
        echo  [ERREUR] Impossible de creer la base '%DB_NAME%'
        pause & exit /b 1
    )
    echo  [OK] Base '%DB_NAME%' creee ^(UTF-8^)
)
echo.

:: ── Permissions ───────────────────────────────────────────────
echo  ────────────────────────────────────────────────────
echo  Attribution des permissions...
echo  ────────────────────────────────────────────────────

"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -c "GRANT ALL PRIVILEGES ON DATABASE %DB_NAME% TO %DB_USER%;" >nul 2>&1
echo  [OK] GRANT ALL PRIVILEGES sur '%DB_NAME%'

"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -d %DB_NAME% -c "GRANT ALL ON SCHEMA public TO %DB_USER%;" >nul 2>&1
echo  [OK] GRANT ALL sur schema public

"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -c "ALTER DATABASE %DB_NAME% OWNER TO %DB_USER%;" >nul 2>&1
echo  [OK] Owner confirme : %DB_USER%
echo.

:: ── Extensions ────────────────────────────────────────────────
echo  [...] Activation des extensions...

"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -d %DB_NAME% -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;" >nul 2>&1
if not errorlevel 1 echo  [OK] Extension : pg_trgm

"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -d %DB_NAME% -c "CREATE EXTENSION IF NOT EXISTS unaccent;" >nul 2>&1
if not errorlevel 1 echo  [OK] Extension : unaccent

"!PSQL!" -U postgres -h %DB_HOST% -p %DB_PORT% -d %DB_NAME% -c "CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";" >nul 2>&1
if not errorlevel 1 echo  [OK] Extension : uuid-ossp
echo.

:: ── Test connexion final ──────────────────────────────────────
echo  ────────────────────────────────────────────────────
echo  Test de connexion avec '%DB_USER%'...
echo  ────────────────────────────────────────────────────

set "PGPASSWORD=%DB_PASS%"
"!PSQL!" -U %DB_USER% -h %DB_HOST% -p %DB_PORT% -d %DB_NAME% -tAc "SELECT 'ok';" >nul 2>&1
if errorlevel 1 (
    echo.
    echo  [!] Test de connexion echoue.
    echo.
    echo  Ajoutez dans pg_hba.conf :
    echo  ^(C:\Program Files\PostgreSQL\XX\data\pg_hba.conf^)
    echo.
    echo    host  %DB_NAME%  %DB_USER%  127.0.0.1/32  scram-sha-256
    echo.
    echo  Puis redemarrez PostgreSQL dans les Services Windows.
    echo.
) else (
    echo  [OK] Connexion reussie : %DB_USER% @ %DB_HOST%:%DB_PORT% / %DB_NAME%
)

:: ── Résumé ────────────────────────────────────────────────────
echo.
echo  ────────────────────────────────────────────────────
echo   Base de donnees prete pour QUANTIS CI TELECOM
echo  ────────────────────────────────────────────────────
echo.
echo   Prochaines etapes dans ce terminal :
echo.
echo     1.  python manage.py migrate
echo     2.  python manage.py createsuperuser
echo     3.  python manage.py runserver
echo.
echo  ────────────────────────────────────────────────────
echo.
pause
