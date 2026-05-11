import { type Dispatch, type SetStateAction } from 'react'
import type { SearchParams } from '../api/types'

interface Props {
  filters: SearchParams
  setFilters: Dispatch<SetStateAction<SearchParams>>
  genres: string[]
  onReset: () => void
}

function Label({ children }: { children: React.ReactNode }) {
  return <span className="block text-xs font-semibold uppercase tracking-wider text-gray-400 mb-1">{children}</span>
}

export default function FilterSidebar({ filters, setFilters, genres, onReset }: Props) {
  function set<K extends keyof SearchParams>(key: K, value: SearchParams[K]) {
    setFilters(prev => ({ ...prev, [key]: value }))
  }

  function toggleGenre(genre: string) {
    const current = filters.genres ?? []
    const next = current.includes(genre)
      ? current.filter(g => g !== genre)
      : [...current, genre]
    set('genres', next)
  }

  return (
    <aside className="w-72 shrink-0 bg-gray-900 border-r border-gray-800 h-screen overflow-y-auto p-5 flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold text-white uppercase tracking-widest">Filters</h2>
        <button
          onClick={onReset}
          className="text-xs text-gray-500 hover:text-gray-300 transition-colors"
        >
          Reset
        </button>
      </div>

      {/* Type toggle */}
      <div>
        <Label>Type</Label>
        <div className="flex gap-1">
          {(['', 'movie', 'tv'] as const).map(t => (
            <button
              key={t || 'all'}
              onClick={() => set('type', t)}
              className={`flex-1 py-1.5 rounded text-xs font-medium transition-colors ${
                (filters.type ?? '') === t
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-800 text-gray-400 hover:text-white'
              }`}
            >
              {t === '' ? 'All' : t === 'movie' ? 'Movies' : 'TV'}
            </button>
          ))}
        </div>
      </div>

      {/* Genres */}
      <div>
        <Label>Genres</Label>
        <div className="space-y-1 max-h-64 overflow-y-auto pr-1">
          {genres.map(genre => (
            <label key={genre} className="flex items-center gap-2 cursor-pointer group">
              <input
                type="checkbox"
                checked={(filters.genres ?? []).includes(genre)}
                onChange={() => toggleGenre(genre)}
                className="rounded border-gray-600 bg-gray-800 text-blue-500 focus:ring-blue-500 focus:ring-offset-0"
              />
              <span className="text-sm text-gray-300 group-hover:text-white transition-colors">
                {genre}
              </span>
            </label>
          ))}
        </div>
      </div>

      {/* Year range */}
      <div>
        <Label>Year</Label>
        <div className="flex gap-2">
          <input
            type="number"
            placeholder="From"
            value={filters.year_min ?? ''}
            min={1900}
            max={2030}
            onChange={e => set('year_min', e.target.value ? Number(e.target.value) : '')}
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
          <input
            type="number"
            placeholder="To"
            value={filters.year_max ?? ''}
            min={1900}
            max={2030}
            onChange={e => set('year_max', e.target.value ? Number(e.target.value) : '')}
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
      </div>

      {/* Rating */}
      <div>
        <Label>Min Rating</Label>
        <div className="flex items-center gap-3">
          <input
            type="range"
            min={0}
            max={10}
            step={0.5}
            value={filters.rating_min ?? 0}
            onChange={e => set('rating_min', Number(e.target.value) || '')}
            className="flex-1 accent-blue-500"
          />
          <span className="text-sm text-white w-8 text-right">
            {filters.rating_min || '—'}
          </span>
        </div>
      </div>

      {/* Cast */}
      <div>
        <Label>Cast includes</Label>
        <input
          type="text"
          placeholder="Actor name…"
          value={filters.cast_name ?? ''}
          onChange={e => set('cast_name', e.target.value)}
          className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
        />
      </div>

      {/* Director */}
      <div>
        <Label>Director / Creator</Label>
        <input
          type="text"
          placeholder="Director name…"
          value={filters.director ?? ''}
          onChange={e => set('director', e.target.value)}
          className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
        />
      </div>

      {/* Sort */}
      <div>
        <Label>Sort by</Label>
        <div className="flex gap-1">
          {(['rating', 'year', 'title'] as const).map(s => (
            <button
              key={s}
              onClick={() => set('sort_by', s)}
              className={`flex-1 py-1.5 rounded text-xs font-medium transition-colors capitalize ${
                (filters.sort_by ?? 'rating') === s
                  ? 'bg-gray-600 text-white'
                  : 'bg-gray-800 text-gray-400 hover:text-white'
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>
    </aside>
  )
}
