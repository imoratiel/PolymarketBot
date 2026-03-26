import { useState, useEffect, useCallback } from 'react'
import { LayoutDashboard, TrendingUp, History, Bot, RefreshCw } from 'lucide-react'
import Dashboard from './components/Dashboard'
import Markets from './components/Markets'
import TradeHistory from './components/TradeHistory'
import BotControl from './components/BotControl'
import { useWebSocket } from './hooks/useWebSocket'
import { api } from './lib/api'
import type { Portfolio, Position } from './types'

type Tab = 'dashboard' | 'markets' | 'history' | 'bot'

const TABS: { id: Tab; label: string; Icon: any }[] = [
  { id: 'dashboard', label: 'Dashboard', Icon: LayoutDashboard },
  { id: 'markets', label: 'Markets', Icon: TrendingUp },
  { id: 'history', label: 'Historial', Icon: History },
  { id: 'bot', label: 'Bot', Icon: Bot },
]

export default function App() {
  const [tab, setTab] = useState<Tab>('dashboard')
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null)
  const [positions, setPositions] = useState<Position[]>([])
  const [wsConnected, setWsConnected] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)

  const refresh = useCallback(async () => {
    try {
      const [p, pos] = await Promise.all([api.getPortfolio(), api.getPositions()])
      setPortfolio(p)
      setPositions(pos)
    } catch (e) {
      console.error(e)
    }
  }, [])

  useEffect(() => { refresh() }, [refresh])

  useWebSocket(useCallback((msg: any) => {
    setWsConnected(true)
    if (msg.type === 'init' || msg.type === 'portfolio') {
      if (msg.portfolio || msg.data) setPortfolio(msg.portfolio ?? msg.data)
      if (msg.positions) setPositions(msg.positions)
    }
    if (msg.type === 'trades') {
      refresh()
    }
  }, [refresh]))

  return (
    <div className="min-h-screen bg-[#0d0f14] text-slate-200 flex flex-col">
      {/* Header */}
      <header className="border-b border-[#232838] px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-[#6c63ff] flex items-center justify-center text-white font-bold text-sm">P</div>
          <span className="font-semibold text-lg tracking-tight">Polymarket Bot</span>
          <span className="text-xs px-2 py-0.5 rounded-full bg-[#161a22] border border-[#232838] text-slate-400">Paper Trading</span>
        </div>
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-green-400' : 'bg-red-400'}`} />
            {wsConnected ? 'Live' : 'Conectando...'}
          </div>
          {portfolio && (
            <div className="text-right">
              <div className="text-xs text-slate-500">Equity Total</div>
              <div className="font-semibold text-sm">${portfolio.total_equity.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
            </div>
          )}
          <button onClick={() => { refresh(); setRefreshKey(k => k + 1) }}
            className="p-1.5 rounded-lg hover:bg-[#232838] text-slate-400 hover:text-white transition-colors">
            <RefreshCw size={14} />
          </button>
        </div>
      </header>

      {/* Nav */}
      <nav className="border-b border-[#232838] px-6 flex gap-1">
        {TABS.map(({ id, label, Icon }) => (
          <button key={id} onClick={() => setTab(id)}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              tab === id
                ? 'border-[#6c63ff] text-white'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}>
            <Icon size={15} />
            {label}
          </button>
        ))}
      </nav>

      {/* Content */}
      <main className="flex-1 p-6 overflow-auto">
        {tab === 'dashboard' && <Dashboard portfolio={portfolio} positions={positions} refreshKey={refreshKey} onRefresh={refresh} />}
        {tab === 'markets' && <Markets positions={positions} onTrade={refresh} />}
        {tab === 'history' && <TradeHistory refreshKey={refreshKey} />}
        {tab === 'bot' && <BotControl onTradeExecuted={refresh} />}
      </main>
    </div>
  )
}
