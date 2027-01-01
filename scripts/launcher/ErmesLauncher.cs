using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

namespace Ermes
{
    static class Program
    {
        private static NotifyIcon trayIcon;
        private static Process backendProcess;
        private static Process browserProcess;
        private static Mutex singleInstanceMutex;
        private const string AppMutexName = "Global\\ErmesKnowledgeAppMutex_8502";
        private const int BackendPort = 8502;
        private const string AppUrl = "http://127.0.0.1:8502/";
        // Senza Ollama /health impiega oltre 2 secondi: Windows riprova la connessione prima di
        // rinunciare. Con 1,5 secondi il lanciatore non lo vedeva mai pronto e, dopo minuti,
        // mostrava un errore con Ermes funzionante.
        private const int HealthTimeoutMs = 10000;

        // Tutto cio' che Ermes avvia entra in questo "job" di Windows. Quando il lanciatore
        // finisce, in qualunque modo (X, "Esci da Ermes", errore, Gestione attivita'), Windows
        // chiude il job e con lui motore, Ollama e finestra: niente resta acceso di nascosto.
        // Un Ollama gia' acceso prima di Ermes non entra nel job e non viene toccato.
        private static IntPtr job = IntPtr.Zero;
        private static DateTime browserStarted;

        [STAThread]
        static void Main()
        {
            bool createdNew;
            singleInstanceMutex = new Mutex(true, AppMutexName, out createdNew);
            if (!createdNew)
            {
                // App is already running, open URL in browser and exit this instance
                OpenAppWindow();
                return;
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            CreateJob();

            // Initialize tray icon
            InitializeTray();

            // Sul thread dell'interfaccia, come ExitApp da "Esci da Ermes".
            System.Windows.Forms.Timer windowWatcher = new System.Windows.Forms.Timer();
            windowWatcher.Interval = 1000;
            windowWatcher.Tick += (s, e) => ExitWhenWindowCloses();
            windowWatcher.Start();

            // Background worker thread for initialization
            Thread initThread = new Thread(InitializeAndLaunch);
            initThread.IsBackground = true;
            initThread.Start();

            Application.Run();
        }

        private static bool OfficeNetworkActive()
        {
            // Scelto dal menu Start ("Ermes sugli altri PC dell'ufficio"): scripts/rete_ufficio.py.
            return File.Exists(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, @"security\rete\attiva.json"));
        }

        private static void ExitWhenWindowCloses()
        {
            Process window = browserProcess;
            if (window == null || !window.HasExited) return;
            browserProcess = null;

            // Una finestra che dura meno di tre secondi non l'ha chiusa una persona: il browser
            // l'ha passata a un altro suo processo. Nel dubbio Ermes resta acceso e lo dice.
            if ((window.ExitTime - browserStarted).TotalSeconds < 3)
            {
                ShowNotification("Ermes e' ancora acceso", "Per spegnerlo: tasto destro su questa icona, Esci da Ermes.", ToolTipIcon.Info);
                return;
            }
            if (OfficeNetworkActive())
            {
                ShowNotification("Ermes resta acceso per i colleghi", "Per spegnerlo: tasto destro su questa icona, Esci da Ermes.", ToolTipIcon.Info);
                return;
            }
            ExitApp();
        }

        private static void InitializeTray()
        {
            ContextMenu contextMenu = new ContextMenu();
            contextMenu.MenuItems.Add("Apri Ermes", (s, e) => OpenAppWindow());
            contextMenu.MenuItems.Add("Verifica Stato", (s, e) => CheckStatusAndNotify());
            contextMenu.MenuItems.Add("-");
            contextMenu.MenuItems.Add("Esci da Ermes", (s, e) => ExitApp());

            trayIcon = new NotifyIcon();
            trayIcon.Text = "Ermes Knowledge RAG";
            
            // Try loading Ermes.ico
            string iconPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Ermes.ico");
            if (File.Exists(iconPath))
            {
                try
                {
                    trayIcon.Icon = new Icon(iconPath);
                }
                catch
                {
                    trayIcon.Icon = SystemIcons.Application;
                }
            }
            else
            {
                trayIcon.Icon = SystemIcons.Application;
            }

            trayIcon.ContextMenu = contextMenu;
            trayIcon.Visible = true;
            trayIcon.DoubleClick += (s, e) => OpenAppWindow();
        }

