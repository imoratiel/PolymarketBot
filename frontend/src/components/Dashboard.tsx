import { useEffect, useState } from 'react'
import { TrendingUp, TrendingDown, DollarSign, Activity, BarChart2 } from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts'
import { api } from '../lib/api'
import type { Portfolio, Position, Trade } from '../types'

interface Props {
  portfolio: Portfolio | null
  positions: Position[]
  refreshKey: number
  onRefresh: () => void
}

function StatCard({ label, value, sub, positive }: { label: string; value: string; sub?: string; positive?: boolean }) {
  return (
    <div className="bg-[#161a22] border border-[#232838] rounded-xl p-4">
      <div className="text-xs text-slate-400 mb-1">{label}</div>
      <div className="text-xl font-bold tracking-tight">{value}</div>
      {sub && (
        <div className={`text-xs mt-1 ${positive === undefined ? 'text-slate-400' : positive ? 'text-green-400' : 'text-red-400'}`}>
          {sub}
        </div>
      )}
    </div>
  )
}

function pnlColor(v: number) { return v >= 0 ? 'text-green-400' : 'text-red-400' }
function fmt(v: number) { return (v >= 0 ? '+' : '') + v.toFixed(2) }

export default function Dashboard({ portfolio, positions, refreshKey, onRefresh }: Props) {
  const [trades, setTrades] = useState<Trade[]>([])
  const [chartData, setChartData] = useState<any[]>([])
  const [closing, setClosing] = useState<number | null>(null)

  useEffect(() => {
    api.getTrades(200).then(t => {
      setTrades(t)
      buildChart(t)
    })
  }, [refreshKey])

  function buildChart(trades: Trade[]) {
    // Build cumulative PnL over time from sells
    let cumPnl = 0
    const points = trades
      .filter(t => t.side === 'sell')
      .sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime())
      .map(t => {
        cumPnl += t.pnl
        return { time: new Date(t.timestamp).toLocaleDateString(), pnl: parseFloat(cumPnl.toFixed(2)) }
      })
    setChartData(points.length ? [{ time: 'Start', pnl: 0 }, ...points] : [])
  }

  async function closePosition(id: number) {
    setClosing(id)
    try {
      await api.sell({ position_id: id })
      onRefresh()
    } catch (e: any) {
      alert(e.message)
    } finally {
      setClosing(null)
    }
  }

  async function resetPaper() {
    if (!confirm('¿Reiniciar paper trading? Se perderán todas las posiciones y el balance.')) return
    await api.resetPaper()
    onRefresh()
  }

  if (!portfolio) return <div className="text-slate-500 text-sm">Cargando...</div>

  return (
    <div className="space-y-6">
      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Balance Disponible" value={`$${portfolio.balance.toLocaleString(undefined, { minimumFractionDigits: 2 })}`} />
        <StatCard label="Equity Total" value={`$${portfolio.total_equity.toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
          sub={`${portfolio.total_return_pct >= 0 ? '+' : ''}${portfolio.total_return_pct.toFixed(2)}% desde inicio`}
          positive={portfolio.total_return_pct >= 0} />
        <StatCard label="P&L No Realizado" value={`$${fmt(portfolio.unrealized_pnl)}`}
          sub="posiciones abiertas" positive={portfolio.unrealized_pnl >= 0} />
        <StatCard label="P&L Realizado" value={`$${fmt(portfolio.realized_pnl)}`}
          sub="trades cerrados" positive={portfolio.realized_pnl >= 0} />
      </div>

      {/* Chart + Positions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        {/* PnL Chart */}
        <div className="bg-[#161a22] border border-[#232838] rounded-xl p-4">
          <div className="flex items-center gap-2 mb-4">
            <BarChart2 size={16} className="text-[#6c63ff]" />
            <h2 className="font-semibold text-sm">P&L Acumulado</h2>
          </div>
          {chartData.length > 1 ? (
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={chartData}>
                <XAxis dataKey="time" tick={{ fill: '#64748b', fontSize: 11 }} tickLine={false} />
                <YAxis tick={{ fill: '#64748b', fontSize: 11 }} tickLine={false} axisLine={false}
                  tickFormatter={v => `$${v}`} />
                <Tooltip
                  contentStyle={{ background: '#161a22', border: '1px solid #232838', borderRadius: 8 }}
                  labelStyle={{ color: '#94a3b8' }}
                  formatter={(v: any) => [`$${v}`, 'P&L']} />
                <ReferenceLine y={0} stroke="#232838" />
                <Line type="monotone" dataKey="pnl" stroke="#6c63ff" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[200px] flex items-center justify-center text-slate-500 text-sm">
              Sin trades cerrados aún
            </div>
          )}
        </div>

        {/* Open Positions */}
        <div className="bg-[#161a22] border border-[#232838] rounded-xl p-4">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Activity size={16} className="text-[#6c63ff]" />
              <h2 className="font-semibold text-sm">Posiciones Abiertas ({positions.length})</h2>
            </div>
          </div>
          {positions.length === 0 ? (
            <div className="text-slate-500 text-sm py-8 text-center">Sin posiciones abiertas</div>
          ) : (
            <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
              {positions.map(pos => {
                const pnl = pos.unrealized_pnl ?? 0
                const pnlPct = pos.avg_price > 0 && pos.current_price
                  ? ((pos.current_price - pos.avg_price) / pos.avg_price * 100)
                  : 0
                return (
                  <div key={pos.id} className="bg-[#0d0f14] rounded-lg p-3 flex items-center justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <div className="text-xs text-slate-300 truncate">{pos.market_question}</div>
                      <div className="flex items-center gap-2 mt-1">
                        <span className={`text-xs px-1.5 py-0.5 rounded font-medium ${pos.outcome === 'YES' ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                          {pos.outcome}
                        </span>
                        <span className="text-xs text-slate-500">{pos.shares.toFixed(1)} shares @ ${pos.avg_price.toFixed(3)}</span>
                        {pos.current_price && (
                          <span className="text-xs text-slate-400">→ ${pos.current_price.toFixed(3)}</span>
                        )}
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <div className={`text-sm font-medium ${pnlColor(pnl)}`}>{fmt(pnl)}</div>
                      <div className={`text-xs ${pnlColor(pnlPct)}`}>{fmt(pnlPct)}%</div>
                    </div>
                    <button
                      onClick={() => closePosition(pos.id)}
                      disabled={closing === pos.id}
                      className="ml-2 text-xs px-2 py-1 rounded bg-[#232838] hover:bg-red-500/20 hover:text-red-400 text-slate-400 transition-colors disabled:opacity-50">
                      {closing === pos.id ? '...' : 'Cerrar'}
                    </button>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>

      {/* Recent trades */}
      <div className="bg-[#161a22] border border-[#232838] rounded-xl p-4">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-sm">Últimos Trades</h2>
          <button onClick={resetPaper} className="text-xs text-red-400 hover:text-red-300 transition-colors">
            Reiniciar Paper
          </button>
        </div>
        {trades.length === 0 ? (
          <div className="text-slate-500 text-sm text-center py-4">Sin trades</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-slate-500 border-b border-[#232838]">
                  <th className="text-left py-2 pr-4">Mercado</th>
                  <th className="text-left pr-4">Outcome</th>
                  <th className="text-left pr-4">Tipo</th>
                  <th className="text-right pr-4">Shares</th>
                  <th className="text-right pr-4">Precio</th>
                  <th className="text-right pr-4">Total</th>
                  <th className="text-right pr-4">P&L</th>
                  <th className="text-right">Fecha</th>
                </tr>
              </thead>
              <tbody>
                {trades.slice(0, 20).map(t => (
                  <tr key={t.id} className="border-b border-[#232838]/50 hover:bg-[#0d0f14]/50">
                    <td className="py-2 pr-4 max-w-[200px] truncate text-slate-300">{t.market_question}</td>
                    <td className="pr-4">
                      <span className={`px-1.5 py-0.5 rounded ${t.outcome === 'YES' ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                        {t.outcome}
                      </span>
                    </td>
                    <td className="pr-4">
                      <span className={`px-1.5 py-0.5 rounded ${t.side === 'buy' ? 'bg-blue-500/20 text-blue-400' : 'bg-orange-500/20 text-orange-400'}`}>
                        {t.side.toUpperCase()}
                      </span>
                    </td>
                    <td className="pr-4 text-right">{t.shares.toFixed(1)}</td>
                    <td className="pr-4 text-right">${t.price.toFixed(3)}</td>
                    <td className="pr-4 text-right">${t.total_cost.toFixed(2)}</td>
                    <td className={`pr-4 text-right ${t.pnl !== 0 ? pnlColor(t.pnl) : 'text-slate-500'}`}>
                      {t.pnl !== 0 ? fmt(t.pnl) : '—'}
                    </td>
                    <td className="text-right text-slate-500">{new Date(t.timestamp).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
