import { useState, useEffect } from 'react'
import { Activity, CheckCircle, XCircle, Server, Database, Cpu, RefreshCw } from 'lucide-react'
import { useTheme } from '../../hooks/useTheme'
import { Card, CardTitle, Button, Badge } from '../../components/ui'

interface HealthStatus {
  status: string
  ollama_ok?: boolean
  openrouter_ok?: boolean
  library_db_ok?: boolean
  library_storage_ok?: boolean
  modules_available?: string[]
  warnings?: string[]
  ollama_message?: string
}

interface ConsistencyReport {
  ok: boolean
  issue_count: number
  checked_documents: number
  missing_originals: string[]
  orphan_files: string[]
  ready_without_chunks: string[]
  partially_embedded_documents: string[]
  embedding_model_mismatch_documents: string[]
  documents_awaiting_vectors?: string[]
}

/** Il valore dell'API ("healthy", "degraded") non va mostrato com'e': e' inglese e non dice cosa fare. */
function statusLabel(status?: string): string {
  switch ((status ?? '').toLowerCase()) {
    case 'healthy':
    case 'ok':
      return 'Operativo'
    case 'degraded':
      return 'Funziona, con avvisi'
    case '':
      return 'Sconosciuto'
    default:
      return 'Non disponibile'
  }
}