        private static void InitializeAndLaunch()
        {
            try
            {
                ShowNotification("Ermes", "Avvio dei componenti in corso...", ToolTipIcon.Info);

                // 1. Ensure Ollama is running
                EnsureOllama();

                // 2. Ensure Backend is running
                EnsureBackend();

                // 3. Open Ermes in native desktop app window
                OpenAppWindow();

                ShowNotification("Ermes Attivo", "Ermes e' pronto all'uso.", ToolTipIcon.Info);
            }
            catch (Exception ex)
            {
                MessageBox.Show("Errore durante l'avvio di Ermes:\n" + ex.Message, "Ermes - Errore", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private static void ShowNotification(string title, string message, ToolTipIcon icon)
        {
            if (trayIcon != null)
            {
                trayIcon.BalloonTipTitle = title;
                trayIcon.BalloonTipText = message;
                trayIcon.BalloonTipIcon = icon;
                trayIcon.ShowBalloonTip(3000);
            }
        }

        private static bool CheckUrl(string url, int timeoutMs = 2000)
        {
            try
            {
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create(url);
                request.Timeout = timeoutMs;
                request.Method = "GET";
                request.Proxy = null; // indirizzi locali: il proxy aziendale non c'entra
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                {
                    return response.StatusCode == HttpStatusCode.OK;
                }
            }
            catch
            {
                return false;
            }
        }

        private static void EnsureOllama()
        {
            if (CheckUrl("http://127.0.0.1:11434/api/tags", 2000))
            {
                return; // Ollama is already running
            }

            // Look for Ollama executable
            string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string programFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);

            string[] candidatePaths = new string[]
            {
                Path.Combine(localAppData, @"Programs\Ollama\ollama.exe"),
                Path.Combine(programFiles, @"Ollama\ollama.exe"),
                "ollama.exe"
            };

            bool started = false;
            foreach (string exe in candidatePaths)
            {
                if (File.Exists(exe) || exe == "ollama.exe")
                {
                    try
                    {
                        ProcessStartInfo psi = new ProcessStartInfo();
                        psi.FileName = exe;
                        psi.Arguments = "serve";
                        psi.CreateNoWindow = true;
                        psi.UseShellExecute = false;
                        psi.WindowStyle = ProcessWindowStyle.Hidden;
                        AddToJob(Process.Start(psi));
                        started = true;
                        break;
                    }
                    catch { }
                }
            }

            if (!started) return; // Ollama non e' installato: non c'e' nulla da attendere

            // Wait up to 6 seconds for Ollama
            for (int i = 0; i < 6; i++)
            {
                Thread.Sleep(1000);
                if (CheckUrl("http://127.0.0.1:11434/api/tags", 1000))
                    break;
            }
        }

        private static void EnsureBackend()
        {
            if (CheckUrl(AppUrl + "health", HealthTimeoutMs))
            {
                return; // Backend is already running
            }

            string baseDir = AppDomain.CurrentDomain.BaseDirectory;

            // Locate Python interpreter
            string[] pythonCandidates = new string[]
            {
                Path.Combine(baseDir, @".venv-ermes\Scripts\python.exe"),
                Path.Combine(baseDir, @"python\python.exe"),
                Path.Combine(baseDir, @"runtime\python.exe")
            };

            string pythonExe = null;
            foreach (string candidate in pythonCandidates)
            {
                if (File.Exists(candidate))
                {
                    pythonExe = candidate;
                    break;
                }
            }

            if (pythonExe == null)
            {
                // Niente ripiego su un "python.exe" qualunque del PC: senza le dipendenze di Ermes
                // fallirebbe in silenzio, e Windows cerca per nome anche nella cartella corrente.
                throw new Exception("Ambiente Python di Ermes non trovato.\nCrea .venv-ermes (vedi README) oppure usa CREA_COLLEGAMENTO_DESKTOP.bat dal repository.");
            }

            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = pythonExe;
            psi.Arguments = OfficeNetworkActive()
                ? "scripts\\rete_ufficio.py --avvia"
                : "-m uvicorn api:app --host 127.0.0.1 --port " + BackendPort;
            psi.WorkingDirectory = baseDir;

            // L'installer include Tesseract in questa cartella: il backend lo cerca nel PATH.
            string tesseract = Path.Combine(baseDir, "tesseract");
            if (File.Exists(Path.Combine(tesseract, "tesseract.exe")))
            {
                psi.EnvironmentVariables["PATH"] = tesseract + ";" + Environment.GetEnvironmentVariable("PATH");
                psi.EnvironmentVariables["TESSDATA_PREFIX"] = Path.Combine(tesseract, "tessdata");
            }

            psi.CreateNoWindow = true;
            psi.UseShellExecute = false;
            psi.WindowStyle = ProcessWindowStyle.Hidden;
            psi.RedirectStandardOutput = true;
            psi.RedirectStandardError = true;

            // Senza finestra, un errore di avvio non lascerebbe traccia da nessuna parte.
            string logPath = Path.Combine(baseDir, @"logs\lanciatore-backend.log");
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(logPath));
                StreamWriter log = new StreamWriter(logPath, false);
                log.AutoFlush = true;
                DataReceivedEventHandler scrivi = delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data == null) return;
                    lock (log) { try { log.WriteLine(e.Data); } catch (IOException) { } }
                };
                backendProcess = new Process();
                backendProcess.StartInfo = psi;
                backendProcess.OutputDataReceived += scrivi;
                backendProcess.ErrorDataReceived += scrivi;
                backendProcess.Start();
                AddToJob(backendProcess);
                backendProcess.BeginOutputReadLine();
                backendProcess.BeginErrorReadLine();
            }
            catch (Exception ex)
            {
                throw new Exception("Impossibile avviare il motore Python:\n" + ex.Message);
            }

