import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle, LockKeyhole, Menu, ShieldCheck, Sparkles, KeyRound } from 'lucide-react'
import Sidebar from './components/layout/Sidebar'
import ChatArea from './components/chat/ChatArea'
// Every tab was in the main bundle: a viewer who only ever asks questions
// downloaded the admin dashboards, the connector wizards and the settings
// panels too. Each tab is now its own chunk, fetched on first visit.
const UserManagement = lazy(() => import('./components/Admin/UserManagement'))
const AuditLogs = lazy(() => import('./components/Admin/AuditLogs'))
const AnalyticsDashboard = lazy(() => import('./components/Admin/AnalyticsDashboard'))
const DocumentsTab = lazy(() => import('./components/documents/DocumentsTab'))
const HealthTab = lazy(() => import('./components/health/HealthTab'))
const StudioTab = lazy(() => import('./components/studio/StudioTab'))
const SettingsTab = lazy(() => import('./components/settings/SettingsTab'))
const ConnectorsTab = lazy(() => import('./components/connectors/ConnectorsTab'))
const OnboardingWizard = lazy(() => import('./components/OnboardingWizard/OnboardingWizard'))
import { ThemeProvider, useTheme } from './hooks/useTheme'
import { ConfirmProvider } from './components/ui/ConfirmDialog'
import type { HealthStatus, Message, TabId } from './types'
import ChoosePassword, { passwordLinkToken } from './components/ChoosePassword'
import { beginLogin, completeLogin, isCallback, type OidcConfig } from './lib/oidc'
import { errorMessage } from './lib/errors'
import { PanelSkeleton } from './components/ui/Skeleton'
import { BrandMark } from './components/ui/BrandMark'

type LibrarySummary = { id: string; name: string; document_count?: number }

