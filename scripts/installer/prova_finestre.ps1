<#
Usa le finestre di Ermes-Setup.exe come farebbe una persona: scelta dell'API
pubblica con consenso, installazione, poi disinstallazione rispondendo "Si" alla
cancellazione dei dati. Lo esegue la CI: CANCELLA la cartella di installazione.

Le finestre si comandano con i messaggi di Windows, senza programmi aggiuntivi.
Salva un'immagine di ogni pagina in .\finestre.
#>
param([Parameter(Mandatory)][string]$Setup, [Parameter(Mandatory)][string]$Cartella)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type @"
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using System.Text;
public class Controllo { public IntPtr H; public string Classe; public string Testo; public bool Attivo; }
public static class Finestre {
  delegate bool Visita(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] static extern bool EnumWindows(Visita v, IntPtr p);
  [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, Visita v, IntPtr p);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode, EntryPoint="SendMessageW")] static extern IntPtr SendText(IntPtr h, int m, IntPtr w, StringBuilder s);
  [DllImport("user32.dll", CharSet=CharSet.Unicode, EntryPoint="SendMessageW")] public static extern IntPtr SetText(IntPtr h, int m, IntPtr w, string s);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, int m, IntPtr w, IntPtr l);
  static Controllo Leggi(IntPtr h) {
    var c = new StringBuilder(256); GetClassName(h, c, 256);
    var t = new StringBuilder(2000); SendText(h, 0x000D, (IntPtr)2000, t);
    return new Controllo { H = h, Classe = c.ToString(), Testo = t.ToString().Replace("&", ""), Attivo = IsWindowEnabled(h) };
  }
  public static List<Controllo> Principali() {
    var l = new List<Controllo>();
    EnumWindows((h, p) => {
      var c = new StringBuilder(256); GetClassName(h, c, 256); string n = c.ToString();
      if (IsWindowVisible(h) && (n == "TWizardForm" || n == "#32770" || n == "TUninstallProgressForm" || n == "Chrome_WidgetWin_1")) l.Add(Leggi(h));
      return true; }, IntPtr.Zero);
    return l;
  }
  public static List<Controllo> Figli(IntPtr padre) {
    var l = new List<Controllo>();
    EnumChildWindows(padre, (h, p) => { if (IsWindowVisible(h)) l.Add(Leggi(h)); return true; }, IntPtr.Zero);
    return l;
  }
}
"@
New-Item -ItemType Directory -Force finestre | Out-Null
$script:numero = 0

function Get-Controlli { foreach ($f in [Finestre]::Principali() | Where-Object { $_.Testo -ne "System Properties" }) { $f; [Finestre]::Figli($f.H) } }

function Save-Immagine([string]$Nome) {
    $script:numero++
    $area = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $immagine = New-Object System.Drawing.Bitmap $area.Width, $area.Height
    [System.Drawing.Graphics]::FromImage($immagine).CopyFromScreen($area.Location, [System.Drawing.Point]::Empty, $area.Size)
    $immagine.Save("$PWD\finestre\$('{0:00}' -f $script:numero)-$Nome.png")
    $immagine.Dispose()
}

function Find-Controllo([string]$Classe, [string]$Testo, [int]$Secondi = 30) {
    $fine = (Get-Date).AddSeconds($Secondi)
    do {
        $trovato = Get-Controlli | Where-Object { $_.Classe -match $Classe -and $_.Testo -match $Testo -and $_.Attivo } | Select-Object -First 1
        if ($trovato) { return $trovato }
        Start-Sleep -Milliseconds 300
    } while ((Get-Date) -lt $fine)
    Save-Immagine "errore"
    Get-Process msedge, chrome, Ermes -ErrorAction SilentlyContinue | Format-Table Name, Id, MainWindowTitle | Out-String | Write-Host
    Get-Controlli | Format-Table Classe, Attivo, Testo -AutoSize | Out-String -Width 200 | Write-Host
    throw "Non trovo '$Testo' ($Classe)"
}

function Invoke-Clic([string]$Testo, [int]$Secondi = 30) {
    $c = Find-Controllo "Button|CheckBox" $Testo $Secondi
    [void][Finestre]::PostMessage($c.H, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)
    Start-Sleep -Milliseconds 700
}

$chiave = "sk-or-prova-della-ci"
$installazione = Start-Process $Setup "/LOG=setup-finestre.log" -PassThru

[void](Find-Controllo "TWizardForm" "Ermes" 60); Save-Immagine "licenza"
Invoke-Clic "^Accetto"; Invoke-Clic "^Avanti"
[void](Find-Controllo "Edit" "Ermes$"); Save-Immagine "cartella"; Invoke-Clic "^Avanti"
Save-Immagine "icona"; Invoke-Clic "^Avanti"

