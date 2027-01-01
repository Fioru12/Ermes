; Inno Setup: Ermes-Setup.exe, che si installa su un Windows senza Python,
; Node.js ne' Tesseract e senza privilegi di amministratore.
;
; Impacchetta soltanto build\installer, preparata e controllata da
; prepara_pacchetto.py: nessun segreto e nessun dato di chi compila.
; La CI lo compila e lo prova (job "installer" e "installer-test").
;
; Installazione silenziosa: Ermes-Setup.exe /VERYSILENT [/AI=estratti|locale|qualita]
; Senza /AI vale "estratti", l'unica scelta che non usa alcun modello.

#define MyAppName "Ermes Knowledge"
#define MyAppVersion "2.11.0"
#define MyAppPublisher "Ermes Team"
#define MyAppExeName "Ermes.exe"
#define Pacchetto "..\..\build\installer"

[Setup]
AppId={{E5F1B1C3-8A39-4D92-BB8A-1A8502E10741}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Ermes
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile={#Pacchetto}\LICENSE
OutputDir=..\..\dist-installer
OutputBaseFilename=Ermes-Setup-v{#MyAppVersion}
SetupIconFile={#Pacchetto}\Ermes.ico
UninstallDisplayIcon={app}\Ermes.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
; Il lanciatore tiene questo mutex: non si aggiorna ne' si toglie Ermes mentre gira.
AppMutex=Global\ErmesKnowledgeAppMutex_8502

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Un aggiornamento non deve mescolare librerie e codice di due versioni.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\tesseract"
Type: filesandordirs; Name: "{app}\api"
Type: filesandordirs; Name: "{app}\core"
Type: filesandordirs; Name: "{app}\frontend"

[Files]
Source: "{#Pacchetto}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\Ermes.ico"
Name: "{group}\Cambia come risponde Ermes"; Filename: "{app}\python\python.exe"; Parameters: "scripts\configure_ai.py --pausa"; WorkingDir: "{app}"; IconFilename: "{app}\Ermes.ico"
Name: "{group}\Ermes sugli altri PC dell'ufficio"; Filename: "{app}\python\python.exe"; Parameters: "scripts\rete_ufficio.py --pausa"; WorkingDir: "{app}"; IconFilename: "{app}\Ermes.ico"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\Ermes.ico"; Tasks: desktopicon

[Run]
Filename: "{win}\notepad.exe"; Parameters: """{app}\LOCAL_LOGIN.txt"""; Description: "Mostra nome utente e password per il primo accesso"; Flags: nowait postinstall skipifsilent; Check: PrimaInstallazione
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Solo cio' che Python genera accanto al codice. I dati si chiedono sotto.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\api"
Type: filesandordirs; Name: "{app}\core"
Type: filesandordirs; Name: "{app}\scripts"
Type: filesandordirs; Name: "{app}\config\__pycache__"
; Il profilo della finestra (solo l'accesso ricordato), creato dal lanciatore.
Type: filesandordirs; Name: "{localappdata}\ErmesKnowledge"

[Code]
var
  PaginaModello: TInputOptionWizardPage;
  PaginaCloud: TInputQueryWizardPage;
  Consenso: TNewCheckBox;
  Nuova, Fallita: Boolean;

function SetEnvironmentVariable(Nome, Valore: String): Boolean;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall';

function PrimaInstallazione: Boolean;
begin
  Result := Nuova and FileExists(ExpandConstant('{app}\LOCAL_LOGIN.txt'));
end;

procedure InitializeWizard;
begin
  PaginaModello := CreateInputOptionPage(wpSelectTasks,
    'Come deve rispondere Ermes', 'Si può cambiare dal menu Start, con "Cambia come risponde Ermes".',
    'Scegli una delle possibilità:', True, False);
  PaginaModello.Add('Solo estratti: mostra i passaggi con la fonte. Nessun modello, nessun dato esce dal computer.');
  PaginaModello.Add('Modello locale con Ollama: nessun dato esce, ma servono almeno 16 GB di memoria e Ollama già installato.');
  PaginaModello.Add('API pubblica (OpenRouter): i passaggi pertinenti a ogni domanda vengono inviati al fornitore.');
  PaginaModello.Add('Qualità migliore, con Ollama: capisce anche domande con parole diverse dal testo e controlla le fonti. Più lenta; almeno 16 GB di memoria.');
  if WizardSilent then begin
    if CompareText(ExpandConstant('{param:AI|estratti}'), 'locale') = 0 then
      PaginaModello.SelectedValueIndex := 1
    else if CompareText(ExpandConstant('{param:AI|estratti}'), 'qualita') = 0 then
      PaginaModello.SelectedValueIndex := 3
    else
      PaginaModello.SelectedValueIndex := 0;
  end;

  PaginaCloud := CreateInputQueryPage(PaginaModello.ID,
    'API pubblica', 'Dati del tuo account OpenRouter', '');
  PaginaCloud.Add('Chiave OpenRouter:', True);
  PaginaCloud.Add('ID del modello:', False);
  Consenso := TNewCheckBox.Create(PaginaCloud);
  Consenso.Parent := PaginaCloud.Surface;
  Consenso.Top := PaginaCloud.Edits[1].Top + PaginaCloud.Edits[1].Height + ScaleY(16);
  Consenso.Width := PaginaCloud.SurfaceWidth;
  Consenso.Height := ScaleY(20);
  Consenso.Caption := 'Acconsento a inviare i passaggi dei documenti a OpenRouter';
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if PageID = PaginaModello.ID then
    Result := FileExists(ExpandConstant('{app}\.env'))
  else if PageID = PaginaCloud.ID then
    Result := FileExists(ExpandConstant('{app}\.env')) or (PaginaModello.SelectedValueIndex <> 2);
end;

{ Una cartella piena di file non di Ermes: i permessi e la disinstallazione li toccherebbero. }
function CartellaAltrui: Boolean;
var
  Trovato: TFindRec;
begin
  Result := False;
  if FileExists(AddBackslash(WizardDirValue) + '.env') or FileExists(AddBackslash(WizardDirValue) + 'Ermes.exe') then Exit;
  if FindFirst(AddBackslash(WizardDirValue) + '*', Trovato) then try
    repeat
      if (Trovato.Name <> '.') and (Trovato.Name <> '..') then Result := True;
    until Result or not FindNext(Trovato);
  finally
    FindClose(Trovato);
  end;
end;

{ Fuori dal profilo (per esempio C:\Ermes) Windows lascia leggere e modificare i
  file agli altri utenti del computer: password, chiavi, documenti. Restano solo
  chi installa, gli amministratori e il sistema. }
function ProteggiCartella: Boolean;
var
  Codice: Integer;
begin
  Result := True;
  if Pos(Lowercase(AddBackslash(GetEnv('USERPROFILE'))), Lowercase(ExpandConstant('{app}'))) = 1 then Exit;
  Result := Exec(ExpandConstant('{sys}\icacls.exe'), '"' + ExpandConstant('{app}') + '" /inheritance:r /grant:r "'
    + GetEnv('USERDOMAIN') + '\' + GetEnv('USERNAME') + ':(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F"',
    '', SW_HIDE, ewWaitUntilTerminated, Codice) and (Codice = 0);
  Log('Ermes: permessi della cartella, codice ' + IntToStr(Codice));
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and CartellaAltrui then begin
    SuppressibleMsgBox('La cartella scelta contiene già altri file. Scegline una vuota o nuova.', mbError, MB_OK, IDOK);
    Result := False;
  end else if (CurPageID = PaginaModello.ID) and (PaginaModello.SelectedValueIndex < 0) then begin
    MsgBox('Scegli una delle possibilità per continuare.', mbInformation, MB_OK);
    Result := False;
  end else if CurPageID = PaginaCloud.ID then begin
    if (Trim(PaginaCloud.Values[0]) = '') or (Trim(PaginaCloud.Values[1]) = '')
        or (Pos('"', PaginaCloud.Values[1]) > 0) or not Consenso.Checked then begin
      MsgBox('Servono la chiave, l''ID del modello e il consenso.', mbInformation, MB_OK);
      Result := False;
    end;
  end;
end;

procedure Esegui(Cosa, Parametri: String; Finestra: Integer);
var
  Codice: Integer;
begin
  if Fallita then Exit;
  Log('Ermes: ' + Cosa);
  WizardForm.StatusLabel.Caption := Cosa + '...';
  if not Exec(ExpandConstant('{app}\python\python.exe'), Parametri, ExpandConstant('{app}'),
      Finestra, ewWaitUntilTerminated, Codice) or (Codice <> 0) then begin
    Fallita := True;
    SuppressibleMsgBox(Cosa + ' non riuscita (codice ' + IntToStr(Codice) + '). Ermes non è configurato: '
      + 'riprova l''installazione e, se si ripete, chiedi assistenza.', mbCriticalError, MB_OK, IDOK);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Env, Scelta, Avvisi, Testo: String;
  Righe: TArrayOfString;
  I: Integer;
begin
  if CurStep = ssInstall then
    Nuova := not FileExists(ExpandConstant('{app}\.env'));
  if CurStep <> ssPostInstall then Exit;
  if not ProteggiCartella then begin
    Fallita := True;
    SuppressibleMsgBox('Non riesco a impedire agli altri utenti del computer di leggere la cartella di Ermes. '
      + 'Installa Ermes nella cartella proposta.', mbCriticalError, MB_OK, IDOK);
  end;
  if not Nuova or Fallita then Exit;

  Env := ExpandConstant('{app}\.env');
  if not FileCopy(ExpandConstant('{app}\.env.example'), Env, True) then Fallita := True;
  Esegui('Creazione delle credenziali', 'scripts\provision_local_demo_auth.py --write', SW_HIDE);
  case PaginaModello.SelectedValueIndex of
    1: Scelta := '--modo locale';
    3: Scelta := '--modo qualita';
    2: Scelta := '--modo cloud --consenso-cloud "--modello=' + Trim(PaginaCloud.Values[1]) + '"';
  else
    Scelta := '--modo estratti';
  end;
  Avvisi := ExpandConstant('{tmp}\avvisi.txt');
  Scelta := Scelta + ' "--file-avvisi=' + Avvisi + '"';
  { La chiave passa dall'ambiente, non dalla riga di comando visibile agli altri utenti. }
  if PaginaModello.SelectedValueIndex = 2 then
    SetEnvironmentVariable('ERMES_SETUP_OPENROUTER_KEY', Trim(PaginaCloud.Values[0]));
  { Con Ollama la finestra resta visibile: scarica un modello di diversi GB. }
  if (PaginaModello.SelectedValueIndex = 1) or (PaginaModello.SelectedValueIndex = 3) then
    Esegui('Configurazione del modello', 'scripts\configure_ai.py ' + Scelta, SW_SHOWNORMAL)
  else
    Esegui('Configurazione del modello', 'scripts\configure_ai.py ' + Scelta, SW_HIDE);
  SetEnvironmentVariable('ERMES_SETUP_OPENROUTER_KEY', '');
  { Per esempio: Ollama manca, o il modello non si e' scaricato. }
  if not Fallita and FileExists(Avvisi) and LoadStringsFromFile(Avvisi, Righe) then begin
    Testo := '';
    for I := 0 to GetArrayLength(Righe) - 1 do
      Testo := Testo + Righe[I] + #13#10;
    Log('Ermes, avvisi: ' + Testo);
    SuppressibleMsgBox(Testo, mbInformation, MB_OK, IDOK);
  end;
  { Senza .env la prossima esecuzione riparte da capo invece di credersi un aggiornamento. }
  if Fallita then DeleteFile(Env);
end;

function GetCustomSetupExitCode: Integer;
begin
  if Fallita then Result := 1 else Result := 0;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Nomi: array of String;
  I: Integer;
begin
  if CurUninstallStep <> usPostUninstall then Exit;
  if not DirExists(ExpandConstant('{app}\data')) then Exit;
  { Risposta predefinita, anche in modalita' silenziosa: i dati restano. }
  if SuppressibleMsgBox('Vuoi cancellare anche i documenti, le biblioteche, gli utenti e i backup di Ermes?'
      + #13#10 + 'Non si possono recuperare. Con "No" restano in ' + ExpandConstant('{app}') + '.',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) <> IDYES then Exit;
  Nomi := ['data', 'storage', 'security', 'logs', 'backups', 'documenti', 'chroma_db', 'config', 'per-i-colleghi'];
  for I := 0 to GetArrayLength(Nomi) - 1 do
    DelTree(ExpandConstant('{app}\') + Nomi[I], True, True, True);
  DeleteFile(ExpandConstant('{app}\.env'));
  DeleteFile(ExpandConstant('{app}\LOCAL_LOGIN.txt'));
  RemoveDir(ExpandConstant('{app}'));
end;
