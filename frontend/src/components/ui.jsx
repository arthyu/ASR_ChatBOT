import { Code, Compass, GraduationCap, Heart, Languages, Lightbulb, Sparkles, X } from 'lucide-react'

export const ICONS = {
  sparkles: Sparkles,
  code: Code,
  'graduation-cap': GraduationCap,
  languages: Languages,
  lightbulb: Lightbulb,
  compass: Compass,
  heart: Heart,
}

export function AssistantIcon({ name, size = 18 }) {
  const Icon = ICONS[name] ?? Sparkles
  return <Icon size={size} aria-hidden />
}

export function Logo() {
  return (
    <span className="flex items-center gap-2 text-lg font-semibold">
      <img src="/favicon.svg" alt="" className="size-7" /> VoiceFlow
    </span>
  )
}

export function Alert({ children, onClose, tone = 'danger' }) {
  if (!children) return null
  return (
    <div
      role="alert"
      className={`flex items-center justify-between gap-3 rounded-lg border bg-card px-3 py-2 text-sm ${
        tone === 'danger' ? 'border-danger text-danger' : 'border-line text-soft'
      }`}
    >
      <span>{children}</span>
      {onClose && (
        <button onClick={onClose} aria-label="Dismiss"><X size={16} /></button>
      )}
    </div>
  )
}

export function Field({ label, hint, children }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-sm text-soft">{hint}</span>}
    </label>
  )
}

export function Toggle({ label, hint, checked, onChange, disabled }) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-4">
      <span>
        <span className="block font-medium">{label}</span>
        {hint && <span className="block text-sm text-soft">{hint}</span>}
      </span>
      <input
        type="checkbox"
        role="switch"
        className="mt-1 size-5 shrink-0 accent-accent"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
    </label>
  )
}

export function Stat({ label, value }) {
  return (
    <div className="card p-4">
      <div className="text-sm text-soft">{label}</div>
      <div className="mt-1 text-2xl font-semibold">{value ?? '–'}</div>
    </div>
  )
}

export const Page = ({ title, children }) => (
  <div className="h-full overflow-y-auto">
    <div className="mx-auto max-w-5xl space-y-6 p-4 sm:p-8">
      <h1 className="text-2xl font-semibold">{title}</h1>
      {children}
    </div>
  </div>
)
