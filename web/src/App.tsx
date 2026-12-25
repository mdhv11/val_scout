import { useEffect, useState } from 'react'
import {
  Alert, AppBar, Box, Button, Container, LinearProgress, MenuItem, Paper,
  Stack, Tab, Tabs, TextField, Toolbar, Typography,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import {
  request, type AntiStrat, type Evidence, type Holder, type Option, type Options,
  type Plants, type Predictability, type Profile, type SelfScout, type Suggestion, type Utility,
} from './api'
import { Tendencies, type Area } from './Tendencies'
import { CoordinatePlot } from './CoordinatePlot'

const names = ['team', 'map', 'side', 'player', 'agent', 'patch', 'comp', 'ability', 'category', 'weapon', 'from', 'to'] as const
type Filter = typeof names[number]

function choices(values: string[] = []): Option[] {
  return values.map((value) => ({ id: value, name: value }))
}

function Select({ label, value, options, empty, change }: {
  label: string; value: string; options: Option[]; empty?: string; change: (value: string) => void
}) {
  const visible = value && !options.some((option) => option.id === value)
    ? [...options, { id: value, name: value }]
    : options
  return (
    <TextField select size="small" label={label} value={value} onChange={(event) => change(event.target.value)}>
      {empty && <MenuItem value="">{empty}</MenuItem>}
      {visible.map(({ id, name }) => <MenuItem key={id} value={id}>{name || id}</MenuItem>)}
    </TextField>
  )
}

function Summary({ label, data }: { label: string; data: Evidence }) {
  return (
    <Paper variant="outlined" sx={{ px: 2.5, py: 2, flex: '1 1 185px' }}>
      <Typography variant="body2" color="text.secondary">{label}</Typography>
      <Typography variant="h4" component="p" sx={{ fontWeight: 700, my: 0.5 }}>
        {data.rounds}<Typography component="span" color="text.secondary"> / {data.total_rounds} rounds</Typography>
      </Typography>
      <Typography variant="body2">{data.pct}% · {data.matches} {data.matches === 1 ? 'series' : 'series total'}</Typography>
    </Paper>
  )
}

const provenances: Record<string, string> = { direct: 'recorded purchase', fallback: 'kill/death fallback' }
const aggressions: Record<string, string> = { aggressive: 'Aggressive', passive: 'Passive', unknown: 'Unclassified' }
const changes: Record<string, string> = {
  first_observation: 'First observation', same_holder: 'Same holder',
  holder_changed: 'Holder changed', after_unobserved_rounds: 'Gap in observations',
}

function holderNames(holders: Holder[]) {
  const names = holders.map((holder) => [holder.player_name || holder.player_id || 'Unknown player', holder.agent].filter(Boolean).join(' · '))
  return names.length ? names.join(', ') : 'No holder observed'
}

function Counters({ rows, thresholds, ours }: {
  rows: Suggestion[]; thresholds?: { min_pct: number; min_rounds: number }; ours?: boolean
}) {
  return (
    <Paper variant="outlined" sx={{ p: 2.5 }}>
      <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
        {ours ? 'What opponents can punish' : 'Suggested counters'}
      </Typography>
      <Stack spacing={1.75}>
        {rows.length ? rows.map((row) => (
          <Box key={row.rule_id + row.tendency_id}>
            <Typography sx={{ fontWeight: 650 }}>{row.title}</Typography>
            <Typography variant="body2">{row.detail}</Typography>
            <Typography variant="caption" color="text.secondary">
              {[row.trigger, row.evidence.rounds + '/' + row.evidence.total_rounds + ' rounds',
                row.evidence.confidence + ' confidence'].filter(Boolean).join(' · ')}
            </Typography>
          </Box>
        )) : (
          <Typography color="text.secondary">
            No tendency reaches {thresholds ? thresholds.min_pct + '% of rounds and ' + thresholds.min_rounds + ' observed rounds' : 'the evidence thresholds'} yet.
          </Typography>
        )}
      </Stack>
    </Paper>
  )
}

function Predictable({ rows }: { rows: Predictability[] }) {
  return (
    <Paper variant="outlined" sx={{ p: 2.5 }}>
      <Typography variant="h6" component="h2" sx={{ mb: 2 }}>How predictable we are</Typography>
      <Stack spacing={1.5}>
        {rows.length ? rows.map((row) => (
          <Reading key={[row.player_id, row.agent, row.ability].join('-')} label={row.text}
            value={Math.round(row.score * 100) + '% repeatable · ' + row.casts + ' casts'} percent={row.score * 100} />
        )) : <Typography color="text.secondary">Not enough casts to score our habits yet.</Typography>}
      </Stack>
    </Paper>
  )
}

function SpikeSites({ data }: { data: Plants }) {
  return (
    <>
      <Paper variant="outlined" sx={{ p: 2.5 }}>
        <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Site split</Typography>
        <Stack spacing={1.5}>
          {data.sites.length ? data.sites.map((site) => (
            <Reading key={JSON.stringify([site.map, site.site])}
              label={[site.map, site.site || 'Unknown site'].filter(Boolean).join(' · ')}
              value={site.plants + '/' + site.rounds + ' rounds · ' + site.share_pct + '% · ' + (site.median_time_s == null
                ? 'timing unavailable' : 'median ' + Number(site.median_time_s.toFixed(1)) + 's')}
              percent={site.share_pct} />
          )) : <Typography color="text.secondary">No plants observed.</Typography>}
        </Stack>
      </Paper>
      <Paper variant="outlined" sx={{ p: 2.5 }}>
        <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Plant timing</Typography>
        <Stack spacing={1.5}>
          {data.timing.length ? data.timing.map((row) => (
            <Reading key={row.id} label={row.text}
              value={row.plants + ' ' + (row.plants === 1 ? 'plant' : 'plants') + ' · ' + row.share_pct + '%'} percent={row.share_pct} />
          )) : <Typography color="text.secondary">No plant timings observed.</Typography>}
        </Stack>
      </Paper>
      <Paper variant="outlined" sx={{ p: 2.5 }}>
        <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Plant tendencies</Typography>
        <Stack spacing={1.5}>
          {data.tendencies.length ? data.tendencies.map((row) => (
            <Box key={row.id}>
              <Typography sx={{ fontWeight: 650 }}>{row.text}</Typography>
              <Typography variant="body2" color="text.secondary">
                {[row.map, row.site, row.callout].filter(Boolean).join(' · ')}
              </Typography>
              <Typography variant="body2">
                {row.plants} {row.plants === 1 ? 'plant' : 'plants'} · {row.median_time_s == null
                  ? 'Timing unavailable' : 'Median time ' + Number(row.median_time_s.toFixed(1)) + 's'}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {row.evidence.rounds}/{row.evidence.total_rounds} rounds · {row.evidence.confidence} confidence
              </Typography>
            </Box>
          )) : <Typography color="text.secondary">No plant tendencies observed.</Typography>}
        </Stack>
      </Paper>
    </>
  )
}

function Reading({ label, value, percent }: { label: string; value: string; percent: number }) {
  return (
    <Box>
      <Stack direction="row" sx={{ justifyContent: "space-between", gap: 2, mb: 0.75 }}>
        <Typography variant="body2">{label}</Typography>
        <Typography variant="body2" color="text.secondary">{value}</Typography>
      </Stack>
      <LinearProgress aria-label={label} variant="determinate" value={percent} sx={{ height: 5, borderRadius: 5 }} />
    </Box>
  )
}

export function App() {
  const [url, setUrl] = useState(() => new URLSearchParams(window.location.search))
  useEffect(() => {
    const onPopState = () => setUrl(new URLSearchParams(window.location.search))
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])
  const requested = url.get('view')
  const view = requested === 'operator' || requested === 'selfscout' || requested === 'plants' ? requested : 'utility'
  const f = (key: Filter, fallback = '') => url.get(key) || fallback
  const team = f('team')
  const map = f('map')

  function update(key: Filter | 'view', value: string) {
    const next = new URLSearchParams(url)
    const clear: Filter[] = key === 'team' ? ['map', 'side', 'player', 'agent', 'patch', 'comp', 'ability', 'category']
      : key === 'map' ? ['side', 'player', 'agent', 'patch', 'comp', 'ability', 'category'] : []
    clear.forEach((filter) => next.delete(filter))
    if (value) next.set(key, value)
    else next.delete(key)
    window.history.pushState(null, '', next.size ? '?' + next : window.location.pathname)
    setUrl(next)
  }

  const optionsQuery = useQuery({
    queryKey: ['options', team, map],
    queryFn: ({ signal }) => request<Options>('/meta/options?' + new URLSearchParams({ team, map }), signal),
  })
  const options = optionsQuery.data
  const from = Number(f('from', '0'))
  const to = Number(f('to', '100'))
  const validTime = Number.isInteger(from) && Number.isInteger(to) && from >= 0 && to >= from
  const weapon = f('weapon') === 'Odin' ? 'Odin' : 'Operator'
  const list = (key: Filter) => f(key) ? [f(key)] : []
  const body = {
    team, map: map || null, side: ['atk', 'def'].includes(f('side')) ? f('side') : null,
    players: list('player'), agents: list('agent'), patch: list('patch'), comp: f('comp') || null,
    t_from: from, t_to: to,
    ...(view === 'operator' ? { weapon } : view === 'plants' ? {}
      : { abilities: list('ability'), categories: list('category') }),
  }

  const utility = useQuery({
    queryKey: ['utility', 'bin-abilities', body],
    queryFn: ({ signal }) => request<Utility>('/utility/heatmap', signal, body),
    enabled: Boolean(team) && validTime && view === 'utility',
  })
  const profile = useQuery({
    queryKey: ['operator', body],
    queryFn: ({ signal }) => request<Profile>('/operator/profile', signal, body),
    enabled: Boolean(team) && validTime && view === 'operator',
  })
  const selfscout = useQuery({
    queryKey: ['selfscout', body],
    queryFn: ({ signal }) => request<SelfScout>('/selfscout', signal, body),
    enabled: Boolean(team) && validTime && view === 'selfscout',
  })
  const plants = useQuery({
    queryKey: ['plants', body],
    queryFn: ({ signal }) => request<Plants>('/plants/profile', signal, body),
    enabled: Boolean(team) && validTime && view === 'plants',
  })
  const antistrat = useQuery({
    queryKey: ['antistrat', body],
    queryFn: ({ signal }) => request<AntiStrat>('/antistrat', signal, body),
    enabled: Boolean(team) && validTime && view !== 'selfscout',
  })
  const [selection, setSelection] = useState<{ url: URLSearchParams; area: Area | null }>()
  const area = selection?.url === url ? selection.area : null
  const selectArea = (area: Area | null) => setSelection({ url, area })
  const report = view === 'operator' ? profile : view === 'selfscout' ? selfscout : view === 'plants' ? plants : utility
  const utilityData = view === 'selfscout' ? selfscout.data?.utility : view === 'plants' ? undefined : utility.data
  const suggestions = view === 'selfscout' ? selfscout.data?.suggestions ?? [] : antistrat.data?.suggestions ?? []
  const plots = view === 'plants'
    ? (plants.data?.bins ?? []).map(bin => ({
        ...bin,
        abilities: Object.entries(bin.callouts).map(([ability, casts]) => ({ ability, agent: null, casts })),
        label: `${bin.count} ${bin.count === 1 ? 'plant' : 'plants'} across ${bin.rounds} ${bin.rounds === 1 ? 'round' : 'rounds'}`,
      }))
    : view !== 'operator'
    ? (utilityData?.bins ?? []).map(bin => ({
        ...bin,
        label: `${bin.count} ${bin.count === 1 ? 'cast' : 'casts'} across ${bin.rounds} ${bin.rounds === 1 ? 'round' : 'rounds'}`,
      }))
    : (profile.data?.positions ?? []).map(position => ({
        ...position,
        label: [
          'Round ' + position.round_no, position.callout || 'Unlabeled position',
          position.player_name, position.agent,
          position.elapsed_s == null ? null : Number(position.elapsed_s.toFixed(1)) + 's',
          provenances[position.provenance] || position.provenance,
        ].filter(Boolean).join(' · '),
        observation: weapon + ' · ' + position.source + ' · ' + (provenances[position.provenance] || position.provenance),
      }))
  const byMap = new Map<string, (typeof plots)[number][]>()
  for (const mark of plots) {
    const name = mark.map || 'Unknown map'
    if (area && name !== area.map) continue
    const existing = byMap.get(name)
    if (existing) existing.push(mark)
    else byMap.set(name, [mark])
  }
  const setups = view === 'operator'
    ? (profile.data?.setups ?? []).map(bin => ({
        ...bin,
        label: `${bin.count} ${bin.count === 1 ? 'setup' : 'setups'} across ${bin.rounds} ${bin.rounds === 1 ? 'round' : 'rounds'}`,
      }))
    : []
  const setupsByMap = new Map<string, (typeof setups)[number][]>()
  for (const mark of setups) {
    const name = mark.map || 'Unknown map'
    const existing = setupsByMap.get(name)
    if (existing) existing.push(mark)
    else setupsByMap.set(name, [mark])
  }
  const empty = view === 'operator'
    ? Boolean(profile.data) && !profile.data?.positions.length && !profile.data?.setups.length
      && !profile.data?.setup_tendencies.length && !profile.data?.holders.length
    : view === 'plants'
    ? Boolean(plants.data) && !plants.data?.bins.length && !plants.data?.sites.length
      && !plants.data?.tendencies.length && !plants.data?.timing.length
    : Boolean(report.data) && !utilityData?.bins.length && !utilityData?.tendencies.length
      && !(view === 'selfscout' && selfscout.data?.predictability.length)

  function filter(key: Filter, label: string, options: Option[], empty?: string) {
    return <Select label={label} value={key === 'weapon' ? weapon : f(key)}
      options={options} empty={empty} change={(value) => update(key, value)} />
  }

  return (
    <>
      <AppBar position="static" color="transparent" elevation={0} sx={{ borderBottom: '1px solid', borderColor: 'divider' }}>
        <Toolbar sx={{ gap: 1.25 }}>
          <Box sx={{ width: 14, height: 14, bgcolor: 'primary.main', transform: 'rotate(45deg)', mx: 0.75 }} />
          <Typography variant="h6" component="div">VAL Scout</Typography>
        </Toolbar>
      </AppBar>
      <Container component="main" maxWidth="lg" sx={{ py: { xs: 3, md: 5 } }}>
        <Typography variant="h3" component="h1" sx={{ fontSize: { xs: '2.4rem', md: '3.3rem' }, mb: 2 }}>
          Match scouting
        </Typography>
        <Tabs value={view} onChange={(_, value: string) => update('view', value)} aria-label="Scouting views" sx={{ mb: 3 }}>
          <Tab value="utility" label="Utility" />
          <Tab value="operator" label="Operator / Odin" />
          <Tab value="plants" label="Spike sites" />
          <Tab value="selfscout" label="Self-scout" />
        </Tabs>

        <Paper variant="outlined" sx={{ p: 2.5, mb: 3 }}>
          <Stack direction="row" sx={{ alignItems: "center", justifyContent: "space-between", mb: 2 }}>
            <Typography component="h2" variant="h6">Filters</Typography>
            <Button size="small" disabled={!names.some((key) => url.has(key))} onClick={() => {
              const next = new URLSearchParams(url)
              names.forEach((key) => next.delete(key))
              window.history.pushState(null, '', next.size ? '?' + next : window.location.pathname)
              setUrl(next)
            }}>Reset filters</Button>
          </Stack>
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0, 1fr)', sm: 'repeat(3, minmax(0, 1fr))', md: 'repeat(5, minmax(0, 1fr))' }, gap: 1.5 }}>
            {filter('team', 'Team', options?.teams ?? [], 'Select a team')}
            {filter('map', 'Map', choices(options?.maps), 'All maps')}
            {filter('side', 'Side', (options?.sides ?? []).filter((side) => side === 'atk' || side === 'def')
              .map((side) => ({ id: side, name: side === 'atk' ? 'Attack' : 'Defense' })), 'Both sides')}
            {filter('player', 'Player', options?.players ?? [], 'All players')}
            {filter('agent', 'Agent', choices(options?.agents), 'All agents')}
            {filter('patch', 'Patch', choices(options?.patches), 'All patches')}
            {filter('comp', 'Composition', choices(options?.compositions), 'All compositions')}
            {view === 'operator' ? filter('weapon', 'Weapon', choices(['Operator', 'Odin'])) : view === 'plants' ? null : <>
              {filter('ability', 'Ability', choices(options?.abilities), 'All abilities')}
              {filter('category', 'Category', choices(options?.categories), 'All categories')}
            </>}
            <TextField label="From (seconds)" type="number" size="small" value={f('from', '0')}
              error={!validTime} onChange={(event) => update('from', event.target.value)} />
            <TextField label="To (seconds)" type="number" size="small" value={f('to', '100')}
              error={!validTime} onChange={(event) => update('to', event.target.value)} />
          </Box>
        </Paper>

        {(optionsQuery.isFetching || report.isFetching) && <LinearProgress aria-label="Loading scouting data" sx={{ mb: 2 }} />}
        {optionsQuery.isError && <Alert severity="error" action={<Button color="inherit" onClick={() => optionsQuery.refetch()}>Retry</Button>}>Could not load filters. Check that the local FastAPI server is running.</Alert>}
        {!validTime && <Alert severity="warning">Enter whole seconds in order, starting at zero or later.</Alert>}
        {report.isError && <Alert severity="error" action={<Button color="inherit" onClick={() => report.refetch()}>Retry</Button>}>{report.error.message}</Alert>}
        {!team && options && <Alert severity="info">{options.teams.length ? 'Select a team to load its scouting report.' : 'Ingest a GRID series to populate this dashboard.'}</Alert>}
        {team && validTime && view === 'plants' && plants.data && (
          <Stack direction="row" sx={{ gap: 2, flexWrap: "wrap", mb: 2 }}>
            <Summary label="Rounds with a spike plant" data={plants.data.plant_rate} />
            <Paper variant="outlined" sx={{ px: 2.5, py: 2, flex: '1 1 185px' }}>
              <Typography variant="body2" color="text.secondary">Defuses conceded</Typography>
              <Typography variant="h4" component="p" sx={{ fontWeight: 700, my: 0.5 }}>{plants.data.defuses}</Typography>
              <Typography variant="body2">{plants.data.evidence.matches} {plants.data.evidence.matches === 1 ? 'series' : 'series total'}</Typography>
            </Paper>
          </Stack>
        )}
        {team && validTime && view !== 'operator' && utilityData && (
          <Stack direction="row" sx={{ gap: 2, flexWrap: "wrap", mb: 2 }}>
            <Summary label={view === 'selfscout' ? 'Our rounds with mapped utility' : 'Rounds with mapped utility'}
              data={utilityData.evidence} />
          </Stack>
        )}
        {team && validTime && view === 'operator' && profile.data && (
          <Stack direction="row" sx={{ gap: 2, flexWrap: "wrap", mb: 2 }}>
            <Summary label="Observed possession" data={profile.data.observed_possession} />
            <Summary label="Recorded purchases" data={profile.data.recorded_purchases} />
          </Stack>
        )}
        {team && validTime && empty && (
          <Alert severity="info">No data for these filters. Widen the time window or clear a filter to load observations.</Alert>
        )}
        {team && validTime && report.data && !empty && (
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: 'minmax(0, 1.25fr) minmax(0, 1fr)' }, gap: 2 }}>
            <Stack spacing={2}>
              {view === 'operator' && [...setupsByMap].map(([name, marks]) => (
                <CoordinatePlot key={'setup-' + name} title={name} marks={marks} heatmap />
              ))}
              {byMap.size ? [...byMap].map(([name, marks]) => (
                <CoordinatePlot key={name} title={name} marks={marks} heatmap={view !== 'operator'}
                  area={area?.callout}
                  detail={view === 'plants' ? 'callouts' : undefined} unit={view === 'plants' ? 'plant' : undefined}
                  onArea={view === 'utility' || view === 'selfscout' ? callout => selectArea(callout ? { map: name, callout } : null) : undefined} />
              )) : <CoordinatePlot title={map || 'Positions'} marks={[]} />}
            </Stack>
            <Stack spacing={2} sx={{ minWidth: 0, order: view === 'operator' ? 0 : { xs: -1, md: 0 } }}>
              {view !== 'operator' && utilityData && (
                <Tendencies rows={utilityData.tendencies} area={area} selectArea={selectArea} />
              )}
              {view === 'plants' && plants.data && <SpikeSites data={plants.data} />}
              {view === 'selfscout' && selfscout.data && <Predictable rows={selfscout.data.predictability} />}
              {view === 'operator' && profile.data && <>
                <Paper variant="outlined" sx={{ p: 2.5 }}>
                  <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Observed holders</Typography>
                  <Stack spacing={1.5}>
                    {profile.data.holders.length ? profile.data.holders.map((holder) => (
                      <Reading key={JSON.stringify([holder.player_id, holder.player_name, holder.agent])}
                        label={[holder.player_name || holder.player_id || 'Unknown player', holder.agent].filter(Boolean).join(' · ')}
                        value={holder.rounds + ' rounds · ' + holder.share_pct + '%'} percent={holder.share_pct} />
                    )) : <Typography color="text.secondary">No holders observed.</Typography>}
                  </Stack>
                </Paper>
                <Paper variant="outlined" sx={{ p: 2.5 }}>
                  <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Kill timing</Typography>
                  <Stack spacing={1.5}>
                    {Object.entries(profile.data.kill_timings).map(([label, evidence]) => (
                      <Reading key={label} label={label} value={evidence.rounds + '/' + evidence.total_rounds + ' rounds'} percent={evidence.pct} />
                    ))}
                  </Stack>
                </Paper>
                <Paper variant="outlined" sx={{ p: 2.5 }}>
                  <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Setup tendencies</Typography>
                  <Stack spacing={1.5}>
                    {profile.data.setup_tendencies.length ? profile.data.setup_tendencies.map((row) => (
                      <Box key={row.id}>
                        <Typography sx={{ fontWeight: 650 }}>{row.text}</Typography>
                        <Typography variant="body2" color="text.secondary">
                          {[aggressions[row.aggression] || row.aggression, row.map, row.callout].filter(Boolean).join(' · ')}
                        </Typography>
                        <Typography variant="body2">
                          {row.observations} {row.observations === 1 ? 'observation' : 'observations'} · {row.rounds_observed} {row.rounds_observed === 1 ? 'round' : 'rounds'} · {row.median_time_s == null
                            ? 'Timing unavailable' : 'Median time ' + Number(row.median_time_s.toFixed(1)) + 's'}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {row.evidence.rounds}/{row.evidence.total_rounds} rounds · {row.evidence.confidence} confidence
                        </Typography>
                      </Box>
                    )) : <Typography color="text.secondary">No defensive setups observed.</Typography>}
                  </Stack>
                </Paper>
                <Paper variant="outlined" sx={{ p: 2.5 }}>
                  <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Setup timing</Typography>
                  <Stack spacing={1.5}>
                    {profile.data.timing_tendencies.length ? profile.data.timing_tendencies.map((row) => (
                      <Reading key={row.id} label={row.text}
                        value={row.observations + ' obs · ' + row.share_pct + '%'} percent={row.share_pct} />
                    )) : <Typography color="text.secondary">No setup timings observed.</Typography>}
                  </Stack>
                </Paper>
                <Paper variant="outlined" sx={{ p: 2.5 }}>
                  <Typography variant="h6" component="h2" sx={{ mb: 2 }}>Possession timeline</Typography>
                  <Stack spacing={1.25} component="ol" sx={{ listStyle: 'none', m: 0, p: 0 }}>
                    {profile.data.possession.length ? profile.data.possession.map((round) => (
                      <Box component="li" key={[round.series_id, round.game_id, round.round_no].join('-')}>
                        <Stack direction="row" sx={{ gap: 2, justifyContent: 'space-between', alignItems: 'baseline' }}>
                          <Typography component="span" sx={{ fontWeight: 650 }}>Round {round.round_no}</Typography>
                          <Typography component="span" variant="body2"
                            color={round.change === 'holder_changed' ? 'primary' : round.change === 'after_unobserved_rounds' ? 'warning.main' : 'text.secondary'}>
                            {changes[round.change] || round.change}
                          </Typography>
                        </Stack>
                        <Typography variant="body2" color="text.secondary">{holderNames(round.holders)}</Typography>
                        {round.change === 'after_unobserved_rounds' && (
                          <Typography variant="caption" color="text.secondary">
                            {round.unobserved_rounds_before ?? 0} {round.unobserved_rounds_before === 1 ? 'round' : 'rounds'} without observations before this one, so the holder may have changed earlier.
                          </Typography>
                        )}
                      </Box>
                    )) : <Typography color="text.secondary">No possession observed.</Typography>}
                  </Stack>
                  <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
                    The feed never confirms a transfer. Changes are inferred from the observed holder of each round.
                  </Typography>
                </Paper>
                <Typography variant="body2" color="text.secondary">
                  {profile.data.coverage.note} Observed {profile.data.coverage.observed_rounds} of {profile.data.coverage.total_rounds} rounds
                  · {profile.data.coverage.direct_rounds} from recorded purchases · {profile.data.coverage.fallback_rounds} from kill/death fallback
                  · {profile.data.coverage.setup_rounds} with a defensive setup.
                </Typography>
              </>}
              <Counters rows={suggestions} thresholds={antistrat.data?.thresholds} ours={view === 'selfscout'} />
            </Stack>
          </Box>
        )}
      </Container>
    </>
  )
}