            // Attende il backend fino a 90 secondi: al primo avvio a freddo l'importazione delle
            // librerie supera spesso i 30 secondi (misurato), e con 15 l'utente vedeva un errore
            // mentre il server stava ancora partendo.
            bool ready = false;
            DateTime scadenza = DateTime.UtcNow.AddSeconds(90);
            while (DateTime.UtcNow < scadenza)
            {
                Thread.Sleep(1000);
                if (CheckUrl(AppUrl + "health", HealthTimeoutMs))
                {
                    ready = true;
                    break;
                }
                if (backendProcess.HasExited)
                {
                    throw new Exception("Il server Ermes si e' chiuso durante l'avvio.\nIl motivo e' in " + logPath);
                }
            }

            if (!ready)
            {
                throw new Exception("Il server Ermes non ha risposto entro 90 secondi sulla porta " + BackendPort + ".\nControlla che la porta non sia gia' usata da un altro programma e il file " + logPath);
            }
        }

        private static void OpenAppWindow()
        {
            string edge = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Microsoft\Edge\Application\msedge.exe");
            if (!File.Exists(edge))
            {
                edge = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Microsoft\Edge\Application\msedge.exe");
            }

            string chrome = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Google\Chrome\Application\chrome.exe");
            if (!File.Exists(chrome))
            {
                chrome = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Google\Chrome\Application\chrome.exe");
            }

            string browserExe = File.Exists(edge) ? edge : (File.Exists(chrome) ? chrome : null);

            if (browserExe != null)
            {
                try
                {
                    ProcessStartInfo psi = new ProcessStartInfo();
                    psi.FileName = browserExe;
                    // Con un profilo suo la finestra e' un processo separato dal browser di tutti i
                    // giorni: cosi' si sa quando viene chiusa, e chiuderla non tocca le altre schede.
                    string profilo = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"ErmesKnowledge\finestra");
                    psi.Arguments = "--app=" + AppUrl + " --user-data-dir=\"" + profilo + "\" --no-first-run --no-default-browser-check --disable-background-mode --hide-crash-restore-bubble";
                    psi.UseShellExecute = false;
                    Process window = Process.Start(psi);
                    // job == 0: un secondo avvio di Ermes.exe, che apre una finestra del primo.
                    if (job != IntPtr.Zero && browserProcess == null)
                    {
                        AddToJob(window);
                        browserStarted = DateTime.Now;
                        browserProcess = window;
                    }
                    return;
                }
                catch { }
            }

            // Fallback to default browser
            try
            {
                Process.Start(AppUrl);
            }
            catch (Exception ex)
            {
                MessageBox.Show("Errore apertura browser: " + ex.Message);
            }
        }

        private static void CheckStatusAndNotify()
        {
            bool backendOk = CheckUrl(AppUrl + "health", HealthTimeoutMs);
            bool ollamaOk = CheckUrl("http://127.0.0.1:11434/api/tags", 2000);

            string msg = "Backend Ermes: " + (backendOk ? "Attivo" : "Non raggiungibile") + "\n" +
                         "Motore Ollama: " + (ollamaOk ? "Attivo" : "Non raggiungibile");

            ShowNotification("Stato Ermes", msg, backendOk ? ToolTipIcon.Info : ToolTipIcon.Warning);
        }

        private static void CreateJob()
        {
            job = CreateJobObject(IntPtr.Zero, null);
            JobLimits limits = new JobLimits();
            limits.LimitFlags = 0x2000; // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if (job != IntPtr.Zero && !SetInformationJobObject(job, 9, ref limits, Marshal.SizeOf(typeof(JobLimits))))
            {
                CloseHandle(job);
                job = IntPtr.Zero;
            }
        }

        private static void AddToJob(Process process)
        {
            if (job != IntPtr.Zero && process != null)
            {
                try { AssignProcessToJobObject(job, process.Handle); }
                catch (InvalidOperationException) { } // gia' finito
            }
        }

        // JOBOBJECT_EXTENDED_LIMIT_INFORMATION a 64 bit
        [StructLayout(LayoutKind.Sequential)]
        private struct JobLimits
        {
            public long PerProcessUserTimeLimit, PerJobUserTimeLimit;
            public uint LimitFlags;
            public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
            public uint ActiveProcessLimit;
            public UIntPtr Affinity;
            public uint PriorityClass, SchedulingClass;
            public ulong ReadOperations, WriteOperations, OtherOperations, ReadBytes, WriteBytes, OtherBytes;
            public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        private static extern IntPtr CreateJobObject(IntPtr attributes, string name);
        [DllImport("kernel32.dll")]
        private static extern bool SetInformationJobObject(IntPtr job, int infoClass, ref JobLimits info, int length);
        [DllImport("kernel32.dll")]
        private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
        [DllImport("kernel32.dll")]
        private static extern bool CloseHandle(IntPtr handle);

        private static void ExitApp()
        {
            try
            {
                if (trayIcon != null)
                {
                    trayIcon.Visible = false;
                    trayIcon.Dispose();
                }

                // Close spawned backend if started by launcher
                if (backendProcess != null && !backendProcess.HasExited)
                {
                    try
                    {
                        backendProcess.Kill();
                    }
                    catch { }
                }
            }
            finally
            {
                if (singleInstanceMutex != null)
                {
                    singleInstanceMutex.ReleaseMutex();
                }
                Application.Exit();
                Environment.Exit(0);
            }
        }
    }
}
