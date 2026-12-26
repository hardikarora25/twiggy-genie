import { Utensils } from 'lucide-react'

export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <span className="brand">
      <span className="brand-badge" aria-hidden="true">
        <Utensils size={16} strokeWidth={2.4} />
      </span>
      {!compact && (
        <span>
          twiggy<span className="brand-accent">genie</span>
        </span>
      )}
    </span>
  )
}

export function VegMark({ vegType }: { vegType: string }) {
  const normalized = vegType === 'veg' ? 'veg' : vegType === 'egg' ? 'egg' : 'nonveg'
  const label = vegType === 'veg' ? 'Vegetarian' : vegType === 'egg' ? 'Eggetarian' : 'Non-vegetarian'
  return (
    <span className={`veg-mark ${normalized}`} title={label} aria-label={label}>
      <i />
    </span>
  )
}
