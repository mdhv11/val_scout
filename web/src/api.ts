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

export type Profile = {
  observed_possession: Evidence
  recorded_purchases: Evidence
  positions: (Coordinates & { round_no: number; callout: string | null; source: string })[]
  holders: { player_id: string | null; player_name: string | null; agent: string | null; rounds: number; share_pct: number }[]
  kill_timings: Record<string, Evidence>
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
