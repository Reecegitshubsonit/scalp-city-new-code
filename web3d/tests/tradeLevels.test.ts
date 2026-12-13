import { describe, it, expect } from 'vitest'
import { levelsAt, tradeLevels } from '../src/model/tradeLevels'
import type { BotEvent } from '../src/model/types'

const T = (m: number) => `2026-10-13T09:${String(m).padStart(2, '0')}:00-04:00`
let seq = 0
const ev = (m: number, bot: string, kind: string, reason_code: string, reason_text: string, state = 'managing', price = 740): BotEvent =>
  ({ seq: ++seq, time: T(m), bot, ticker: bot.split('-')[0], kind, state, reason_code, reason_text, inputs: { price }, charge_pct: null } as BotEvent)

const day = [
  ev(31, 'QQQ-VWAP', 'state_change', 'SIGNAL', 'PUT signal at 740.18', 'fired', 740.18),
  ev(31, 'QQQ-VWAP', 'fill', 'ENTRY_FILL', 'bought 10 QQQ261014P00740000 @ 3.63 (broker)', 'managing', 740.18),
  ev(32, 'QQQ-VWAP', 'tick', 'HOLDING', 'PUT held, stop 740.83, target 738.87'),
  ev(33, 'QQQ-VWAP', 'state_change', 'EXIT_RETRY', 'exit not filled (NO_FILL); retrying next bar'),
  ev(34, 'QQQ-VWAP', 'trade_closed', 'COOLDOWN', 'trade P&L -180.00', 'cooldown'),
  ev(40, 'QQQ-VWAP', 'state_change', 'SIGNAL', 'CALL signal at 741.00', 'fired', 741),
  ev(40, 'QQQ-VWAP', 'fill', 'ENTRY_FILL', 'bought 10 QQQ261014C00741000 @ 2.00 (broker)', 'managing', 741),
  ev(41, 'QQQ-VWAP', 'tick', 'HOLDING', 'CALL held, stop 740.30, target 742.40'),
]

describe('tradeLevels', () => {
  it('gives every trade its own stop and target, entry to exit', () => {
    const lv = tradeLevels(day)
    expect(lv).toHaveLength(2)
    expect(lv[0]).toMatchObject({ bot: 'QQQ-VWAP', side: 'PUT', entry: T(31), exit: T(34), entryPrice: 740.18, stop: 740.83, target: 738.87 })
    expect(lv[1]).toMatchObject({ side: 'CALL', entry: T(40), exit: null, stop: 740.3, target: 742.4 })
  })
  it('picks up a trade recovered after an engine restart', () => {
    const lv = tradeLevels([ev(50, 'SPY-EMA50', 'state_change', 'HOLDING', 'CALL recovered, stop 777.50, target 778.16')])
    expect(lv[0]).toMatchObject({ bot: 'SPY-EMA50', side: 'CALL', exit: null, stop: 777.5 })
  })
  it('a trailing trade keeps its stop, drops the target the bot never takes, and records the trail', () => {
    const trailTick = (m: number, stop: number, trailStop: number | null, price: number): BotEvent =>
      ({ ...ev(m, 'IWM-RANGE', 'tick', 'HOLDING', `PUT held, stop ${stop.toFixed(2)}, trail arms on a close <= 269.53, no target`, 'managing', price),
         side: 'PUT', entry_und: 269.65, stop_und: stop, target_und: 269.17, trail: true, best_close: price, trail_stop: trailStop } as BotEvent)
    const lv = tradeLevels([
      ev(59, 'IWM-RANGE', 'state_change', 'SIGNAL', 'PUT signal at 269.65 (PUT trigger, trend side)', 'fired', 269.65),
      ev(59, 'IWM-RANGE', 'fill', 'ENTRY_FILL', 'bought 10 IWM261209P00270000 @ 2.18 (broker)', 'managing', 269.65),
      trailTick(0, 269.9, null, 269.58),
      trailTick(2, 269.9, 269.8598, 269.498),
      trailTick(3, 269.9, 269.7695, 269.41),
      ev(14, 'IWM-RANGE', 'trade_closed', 'COOLDOWN', 'trade P&L -70.00', 'cooldown'),
    ])
    expect(lv).toHaveLength(1)
    expect(lv[0]).toMatchObject({ bot: 'IWM-RANGE', side: 'PUT', stop: 269.9, target: null })
    expect(lv[0].trailPath).toEqual([
      { time: T(2), stop: 269.8598 },
      { time: T(3), stop: 269.7695 },
    ])
  })
  it('replay: hides later trades and reopens trades closed after the position', () => {
    const at = levelsAt(tradeLevels(day), Date.parse(T(32)))
    expect(at).toHaveLength(1)
    expect(at[0].exit).toBeNull()
  })
})
