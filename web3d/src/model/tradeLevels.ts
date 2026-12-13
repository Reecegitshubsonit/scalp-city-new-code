import type { BotEvent, Side } from './types'
import { parseStopTarget } from './history'
import { parseSignalSide } from './side'

/** One step of a trailing stop: the stop in force at that bar's close. */
export interface TrailPoint { time: string; stop: number }

/** One trade's levels on the underlying, from its entry candle to its exit candle (exit null while open).
 *  target is null for a trailing-stop trade (Scalp City V2 sets no fixed target); trailPath is the stop as it ratcheted. */
export interface TradeLevel {
  bot: string; ticker: string; side: Side | null; entry: string; exit: string | null
  entryPrice: number | null; stop: number; target: number | null; trailPath: TrailPoint[]
}

type Open = Omit<TradeLevel, 'stop' | 'target'> & { stop: number | null; target: number | null }

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)

/** The stop actually in force: the initial stop, tightened by the trail once armed (scalpcity/bot.py effective_stop). */
export function effectiveStop(side: Side | null, stop: number, trailStop: number | null): number {
  if (trailStop === null) return stop
  return side === 'PUT' ? Math.min(stop, trailStop) : Math.max(stop, trailStop)
}

/** The levels an event carries: the engine's own numbers on a holding tick, else the "stop X, target Y" text.
 *  A trailing trade reports target_und too, but the bot never uses it, so it is dropped rather than drawn. */
function levelsOf(e: BotEvent): { stop: number; target: number | null } | null {
  const stop = num(e.stop_und)
  if (stop !== null) return { stop, target: e.trail === true ? null : num(e.target_und) }
  return parseStopTarget(e.reason_text)
}

/** Every trade of a day with the levels the engine set for it, read from the event log. */
export function tradeLevels(events: BotEvent[]): TradeLevel[] {
  const out: TradeLevel[] = []
  const side: Record<string, Side | null> = {}
  const open: Record<string, Open> = {}
  for (const e of events) {
    if (e.reason_code === 'SIGNAL') side[e.bot] = parseSignalSide(e.reason_text)
    if (e.kind === 'fill' && e.reason_code === 'ENTRY_FILL') {
      open[e.bot] = { bot: e.bot, ticker: e.ticker, side: side[e.bot] ?? parseSignalSide(e.reason_text), entry: e.time, exit: null,
        entryPrice: num(e.inputs?.price), stop: null, target: null, trailPath: [] }
      continue
    }
    let t = open[e.bot]
    if (!t) {
      // engine restart mid-trade: the position comes back on a managing event carrying its levels
      const lv = e.state === 'managing' ? levelsOf(e) : null
      if (!lv) continue
      t = open[e.bot] = { bot: e.bot, ticker: e.ticker, side: parseSignalSide(e.reason_text), entry: e.time, exit: null,
        entryPrice: null, stop: lv.stop, target: lv.target, trailPath: [] }
    } else {
      const lv = levelsOf(e)
      if (lv) {
        if (t.stop === null) { t.stop = lv.stop; t.target = lv.target }
        const ts = num(e.trail_stop)
        if (ts !== null) t.trailPath.push({ time: e.time, stop: effectiveStop(t.side, lv.stop, ts) })
      }
    }
    if (e.kind === 'trade_closed') {
      if (t.stop !== null) out.push({ ...t, stop: t.stop, exit: e.time })
      delete open[e.bot]
    }
  }
  for (const t of Object.values(open)) if (t.stop !== null) out.push({ ...t, stop: t.stop })
  return out.sort((a, b) => (a.entry < b.entry ? -1 : a.entry > b.entry ? 1 : 0))
}

/** Levels as of a replay position: trades entered later are dropped, exits after it read as still open. */
export function levelsAt(levels: TradeLevel[], ms: number): TradeLevel[] {
  return levels
    .filter(t => Date.parse(t.entry) <= ms)
    .map(t => ({
      ...t,
      trailPath: t.trailPath.filter(p => Date.parse(p.time) <= ms),
      ...(t.exit && Date.parse(t.exit) > ms ? { exit: null } : {}),
    }))
}
