import { useEffect, useState } from 'react'
import {
  Alert, AppBar, Box, Button, Container, LinearProgress, MenuItem, Paper,
  Stack, Tab, Tabs, TextField, Toolbar, Typography,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { request, type Evidence, type Option, type Options, type Profile, type Utility } from './api'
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
  const view = url.get('view') === 'operator' ? 'operator' : 'utility'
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
    ...(view === 'utility' ? { abilities: list('ability'), categories: list('category') } : { weapon }),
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
  const [selection, setSelection] = useState<{ url: URLSearchParams; area: Area | null }>()
  const area = selection?.url === url ? selection.area : null
  const selectArea = (area: Area | null) => setSelection({ url, area })
  const report = view === 'utility' ? utility : profile
  const plots = view === 'utility'
    ? (utility.data?.bins ?? []).map(bin => ({
        ...bin,
        label: `${bin.count} ${bin.count === 1 ? 'cast' : 'casts'} across ${bin.rounds} ${bin.rounds === 1 ? 'round' : 'rounds'}`,
      }))
    : (profile.data?.positions ?? []).map(({ u, v, map, callout, round_no, source }) => ({
        u, v, map, label: (callout || 'Unlabeled position') + ' · Round ' + round_no + ' · ' + source,
      }))
  const byMap = new Map<string, typeof plots>()
  for (const mark of plots) {
    const name = mark.map || 'Unknown map'
    if (area && name !== area.map) continue
    const existing = byMap.get(name)
    if (existing) existing.push(mark)
    else byMap.set(name, [mark])
  }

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
            {view === 'utility' ? <>
              {filter('ability', 'Ability', choices(options?.abilities), 'All abilities')}
              {filter('category', 'Category', choices(options?.categories), 'All categories')}
            </> : filter('weapon', 'Weapon', choices(['Operator', 'Odin']))}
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
        {team && validTime && view === 'utility' && utility.data && (
          <Stack direction="row" sx={{ gap: 2, flexWrap: "wrap", mb: 2 }}>
            <Summary label="Rounds with mapped utility" data={utility.data.evidence} />
          </Stack>
        )}
        {team && validTime && view === 'operator' && profile.data && (
          <Stack direction="row" sx={{ gap: 2, flexWrap: "wrap", mb: 2 }}>
            <Summary label="Observed possession" data={profile.data.observed_possession} />
            <Summary label="Recorded purchases" data={profile.data.recorded_purchases} />
          </Stack>
        )}
        {team && validTime && report.data && (
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: 'minmax(0, 1.25fr) minmax(0, 1fr)' }, gap: 2 }}>
            <Stack spacing={2}>
              {byMap.size ? [...byMap].map(([name, marks]) => (
                <CoordinatePlot key={name} title={name} marks={marks} heatmap={view === 'utility'}
                  area={area?.callout}
                  onArea={view === 'utility' ? callout => selectArea(callout ? { map: name, callout } : null) : undefined} />
              )) : <CoordinatePlot title={map || 'Positions'} marks={[]} />}
            </Stack>
            <Stack spacing={2} sx={{ minWidth: 0, order: view === 'utility' ? { xs: -1, md: 0 } : 0 }}>
              {view === 'utility' && utility.data && (
                <Tendencies rows={utility.data.tendencies} area={area} selectArea={selectArea} />
              )}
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
                <Typography variant="body2" color="text.secondary">
                  Mapped points show kill locations. Purchase counts cover events explicitly recorded in GRID.
                </Typography>
              </>}
            </Stack>
          </Box>
        )}
      </Container>
    </>
  )
}
