import { useEffect, useState } from 'react'
import { Play, Square, Settings, Activity, Terminal } from 'lucide-react'
import { api } from '../lib/api'
import type { BotConfig, LogEntry } from '../types'

interface Props { onTradeExecuted: () => void }

const STRATEGIES = [
  { id: 'momentum', label: 'Momentum', desc: 'Compra outcomes con probabilidad >70%, stop-loss automático.' },
  { id: 'value', label: 'Value / Contrarian', desc: 'Compra outcomes subvalorados (<5% o >95%), take-profit en +30%.' },
  { id: 'combined', label: 'Combinada (60% / 40%)', desc: 'Ejecuta Momentum y Value al mismo tiempo con presupuestos separados.' },
]

export default function BotControl({ onTradeExecuted }: Props) {
  const [config, setConfig] = useState<BotConfig | null>(null)
  const [log, setLog] = useState<LogEntry[]>([])
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [draft, setDraft] = useState<Partial<BotConfig>>({})

  async function loadStatus() {
    const cfg = await api.getBotStatus()
    setConfig(cfg)
    setLog(cfg.log || [])
    setDraft({
      strategy: cfg.strategy,
      max_position_size: cfg.max_position_size,
      max_positions: cfg.max_positions,
      min_probability: cfg.min_probability,
      min_volume: cfg.min_volume,
    })
  }

  useEffect(() => {
    loadStatus()
    const t = setInterval(loadStatus, 10000)
    return () => clearInterval(t)
  }, [])

  async function toggleBot() {
    setLoading(true)
    try {
      if (config?.running) {
        await api.stopBot()
      } else {
        await api.startBot()
      }
      await loadStatus()
    } finally {
      setLoading(false)
    }
  }

  async function saveConfig() {
    setSaving(true)
    try {
      await api.updateBotConfig(draft)
      await loadStatus()
    } finally {
      setSaving(false)
    }
  }

  if (!config) return <div className="text-slate-500 text-sm">Cargando...</div>

  return (
    <div className="space-y-6 max-w-3xl">
      {/* Status banner */}
      <div className={`flex items-center justify-between rounded-xl border p-5 ${
        config.running
          ? 'border-green-500/30 bg-green-500/5'
          : 'border-[#232838] bg-[#161a22]'
      }`}>
        <div className="flex items-center gap-3">
          <div className={`w-3 h-3 rounded-full ${config.running ? 'bg-green-400 animate-pulse' : 'bg-slate-600'}`} />
          <div>
            <div className="font-semibold">{config.running ? 'Bot Activo' : 'Bot Detenido'}</div>
            <div className="text-xs text-slate-400 mt-0.5">
              Estrategia: <span className="text-slate-200 capitalize">{config.strategy}</span>
              {' · '}Interval: 60s
            </div>
          </div>
        </div>
        <button onClick={toggleBot} disabled={loading}
          className={`flex items-center gap-2 px-5 py-2.5 rounded-xl font-medium text-sm transition-all disabled:opacity-50 ${
            config.running
              ? 'bg-red-500/20 text-red-400 hover:bg-red-500/30 border border-red-500/30'
              : 'bg-green-500/20 text-green-400 hover:bg-green-500/30 border border-green-500/30'
          }`}>
          {config.running ? <Square size={15} /> : <Play size={15} />}
          {loading ? '...' : config.running ? 'Detener' : 'Iniciar'}
        </button>
      </div>

      {/* Config */}
      <div className="bg-[#161a22] border border-[#232838] rounded-xl p-5 space-y-5">
        <div className="flex items-center gap-2 mb-2">
          <Settings size={15} className="text-[#6c63ff]" />
          <h2 className="font-semibold text-sm">Configuración</h2>
        </div>

        {/* Strategy selector */}
        <div>
          <label className="text-xs text-slate-400 mb-2 block">Estrategia</label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {STRATEGIES.map(s => (
              <button key={s.id}
                onClick={() => setDraft(d => ({ ...d, strategy: s.id }))}
                className={`text-left p-3 rounded-xl border transition-all ${
                  draft.strategy === s.id
                    ? 'border-[#6c63ff] bg-[#6c63ff]/10'
                    : 'border-[#232838] hover:border-slate-500'
                }`}>
                <div className="font-medium text-sm">{s.label}</div>
                <div className="text-xs text-slate-400 mt-0.5">{s.desc}</div>
              </button>
            ))}
          </div>
        </div>

        {/* Numeric params */}
        <div className="grid grid-cols-2 gap-4">
          {[
            { key: 'max_position_size', label: 'Tamaño máximo posición ($)', min: 10, max: 1000, step: 10 },
            { key: 'max_positions', label: 'Máx. posiciones simultáneas', min: 1, max: 20, step: 1 },
            { key: 'min_probability', label: 'Prob. mínima de entrada', min: 0.01, max: 0.5, step: 0.01 },
            { key: 'min_volume', label: 'Volumen mínimo del mercado ($)', min: 100, max: 100000, step: 100 },
          ].map(({ key, label, min, max, step }) => (
            <div key={key}>
              <label className="text-xs text-slate-400 mb-1 block">{label}</label>
              <input
                type="number" min={min} max={max} step={step}
                value={(draft as any)[key] ?? ''}
                onChange={e => setDraft(d => ({ ...d, [key]: parseFloat(e.target.value) }))}
                className="w-full bg-[#0d0f14] border border-[#232838] rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-[#6c63ff]"
              />
            </div>
          ))}
        </div>

        <button onClick={saveConfig} disabled={saving}
          className="w-full py-2.5 rounded-xl bg-[#6c63ff] text-white text-sm font-medium hover:bg-[#5a52d5] transition-colors disabled:opacity-50">
          {saving ? 'Guardando...' : 'Guardar Configuración'}
        </button>
      </div>

      {/* Log */}
      <div className="bg-[#161a22] border border-[#232838] rounded-xl p-4">
        <div className="flex items-center gap-2 mb-3">
          <Terminal size={15} className="text-[#6c63ff]" />
          <h2 className="font-semibold text-sm">Log del Bot</h2>
          <span className="text-xs text-slate-500 ml-auto">{log.length} entradas</span>
        </div>
        <div className="bg-[#0d0f14] rounded-lg p-3 h-64 overflow-y-auto font-mono text-xs space-y-1">
          {log.length === 0 ? (
            <div className="text-slate-500 text-center py-4">Sin actividad aún</div>
          ) : (
            log.map((entry, i) => (
              <div key={i} className="flex gap-2">
                <span className="text-slate-600 shrink-0">
                  {new Date(entry.ts).toLocaleTimeString()}
                </span>
                <span className={
                  entry.msg.startsWith('BUY') ? 'text-green-400' :
                  entry.msg.startsWith('SELL') ? 'text-orange-400' :
                  entry.msg.startsWith('Error') ? 'text-red-400' :
                  'text-slate-300'
                }>
                  {entry.msg}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
