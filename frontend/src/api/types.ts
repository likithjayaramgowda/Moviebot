export interface CastEntry {
  person_tmdb_id: number | null
  name: string
  character: string | null
  order: number
}

export interface TitleOut {
  tmdb_id: number
  media_type: 'movie' | 'tv'
  title: string
  original_title: string | null
  year: number | null
  runtime: number | null
  genres: string[]
  director: string | null
  plot_summary: string | null
  poster_url: string | null
  tmdb_rating: number | null
  vote_count: number
  language: string | null
  country: string | null
}

export interface TitleDetail extends TitleOut {
  cast: CastEntry[]
  semantic_profile: Record<string, unknown> | null
}

export interface MatchedElement {
  element_type: string
  text: string
  saliency: number
  similarity: number
}

export interface HybridTitleOut extends TitleOut {
  final_score: number
  vector_score: number
  filter_bonus: number
  matched_elements: MatchedElement[]
}

export interface UncertaintyFlag {
  field: string
  interpretation: string
  alternatives: string[]
}

export interface IntentOut {
  genres: string[]
  year_min: number | null
  year_max: number | null
  rating_min: number | null
  content_type: 'movie' | 'tv' | null
  cast_includes: string[]
  director_includes: string[]
  language: string | null
  semantic_intent: string
  uncertainty_flags: UncertaintyFlag[]
}

export interface SearchResponse {
  total: number
  page: number
  page_size: number
  total_pages: number
  results: TitleOut[]
}

export interface HybridSearchResponse {
  total: number
  page: number
  page_size: number
  total_pages: number
  results: HybridTitleOut[]
  intent: IntentOut
}

export interface GenreOut {
  name: string
  tmdb_genre_id: number
}

export interface SearchParams {
  genres?: string[]
  year_min?: number | ''
  year_max?: number | ''
  rating_min?: number | ''
  type?: 'movie' | 'tv' | ''
  cast_name?: string
  director?: string
  sort_by?: 'rating' | 'year' | 'title' | 'votes'
  sort_order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}
