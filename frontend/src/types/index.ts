export interface Market {
  id: string
  question: string
  slug?: string
  description?: string
  endDate?: string
  volume?: number
  volume24hr?: number
  liquidity?: number
  yes_price?: number | null
  no_price?: number | null
  yes_token_id?: string | null
  no_token_id?: string | null
  active?: boolean
  closed?: boolean
  tokens?: Token[]
}

export interface Token {
  token_id: string
  outcome: string
  price?: number
}

export interface Position {
  id: number
  market_id: string
  market_question: string
  outcome: string
  token_id: string
  shares: number
  avg_price: number
  current_price?: number | null
  unrealized_pnl?: number
  current_value?: number
  opened_at: string
  status: string
}

export interface Trade {
  id: number
  market_id: string
  market_question: string
  outcome: string
  token_id: string
  side: 'buy' | 'sell'
  shares: number
  price: number
  total_cost: number
  pnl: number
  trade_type: 'manual' | 'bot'
  strategy?: string
  timestamp: string
}

export interface Portfolio {
  balance: number
  invested: number
  current_value: number
  total_equity: number
  unrealized_pnl: number
  realized_pnl: number
  total_pnl: number
  total_return_pct: number
  open_positions: number
}

export interface BotConfig {
  strategy: string
  enabled: number
  max_position_size: number
  max_positions: number
  min_probability: number
  max_probability: number
  min_volume: number
  running: boolean
  log?: LogEntry[]
}

export interface LogEntry {
  ts: string
  msg: string
}
