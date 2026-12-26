import { useState } from 'react'

const SERIES = [['text', 'Text', 'bg-series-1'], ['voice', 'Voice', 'bg-series-2']]
const HEIGHT = 180
const label = (iso) =>
  new Date(`${iso}T00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

/** Smallest even 1/2/5 step value at or above max, so the midpoint tick is whole. */
function niceMax(max) {
  let scale = 1
  while (true) {
    for (const n of [2, 4, 6, 10]) if (n * scale >= max) return n * scale
    scale *= 10
  }
}

export function DailyChart({ data }) {
  const [active, setActive] = useState(null)
  const max = niceMax(Math.max(...data.map((d) => d.text + d.voice)))
  const hovered = active === null ? null : data[active]
  const every = Math.ceil(data.length / 7)
  return (
    <div>
      <div className="mt-1 flex flex-wrap items-center gap-4 text-sm text-soft">
        {SERIES.map(([key, name, color]) => (
          <span key={key} className="flex items-center gap-1.5"><i className={`size-2.5 rounded-sm ${color}`} />{name}</span>
        ))}
      </div>
      <div className="mt-5 flex gap-2">
        <div className="relative w-8 text-right text-xs text-soft" style={{ height: HEIGHT }}>
          {[1, 0.5, 0].map((f) => (
            <span key={f} className="absolute right-0 -translate-y-1/2" style={{ top: HEIGHT * (1 - f) }}>
              {(max * f).toLocaleString()}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div className="relative flex" style={{ height: HEIGHT }} onMouseLeave={() => setActive(null)}>
            {[0, 0.5, 1].map((f) => (
              <div key={f} className="pointer-events-none absolute inset-x-0 border-t border-line" style={{ top: HEIGHT * f }} />
            ))}
            {data.map((d, i) => {
              const px = (n) => (n / max) * HEIGHT
              return (
                <div
                  key={d.date} tabIndex={0} role="img"
                  aria-label={`${label(d.date)}: ${d.text} text, ${d.voice} voice`}
                  onMouseEnter={() => setActive(i)} onFocus={() => setActive(i)} onBlur={() => setActive(null)}
                  className={`relative flex flex-1 flex-col items-center justify-end ${active === i ? 'bg-tint' : ''}`}
                >
                  {d.voice > 0 && <div className="w-3/5 max-w-6 rounded-t bg-series-2" style={{ height: px(d.voice) }} />}
                  {d.text > 0 && (
                    <div
                      className={`w-3/5 max-w-6 bg-series-1 ${d.voice ? '' : 'rounded-t'}`}
                      style={{ height: Math.max(px(d.text) - (d.voice ? 2 : 0), 1), marginTop: d.voice ? 2 : 0 }}
                    />
                  )}
                </div>
              )
            })}
            {hovered && (
              <div
                className="pointer-events-none absolute top-0 z-10 whitespace-nowrap rounded-lg border border-line bg-card px-3 py-2 text-sm shadow-lg"
                style={{
                  left: `${((active + 0.5) / data.length) * 100}%`,
                  transform: `translateX(${active > data.length / 2 ? 'calc(-100% - 16px)' : '16px'})`,
                }}
              >
                <div className="font-medium">{label(hovered.date)}</div>
                {SERIES.map(([key, name, color]) => (
                  <div key={key} className="flex items-center gap-1.5 text-soft">
                    <i className={`size-2.5 rounded-sm ${color}`} />{name}
                    <b className="ml-auto pl-3 text-ink">{hovered[key]}</b>
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="mt-1 flex h-4 text-xs text-soft">
            {data.map((d, i) => (
              <span key={d.date} className="flex flex-1 justify-center whitespace-nowrap">
                <span className="w-0"><span className="block w-max -translate-x-1/2">{i % every === 0 && label(d.date)}</span></span>
              </span>
            ))}
          </div>
        </div>
      </div>
      <details className="mt-4 text-sm">
        <summary className="cursor-pointer text-soft">View as table</summary>
        <table className="mt-2 w-full max-w-sm text-left">
          <thead className="text-soft"><tr><th>Date</th><th>Text</th><th>Voice</th></tr></thead>
          <tbody>{data.map((d) => <tr key={d.date}><td>{label(d.date)}</td><td>{d.text}</td><td>{d.voice}</td></tr>)}</tbody>
        </table>
      </details>
    </div>
  )
}

export function BarList({ data }) {
  const max = Math.max(1, ...data.map((d) => d.messages))
  return (
    <ul className="space-y-3">
      {data.map((d) => (
        <li key={d.name} className="grid grid-cols-[9rem_1fr] items-center gap-3 text-sm" title={`${d.name}: ${d.messages}`}>
          <span className="truncate">{d.name}</span>
          <span className="flex items-center gap-2 pr-12">
            <span className="h-4 rounded-r bg-series-1" style={{ width: `${(d.messages / max) * 100}%` }} />
            <span>{d.messages.toLocaleString()}</span>
          </span>
        </li>
      ))}
    </ul>
  )
}
