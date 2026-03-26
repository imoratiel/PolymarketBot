import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import type { Trade } from '../types'

interface Props { refreshKey: number }

function pnlColor(v: number) { return v >= 0 ? 'text-green-400' : 'text-red-400' }

export default function TradeHistory({ refreshKey }: Props) {
  const [trades, setTrades] = useState<Trade[]>([])
  const [filter, setFilter] = useState<'all' | 'buy' | 'sell' | 'bot' | 'manual'>('all')

  useEffect(() => {
    api.getTrades(200).then(setTrades)
  }, [refreshKey])

  const filtered = trades.filter(t => {
    if (filter === 'buy') return t.side === 'buy'
    if (filter === 'sell') return t.side === 'sell'
    if (filter === 'bot') return t.trade_type === 'bot'
    if (filter === 'manual') return t.trade_type === 'manual'
    return true
  })

  const totalPnl = trades.filter(t => t.side === 'sell').reduce((s, t) => s + t.pnl, 0)
  const wins = trades.filter(t => t.side === 'sell' && t.pnl > 0).length
  const losses = trades.filter(t => t.side === 'sell' && t.pnl < 0).length

  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="grid grid-cols-3 gap-4">
        {[
          { label: 'P&L Total Realizado', value: `$${(totalPnl >= 0 ? '+' : '') + totalPnl.toFixed(2)}`, pos: totalPnl >= 0 },
          { label: 'Trades ganadores', value: `${wins}`, pos: true },
          { label: 'Trades perdedores', value: `${losses}`, pos: losses === 0 },
        ].map(s => (
          <div key={s.label} className="bg-[#161a22] border border-[#232838] rounded-xl p-4">
            <div className="text-xs text-slate-400">{s.label}</div>
            <div className={`text-xl font-bold mt-1 ${s.pos ? 'text-green-400' : 'text-red-400'}`}>{s.value}</div>
          </div>
        ))}
      </div>

      {/* Filters */}
      <div className="flex gap-2">
        {(['all', 'buy', 'sell', 'bot', 'manual'] as const).map(f => (
          <button key={f} onClick={() => setFilter(f)}
            className={`text-xs px-3 py-1.5 rounded-lg border transition-colors ${
              filter === f ? 'border-[#6c63ff] bg-[#6c63ff]/20 text-[#a89bff]' : 'border-[#232838] text-slate-400 hover:border-slate-500'
            }`}>
            {f === 'all' ? 'Todo' : f.charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
        <span className="text-xs text-slate-500 ml-auto my-auto">{filtered.length} trades</span>
      </div>

      {/* Table */}
      <div className="bg-[#161a22] border border-[#232838] rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="border-b border-[#232838]">
              <tr className="text-slate-500">
                <th className="text-left px-4 py-3">Mercado</th>
                <th className="text-left px-3 py-3">Outcome</th>
                <th className="text-left px-3 py-3">Side</th>
                <th className="text-left px-3 py-3">Tipo</th>
                <th className="text-right px-3 py-3">Shares</th>
                <th className="text-right px-3 py-3">Precio</th>
                <th className="text-right px-3 py-3">Total</th>
                <th className="text-right px-3 py-3">P&L</th>
                <th className="text-right px-4 py-3">Fecha</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr><td colSpan={9} className="text-center text-slate-500 py-10">Sin trades</td></tr>
              ) : filtered.map(t => (
                <tr key={t.id} className="border-b border-[#232838]/40 hover:bg-[#0d0f14]/40">
                  <td className="px-4 py-2.5 max-w-[200px] truncate text-slate-300">{t.market_question}</td>
                  <td className="px-3 py-2.5">
                    <span className={`px-1.5 py-0.5 rounded ${t.outcome === 'YES' ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                      {t.outcome}
                    </span>
                  </td>
                  <td className="px-3 py-2.5">
                    <span className={`px-1.5 py-0.5 rounded ${t.side === 'buy' ? 'bg-blue-500/20 text-blue-400' : 'bg-orange-500/20 text-orange-400'}`}>
                      {t.side.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-3 py-2.5">
                    <span className={`px-1.5 py-0.5 rounded ${t.trade_type === 'bot' ? 'bg-purple-500/20 text-purple-400' : 'bg-slate-500/20 text-slate-400'}`}>
                      {t.trade_type === 'bot' ? `BOT${t.strategy ? ` (${t.strategy})` : ''}` : 'Manual'}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-right">{t.shares.toFixed(1)}</td>
                  <td className="px-3 py-2.5 text-right">${t.price.toFixed(3)}</td>
                  <td className="px-3 py-2.5 text-right">${t.total_cost.toFixed(2)}</td>
                  <td className={`px-3 py-2.5 text-right ${t.pnl !== 0 ? pnlColor(t.pnl) : 'text-slate-600'}`}>
                    {t.pnl !== 0 ? `${t.pnl >= 0 ? '+' : ''}${t.pnl.toFixed(2)}` : '—'}
                  </td>
                  <td className="px-4 py-2.5 text-right text-slate-500">
                    {new Date(t.timestamp).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
