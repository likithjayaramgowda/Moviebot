import type { GenreOut, SearchParams, SearchResponse, TitleDetail } from './types'

const BASE = '/api'

function buildQuery(params: SearchParams): string {
  const q = new URLSearchParams()
  if (params.genres?.length) params.genres.forEach(g => q.append('genres', g))
  if (params.year_min !== '' && params.year_min != null) q.set('year_min', String(params.year_min))
  if (params.year_max !== '' && params.year_max != null) q.set('year_max', String(params.year_max))
  if (params.rating_min !== '' && params.rating_min != null) q.set('rating_min', String(params.rating_min))
  if (params.type) q.set('type', params.type)
  if (params.cast_name?.trim()) q.set('cast_name', params.cast_name.trim())
  if (params.director?.trim()) q.set('director', params.director.trim())
  if (params.sort_by) q.set('sort_by', params.sort_by)
  if (params.sort_order) q.set('sort_order', params.sort_order)
  if (params.page) q.set('page', String(params.page))
  if (params.page_size) q.set('page_size', String(params.page_size))
  return q.toString()
}

export async function searchTitles(params: SearchParams): Promise<SearchResponse> {
  const qs = buildQuery(params)
  const res = await fetch(`${BASE}/search?${qs}`)
  if (!res.ok) throw new Error(`Search failed: ${res.status}`)
  return res.json() as Promise<SearchResponse>
}

export async function fetchGenres(): Promise<GenreOut[]> {
  const res = await fetch(`${BASE}/genres`)
  if (!res.ok) throw new Error('Failed to load genres')
  return res.json() as Promise<GenreOut[]>
}

export async function fetchTitle(tmdbId: number): Promise<TitleDetail> {
  const res = await fetch(`${BASE}/titles/${tmdbId}`)
  if (!res.ok) throw new Error(`Title not found: ${tmdbId}`)
  return res.json() as Promise<TitleDetail>
}
