import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchGenres, searchTitles } from './api/client'
import type { SearchParams, SearchResponse } from './api/types'
import FilterSidebar from './components/FilterSidebar'
import Pagination from './components/Pagination'
import ResultCard from './components/ResultCard'

const DEFAULT_FILTERS: SearchParams = {
  genres: [],
  year_min: '',
  year_max: '',
  rating_min: '',
  type: '',
  cast_name: '',
  director: '',
  sort_by: 'rating',
  sort_order: 'desc',
}

const PAGE_SIZE = 24

function useDebounce<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return debounced
}

export default function App() {
  const [filters, setFilters] = useState<SearchParams>(DEFAULT_FILTERS)
  const [page, setPage] = useState(1)
  const [response, setResponse] = useState<SearchResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [genres, setGenres] = useState<string[]>([])

  const debouncedFilters = useDebounce(filters, 300)
  const abortRef = useRef<AbortController | null>(null)

  // Load genre list once
  useEffect(() => {
    fetchGenres()
      .then(gs => setGenres(gs.map(g => g.name)))
      .catch(() => { /* backend not up yet */ })
  }, [])

  // Execute search on filter/page change
  useEffect(() => {
    abortRef.current?.abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl

    setLoading(true)
    setError(null)

    searchTitles({ ...debouncedFilters, page, page_size: PAGE_SIZE })
      .then(data => {
        if (!ctrl.signal.aborted) {
          setResponse(data)
          setLoading(false)
        }
      })
      .catch(err => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Search failed')
          setLoading(false)
        }
      })

    return () => ctrl.abort()
  }, [debouncedFilters, page])

  const handleSetFilters = useCallback((fn: React.SetStateAction<SearchParams>) => {
    setPage(1)
    setFilters(fn)
  }, [])

  function handleReset() {
    setPage(1)
    setFilters(DEFAULT_FILTERS)
  }

  const results = response?.results ?? []

  return (
    <div className="min-h-screen bg-gray-950 text-white flex flex-col">
      {/* Header */}
      <header className="sticky top-0 z-20 bg-gray-950/95 backdrop-blur border-b border-gray-800">
        <div className="px-4 py-3 flex items-center gap-4">
          <span className="text-lg font-bold tracking-tight shrink-0">🎬 Moviebot</span>
          {response && (
            <span className="text-gray-500 text-sm">
              {loading ? 'Loading…' : `${response.total} result${response.total !== 1 ? 's' : ''}`}
            </span>
          )}
        </div>
      </header>

      <div className="flex flex-1">
        {/* Sidebar */}
        <FilterSidebar
          filters={filters}
          setFilters={handleSetFilters}
          genres={genres}
          onReset={handleReset}
        />

        {/* Main */}
        <main className="flex-1 flex flex-col min-h-0 overflow-y-auto">
          <div className="flex-1 p-6">
            {error && (
              <div className="mb-6 p-4 bg-red-950 border border-red-800 rounded-lg text-red-300 text-sm">
                {error} — is the backend running?
              </div>
            )}

            {/* Loading skeleton */}
            {loading && !response && (
              <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 2xl:grid-cols-5 gap-4">
                {Array.from({ length: 12 }).map((_, i) => (
                  <div key={i} className="bg-gray-900 rounded-xl overflow-hidden border border-gray-800 animate-pulse">
                    <div className="aspect-[2/3] bg-gray-800" />
                    <div className="p-3 space-y-2">
                      <div className="h-4 bg-gray-800 rounded w-3/4" />
                      <div className="h-3 bg-gray-800 rounded w-1/2" />
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Empty state */}
            {!loading && results.length === 0 && !error && response !== null && (
              <div className="flex flex-col items-center justify-center py-24 text-center">
                <svg className="w-12 h-12 text-gray-700 mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                    d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
                <p className="text-gray-500 text-lg font-medium">No results found</p>
                <p className="text-gray-600 text-sm mt-1">Try adjusting your filters</p>
                <button onClick={handleReset} className="mt-4 text-violet-500 hover:text-violet-400 text-sm">
                  Reset filters
                </button>
              </div>
            )}

            {/* Results */}
            {results.length > 0 && (
              <>
                <div className={`grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 2xl:grid-cols-5 gap-4 transition-opacity ${loading ? 'opacity-50' : 'opacity-100'}`}>
                  {results.map(title => (
                    <ResultCard key={title.tmdb_id} title={title} />
                  ))}
                </div>

                {response && (
                  <Pagination
                    page={page}
                    totalPages={response.total_pages}
                    total={response.total}
                    pageSize={PAGE_SIZE}
                    onPage={setPage}
                  />
                )}
              </>
            )}

            {/* Initial connecting state */}
            {response === null && !loading && !error && (
              <div className="flex items-center justify-center h-64 text-gray-700 text-sm">
                Connecting to backend…
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  )
}