# Nessuna scelta e' preselezionata: "Avanti" deve fermarsi e chiederla.
$elenco = Find-Controllo "TNewCheckListBox" ""
Invoke-Clic "^Avanti"
[void](Find-Controllo "Static|#32770|Text" "Scegli una delle poss"); Save-Immagine "scelta-mancante"; Invoke-Clic "^OK$"
[void][Finestre]::SendMessage($elenco.H, 0x0186, [IntPtr]2, [IntPtr]::Zero)      # LB_SETCURSEL
[void][Finestre]::PostMessage($elenco.H, 0x0100, [IntPtr]0x20, [IntPtr]::Zero)    # barra spaziatrice
[void][Finestre]::PostMessage($elenco.H, 0x0101, [IntPtr]0x20, [IntPtr]::Zero)
Start-Sleep 1; Save-Immagine "modello"; Invoke-Clic "^Avanti"

$consenso = Find-Controllo "CheckBox" "^Acconsento"
$campi = @(Get-Controlli | Where-Object { $_.Classe -match "Edit" })
[void][Finestre]::SetText($campi[0].H, 0x000C, [IntPtr]::Zero, $chiave)
[void][Finestre]::SetText($campi[1].H, 0x000C, [IntPtr]::Zero, "fornitore/modello-di-prova")
# Senza consenso non si prosegue.
Invoke-Clic "^Avanti"; [void](Find-Controllo "Static|#32770|Text" "consenso"); Invoke-Clic "^OK$"
[void][Finestre]::PostMessage($consenso.H, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)
Start-Sleep 1; Save-Immagine "api"; Invoke-Clic "^Avanti"
Save-Immagine "riepilogo"; Invoke-Clic "^Installa"
[void](Find-Controllo "Button" "^Fine" 300); Save-Immagine "fine"

$env_ = Get-Content "$Cartella\.env"
foreach ($riga in "ERMES_LIBRARY_ASSISTANT_MODE=approved_openrouter", "ERMES_LIBRARY_CLOUD_CONSENT=1", "OPENROUTER_API_KEY=$chiave", "OPENROUTER_MODEL=fornitore/modello-di-prova") {
    if ($env_ -notcontains $riga) { throw "Nel .env manca la scelta $($riga.Split('=')[0])" }
}
if (Select-String -Quiet $chiave setup-finestre.log) { throw "La chiave e' finita nel registro dell'installazione" }

# "Fine" con le caselle predefinite: si aprono le credenziali ed Ermes.
Invoke-Clic "^Fine"
if (-not $installazione.WaitForExit(30000)) { throw "L'installer non si e' chiuso" }
foreach ($i in 1..90) {
    curl.exe -fs -o NUL http://127.0.0.1:8502/health
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep 1
}
if ($LASTEXITCODE -ne 0) { throw "Ermes non e' partito dalla pagina finale" }
if (-not (Get-Process notepad -ErrorAction SilentlyContinue)) { throw "Le credenziali non sono state mostrate" }
# Chiuso prima dell'immagine: mostra la password, e l'immagine e' pubblica.
Get-Process notepad | Stop-Process -Force
# La finestra di Ermes e' Edge o Chrome senza barra degli indirizzi.
$orologio = [Diagnostics.Stopwatch]::StartNew()
[void](Find-Controllo "^Chrome_WidgetWin_1$" "Ermes" 90)
Write-Host "Finestra di Ermes aperta $([int]$orologio.Elapsed.TotalSeconds) s dopo che il server risponde"
Start-Sleep 5; Save-Immagine "ermes"

Get-Process Ermes, notepad -ErrorAction SilentlyContinue | Stop-Process -Force
Get-NetTCPConnection -LocalPort 8502 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
Start-Sleep 3

Start-Process "$Cartella\unins000.exe"
Invoke-Clic "^(S.|Yes)$"
[void](Find-Controllo "Static|#32770|Text" "Vuoi cancellare anche" 120); Save-Immagine "cancellare-i-dati"
Invoke-Clic "^(S.|Yes)$"
Start-Sleep 5; Save-Immagine "rimosso"; Invoke-Clic "^OK$"
Start-Sleep 3
if (Test-Path $Cartella) { Get-ChildItem $Cartella -Recurse | Select-Object -First 20 FullName | Out-Host; throw "Con la conferma i dati andavano cancellati" }
Write-Host "FINESTRE_OK: installato dalle finestre con API pubblica, avviato, rimosso con i dati"
exit 0
