<#
.SYNOPSIS
    Installatore Grafico Wizard di Ermes Knowledge per Windows
.DESCRIPTION
    Fornisce una procedura guidata grafica (GUI WPF) a passi per l'installazione,
    configurazione e primo avvio di Ermes Knowledge su Windows.
#>

param(
    [switch]$NoGui,
    # Preme i pulsanti da solo con la scelta "solo estratti". Serve alla CI.
    [switch]$ProvaAutomatica
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $PSScriptRoot
if (-not $scriptDir) { $scriptDir = (Get-Location).Path }

# Path utili
$projectRoot   = $scriptDir
$venvPython    = Join-Path $projectRoot ".venv-ermes\Scripts\python.exe"
$envFile       = Join-Path $projectRoot ".env"
$envExample    = Join-Path $projectRoot ".env.example"

# Funzioni di controllo prerequisiti
function Test-CommandExists {
    param([string]$cmd)
    $res = Get-Command $cmd -ErrorAction SilentlyContinue
    return ($null -ne $res)
}

function Get-PythonStatus {
    # Si esegue davvero: su un Windows nuovo "python" esiste ma e' solo il
    # rimando al Microsoft Store, e una versione vecchia non basta.
    $ErrorActionPreference = "Continue"
    $prova = "import sys; print(sys.version.split()[0]); print(sys.executable); sys.exit(sys.version_info < (3, 11))"
    $trovata = "Non installato"
    foreach ($comando in @(@("python"), @("py", "-3"))) {
        if (-not (Test-CommandExists $comando[0])) { continue }
        $argomenti = @($comando | Select-Object -Skip 1) + @("-c", $prova)
        $righe = @(& $comando[0] @argomenti 2>$null)
        if ($LASTEXITCODE -eq 0 -and $righe.Count -ge 2) {
            return @{ Found = $true; Version = "Python $($righe[0])"; Cmd = $righe[1] }
        }
        if ($righe.Count -ge 2) { $trovata = "Trovato $($righe[0]), serve 3.11 o successivo" }
    }
    return @{ Found = $false; Version = $trovata; Cmd = $null }
}

function Get-NodeStatus {
    if (Test-CommandExists "npm.cmd") {
        $v = (& npm.cmd --version)
        return @{ Found = $true; Version = "npm v$v" }
    }
    return @{ Found = $false; Version = "Non installato" }
}

function Get-DockerStatus {
    if (Test-CommandExists "docker") {
        $v = (& docker --version 2>&1)
        return @{ Found = $true; Version = $v }
    }
    return @{ Found = $false; Version = "Non installato o non avviato" }
}

# Se l'utente richiede modalita' non grafica (fallback console)
if ($NoGui) {
    Write-Host "=== Ermes Knowledge Wizard (Console Mode) ===" -ForegroundColor Cyan
    & "$projectRoot\INSTALLA_ERMES.bat"
    exit 0
}

# Caricamento librerie WPF
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase

[xml]$xaml = @"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Ermes Knowledge - Installazione Guidata (Setup Wizard)"
        Height="540" Width="760"
        WindowStartupLocation="CenterScreen"
        ResizeMode="CanMinimize"
        Background="#0F172A"
        FontFamily="Segoe UI">
    <Window.Resources>
        <Style TargetType="Button">
            <Setter Property="Padding" Value="14,6"/>
            <Setter Property="FontSize" Value="13"/>
            <Setter Property="FontWeight" Value="SemiBold"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="BorderThickness" Value="0"/>
            <Setter Property="Foreground" Value="White"/>
            <Setter Property="Background" Value="#2563EB"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border Background="{TemplateBinding Background}" CornerRadius="6" Padding="{TemplateBinding Padding}">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>
    </Window.Resources>

    <Grid>
        <Grid.ColumnDefinitions>
            <ColumnDefinition Width="220"/>
            <ColumnDefinition Width="*"/>
        </Grid.ColumnDefinitions>

        <!-- Barra Laterale Sinistra (Branding e Passi) -->
        <Border Grid.Column="0" Background="#1E293B" BorderBrush="#334155" BorderThickness="0,0,1,0" Padding="20">
            <DockPanel LastChildFill="True">
                <!-- Header Branding -->
                <StackPanel DockPanel.Dock="Top" Margin="0,0,0,24">
                    <Border Width="64" Height="64" CornerRadius="14" Background="#2563EB" Margin="0,0,0,12" HorizontalAlignment="Left">
                        <TextBlock Text="EK" FontSize="26" FontWeight="Bold" Foreground="White" HorizontalAlignment="Center" VerticalAlignment="Center"/>
                    </Border>
                    <TextBlock Text="Ermes Knowledge" FontSize="18" FontWeight="Bold" Foreground="White"/>
                    <TextBlock Text="v2.2.6 Enterprise Setup" FontSize="12" Foreground="#94A3B8" Margin="0,2,0,0"/>
                </StackPanel>

                <!-- Indicatori dei Passi del Wizard -->
                <StackPanel VerticalAlignment="Center">
                    <TextBlock x:Name="StepInd1" Text="1. Benvenuto" FontSize="13" Foreground="#38BDF8" FontWeight="Bold" Margin="0,8"/>
                    <TextBlock x:Name="StepInd2" Text="2. Modalita' Setup" FontSize="13" Foreground="#64748B" Margin="0,8"/>
                    <TextBlock x:Name="StepIndAi" Text="3. Intelligenza artificiale" FontSize="13" Foreground="#64748B" Margin="0,8"/>
                    <TextBlock x:Name="StepInd3" Text="4. Controllo Requisiti" FontSize="13" Foreground="#64748B" Margin="0,8"/>
                    <TextBlock x:Name="StepInd4" Text="5. Installazione" FontSize="13" Foreground="#64748B" Margin="0,8"/>
                    <TextBlock x:Name="StepInd5" Text="6. Completamento" FontSize="13" Foreground="#64748B" Margin="0,8"/>
                </StackPanel>

                <!-- Footer Laterale -->
                <TextBlock DockPanel.Dock="Bottom" Text="Sicuro - Local First - Evidence Based" FontSize="10" Foreground="#475569" TextWrapping="Wrap"/>
            </DockPanel>
        </Border>

        <!-- Area Contenuti Destra -->
        <Grid Grid.Column="1" Background="#0F172A" Margin="24">
            <Grid.RowDefinitions>
                <RowDefinition Height="*"/>
                <RowDefinition Height="Auto"/>
            </Grid.RowDefinitions>

            <!-- PAGINA 1: BENVENUTO -->
            <StackPanel x:Name="Page1" Visibility="Visible" Grid.Row="0">
                <TextBlock Text="Benvenuto in Ermes Knowledge" FontSize="22" FontWeight="Bold" Foreground="White" Margin="0,0,0,8"/>
                <TextBlock Text="Piattaforma Sovrana di Enterprise Document Intelligence" FontSize="13" Foreground="#38BDF8" Margin="0,0,0,16"/>
                <TextBlock Text="Questa procedura guidata configurera' il sistema sul tuo computer in pochi minuti, preparando l'ambiente locale, i modelli di embedding e l'interfaccia web." FontSize="13" Foreground="#CBD5E1" TextWrapping="Wrap" LineHeight="20" Margin="0,0,0,16"/>
                
                <Border Background="#1E293B" CornerRadius="8" Padding="14" Margin="0,0,0,16">
                    <StackPanel>
                        <TextBlock Text="Caratteristiche Principali:" FontSize="13" FontWeight="SemiBold" Foreground="White" Margin="0,0,0,8"/>
                        <TextBlock Text="[x] 100% Locale e Privato: i tuoi file non lasciano il perimetro aziendale" FontSize="12" Foreground="#94A3B8" Margin="0,3"/>
                        <TextBlock Text="[x] Evidence-First: ogni risposta cita l'esatta pagina del documento" FontSize="12" Foreground="#94A3B8" Margin="0,3"/>
                        <TextBlock Text="[x] Streaming Real-Time: risposte istantanee token-by-token (SSE)" FontSize="12" Foreground="#94A3B8" Margin="0,3"/>
                        <TextBlock Text="[x] Multi-Formato: PDF con OCR, DOCX, XLSX, TXT, Markdown e NAS" FontSize="12" Foreground="#94A3B8" Margin="0,3"/>
                    </StackPanel>
                </Border>
                <TextBlock Text="Fai clic su 'Avanti' per selezionare la modalita' di installazione." FontSize="12" Foreground="#64748B"/>
            </StackPanel>

            <!-- PAGINA 2: MODALITA INSTALLAZIONE -->
            <StackPanel x:Name="Page2" Visibility="Collapsed" Grid.Row="0">
                <TextBlock Text="Scegli la modalita' di installazione" FontSize="20" FontWeight="Bold" Foreground="White" Margin="0,0,0,6"/>
                <TextBlock Text="Seleziona come desideri eseguire Ermes Knowledge sul tuo computer." FontSize="13" Foreground="#94A3B8" Margin="0,0,0,16"/>

                <Border Background="#1E293B" CornerRadius="8" Padding="14" Margin="0,0,0,12">
                    <StackPanel>
                        <RadioButton x:Name="RadioStandalone" GroupName="Mode" IsChecked="True" Foreground="White" FontSize="14" FontWeight="SemiBold">
                            <TextBlock Text="Installazione Standalone (Consigliata per Windows)" Margin="6,0,0,0"/>
                        </RadioButton>
                        <TextBlock Text="Esegue Ermes direttamente su Windows creando un ambiente Python isolato. Ideale per la massima velocita' e per PC individuali." FontSize="12" Foreground="#94A3B8" Margin="26,4,0,0" TextWrapping="Wrap"/>
                    </StackPanel>
                </Border>

                <Border Background="#1E293B" CornerRadius="8" Padding="14" Margin="0,0,0,16">
                    <StackPanel>
                        <RadioButton x:Name="RadioDocker" GroupName="Mode" Foreground="White" FontSize="14" FontWeight="SemiBold">
                            <TextBlock Text="Installazione con Docker Compose" Margin="6,0,0,0"/>
                        </RadioButton>
                        <TextBlock Text="Esegue l'intero stack (Frontend + Backend + Nginx) all'interno di container Docker. Ideale per server aziendali o sistemisti." FontSize="12" Foreground="#94A3B8" Margin="26,4,0,0" TextWrapping="Wrap"/>
                    </StackPanel>
                </Border>

                <CheckBox x:Name="CheckDesktopShortcut" IsChecked="True" Foreground="White" FontSize="13" Margin="4,4,0,0">
                    <TextBlock Text="Crea un'icona di avvio rapido sul Desktop di Windows" Margin="4,0,0,0"/>
                </CheckBox>
            </StackPanel>

            <!-- PAGINA AI: SCELTA DEL MODELLO (scripts/configure_ai.py) -->
            <ScrollViewer x:Name="PageAi" Visibility="Collapsed" Grid.Row="0" VerticalScrollBarVisibility="Auto">
            <StackPanel>
                <TextBlock Text="Come deve rispondere Ermes?" FontSize="20" FontWeight="Bold" Foreground="White" Margin="0,0,0,6"/>
                <TextBlock Text="Scegli tu: nessuna opzione e' preselezionata. Potrai cambiarla in seguito, anche biblioteca per biblioteca." FontSize="13" Foreground="#94A3B8" Margin="0,0,0,12" TextWrapping="Wrap"/>

                <Border Background="#1E293B" CornerRadius="8" Padding="12" Margin="0,0,0,8">
                    <StackPanel>
                        <RadioButton x:Name="RadioAiExcerpts" GroupName="Ai" Foreground="White" FontSize="14" FontWeight="SemiBold">
                            <TextBlock Text="Solo estratti (nessun modello)" Margin="6,0,0,0"/>
                        </RadioButton>
                        <TextBlock Text="Mostra i passaggi pertinenti con la fonte, senza generare testo. Funziona su qualunque computer e nessun dato esce." FontSize="12" Foreground="#94A3B8" Margin="26,4,0,0" TextWrapping="Wrap"/>
                    </StackPanel>
                </Border>

                <Border Background="#1E293B" CornerRadius="8" Padding="12" Margin="0,0,0,8">
                    <StackPanel>
                        <RadioButton x:Name="RadioAiLocal" GroupName="Ai" Foreground="White" FontSize="14" FontWeight="SemiBold">
                            <TextBlock Text="Modello locale con Ollama" Margin="6,0,0,0"/>
                        </RadioButton>
                        <TextBlock Text="Risposte scritte da un modello che gira su questo computer: nessun dato esce, ma serve memoria." FontSize="12" Foreground="#94A3B8" Margin="26,4,0,0" TextWrapping="Wrap"/>
                        <TextBlock x:Name="TxtAiHardware" Text="" FontSize="12" Foreground="#EAB308" Margin="26,4,0,0" TextWrapping="Wrap"/>
                    </StackPanel>
                </Border>

                <Border Background="#1E293B" CornerRadius="8" Padding="12" Margin="0,0,0,8">
                    <StackPanel>
                        <RadioButton x:Name="RadioAiCloud" GroupName="Ai" Foreground="White" FontSize="14" FontWeight="SemiBold">
                            <TextBlock Text="API pubblica (OpenRouter)" Margin="6,0,0,0"/>
                        </RadioButton>
                        <TextBlock Text="Funziona anche su un computer modesto. I passaggi dei documenti pertinenti a ogni domanda vengono inviati al provider." FontSize="12" Foreground="#94A3B8" Margin="26,4,0,0" TextWrapping="Wrap"/>
                        <StackPanel x:Name="PanelAiCloud" Margin="26,8,0,0" Visibility="Collapsed">
                            <TextBlock Text="Chiave OpenRouter (openrouter.ai/keys)" FontSize="12" Foreground="White"/>
                            <PasswordBox x:Name="PwdAiKey" Margin="0,2,0,6" Padding="4"/>
                            <TextBlock Text="ID del modello (copialo dalla pagina del modello su openrouter.ai/models)" FontSize="12" Foreground="White" TextWrapping="Wrap"/>
                            <TextBox x:Name="TxtAiModel" Margin="0,2,0,6" Padding="4"/>
                            <CheckBox x:Name="CheckAiConsent" Foreground="White" FontSize="12">
                                <TextBlock Text="Acconsento a inviare a OpenRouter i passaggi dei documenti pertinenti alle domande." TextWrapping="Wrap" Margin="4,0,0,0"/>
                            </CheckBox>
                        </StackPanel>
                    </StackPanel>
                </Border>

                <CheckBox x:Name="CheckAiVerify" IsEnabled="False" Foreground="White" FontSize="13" Margin="4,4,0,0">
                    <TextBlock x:Name="TxtAiVerify" Text="Attiva la verifica dell'evidenza: scarta i passaggi che non rispondono davvero alla domanda. Costa una chiamata al modello per passaggio e scarta anche alcune risposte giuste." TextWrapping="Wrap" Margin="4,0,0,0"/>
                </CheckBox>
                <TextBlock x:Name="TxtAiAdvice" Text="Scegli una delle tre opzioni per continuare." FontSize="12" Foreground="#38BDF8" Margin="4,8,0,0" TextWrapping="Wrap"/>
            </StackPanel>
            </ScrollViewer>

            <!-- PAGINA 3: CONTROLLO REQUISITI -->
            <StackPanel x:Name="Page3" Visibility="Collapsed" Grid.Row="0">
                <TextBlock Text="Verifica dei Prerequisiti" FontSize="20" FontWeight="Bold" Foreground="White" Margin="0,0,0,6"/>
                <TextBlock Text="Controllo dei componenti necessari prima di procedere all'installazione." FontSize="13" Foreground="#94A3B8" Margin="0,0,0,16"/>

                <Border Background="#1E293B" CornerRadius="8" Padding="14" Margin="0,0,0,12">
                    <Grid>
                        <Grid.ColumnDefinitions>
                            <ColumnDefinition Width="36"/>
                            <ColumnDefinition Width="*"/>
                            <ColumnDefinition Width="Auto"/>
                        </Grid.ColumnDefinitions>
                        <TextBlock Text="PY" FontSize="14" FontWeight="Bold" Foreground="#38BDF8" VerticalAlignment="Center" Margin="0,0,8,0"/>
                        <StackPanel Grid.Column="1" VerticalAlignment="Center">
                            <TextBlock Text="Python (3.11 o 3.12)" FontSize="13" FontWeight="SemiBold" Foreground="White"/>
                            <TextBlock x:Name="TxtPythonStatus" Text="Verifica in corso..." FontSize="12" Foreground="#94A3B8"/>
                        </StackPanel>
                        <TextBlock x:Name="BadgePython" Grid.Column="2" Text="OK" FontSize="13" FontWeight="Bold" Foreground="#EAB308" VerticalAlignment="Center"/>
                    </Grid>
                </Border>

                <Border Background="#1E293B" CornerRadius="8" Padding="14" Margin="0,0,0,12">
                    <Grid>
                        <Grid.ColumnDefinitions>
                            <ColumnDefinition Width="36"/>
                            <ColumnDefinition Width="*"/>
                            <ColumnDefinition Width="Auto"/>
                        </Grid.ColumnDefinitions>
                        <TextBlock Text="JS" FontSize="14" FontWeight="Bold" Foreground="#38BDF8" VerticalAlignment="Center" Margin="0,0,8,0"/>
                        <StackPanel Grid.Column="1" VerticalAlignment="Center">
                            <TextBlock Text="Node.js e npm (Frontend React)" FontSize="13" FontWeight="SemiBold" Foreground="White"/>
                            <TextBlock x:Name="TxtNodeStatus" Text="Verifica in corso..." FontSize="12" Foreground="#94A3B8"/>
                        </StackPanel>
                        <TextBlock x:Name="BadgeNode" Grid.Column="2" Text="OK" FontSize="13" FontWeight="Bold" Foreground="#EAB308" VerticalAlignment="Center"/>
                    </Grid>
                </Border>

                <Border Background="#1E293B" CornerRadius="8" Padding="14" Margin="0,0,0,12">
                    <Grid>
                        <Grid.ColumnDefinitions>
                            <ColumnDefinition Width="36"/>
                            <ColumnDefinition Width="*"/>
                            <ColumnDefinition Width="Auto"/>
                        </Grid.ColumnDefinitions>
                        <TextBlock Text="DK" FontSize="14" FontWeight="Bold" Foreground="#38BDF8" VerticalAlignment="Center" Margin="0,0,8,0"/>
                        <StackPanel Grid.Column="1" VerticalAlignment="Center">
                            <TextBlock Text="Docker Desktop (Opzionale)" FontSize="13" FontWeight="SemiBold" Foreground="White"/>
                            <TextBlock x:Name="TxtDockerStatus" Text="Verifica in corso..." FontSize="12" Foreground="#94A3B8"/>
                        </StackPanel>
                        <TextBlock x:Name="BadgeDocker" Grid.Column="2" Text="--" FontSize="13" FontWeight="Bold" Foreground="#94A3B8" VerticalAlignment="Center"/>
                    </Grid>
                </Border>

                <TextBlock x:Name="TxtPrereqAdvice" Text="Tutti i prerequisiti principali sono soddisfatti. Premi 'Installa Ora' per procedere." FontSize="12" Foreground="#38BDF8" Margin="4,4,0,0" TextWrapping="Wrap"/>
            </StackPanel>

            <!-- PAGINA 4: INSTALLAZIONE IN CORSO -->
            <StackPanel x:Name="Page4" Visibility="Collapsed" Grid.Row="0">
                <TextBlock Text="Installazione in corso..." FontSize="20" FontWeight="Bold" Foreground="White" Margin="0,0,0,6"/>
                <TextBlock x:Name="TxtInstallStatus" Text="Preparazione ambiente..." FontSize="13" Foreground="#38BDF8" Margin="0,0,0,16"/>

                <ProgressBar x:Name="InstallProgressBar" Height="10" Value="10" Maximum="100" Margin="0,0,0,16" Background="#1E293B" Foreground="#2563EB"/>

                <Border Background="#1E293B" CornerRadius="8" Padding="12" Height="200">
                    <ScrollViewer x:Name="LogScrollViewer" VerticalScrollBarVisibility="Auto">
                        <TextBox x:Name="TxtInstallLog" Background="Transparent" Foreground="#94A3B8" BorderThickness="0" FontFamily="Consolas" FontSize="11" TextWrapping="Wrap" IsReadOnly="True"/>
                    </ScrollViewer>
                </Border>
            </StackPanel>

            <!-- PAGINA 5: COMPLETAMENTO -->
            <StackPanel x:Name="Page5" Visibility="Collapsed" Grid.Row="0">
                <TextBlock Text="Installazione Completata con Successo!" FontSize="22" FontWeight="Bold" Foreground="#4ADE80" Margin="0,0,0,6"/>
                <TextBlock Text="Ermes Knowledge e' stato configurato ed e' pronto all'uso." FontSize="13" Foreground="#CBD5E1" Margin="0,0,0,16"/>

                <Border Background="#1E293B" CornerRadius="8" Padding="14" Margin="0,0,0,16">
                    <StackPanel>
                        <TextBlock Text="Credenziali di Accesso Generate:" FontSize="13" FontWeight="SemiBold" Foreground="White" Margin="0,0,0,8"/>
                        <TextBlock Text="URL Accesso: http://localhost:3000 (con Docker: http://localhost:8502)" FontSize="12" Foreground="#38BDF8" Margin="0,2"/>
                        <TextBlock Text="Username: admin" FontSize="12" Foreground="#94A3B8" Margin="0,2"/>
                        <TextBlock Text="File credenziali: salvate in sicurezza nel file LOCAL_LOGIN.txt" FontSize="12" Foreground="#94A3B8" Margin="0,2"/>
                    </StackPanel>
                </Border>

                <CheckBox x:Name="CheckLaunchNow" IsChecked="True" Foreground="White" FontSize="13" Margin="4,0,0,12">
                    <TextBlock Text="Avvia subito Ermes Knowledge e apri il browser" Margin="4,0,0,0"/>
                </CheckBox>

                <TextBlock Text="Puoi avviare Ermes in qualunque momento dal Desktop o con il file 'AVVIA_ERMES.bat'." FontSize="12" Foreground="#64748B" TextWrapping="Wrap"/>
            </StackPanel>

            <!-- BARRA PULSANTI DI NAVIGAZIONE IN BASSO -->
            <Border Grid.Row="1" BorderBrush="#334155" BorderThickness="0,1,0,0" Padding="0,16,0,0">
                <DockPanel LastChildFill="False">
                    <Button x:Name="BtnCancel" Content="Annulla" DockPanel.Dock="Left" Background="#334155" Width="90"/>
                    <Button x:Name="BtnNext" Content="Avanti >" DockPanel.Dock="Right" Width="110"/>
                    <Button x:Name="BtnBack" Content="&lt; Indietro" DockPanel.Dock="Right" Background="#334155" Width="90" Margin="0,0,10,0" Visibility="Collapsed"/>
                </DockPanel>
            </Border>
        </Grid>
    </Grid>
</Window>
"@

$reader = (New-Object System.Xml.XmlNodeReader $xaml)
$window = [System.Windows.Markup.XamlReader]::Load($reader)

# Mappa elementi per nome
$xaml.SelectNodes("//*[@*[local-name()='Name']]") | ForEach-Object {
    Set-Variable -Name ($_.Name) -Value $window.FindName($_.Name) -Scope Script
}

# Variabile di stato del passo corrente
$script:CurrentStep = 1

function Update-WizardUI {
    # Reset indicatori laterali
    $StepInd1.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#64748B")
    $StepInd2.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#64748B")
    $StepIndAi.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#64748B")
    $StepInd3.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#64748B")
    $StepInd4.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#64748B")
    $StepInd5.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#64748B")
    $StepInd1.FontWeight = [System.Windows.FontWeights]::Normal
    $StepInd2.FontWeight = [System.Windows.FontWeights]::Normal
    $StepIndAi.FontWeight = [System.Windows.FontWeights]::Normal
    $StepInd3.FontWeight = [System.Windows.FontWeights]::Normal
    $StepInd4.FontWeight = [System.Windows.FontWeights]::Normal
    $StepInd5.FontWeight = [System.Windows.FontWeights]::Normal

    $Page1.Visibility = [System.Windows.Visibility]::Collapsed
    $Page2.Visibility = [System.Windows.Visibility]::Collapsed
    $PageAi.Visibility = [System.Windows.Visibility]::Collapsed
    $Page3.Visibility = [System.Windows.Visibility]::Collapsed
    $Page4.Visibility = [System.Windows.Visibility]::Collapsed
    $Page5.Visibility = [System.Windows.Visibility]::Collapsed

    $activeBrush = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#38BDF8")

    switch ($script:CurrentStep) {
        1 {
            $Page1.Visibility = [System.Windows.Visibility]::Visible
            $StepInd1.Foreground = $activeBrush
            $StepInd1.FontWeight = [System.Windows.FontWeights]::Bold
            $BtnBack.Visibility = [System.Windows.Visibility]::Collapsed
            $BtnNext.Content = "Avanti >"
            $BtnNext.IsEnabled = $true
        }
        2 {
            $Page2.Visibility = [System.Windows.Visibility]::Visible
            $StepInd2.Foreground = $activeBrush
            $StepInd2.FontWeight = [System.Windows.FontWeights]::Bold
            $BtnBack.Visibility = [System.Windows.Visibility]::Visible
            $BtnNext.Content = "Avanti >"
            $BtnNext.IsEnabled = $true
        }
        3 {
            $PageAi.Visibility = [System.Windows.Visibility]::Visible
            $StepIndAi.Foreground = $activeBrush
            $StepIndAi.FontWeight = [System.Windows.FontWeights]::Bold
            $BtnBack.Visibility = [System.Windows.Visibility]::Visible
            $BtnNext.Content = "Avanti >"
            Update-AiChoice
        }
        4 {
            $Page3.Visibility = [System.Windows.Visibility]::Visible
            $StepInd3.Foreground = $activeBrush
            $StepInd3.FontWeight = [System.Windows.FontWeights]::Bold
            $BtnBack.Visibility = [System.Windows.Visibility]::Visible
            $BtnNext.Content = "Installa Ora"
            $BtnNext.Visibility = [System.Windows.Visibility]::Visible
            Run-PrereqCheck
        }
        5 {
            $Page4.Visibility = [System.Windows.Visibility]::Visible
            $StepInd4.Foreground = $activeBrush
            $StepInd4.FontWeight = [System.Windows.FontWeights]::Bold
            $BtnBack.Visibility = [System.Windows.Visibility]::Collapsed
            $BtnNext.Visibility = [System.Windows.Visibility]::Collapsed
            $BtnCancel.IsEnabled = $false
        }
        6 {
            $Page5.Visibility = [System.Windows.Visibility]::Visible
            $StepInd5.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#4ADE80")
            $StepInd5.FontWeight = [System.Windows.FontWeights]::Bold
            $BtnBack.Visibility = [System.Windows.Visibility]::Collapsed
            $BtnNext.Visibility = [System.Windows.Visibility]::Visible
            $BtnNext.Content = "Fine e Avvia"
            $BtnNext.IsEnabled = $true
            $BtnCancel.Visibility = [System.Windows.Visibility]::Collapsed
        }
    }
}

# Scelta del modello: le regole (RAM, consenso, chiave) stanno in
# scripts/configure_ai.py, che e' testato; qui solo la raccolta dei dati.
function Get-RamGb {
    try {
        $bytes = (Get-CimInstance -ClassName Win32_ComputerSystem).TotalPhysicalMemory
        return [math]::Round($bytes / 1GB, 1)
    } catch {
        return $null
    }
}

function Update-AiChoice {
    $cloud = [bool]$RadioAiCloud.IsChecked
    $local = [bool]$RadioAiLocal.IsChecked
    $chosen = $cloud -or $local -or [bool]$RadioAiExcerpts.IsChecked
    $PanelAiCloud.Visibility = if ($cloud) { [System.Windows.Visibility]::Visible } else { [System.Windows.Visibility]::Collapsed }
    # La verifica richiede un modello: con "solo estratti" non c'e'.
    $CheckAiVerify.IsEnabled = ($cloud -or $local)
    if (-not ($cloud -or $local)) { $CheckAiVerify.IsChecked = $false }
    # In locale la casella accende la combinazione misurata (modo "qualita"):
    # ricerca per significato e verifica insieme.
    $TxtAiVerify.Text = if ($local) {
        "Qualita' migliore: capisce anche domande con parole diverse dal testo e controlla le fonti. Risposte piu' lente; servono almeno 16 GB di memoria."
    } else {
        "Attiva la verifica dell'evidenza: scarta i passaggi che non rispondono davvero alla domanda. Costa una chiamata al modello per passaggio e scarta anche alcune risposte giuste."
    }

    if ($local) {
        $ram = Get-RamGb
        $ollama = if (Test-CommandExists "ollama") { "Ollama trovato." } else { "Ollama non trovato: installalo da ollama.com, il modello verra' scaricato dopo." }
        if ($null -eq $ram) {
            $TxtAiHardware.Text = "Memoria non rilevata. $ollama"
        } elseif ($ram -lt 8) {
            $TxtAiHardware.Text = "$ram GB di RAM: un modello locale sara' molto lento. Valuta l'API pubblica. $ollama"
        } elseif ($ram -lt 15) {
            $TxtAiHardware.Text = "$ram GB di RAM: verra' usato il modello piu' leggero. $ollama"
        } else {
            $TxtAiHardware.Text = "$ram GB di RAM: sufficienti. $ollama"
        }
    } else {
        $TxtAiHardware.Text = ""
    }

    $ok = $chosen
    $advice = "Scegli una delle tre opzioni per continuare."
    if ($cloud) {
        if (-not $PwdAiKey.Password.Trim() -or -not $TxtAiModel.Text.Trim()) {
            $ok = $false
            $advice = "Inserisci chiave e ID del modello."
        } elseif (-not $CheckAiConsent.IsChecked) {
            $ok = $false
            $advice = "Serve il consenso esplicito all'invio dei passaggi."
        }
    }
    if ($ok) { $advice = "Scelta pronta. Potrai cambiarla rilanciando scripts\configure_ai.py." }
    $TxtAiAdvice.Text = $advice
    if ($script:CurrentStep -eq 3) { $BtnNext.IsEnabled = $ok }
}

function Run-PrereqCheck {
    $py = Get-PythonStatus
    if ($py.Found) {
        $TxtPythonStatus.Text = $py.Version
        $BadgePython.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#4ADE80")
        $BadgePython.Text = "OK"
    } else {
        $TxtPythonStatus.Text = "$($py.Version). Scarica Python da python.org"
        $BadgePython.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#EF4444")
        $BadgePython.Text = "NO"
    }

    $node = Get-NodeStatus
    if ($node.Found) {
        $TxtNodeStatus.Text = $node.Version
        $BadgeNode.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#4ADE80")
        $BadgeNode.Text = "OK"
    } else {
        $TxtNodeStatus.Text = "Non trovato. Scarica Node.js LTS da nodejs.org (non serve con Docker)."
        $BadgeNode.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#EAB308")
        $BadgeNode.Text = "WARN"
    }

    $dock = Get-DockerStatus
    if ($dock.Found) {
        $TxtDockerStatus.Text = $dock.Version
        $BadgeDocker.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#4ADE80")
        $BadgeDocker.Text = "OK"
    } else {
        $TxtDockerStatus.Text = "Non attivo (necessario solo per modalita' Docker)"
        $BadgeDocker.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#94A3B8")
        $BadgeDocker.Text = "--"
    }

    if ($RadioDocker.IsChecked -and -not $dock.Found) {
        $BtnNext.IsEnabled = $false
        $TxtPrereqAdvice.Text = "La modalita' Docker richiede Docker Desktop in esecuzione."
        $TxtPrereqAdvice.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#EF4444")
    } elseif (-not $py.Found) {
        $BtnNext.IsEnabled = $false
        $TxtPrereqAdvice.Text = "Serve Python 3.11 o successivo (con Docker, per creare le credenziali)."
        $TxtPrereqAdvice.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#EF4444")
    } elseif ($RadioStandalone.IsChecked -and -not $node.Found) {
        $BtnNext.IsEnabled = $false
        $TxtPrereqAdvice.Text = "Serve Node.js: senza, l'interfaccia di Ermes non si avvia."
        $TxtPrereqAdvice.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#EF4444")
    } else {
        $BtnNext.IsEnabled = $true
        $TxtPrereqAdvice.Text = "Prerequisiti verificati. Fai clic su 'Installa Ora' per avviare il processo."
        $TxtPrereqAdvice.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#38BDF8")
    }
}

# Il lavoro sta in installa_componenti.ps1, in un altro processo; qui se ne
# leggono le righe "NN|messaggio" mentre arrivano.
function Read-Avanzamento {
    $righe = @(Get-Content -LiteralPath $script:FileUscita -ErrorAction SilentlyContinue)
    foreach ($riga in ($righe | Select-Object -Skip $script:RigheLette)) {
        $script:RigheLette++
        $percento, $testo = $riga -split '\|', 2
        if ($null -eq $testo) { continue }
        if ([int]$percento -gt 0) { $InstallProgressBar.Value = [int]$percento }
        $TxtInstallStatus.Text = $testo
        $TxtInstallLog.AppendText("[$((Get-Date).ToString('HH:mm:ss'))] $testo`r`n")
        $LogScrollViewer.ScrollToEnd()
    }
}

function Start-InstallationProcess {
    $script:CurrentStep = 5
    Update-WizardUI
    $TxtInstallStatus.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#38BDF8")

    $modo = if ($RadioAiCloud.IsChecked) { "cloud" } elseif ($RadioAiLocal.IsChecked) { "locale" } else { "estratti" }
    $qualita = $modo -eq "locale" -and $CheckAiVerify.IsChecked
    if ($qualita) { $modo = "qualita" }
    $python = (Get-PythonStatus).Cmd
    $argomenti = "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\installa_componenti.ps1`" -Python `"$python`" -Modo $modo"
    if ($CheckAiVerify.IsChecked -and -not $qualita) { $argomenti += " -Verifica" }
    if ($modo -eq "cloud") { $argomenti += " -ConsensoCloud" }
    if ($RadioDocker.IsChecked) { $argomenti += " -Docker" }
    if ($CheckDesktopShortcut.IsChecked) { $argomenti += " -Collegamento" }

    $script:FileUscita = [System.IO.Path]::GetTempFileName()
    $script:RigheLette = 0
    # Il figlio eredita le variabili; subito dopo si tolgono da questo processo.
    if ($modo -eq "cloud") {
        $env:ERMES_SETUP_OPENROUTER_KEY = $PwdAiKey.Password.Trim()
        $env:ERMES_SETUP_MODELLO = $TxtAiModel.Text.Trim()
    }
    try {
        $script:Processo = Start-Process -FilePath "powershell.exe" -ArgumentList $argomenti -WindowStyle Hidden -PassThru -RedirectStandardOutput $script:FileUscita
        # Senza leggere Handle, in PowerShell 5.1 ExitCode resta vuoto.
        $null = $script:Processo.Handle
    } finally {
        Remove-Item Env:\ERMES_SETUP_OPENROUTER_KEY, Env:\ERMES_SETUP_MODELLO -ErrorAction SilentlyContinue
    }

    $script:Orologio = [System.Windows.Threading.DispatcherTimer]::new()
    $script:Orologio.Interval = [TimeSpan]::FromMilliseconds(500)
    $script:Orologio.Add_Tick({
        $finito = $script:Processo.HasExited
        Read-Avanzamento
        if (-not $finito) { return }
        $script:Orologio.Stop()
        Remove-Item -LiteralPath $script:FileUscita -ErrorAction SilentlyContinue
        if ($script:Processo.ExitCode -eq 0) {
            $script:CurrentStep = 6
            Update-WizardUI
        } else {
            $TxtInstallStatus.Text = "Installazione NON riuscita. Leggi il motivo qui sotto, poi torna indietro e riprova."
            $TxtInstallStatus.Foreground = [System.Windows.Media.BrushConverter]::new().ConvertFromString("#EF4444")
            $BtnCancel.IsEnabled = $true
            $BtnCancel.Content = "Chiudi"
            $BtnBack.Visibility = [System.Windows.Visibility]::Visible
        }
    })
    $script:Orologio.Start()
}

# Eventi Pulsanti
$BtnNext.Add_Click({
    if ($script:CurrentStep -eq 1) {
        $script:CurrentStep = 2
        Update-WizardUI
    } elseif ($script:CurrentStep -eq 2) {
        $script:CurrentStep = 3
        Update-WizardUI
    } elseif ($script:CurrentStep -eq 3) {
        $script:CurrentStep = 4
        Update-WizardUI
    } elseif ($script:CurrentStep -eq 4) {
        Start-InstallationProcess
    } elseif ($script:CurrentStep -eq 6) {
        if ($CheckLaunchNow.IsChecked) {
            if ($RadioDocker.IsChecked) {
                Start-Process "$projectRoot\AVVIA_DOCKER.bat"
            } else {
                Start-Process "$projectRoot\AVVIA_ERMES.bat"
            }
        }
        $window.Close()
    }
})

$BtnBack.Add_Click({
    if ($script:CurrentStep -gt 1) {
        $script:CurrentStep--
        Update-WizardUI
    }
})

$BtnCancel.Add_Click({
    $window.Close()
})

# La scelta del modello si ricontrolla a ogni modifica dei suoi campi.
foreach ($control in @($RadioAiExcerpts, $RadioAiLocal, $RadioAiCloud, $CheckAiConsent)) {
    $control.Add_Checked({ Update-AiChoice })
    $control.Add_Unchecked({ Update-AiChoice })
}
$PwdAiKey.Add_PasswordChanged({ Update-AiChoice })
$TxtAiModel.Add_TextChanged({ Update-AiChoice })

if ($ProvaAutomatica) {
    $clic = { param($b) $b.RaiseEvent([System.Windows.RoutedEventArgs]::new([System.Windows.Controls.Primitives.ButtonBase]::ClickEvent)) }
    $script:Prova = [System.Windows.Threading.DispatcherTimer]::new()
    $script:Prova.Interval = [TimeSpan]::FromSeconds(1)
    $script:Prova.Add_Tick({
        if ($script:CurrentStep -eq 3) { $RadioAiExcerpts.IsChecked = $true }
        if ($script:CurrentStep -eq 5 -and $BtnCancel.IsEnabled) {
            $script:Prova.Stop(); $window.Close()
        } elseif ($script:CurrentStep -eq 6) {
            $script:Prova.Stop(); $CheckLaunchNow.IsChecked = $false; & $clic $BtnNext
        } elseif ($script:CurrentStep -lt 5) {
            if ($BtnNext.IsEnabled) { & $clic $BtnNext } else { $script:Prova.Stop(); $window.Close() }
        }
    })
    $script:Prova.Start()
}

# Avvio finestra
Update-WizardUI
$window.ShowDialog() | Out-Null
if ($ProvaAutomatica) {
    Write-Host "$($TxtPrereqAdvice.Text)`n$($TxtInstallLog.Text)"
    if ($script:CurrentStep -ne 6) { exit 1 }
}