function AppInner() {
  const { t } = useTheme()
  const [activeTab, setActiveTab] = useState<TabId>('chat')
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [libraries, setLibraries] = useState<LibrarySummary[]>([])
  const [selectedLibraryId, setSelectedLibraryId] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [conversations, setConversations] = useState<Array<{ id: string; title: string; updated_at: number }>>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null)
  const [inputMessage, setInputMessage] = useState('')
  const [isGenerating, setIsGenerating] = useState(false)
    const [authState, setAuthState] = useState<'checking' | 'anonymous' | 'authenticated'>('checking')
  const [showOnboarding, setShowOnboarding] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [currentUser, setCurrentUser] = useState<{ username: string; role: string } | null>(null)
  const [oidcConfig, setOidcConfig] = useState<OidcConfig | null>(null)
  const [loginUsername, setLoginUsername] = useState('')
  const [passwordSaved, setPasswordSaved] = useState(false)
  const [passwordLink, setPasswordLink] = useState(passwordLinkToken)
  useEffect(() => {
    const read = () => setPasswordLink(passwordLinkToken())
    window.addEventListener('hashchange', read)
    return () => window.removeEventListener('hashchange', read)
  }, [])
  const [loginPassword, setLoginPassword] = useState('')
  const [loginError, setLoginError] = useState('')
  const [notif, setNotif] = useState<{ message: string; type: 'success' | 'error' } | null>(null)
  const abortRef = useRef<AbortController | null>(null)
  const notifTimer = useRef<number | null>(null)

  const suggestions = [
    { title: 'Trova una procedura', desc: 'Cerca la procedura per richiedere ferie', prompt: 'Qual è la procedura per richiedere ferie?' },
    { title: 'Riassumi un documento', desc: 'Spiega i punti chiave di una policy', prompt: 'Riassumi i punti chiave della policy più recente.' },
    { title: 'Cerca una scadenza', desc: 'Trova le scadenze nei documenti', prompt: 'Quali scadenze importanti sono indicate nei documenti?' },
    { title: 'Confronta fonti', desc: 'Evidenzia differenze tra procedure', prompt: 'Ci sono differenze tra le procedure disponibili su questo argomento?' },
  ]

  const showNotif = (message: string, type: 'success' | 'error' = 'success') => {
    // One timer at a time: two quick notifications used to leave the first
    // timer alive, and it dismissed the second one early.
    if (notifTimer.current !== null) window.clearTimeout(notifTimer.current)
    setNotif({ message, type })
    notifTimer.current = window.setTimeout(() => { setNotif(null); notifTimer.current = null }, 4000)
  }
  useEffect(() => () => { if (notifTimer.current !== null) window.clearTimeout(notifTimer.current) }, [])

  const fetchData = async () => {
    try {
      const librariesResponse = await fetch('/api/libraries', { credentials: 'include' })
      if (librariesResponse.ok) {
        const data = await librariesResponse.json()
        const items: LibrarySummary[] = data.items ?? []
        setLibraries(items)
        setSelectedLibraryId(current => current && items.some(item => item.id === current) ? current : items[0]?.id ?? '')
        if (items.length === 0 && authState === 'authenticated') {
          const dismissed = localStorage.getItem('ermes_onboarding_dismissed')
          if (!dismissed) setShowOnboarding(true)
        }
      }
    } catch {
      showNotif('Impossibile caricare le biblioteche.', 'error')
    }

    try {
      const healthResponse = await fetch('/health', { credentials: 'include' })
      if (healthResponse.ok) setHealth(await healthResponse.json())
    } catch {
      // Ignora errori di health check di sottofondo
    }
  }

  // Biblioteche e documenti vengono creati anche da altre schede
  // (DocumentsTab, OnboardingWizard) che non aggiornano questo elenco: lo si
  // rilegge a ogni cambio di scheda, altrimenti l'assistente e lo Studio
  // mostrano uno stato vecchio finche' non si ricarica la pagina.
  useEffect(() => {
    if (authState === 'authenticated') void fetchData()
  }, [activeTab])

  useEffect(() => {
    const configRequest = fetch('/api/auth/oidc/config')
      .then(res => res.json())
      .then((data: OidcConfig) => { setOidcConfig(data); return data })
      .catch(() => null)

    // Back from the identity provider: finish the SSO before asking who we
    // are, otherwise /api/auth/me answers 401 and the login form flashes.
    if (isCallback()) {
      configRequest.then(async config => {
        try {
          if (!config) throw new Error('Configurazione SSO non disponibile')
          setCurrentUser(await completeLogin(config))
          setAuthState('authenticated')
        } catch (error) {
          setLoginError(errorMessage(error))
          setAuthState('anonymous')
        }
      })
      return
    }

    fetch('/api/auth/me', { credentials: 'include' })
      .then(async response => {
        if (!response.ok) return setAuthState('anonymous')
        setCurrentUser(await response.json())
        setAuthState('authenticated')
      })
      .catch(() => setAuthState('anonymous'))
  }, [])

  useEffect(() => {
    if (authState === 'authenticated') fetchData()
  }, [authState])

  // Event listeners: il wizard può aprire la chat o chiudersi da App
  useEffect(() => {
    const openChat = () => { setShowOnboarding(false); setActiveTab('connectors') }
    const closeOnboarding = () => { setShowOnboarding(false); localStorage.setItem('ermes_onboarding_dismissed', '1') }
    window.addEventListener('openChat', openChat)
    window.addEventListener('closeOnboarding', closeOnboarding)
    return () => {
      window.removeEventListener('openChat', openChat)
      window.removeEventListener('closeOnboarding', closeOnboarding)
    }
  }, [])

  const loadConversations = async (libraryId: string) => {
    if (!libraryId) {
      setConversations([])
      return
    }
    try {
      const res = await fetch(`/api/conversations?library_id=${encodeURIComponent(libraryId)}`, { credentials: 'include' })
      if (res.ok) {
        const data = await res.json()
        setConversations(data.items ?? [])
      }
    } catch {
      // Ignora errori di caricamento conversazioni
    }
  }

  useEffect(() => {
    setActiveConversationId(null)
    setMessages([])
    if (selectedLibraryId && authState === 'authenticated') {
      loadConversations(selectedLibraryId)
    }
    return () => {
      abortRef.current?.abort()
    }
  }, [selectedLibraryId, authState])

  const selectConversation = async (convId: string) => {
    try {
      const res = await fetch(`/api/conversations/${convId}`, { credentials: 'include' })
      if (!res.ok) throw new Error('Conversazione non trovata')
      const data = await res.json()
      setActiveConversationId(convId)
      const mapped: Message[] = (data.messages || []).map((m: { id: string; role: string; content: string; created_at: number; citations?: Message['sources'] }) => ({
        id: m.id,
        role: m.role as 'user' | 'assistant',
        content: m.content,
        timestamp: new Date(m.created_at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        sources: m.citations,
      }))
      setMessages(mapped)
    } catch {
      showNotif('Impossibile caricare la conversazione', 'error')
    }
  }

  const deleteConversation = async (convId: string) => {
    try {
      const res = await fetch(`/api/conversations/${convId}`, { method: 'DELETE', credentials: 'include' })
      if (res.ok) {
        setConversations(prev => prev.filter(c => c.id !== convId))
        if (activeConversationId === convId) {
          setActiveConversationId(null)
          setMessages([])
        }
        showNotif('Conversazione eliminata', 'success')
      }
    } catch {
      showNotif('Errore durante la cancellazione della conversazione', 'error')
    }
  }

  const newConversation = () => {
    setActiveConversationId(null)
    setMessages([])
  }

  const sendQuestion = async (question: string) => {
    if (isGenerating || !question.trim()) return
    if (!selectedLibraryId) return showNotif('Seleziona una biblioteca prima di fare una domanda', 'error')
    const now = new Date().toLocaleTimeString()
    const answerId = crypto.randomUUID?.() ?? Math.random().toString(36).slice(2)
    const convId = activeConversationId || (crypto.randomUUID?.() ?? Math.random().toString(36).slice(2))
    if (!activeConversationId) {
      setActiveConversationId(convId)
    }
    // Le ultime domande dell'utente, al massimo tre: il server le usa solo per
    // riscrivere una domanda di raffinamento in forma autonoma prima del
    // recupero, e non le conserva. Le risposte non partono: contengono testo
    // dei documenti, che non deve raggiungere un modello per questa via.
    const history = messages
      .filter(message => message.role === 'user')
      .slice(-3)
      .map(message => ({ question: message.content.slice(0, 2000) }))
    setMessages(previous => [
      ...previous,
      { id: crypto.randomUUID?.() ?? Math.random().toString(36).slice(2), role: 'user', content: question, timestamp: now },
      { id: answerId, role: 'assistant', content: '', timestamp: now },
    ])
    setInputMessage('')
    setIsGenerating(true)
    const controller = new AbortController()
    abortRef.current = controller
    let reader: ReadableStreamDefaultReader<Uint8Array> | null = null
    try {
      const response = await fetch(`/api/libraries/${selectedLibraryId}/ask/stream`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, history, conversation_id: convId }), signal: controller.signal,
        credentials: 'include',
      })
      if (!response.ok) throw new Error('Impossibile interrogare la biblioteca')
      if (!response.body) throw new Error('Streaming non supportato')

      reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const events = buffer.split('\n\n')
        buffer = events.pop() || ''

        for (const evt of events) {
          const lines = evt.split('\n')
          let eventType = 'message'
          let dataStr = ''
          for (const line of lines) {
            if (line.startsWith('event: ')) {
              eventType = line.slice(7).trim()
            } else if (line.startsWith('data: ')) {
              dataStr = line.slice(6).trim()
            }
          }
          if (!dataStr) continue
          try {
            const parsed = JSON.parse(dataStr)
            if (eventType === 'status') {
              const stepLabel = parsed.step === 'retrieving' ? 'Ricerca evidenze nei documenti…'
                : parsed.step === 'verifying' ? 'Verifica passaggi con il modello…'
                : parsed.step === 'composing' ? 'Composizione della risposta…'
                : parsed.step
              setMessages(previous => previous.map(message => message.id === answerId
                ? { ...message, statusStep: stepLabel }
                : message))
            } else if (eventType === 'citations') {
              setMessages(previous => previous.map(message => message.id === answerId
                ? { ...message, sources: parsed.citations ?? [] }
                : message))
            } else if (eventType === 'answer') {
              setMessages(previous => previous.map(message => message.id === answerId
                ? { ...message, content: (message.content || '') + (parsed.chunk ?? '') }
                : message))
            } else if (eventType === 'done') {
              loadConversations(selectedLibraryId)
              const returnedId = parsed.answer_id || answerId
              setMessages(previous => previous.map(message => message.id === answerId
                ? {
                    ...message,
                    id: returnedId,
                    content: parsed.answer,
                    evidence: parsed.evidence,
                    sources: parsed.citations ?? [],
                    searchedAs: parsed.meta?.conversation?.question_rewritten_to ?? null,
                    notices: parsed.meta?.notices ?? [],
                    statusStep: null,
                  }
                : message))
            }
          } catch {
            // Ignora frammenti non JSON
          }
        }
      }
    } catch (error) {
      const content = error instanceof DOMException && error.name === 'AbortError'
        ? 'Richiesta annullata.'
        : 'Non riesco a completare la richiesta. Riprova tra poco.'
      setMessages(previous => previous.map(message => message.id === answerId ? { ...message, content } : message))
    } finally {
      if (reader) {
        try {
          await reader.cancel()
        } catch {
          // Stream already closed or locked
        }
      }
      setIsGenerating(false)
      abortRef.current = null
    }
  }

  const handleSsoLogin = async () => {
    setLoginError('')
    try {
      if (!oidcConfig) throw new Error('Configurazione SSO non disponibile')
      await beginLogin(oidcConfig)
    } catch (error) {
      setLoginError(errorMessage(error))
    }
  }

  const handleLogout = async () => {
    abortRef.current?.abort()
    try {
      await fetch('/api/auth/logout', { method: 'POST', credentials: 'include' })
    } catch {
      // The server session may already be gone; the client state goes anyway.
    }
    setCurrentUser(null)
    setMessages([])
    setLibraries([])
    setSelectedLibraryId('')
    setActiveTab('chat')
    setAuthState('anonymous')
  }

  const handleLogin = async (event: React.FormEvent) => {
    event.preventDefault()
    setLoginError('')
    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: loginUsername, password: loginPassword }),
        credentials: 'include',
      })
      if (!response.ok) {
        const errDetail = await response.json().catch(() => ({}))
        throw new Error(errDetail.detail || `Errore di accesso (${response.status})`)
      }
      setCurrentUser(await response.json())
      setLoginPassword('')
      setPasswordSaved(false)
      setAuthState('authenticated')
    } catch (error) {
      setLoginError(error instanceof Error ? error.message : 'Accesso non riuscito')
    }
  }

  const tabHeaders: Record<TabId, string> = {
    chat: 'Assistente documentale', studio: 'Studio della biblioteca', docs: 'Biblioteche e documenti', connectors: 'Collegamenti esterni',
    health: 'Stato del sistema', settings: 'Impostazioni',
    'admin-analytics': 'Domande senza risposta',
    'admin-users': 'Accessi e chiavi API', 'admin-audit': 'Registro attività',
  }

  if (passwordLink) {
    return <ChoosePassword key={passwordLink} token={passwordLink} onDone={async username => {
      // Il codice usato non resta nella cronologia; se era aperta un'altra
      // sessione si riparte dall'accesso con il nome giusto.
      window.history.replaceState(null, '', window.location.pathname)
      if (username) {
        if (authState === 'authenticated') await fetch('/api/auth/logout', { method: 'POST', credentials: 'include' }).catch(() => null)
        setLoginUsername(username)
        setPasswordSaved(true)
        setAuthState('anonymous')
      }
      setPasswordLink('')
    }} />
  }

  if (authState !== 'authenticated') {
    return <main className={`ermes-app-shell ermes-grid flex min-h-screen items-center justify-center p-6 ${t.bg}`}>
      <div className="grid w-full max-w-5xl overflow-hidden rounded-3xl border border-slate-200 bg-white/90 shadow-2xl shadow-slate-300/50 dark:border-white/10 dark:bg-slate-800 dark:shadow-slate-950/40 ermes-glass lg:grid-cols-[1.05fr_.95fr]">
        <section className="hidden min-h-136 flex-col justify-between border-r border-slate-200 dark:border-white/8 bg-linear-to-br from-blue-600/10 via-slate-100/40 to-indigo-500/10 dark:from-blue-600/20 dark:via-slate-950/20 dark:to-indigo-500/10 p-10 lg:flex">
          <div><BrandMark className="h-12 w-12" /><p className="mt-12 text-xs font-bold text-blue-300">ERMES Knowledge</p><h1 className="mt-4 max-w-md text-4xl font-semibold leading-tight tracking-tight text-slate-900 dark:text-white">La conoscenza aziendale, finalmente consultabile.</h1><p className="mt-5 max-w-md text-sm leading-6 text-slate-300">Organizza documenti, cerca passaggi e ottieni risposte legate alle fonti originali.</p></div>
          <div className="space-y-3 text-sm text-slate-300"><p className="flex items-center gap-3"><ShieldCheck className="h-4 w-4 text-emerald-400" />I documenti restano nella tua azienda</p><p className="flex items-center gap-3"><Sparkles className="h-4 w-4 text-blue-300" />Ogni risposta dice da quale documento viene</p></div>
        </section>
        <form onSubmit={handleLogin} className="flex min-h-136 w-full flex-col justify-center p-7 sm:p-10">
          <div className="mb-8"><div className="mb-6 flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/10 text-blue-300 lg:hidden"><LockKeyhole className="h-5 w-5" /></div><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">Accedi al tuo spazio</h2><p className="mt-2 text-sm leading-6 text-slate-400">Usa le credenziali o il provider SSO della tua organizzazione.</p></div>
          {passwordSaved && <p role="status" className="mb-5 rounded-lg bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">Password salvata: ora puoi accedere.</p>}
          {authState === 'checking' ? <p className="mt-6 text-sm text-slate-400">Verifica sessione…</p> : <>
            {oidcConfig?.enabled && (
              <div className="mb-6">
                <button
                  type="button"
                  onClick={handleSsoLogin}
                  className="flex w-full items-center justify-center gap-2 rounded-xl border border-blue-500/30 bg-blue-500/10 px-4 py-3 font-semibold text-blue-300 transition hover:bg-blue-500/20"
                >
                  <KeyRound className="h-4 w-4 text-blue-400" /> Accedi con SSO Aziendale
                </button>
                <div className="my-5 flex items-center gap-3"><div className="h-px flex-1 bg-white/10" /><span className="text-[11px] font-medium text-slate-500">oppure account locale</span><div className="h-px flex-1 bg-white/10" /></div>
              </div>
            )}
            <label className="block text-sm font-medium text-slate-300">Utente<input value={loginUsername} onChange={event => setLoginUsername(event.target.value)} placeholder="nome utente" className={`mt-2 w-full rounded-xl border px-3.5 py-3 outline-hidden ${t.sidebarInput}`} autoComplete="username" /></label><label className="mt-5 block text-sm font-medium text-slate-300">Password<input type="password" value={loginPassword} onChange={event => setLoginPassword(event.target.value)} className={`mt-2 w-full rounded-xl border px-3.5 py-3 outline-hidden ${t.sidebarInput}`} autoComplete="current-password" /></label>{loginError && <p className="mt-4 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{loginError}</p>}<button className="mt-7 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 hover:bg-blue-500 px-4 py-3 font-semibold text-white shadow-lg shadow-blue-900/30 transition hover:from-blue-500 hover:to-indigo-500">Accedi <LockKeyhole className="h-4 w-4" /></button></>}
          <p className="mt-7 text-center text-xs leading-5 text-slate-500">Le tue sessioni restano protette su questo server.</p>
        </form>
      </div>
    </main>
  }

  return <div className={`ermes-app-shell flex h-screen overflow-hidden font-sans antialiased ${t.bg}`}>
    <a href="#main-content" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-100 focus:rounded-lg focus:bg-blue-600 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg">Vai al contenuto</a>
    {showOnboarding && currentUser && (
      <Suspense fallback={null}>
      <OnboardingWizard
        onLibraryCreated={async libraryId => {
          // Senza ricaricare l'elenco, l'app continuava a dire "Crea la prima
          // biblioteca" subito dopo averla creata. Poi si va dove serve:
          // caricare il primo documento.
          setShowOnboarding(false)
          await fetchData()
          setSelectedLibraryId(libraryId)
          setActiveTab('docs')
        }}
        showNotif={showNotif}
      />
      </Suspense>
    )}
    <Sidebar activeTab={activeTab} onTabChange={setActiveTab} healthStatus={health ? { status: health.status } : undefined} onRefresh={fetchData} isAdmin={currentUser?.role === 'admin'} username={currentUser?.username} onLogout={handleLogout} mobileOpen={mobileMenuOpen} onMobileClose={() => setMobileMenuOpen(false)} />
    <main id="main-content" tabIndex={-1} className="relative flex flex-1 flex-col overflow-hidden outline-hidden ermes-panel md:mt-2 md:rounded-tl-2xl md:border-l md:border-t md:border-slate-200 dark:md:border-white/8">
      {notif && <div className={`absolute right-4 top-4 z-50 flex items-center gap-2.5 rounded-xl border px-4 py-3 shadow-lg ${notif.type === 'error' ? 'border-rose-800 bg-rose-950/90 text-rose-200' : 'border-emerald-800 bg-emerald-950/90 text-emerald-200'}`}>{notif.type === 'error' ? <AlertTriangle className="h-4 w-4" /> : <CheckCircle className="h-4 w-4" />}<span className="text-sm font-medium">{notif.message}</span></div>}
      <header className={`app-titlebar z-10 flex h-18 items-center justify-between gap-3 border-b px-4 md:px-7 ${t.header}`}><div className="flex min-w-0 items-center gap-3"><button type="button" onClick={() => setMobileMenuOpen(true)} aria-label="Apri il menu" aria-controls="ermes-menu" aria-expanded={mobileMenuOpen} className="rounded-lg border border-white/10 p-2 text-slate-300 md:hidden"><Menu className="h-5 w-5" /></button><div className="min-w-0"><h1 className={`text-base font-semibold ${t.cardTitle}`}>{tabHeaders[activeTab]}</h1></div></div><p className={`hidden text-xs md:block ${t.cardDesc}`}>Ogni biblioteca decide come usare l’IA</p></header>
      <div className="flex-1 overflow-hidden">
        <Suspense fallback={<PanelSkeleton />}>
        {activeTab === 'chat' && (
          <ChatArea
            messages={messages}
            inputMessage={inputMessage}
            onInputChange={setInputMessage}
            onSend={sendQuestion}
            onStop={() => abortRef.current?.abort()}
            onClearChat={newConversation}
            isGenerating={isGenerating}
            suggestions={suggestions}
            libraries={libraries}
            selectedLibraryId={selectedLibraryId}
            onLibraryChange={setSelectedLibraryId}
            selectedLibraryDocumentCount={libraries.find(library => library.id === selectedLibraryId)?.document_count ?? 0}
            onOpenLibraries={() => setActiveTab('docs')}
            conversations={conversations}
            activeConversationId={activeConversationId}
            onSelectConversation={selectConversation}
            onNewConversation={newConversation}
            onDeleteConversation={deleteConversation}
          />
        )}
        {activeTab === 'studio' && (
          <StudioTab
            libraries={libraries}
            selectedLibraryId={selectedLibraryId}
            onSelectLibrary={setSelectedLibraryId}
            onAsk={question => { setActiveTab('chat'); void sendQuestion(question) }}
          />
        )}
        {activeTab === 'docs' && <DocumentsTab showNotif={showNotif} />}
        {activeTab === 'connectors' && <div className="h-full overflow-y-auto p-4"><ConnectorsTab showNotif={showNotif} /></div>}
        {activeTab === 'health' && <HealthTab />}
        {activeTab === 'settings' && <SettingsTab showNotif={showNotif} isAdmin={currentUser?.role === 'admin'} />}
        {activeTab === 'admin-analytics' && currentUser?.role === 'admin' && <div className="h-full overflow-y-auto p-8"><AnalyticsDashboard showNotif={showNotif} /></div>}
        {activeTab === 'admin-users' && currentUser?.role === 'admin' && <div className="h-full overflow-y-auto p-8"><UserManagement showNotif={showNotif} /></div>}
        {activeTab === 'admin-audit' && currentUser?.role === 'admin' && <div className="h-full overflow-y-auto p-8"><AuditLogs showNotif={showNotif} /></div>}
        </Suspense>
      </div>
    </main>
  </div>
}

export default function App() {
  return <ThemeProvider><ConfirmProvider><AppInner /></ConfirmProvider></ThemeProvider>
}
