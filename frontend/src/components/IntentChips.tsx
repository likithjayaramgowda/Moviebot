import type { IntentOut } from '../api/types'

interface Props {
  intent: IntentOut
  onRemoveGenre: (g: string) => void
  onRemoveCast: (name: string) => void
  onRemoveDirector: (name: string) => void
  onClearYearMin: () => void
  onClearYearMax: () => void
  onClearRating: () => void
  onClearType: () => void
  onClearSemantic: () => void
}

interface ChipProps {
  label: string
  value: string
  color: string
  onRemove: () => void
}

function Chip({ label, value, color, onRemove }: ChipProps) {
  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium ${color}`}>
      <span className="opacity-70">{label}:</span>
      <span>{value}</span>
      <button
        onClick={onRemove}
        className="ml-0.5 opacity-60 hover:opacity-100 transition-opacity"
        aria-label={`Remove ${label} ${value}`}
      >
        ×
      </button>
    </span>
  )
}

export default function IntentChips({
  intent,
  onRemoveGenre,
  onRemoveCast,
  onRemoveDirector,
  onClearYearMin,
  onClearYearMax,
  onClearRating,
  onClearType,
  onClearSemantic,
}: Props) {
  const hasAny =
    intent.genres.length > 0 ||
    intent.cast_includes.length > 0 ||
    intent.director_includes.length > 0 ||
    intent.year_min != null ||
    intent.year_max != null ||
    intent.rating_min != null ||
    intent.content_type != null ||
    intent.semantic_intent.trim() !== ''

  if (!hasAny) return null

  return (
    <div className="flex flex-wrap gap-2 px-4 py-2 border-b border-gray-800 bg-gray-900/50">
      {intent.semantic_intent.trim() && (
        <Chip
          label="Vibe"
          value={intent.semantic_intent.length > 48
            ? intent.semantic_intent.slice(0, 46) + '…'
            : intent.semantic_intent}
          color="bg-violet-950 text-violet-300 border border-violet-800"
          onRemove={onClearSemantic}
        />
      )}
      {intent.genres.map(g => (
        <Chip
          key={g}
          label="Genre"
          value={g}
          color="bg-blue-950 text-blue-300 border border-blue-800"
          onRemove={() => onRemoveGenre(g)}
        />
      ))}
      {intent.content_type && (
        <Chip
          label="Type"
          value={intent.content_type === 'movie' ? 'Movies' : 'TV'}
          color="bg-indigo-950 text-indigo-300 border border-indigo-800"
          onRemove={onClearType}
        />
      )}
      {intent.rating_min != null && (
        <Chip
          label="Rating"
          value={`≥ ${intent.rating_min}`}
          color="bg-yellow-950 text-yellow-300 border border-yellow-800"
          onRemove={onClearRating}
        />
      )}
      {intent.year_min != null && (
        <Chip
          label="From"
          value={String(intent.year_min)}
          color="bg-gray-800 text-gray-300 border border-gray-700"
          onRemove={onClearYearMin}
        />
      )}
      {intent.year_max != null && (
        <Chip
          label="Until"
          value={String(intent.year_max)}
          color="bg-gray-800 text-gray-300 border border-gray-700"
          onRemove={onClearYearMax}
        />
      )}
      {intent.cast_includes.map(name => (
        <Chip
          key={name}
          label="Actor"
          value={name}
          color="bg-emerald-950 text-emerald-300 border border-emerald-800"
          onRemove={() => onRemoveCast(name)}
        />
      ))}
      {intent.director_includes.map(name => (
        <Chip
          key={name}
          label="Director"
          value={name}
          color="bg-rose-950 text-rose-300 border border-rose-800"
          onRemove={() => onRemoveDirector(name)}
        />
      ))}
    </div>
  )
}
