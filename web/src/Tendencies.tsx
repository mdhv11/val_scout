import { Box, ButtonBase, LinearProgress, MenuItem, Paper, Stack, Tab, Tabs, TextField, Typography } from '@mui/material'
import type { Utility } from './api'

export type Area = { map: string; callout: string }

type Props = {
  rows: Utility['tendencies']
  area: Area | null
  selectArea: (area: Area | null) => void
}

function areaKey(area: Area) {
  return JSON.stringify([area.map, area.callout])
}

export function Tendencies({ rows, area, selectArea }: Props) {
  const locations = new Map<string, Area>()
  for (const row of rows) {
    const location = { map: row.map ?? 'Unknown map', callout: row.callout }
    locations.set(areaKey(location), location)
  }
  if (area) locations.set(areaKey(area), area)
  const options = [...locations.values()].sort((a, b) =>
    a.map.localeCompare(b.map) || a.callout.localeCompare(b.callout))
  const first = rows[0]
  const shown = area
    ? rows.filter(row => (row.map ?? 'Unknown map') === area.map && row.callout === area.callout)
    : rows.slice(0, 5)

  return (
    <Paper variant="outlined" sx={{ p: { xs: 2, sm: 2.5 }, position: { md: 'sticky' }, top: 16 }}>
      <Typography component="h2" variant="h6">Utility tendencies</Typography>
      <Tabs value={area ? 1 : 0} variant="fullWidth" aria-label="Utility breakdown"
        sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}
        onChange={(_, tab) => selectArea(tab ? { map: first.map ?? 'Unknown map', callout: first.callout } : null)}>
        <Tab label="Top 5" />
        <Tab label="By area" disabled={!first} />
      </Tabs>
      {area && (
        <TextField select fullWidth label="Map and callout" size="small" sx={{ mb: 1.5 }}
          value={areaKey(area)} onChange={event => selectArea(locations.get(event.target.value)!)}>
          {options.map(option => (
            <MenuItem key={areaKey(option)} value={areaKey(option)}>{option.map} · {option.callout}</MenuItem>
          ))}
        </TextField>
      )}
      <Typography variant="body2" color="text.secondary" aria-live="polite">
        {!shown.length ? 'No casts recorded for this selection.' : area
          ? 'Grouped by nearest callout. Timing is measured from round start.'
          : 'Ranked by share of rounds on each map. Select a pattern to explore its area.'}
      </Typography>
      {shown.map((row, index) => {
        const { evidence, agent, ability, callout, map, casts, median_time_s } = row
        const content = (
          <Box sx={{ width: '100%', py: 1.5 }}>
            <Stack direction="row" sx={{ gap: 1, justifyContent: 'space-between', alignItems: 'baseline' }}>
              <Typography component="span" sx={{ fontWeight: 650, textTransform: 'capitalize' }}>
                {area ? '' : (index + 1) + '. '}{ability.replace(/[-_]/g, ' ')}
              </Typography>
              <Typography component="span" color="primary" sx={{ fontWeight: 700 }}>{evidence.pct}%</Typography>
            </Stack>
            <Typography variant="body2" color="text.secondary">
              {[agent, ...(area ? [row.category] : [map, callout])].filter(Boolean).join(' · ')}
            </Typography>
            <LinearProgress variant="determinate" aria-label="Round frequency" value={evidence.pct}
              sx={{ my: 1, height: 4, borderRadius: 2 }} />
            <Typography variant="caption" color="text.secondary">
              {evidence.rounds}/{evidence.total_rounds} rounds · {evidence.confidence} confidence
            </Typography>
            {area && <Typography variant="body2">
              {casts} {casts === 1 ? 'cast' : 'casts'} · {median_time_s == null
                ? 'Timing unavailable' : 'Median time ' + Number(median_time_s.toFixed(1)) + 's'}
            </Typography>}
          </Box>
        )
        return (
          <Box key={row.id} sx={{ borderBottom: index < shown.length - 1 ? 1 : 0, borderColor: 'divider' }}>
            {area ? content : (
              <ButtonBase component="div" onClick={() => selectArea({ map: map ?? 'Unknown map', callout })}
                sx={{ width: '100%', textAlign: 'left', borderRadius: 1, px: 1,
                  '&:hover, &.Mui-focusVisible': { bgcolor: 'action.hover' },
                  '&.Mui-focusVisible': { outline: '2px solid', outlineColor: 'primary.main' } }}>
                {content}
              </ButtonBase>
            )}
          </Box>
        )
      })}
    </Paper>
  )
}
