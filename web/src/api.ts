export type Evidence = {
  rounds: number
  total_rounds: number
  matches: number
  pct: number
  confidence: 'low' | 'medium' | 'high'
}

export type Option = { id: string; name: string | null }

export type Options = {
  teams: Option[]
  maps: string[]
  sides: string[]
  players: Option[]
  agents: string[]
  patches: string[]
  compositions: string[]
  abilities: string[]
  categories: string[]
}

type Coordinates = { u: number; v: number; map: string | null }

export type BinAbility = { ability: string; agent: string | null; casts: number }

export type Utility = {
  evidence: Evidence
  bins: (Coordinates & { abilities: BinAbility[]; radius: number; points: [number, number][]; count: number; rounds: number })[]
  tendencies: (Coordinates & {
    id: string; callout: string; ability: string; agent: string | null; category: string | null
    casts: number; median_time_s: number | null; evidence: Evidence
  })[]
}

export type Provenance = 'direct' | 'fallback'

export type Aggression = 'aggressive' | 'passive' | 'unknown'

export type Holder = {
  player_id: string | null; player_name: string | null; agent: string | null
  source: string; provenance: Provenance
}

export type Profile = {
  weapon: string
  observed_possession: Evidence
  recorded_purchases: Evidence
  positions: (Coordinates & {
    round_no: number; callout: string | null; source: string
    player_name: string | null; agent: string | null; elapsed_s: number | null
    provenance: Provenance; side: string | null; player_id: string | null
    site: string | null; aggression: Aggression
  })[]
  holders: { player_id: string | null; player_name: string | null; agent: string | null; rounds: number; share_pct: number }[]
  kill_timings: Record<string, Evidence>
  setups: (Coordinates & {
    radius: number; points: [number, number][]; count: number; rounds: number
    aggression: Record<string, number>
  })[]
  setup_tendencies: (Coordinates & {
    id: string; text: string; callout: string; aggression: Aggression
    observations: number; rounds_observed: number; median_time_s: number | null; evidence: Evidence
  })[]
  timing_tendencies: { id: string; callout: string; bucket: string; observations: number; share_pct: number; text: string }[]
  possession: {
    series_id: string; game_id: string; round_no: number
    change: 'first_observation' | 'same_holder' | 'holder_changed' | 'after_unobserved_rounds'
    unobserved_rounds_before: number | null; confirmed_transfer: boolean
    holders: Holder[]
  }[]
  coverage: {
    total_rounds: number; observed_rounds: number; direct_rounds: number
    fallback_rounds: number; setup_rounds: number
    by_source: Record<string, number>; note: string
  }
}

export type Plants = {
  plant_rate: Evidence
  defuses: number
  sites: { map: string | null; site: string | null; plants: number; rounds: number; share_pct: number; median_time_s: number | null; evidence: Evidence }[]
  bins: (Coordinates & { radius: number; points: [number, number][]; count: number; rounds: number; callouts: Record<string, number> })[]
  timing: { id: string; site: string | null; bucket: string; plants: number; share_pct: number; text: string }[]
  tendencies: (Coordinates & {
    id: string; text: string; callout: string; site: string | null
    plants: number; median_time_s: number | null; evidence: Evidence
  })[]
  evidence: Evidence
}

export type Suggestion = {
  tendency_id: string; rule_id: string; source: string; title: string; detail: string
  trigger: string; callout: string | null; map: string | null; evidence: Evidence
}

export type AntiStrat = {
  thresholds: { min_pct: number; min_rounds: number }
  suggestions: Suggestion[]
}

export type Predictability = {
  player_id: string | null; player_name: string | null; agent: string | null; ability: string
  score: number; casts: number; rounds: number; callouts: number
  top_callout: string; top_callout_pct: number; confidence: Evidence['confidence']; text: string
}

export type SelfScout = {
  utility: Utility
  operator: Profile
  predictability: Predictability[]
  suggestions: Suggestion[]
}

export async function request<T>(path: string, signal: AbortSignal, body?: Record<string, unknown>): Promise<T> {
  const response = await fetch('/api' + path, {
    signal,
    ...(body && {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  })
  if (!response.ok) {
    throw new Error('The scouting API returned HTTP ' + response.status + '.')
  }
  return response.json()
}
