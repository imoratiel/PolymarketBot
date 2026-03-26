import { useEffect, useState, useCallback } from 'react'
import { Search, RefreshCw, TrendingUp } from 'lucide-react'
import { api } from '../lib/api'
import type { Market, Position } from '../types'

interface Props {
  positions: Position[]
  onTrade: () => void
}

function PriceBar({ price, color }: { price: number; color: string }) {
  return (
    <div className="w-full bg-[#232838] rounded-full h-1.5 mt-1">
      <div className={`h-1.5 rounded-full ${color}`} style={{ width: `${Math.min(price * 100, 100)}%` }} />
    </div>
  )
}

interface TradeModalProps {
  market: Market
  onClose: () => void
  onDone: () => void
}

function TradeModal({ market, onClose, onDone }: TradeModalProps) {
  const [outcome, setOutcome] = useState<'YES' | 'NO'>('YES')
  const [shares, setShares] = useState('10')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const price = outcome === 'YES' ? market.yes_price : market.no_price
  const tokenId = outcome === 'YES' ? market.yes_token_id : market.no_token_id
  const cost = price ? parseFloat(shares || '0') * price : 0

  async function submit() {
    if (!tokenId || !price) return setError('No hay precio disponible')
    const s = parseFloat(shares)
    if (!s || s <= 0) return setError('Shares inválidas')
    setLoading(true)
    setError('')
    try {
      await api.buy({
        market_id: market.id,
        market_question: market.question,
        outcome,
        token_id: tokenId,
        shares: s,
        price,
      })
      onDone()
      onClose()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-[#161a22] border border-[#232838] rounded-2xl p-6 w-full max-w-md" onClick={e => e.stopPropagation()}>
        <h3 className="font-semibold mb-1">Comprar Posición</h3>
        <p className="text-xs text-slate-400 mb-5 line-clamp-2">{market.question}</p>

        <div className="flex gap-2 mb-4">
          {(['YES', 'NO'] as const).map(o => {
            const p = o === 'YES' ? market.yes_price : market.no_price
            return (
              <button key={o}
                onClick={() => setOutcome(o)}
                disabled={!p}
                className={`flex-1 py-3 rounded-xl border font-medium text-sm transition-all ${
                  outcome === o
                    ? o === 'YES'
                      ? 'border-green-500 bg-green-500/20 text-green-400'
                      : 'border-red-500 bg-red-500/20 text-red-400'
                    : 'border-[#232838] text-slate-400 hover:border-slate-500'
                } disabled:opacity-40`}>
                {o} {p ? `$${p.toFixed(3)}` : 'N/A'}
              </button>
            )
          })}
        </div>

        <div className="mb-4">
          <label className="text-xs text-slate-400 mb-1 block">Shares</label>
          <input type="number" min="1" value={shares} onChange={e => setShares(e.target.value)}
            className="w-full bg-[#0d0f14] border border-[#232838] rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-[#6c63ff]" />
        </div>

        <div className="bg-[#0d0f14] rounded-lg p-3 mb-4 text-sm">
          <div className="flex justify-between text-slate-400">
            <span>Precio unitario</span><span>${price?.toFixed(3) ?? '—'}</span>
          </div>
          <div className="flex justify-between font-medium mt-1">
            <span>Costo total</span><span>${cost.toFixed(2)}</span>
          </div>
        </div>

        {error && <div className="text-red-400 text-xs mb-3">{error}</div>}

        <div className="flex gap-2">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-[#232838] text-slate-400 text-sm hover:bg-[#232838] transition-colors">
            Cancelar
          </button>
          <button onClick={submit} disabled={loading || !tokenId}
            className="flex-1 py-2.5 rounded-xl bg-[#6c63ff] text-white text-sm font-medium hover:bg-[#5a52d5] transition-colors disabled:opacity-50">
            {loading ? 'Comprando...' : 'Comprar'}
          </button>
        </div>
      </div>
    </div>
  )
}

export default function Markets({ positions, onTrade }: Props) {
  const [markets, setMarkets] = useState<Market[]>([])
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Market | null>(null)

  const positionedIds = new Set(positions.map(p => p.market_id))

  const load = useCallback(async (q?: string) => {
    setLoading(true)
    try {
      const data = await api.getMarkets({ limit: 40, search: q })
      setMarkets(data.markets || [])
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    const t = setTimeout(() => load(search || undefined), 400)
    return () => clearTimeout(t)
  }, [search, load])

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <div className="relative flex-1">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input value={search} onChange={e => setSearch(e.target.value)}
            placeholder="Buscar mercados..."
            className="w-full bg-[#161a22] border border-[#232838] rounded-xl pl-8 pr-3 py-2.5 text-sm focus:outline-none focus:border-[#6c63ff]" />
        </div>
        <button onClick={() => load(search || undefined)}
          className="p-2.5 bg-[#161a22] border border-[#232838] rounded-xl hover:bg-[#232838] text-slate-400 transition-colors">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
        </button>
      </div>

      {loading && markets.length === 0 && (
        <div className="text-center text-slate-500 text-sm py-12">Cargando mercados...</div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {markets.map(m => {
          const hasPosition = positionedIds.has(m.id)
          const vol = m.volume24hr ?? m.volume ?? 0
          return (
            <div key={m.id}
              className="bg-[#161a22] border border-[#232838] rounded-xl p-4 hover:border-[#3a4055] transition-colors">
              <div className="flex items-start justify-between gap-2 mb-3">
                <div>
                  <p className="text-sm text-slate-200 line-clamp-2 leading-snug">{m.question}</p>
                  {hasPosition && (
                    <span className="inline-block mt-1 text-xs px-2 py-0.5 rounded-full bg-[#6c63ff]/20 text-[#a89bff]">
                      Posición abierta
                    </span>
                  )}
                </div>
                <TrendingUp size={14} className="text-slate-500 shrink-0 mt-0.5" />
              </div>

              <div className="space-y-2 mb-4">
                {m.yes_price != null && (
                  <div>
                    <div className="flex justify-between text-xs">
                      <span className="text-green-400">YES</span>
                      <span className="text-slate-300">{(m.yes_price * 100).toFixed(1)}%</span>
                    </div>
                    <PriceBar price={m.yes_price} color="bg-green-500" />
                  </div>
                )}
                {m.no_price != null && (
                  <div>
                    <div className="flex justify-between text-xs">
                      <span className="text-red-400">NO</span>
                      <span className="text-slate-300">{(m.no_price * 100).toFixed(1)}%</span>
                    </div>
                    <PriceBar price={m.no_price} color="bg-red-500" />
                  </div>
                )}
                {m.yes_price == null && m.no_price == null && (
                  <div className="text-xs text-slate-500">Precio no disponible</div>
                )}
              </div>

              <div className="flex items-center justify-between">
                <div className="text-xs text-slate-500">
                  Vol 24h: ${vol > 0 ? (vol / 1000).toFixed(0) + 'K' : '—'}
                </div>
                <button onClick={() => setSelected(m)}
                  disabled={!m.yes_token_id && !m.no_token_id}
                  className="text-xs px-3 py-1.5 rounded-lg bg-[#6c63ff]/20 text-[#a89bff] hover:bg-[#6c63ff]/30 transition-colors disabled:opacity-40">
                  Operar
                </button>
              </div>
            </div>
          )
        })}
      </div>

      {selected && <TradeModal market={selected} onClose={() => setSelected(null)} onDone={onTrade} />}
    </div>
  )
}
