import type { TitleOut } from '../api/types'

interface Props {
  title: TitleOut
}

function StarRating({ rating }: { rating: number | null }) {
  if (rating == null) return <span className="text-gray-600 text-xs">No rating</span>
  return (
    <span className="flex items-center gap-1">
      <svg className="w-3.5 h-3.5 text-yellow-400 fill-current" viewBox="0 0 20 20">
        <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
      </svg>
      <span className="text-yellow-400 text-xs font-semibold">{rating.toFixed(1)}</span>
      <span className="text-gray-600 text-xs">/10</span>
    </span>
  )
}

export default function ResultCard({ title }: Props) {
  return (
    <article className="bg-gray-900 rounded-xl overflow-hidden border border-gray-800 hover:border-gray-600 transition-colors flex flex-col group">
      {/* Poster */}
      <div className="aspect-[2/3] bg-gray-800 relative overflow-hidden">
        {title.poster_url ? (
          <img
            src={title.poster_url}
            alt={title.title}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
            loading="lazy"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-gray-700">
            <svg className="w-12 h-12" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1}
                d="M7 4v16M17 4v16M3 8h4m10 0h4M3 12h18M3 16h4m10 0h4M4 20h16a1 1 0 001-1V5a1 1 0 00-1-1H4a1 1 0 00-1 1v14a1 1 0 001 1z" />
            </svg>
          </div>
        )}
        <span className={`absolute top-2 left-2 px-1.5 py-0.5 rounded text-xs font-bold uppercase ${
          title.media_type === 'movie' ? 'bg-blue-600 text-white' : 'bg-purple-600 text-white'
        }`}>
          {title.media_type === 'movie' ? 'Film' : 'TV'}
        </span>
      </div>

      {/* Content */}
      <div className="p-3 flex flex-col gap-2 flex-1">
        <div>
          <h3 className="font-semibold text-white text-sm leading-tight line-clamp-2" title={title.title}>
            {title.title}
          </h3>
          <p className="text-gray-500 text-xs mt-0.5">
            {title.year ?? '—'}
            {title.runtime ? ` · ${title.runtime}m` : ''}
            {title.director ? ` · ${title.director}` : ''}
          </p>
        </div>

        <StarRating rating={title.tmdb_rating} />

        {title.genres.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {title.genres.slice(0, 3).map(g => (
              <span key={g} className="px-1.5 py-0.5 bg-gray-800 text-gray-400 rounded text-xs">
                {g}
              </span>
            ))}
          </div>
        )}

        {title.plot_summary && (
          <p className="text-gray-500 text-xs leading-relaxed line-clamp-3">
            {title.plot_summary}
          </p>
        )}
      </div>
    </article>
  )
}
