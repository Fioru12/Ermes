@echo off
REM Dal collegamento o come amministratore la cartella corrente puo' essere un'altra.
cd /d "%~dp0"
title Ermes Knowledge - Installatore Automatico
color 0B
cls

echo ==============================================================================
echo        ERMES KNOWLEDGE - INSTALLATORE AUTOMATICO ENTERPRISE
echo ==============================================================================
echo.
echo  Questo strumento preparera' l'ambiente completo sul tuo computer:
echo   1. Verifica dei prerequisiti (Python 3.11+ e Node.js)
echo   2. Creazione dell'ambiente virtuale isolato (.venv-ermes)
echo   3. Installazione automatica delle dipendenze Python
echo   4. Installazione e configurazione dell'interfaccia React
echo   5. Configurazione del file .env e credenziali di primo accesso
echo   6. Creazione icona di avvio rapido sul Desktop
echo.
echo ==============================================================================
echo.

REM 1. Verifica Python
echo [1/6] Verifica presenza di Python...
python --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    py --version >nul 2>&1
    if %ERRORLEVEL% NEQ 0 (
        color 0C
        echo.
        echo [ERRORE] Python non e' installato o non e' presente nel PATH di Windows!
        echo Scarica e installa Python 3.11 o 3.12 da https://www.python.org/
        echo IMPORTANTE: Ricordati di spuntare "Add Python to PATH" durante il setup.
        echo.
        pause
        exit /b 1
    )
    set "PY_CMD=py"
) else (
    set "PY_CMD=python"
)
%PY_CMD% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    color 0C
    echo [ERRORE] Serve Python 3.11 o successivo. Versione trovata:
    %PY_CMD% --version
    echo Scaricalo da https://www.python.org/ e ripeti l'installazione.
    pause
    exit /b 1
)
echo      -^> Python rilevato con successo.

REM 2. Verifica Node.js
echo.
echo [2/6] Verifica presenza di Node.js e npm...
call npm.cmd --version >nul 2>&1
if errorlevel 1 (
    color 0C
    echo [ERRORE] Node.js non trovato: senza, l'interfaccia di Ermes non si avvia.
    echo Installa la versione LTS da https://nodejs.org/ e ripeti l'installazione.
    echo In alternativa usa Docker, con AVVIA_DOCKER.bat: li' Node.js non serve.
    pause
    exit /b 1
)
echo      -^> Node.js e npm rilevati con successo.

REM 3. Creazione Ambiente Virtuale Python
echo.
echo [3/6] Configurazione ambiente virtuale Python (.venv-ermes)...
if not exist ".venv-ermes" (
    echo      -^> Creazione del virtual environment in corso...
    %PY_CMD% -m venv .venv-ermes
    if %ERRORLEVEL% NEQ 0 (
        color 0C
        echo [ERRORE] Impossibile creare il virtual environment.
        pause
        exit /b 1
    )
    echo      -^> Virtual environment creato.
) else (
    echo      -^> Virtual environment .venv-ermes gia' esistente.
)

REM 4. Installazione Dipendenze Python
echo.
echo [4/6] Installazione pacchetti e librerie di Ermes...
echo      -^> Aggiornamento pip...
.\.venv-ermes\Scripts\python.exe -m pip install --upgrade pip >nul 2>&1
echo      -^> Installazione requirements.txt...
.\.venv-ermes\Scripts\pip.exe install -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    color 0C
    echo [ERRORE] Si e' verificato un problema durante l'installazione dei requisiti Python.
    pause
    exit /b 1
)
echo      -^> Dipendenze Python installate con successo.

REM 5. Configurazione Frontend React
echo.
echo [5/6] Preparazione interfaccia utente Frontend...
if exist "frontend\package.json" (
    echo      -^> Installazione dipendenze frontend npm...
    REM Si entra nella cartella: su Windows "npm --prefix frontend install" cerca
    REM package.json in quella corrente. "||" perche' npm esce anche con codici
    REM negativi, che "if errorlevel 1" non vede.
    pushd frontend
    call npm.cmd install || (
        color 0C
        echo [ERRORE] Installazione dell'interfaccia non riuscita. Controlla la connessione e riprova.
        pause
        exit /b 1
    )
    echo      -^> Compilazione bundle di produzione...
    call npm.cmd run build || (
        color 0C
        echo [ERRORE] Compilazione dell'interfaccia non riuscita. Il motivo e' nelle righe sopra.
        pause
        exit /b 1
    )
    popd
    echo      -^> Frontend pronto.
) else (
    echo      -^> Cartella frontend non trovata, passaggio ignorato.
)

REM 6. Configurazione Ambiente .env e Accessi
echo.
echo [6/6] Configurazione file .env e credenziali di accesso...
if not exist ".env" (
    if exist ".env.example" (
        echo      -^> Creazione file .env da .env.example...
        copy /y .env.example .env >nul
    )
)
echo      -^> Generazione credenziali sicure di primo accesso...
.\.venv-ermes\Scripts\python.exe scripts\provision_local_demo_auth.py --write
if errorlevel 1 (
    color 0C
    echo [ERRORE] Credenziali di primo accesso non create.
    pause
    exit /b 1
)

REM 6b. Scelta del modello: solo estratti, Ollama locale o API pubblica.
REM Nessuna opzione preselezionata; si puo' rifare con lo stesso comando.
echo.
echo      -^> Scelta del modello di intelligenza artificiale...
.\.venv-ermes\Scripts\python.exe scripts\configure_ai.py

REM 7. Creazione Collegamento sul Desktop
echo.
powershell.exe -ExecutionPolicy Bypass -File "scripts\CREA_COLLEGAMENTO_DESKTOP.ps1"

color 0A
cls
echo ==============================================================================
echo           INSTALLAZIONE DI ERMES KNOWLEDGE COMPLETATA CON SUCCESSO!
echo ==============================================================================
echo.
echo  Tutti i componenti sono configurati e pronti per essere utilizzati.
echo.
echo  Come avviare Ermes:
echo   - Fai doppio clic sul file "AVVIA_ERMES.bat" in questa cartella
echo   - Oppure fai doppio clic sull'icona "Ermes Knowledge" sul Desktop
echo.
echo  Il sistema aprira' automaticamente il browser all'indirizzo:
echo   -^> http://localhost:3000
echo.
echo  Le credenziali generate sono salvate nel file "LOCAL_LOGIN.txt".
echo ==============================================================================
echo.
REM Esplicito: "color" e "cls" possono lasciare un codice di errore.
exit /b 0