export default function HealthTab() {
  const { t } = useTheme()
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [consistency, setConsistency] = useState<ConsistencyReport | null>(null)
  const [loading, setLoading] = useState(true)

  const fetchHealth = async () => {
    setLoading(true)
    try {
      const res = await fetch('/health', { credentials: 'include' })
      if (res.ok) setHealth(await res.json())
    } catch { setHealth(null) }
    // Diagnostica coerenza indice: solo admin (403 -> card nascosta).
    try {
      const res = await fetch('/api/libraries/index-consistency', { credentials: 'include' })
      setConsistency(res.ok ? await res.json() : null)
    } catch { setConsistency(null) }
    setLoading(false)
  }

  useEffect(() => { fetchHealth() }, [])

  const statusIcon = (s: string) => {
    if (!s) return <XCircle className="w-4 h-4 text-rose-500" />
    const status = s.toLowerCase()
    if (status === 'healthy' || status === 'ok') return <CheckCircle className="w-4 h-4 text-emerald-500" />
    if (status === 'degraded') return <CheckCircle className="w-4 h-4 text-amber-500" />
    return <XCircle className="w-4 h-4 text-rose-500" />
  }

  if (loading) return <div className={`flex-1 flex items-center justify-center ${t.chatBg}`}>
    <RefreshCw className="w-8 h-8 text-slate-500 animate-spin" />
  </div>

  if (!health) return <div className={`flex-1 flex items-center justify-center ${t.chatBg}`}>
    <p className="text-slate-500">Impossibile recuperare lo stato del sistema.</p>
  </div>

  return (
    <div className={`flex-1 overflow-y-auto p-6 lg:p-10 ${t.chatBg}`}>
      <CardTitle><Activity className="w-5 h-5 text-emerald-400" />Stato Sistema</CardTitle>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mt-6">
        <Card>
          <div className="flex items-center gap-2 mb-3">
            <Server className="w-4 h-4 text-blue-400" />
            <span className="text-sm font-bold">API Server</span>
            {statusIcon(health.status)}
          </div>
          <p className={`text-xs ${t.cardDesc}`}>Stato: <span className="font-medium text-slate-300">{statusLabel(health.status)}</span></p>
        </Card>
        <Card>
          <div className="flex items-center gap-2 mb-3">
            <Database className="w-4 h-4 text-purple-400" />
            <span className="text-sm font-bold">Documenti</span>
            {statusIcon(health.library_storage_ok ? 'healthy' : 'error')}
          </div>
          <p className={`text-xs ${t.cardDesc}`}>Stato: <span className="font-medium text-slate-300 capitalize">{health.library_storage_ok ? 'pronto' : 'non disponibile'}</span></p>
        </Card>
        <Card>
          <div className="flex items-center gap-2 mb-3">
            <Database className="w-4 h-4 text-emerald-400" />
            <span className="text-sm font-bold">Indice locale</span>
            {statusIcon(health.library_db_ok ? 'healthy' : 'error')}
          </div>
          <p className={`text-xs ${t.cardDesc}`}>Stato: <span className="font-medium text-slate-300 capitalize">{health.library_db_ok ? 'metadati SQLite pronti' : 'non disponibile'}</span></p>
        </Card>
        <Card>
          <div className="flex items-center gap-2 mb-3">
            <Cpu className="w-4 h-4 text-amber-400" />
            <span className="text-sm font-bold">Provider LLM</span>
            {statusIcon(health.ollama_ok || health.openrouter_ok ? 'healthy' : 'degraded')}
          </div>
          <p className={`text-xs ${t.cardDesc}`}>Stato: <span className="font-medium text-slate-300 capitalize">{health.ollama_ok || health.openrouter_ok ? 'disponibile' : 'opzionale/non configurato'}</span></p>
        </Card>
        <Card>
          <div className="flex items-center gap-2 mb-3">
            <Activity className="w-4 h-4 text-rose-400" />
            <span className="text-sm font-bold">Generale</span>
            {statusIcon(health.status)}
          </div>
          <p className={`text-xs ${t.cardDesc}`}>Stato: <span className="font-medium text-slate-300">{statusLabel(health.status)}</span></p>
        </Card>
      </div>

      {((health.warnings?.length ?? 0) > 0 || (health.ollama_message && !health.ollama_ok)) && (
        <section aria-labelledby="health-warnings" className="mt-6 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-5">
          <h2 id="health-warnings" className="mb-2 text-sm font-bold text-amber-700 dark:text-amber-200">Cosa richiede attenzione</h2>
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700 dark:text-slate-300">
            {health.warnings?.map(warning => <li key={warning}>{warning}</li>)}
            {health.ollama_message && !health.ollama_ok && <li>{health.ollama_message}</li>}
          </ul>
        </section>
      )}

      {health.modules_available && health.modules_available.length > 0 && (
        <div className="mt-8">
          <CardTitle className="mb-4"><Database className="w-4 h-4 text-indigo-400" />Moduli RAG</CardTitle>
          <div className="space-y-2">
            {health.modules_available.map((name) => (
              <div key={name} className={`border rounded-xl px-4 py-3 flex items-center justify-between ${t.card}`}>
                <div className="flex items-center gap-2">
                  <Database className="w-3.5 h-3.5 text-blue-400" />
                  <span className="font-medium text-sm">{name}</span>
                </div>
                <div className="flex items-center gap-3">
                  <Badge color="blue">disponibile</Badge>
                  {statusIcon('healthy')}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {consistency && (
        <div className="mt-8">
          <CardTitle className="mb-4"><Database className="w-4 h-4 text-cyan-400" />Coerenza Indice</CardTitle>
          <Card>
            <div className="flex items-center gap-2 mb-3">
              <Database className="w-4 h-4 text-cyan-400" />
              <span className="text-sm font-bold">Diagnostica biblioteche</span>
              {statusIcon(consistency.ok ? 'healthy' : 'degraded')}
            </div>
            <p className={`text-xs ${t.cardDesc}`}>
              Documenti verificati: <span className="font-medium text-slate-300">{consistency.checked_documents}</span>
              {' '}&middot; Problemi: <span className="font-medium text-slate-300">{consistency.issue_count}</span>
            </p>
            {(consistency.documents_awaiting_vectors?.length ?? 0) > 0 && (
              <p className={`text-xs mt-2 ${t.cardDesc}`}>
                In preparazione per la ricerca per significato: {consistency.documents_awaiting_vectors?.length}. Intanto questi documenti si trovano solo per parole.
              </p>
            )}
            {consistency.issue_count > 0 && (
              <ul className={`text-xs mt-2 space-y-1 ${t.cardDesc}`}>
                <li>Originali mancanti: {consistency.missing_originals.length}</li>
                <li>File orfani: {consistency.orphan_files.length}</li>
                <li>Ready senza chunk: {consistency.ready_without_chunks.length}</li>
                <li>Parzialmente indicizzati: {consistency.partially_embedded_documents.length}</li>
                <li>Modello embedding diverso: {consistency.embedding_model_mismatch_documents.length}</li>
              </ul>
            )}
          </Card>
        </div>
      )}

      <div className="mt-8 flex justify-center">
        <Button variant="secondary" onClick={fetchHealth}>
          <RefreshCw className="w-3.5 h-3.5" /> Aggiorna
        </Button>
      </div>
    </div>
  )
}
