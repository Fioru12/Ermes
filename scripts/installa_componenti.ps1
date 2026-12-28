# installa_componenti.ps1 - Il lavoro del setup grafico (Setup_Wizard.ps1).
#
# Sta in un processo a parte perche' PowerShell non puo' eseguire uno script in
# un thread di BackgroundWorker: il setup falliva subito e mostrava comunque
# "completata con successo".
#
# Scrive su stdout righe "NN|messaggio" (percentuale). Esce con 1 al primo
# errore; i dettagli sono in logs\setup.log. Chiave e modello del provider
# arrivano dalle variabili ERMES_SETUP_OPENROUTER_KEY e ERMES_SETUP_MODELLO,
# non dalla riga di comando, visibile agli altri utenti.
param(
    [Parameter(Mandatory = $true)][string]$Python,
    [Parameter(Mandatory = $true)][ValidateSet("estratti", "locale", "cloud", "qualita")][string]$Modo,
    [switch]$Verifica,
    [switch]$ConsensoCloud,
    [switch]$Docker,
    [switch]$Collegamento
)

# Con "Stop", in Windows PowerShell 5.1 una riga su stderr di un programma
# esterno diventa un errore anche se il programma e' riuscito.
$ErrorActionPreference = "Continue"
$radice = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $radice
New-Item -ItemType Directory -Force -Path "logs" | Out-Null
$registro = Join-Path $radice "logs\setup.log"
Set-Content -LiteralPath $registro -Value "Setup $(Get-Date -Format s)" -Encoding UTF8

function Write-Avanzamento {
    param([int]$Percento, [string]$Testo)
    [Console]::Out.WriteLine("$Percento|$Testo")
}

function Invoke-Passo {
    param([string]$Cosa, [scriptblock]$Comando)
    $global:LASTEXITCODE = 0
    & $Comando 2>&1 | ForEach-Object { "$_" } | Tee-Object -Variable righe | Out-File -LiteralPath $registro -Append -Encoding UTF8
    if ($LASTEXITCODE -ne 0) {
        $righe | Where-Object { $_.Trim() } | Select-Object -Last 6 | ForEach-Object { Write-Avanzamento 0 "  $_" }
        Write-Avanzamento 0 "ERRORE: $Cosa non riuscita. Dettagli in logs\setup.log"
        exit 1
    }
    $script:Uscita = $righe
}

$ambiente = Join-Path $radice ".venv-ermes\Scripts\python.exe"
if ($Docker) {
    $ambiente = $Python
} else {
    if (-not (Test-Path -LiteralPath $ambiente)) {
        Write-Avanzamento 10 "Creazione dell'ambiente Python..."
        Invoke-Passo "Creazione dell'ambiente Python" { & $Python -m venv .venv-ermes }
    }
    Write-Avanzamento 20 "Installazione delle librerie Python (qualche minuto)..."
    Invoke-Passo "Installazione delle librerie Python" { & $ambiente -m pip install --disable-pip-version-check -r requirements.txt }

    # Dentro la cartella: su Windows "npm --prefix frontend install" cerca
    # package.json in quella corrente.
    Push-Location frontend
    Write-Avanzamento 55 "Installazione dell'interfaccia..."
    Invoke-Passo "Installazione dell'interfaccia" { & npm.cmd install }
    Write-Avanzamento 75 "Compilazione dell'interfaccia..."
    Invoke-Passo "Compilazione dell'interfaccia" { & npm.cmd run build }
    Pop-Location
}

Write-Avanzamento 85 "Creazione delle credenziali di accesso..."
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Invoke-Passo "Creazione delle credenziali" { & $ambiente scripts\provision_local_demo_auth.py --write }

Write-Avanzamento 88 "Configurazione del modello ($Modo)..."
$opzioni = @("--modo", $Modo)
if ($Verifica) { $opzioni += "--verifica" }
if ($ConsensoCloud) { $opzioni += "--consenso-cloud" }
if ($Modo -eq "cloud") { $opzioni += "--modello=$env:ERMES_SETUP_MODELLO" }
if ($Docker) { $opzioni += "--senza-download" }
Invoke-Passo "Configurazione del modello" { & $ambiente scripts\configure_ai.py @opzioni }
$Uscita | Where-Object { $_ -like "AVVISO:*" } | ForEach-Object { Write-Avanzamento 90 $_ }

if ($Docker) {
    Write-Avanzamento 92 "Creazione e avvio dei container (qualche minuto)..."
    Invoke-Passo "Avvio dei container Docker" { & docker compose up -d }
}
if ($Collegamento) {
    Write-Avanzamento 95 "Creazione dell'icona sul Desktop..."
    Invoke-Passo "Creazione dell'icona" { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\CREA_COLLEGAMENTO_DESKTOP.ps1 }
}
Write-Avanzamento 100 "Installazione completata."
exit 0
