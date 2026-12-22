import { useState } from 'react'
import { Box, Button, Checkbox, FormControlLabel, Paper, Popover, Stack, TextField, Typography } from '@mui/material'

import type { BinAbility } from './api'
import { CalloutOverlay } from './CalloutOverlay'
import { mapCallouts } from './callouts'
import catalog from '../../valscout/static/maps.json'

const mapKeys = new Map<string, string>()
const callouts = new Map<string, ReturnType<typeof mapCallouts>>()
for (const [key, map] of Object.entries(catalog.maps)) {
  callouts.set(key, mapCallouts(map))
  for (const alias of [key, map.name, map.uuid, map.map_url, map.map_url.split('/').pop()!]) {
    mapKeys.set(alias.toLowerCase(), key)
  }
}

type Mark = { u: number; v: number; label: string; abilities?: BinAbility[]; count?: number; radius?: number; points?: [number, number][] }

function hexagon(radius: number) {
  const halfWidth = radius * Math.sqrt(3) / 2
  const halfHeight = radius / 2
  return `0,-${radius} ${halfWidth},-${halfHeight} ${halfWidth},${halfHeight} 0,${radius} -${halfWidth},${halfHeight} -${halfWidth},-${halfHeight}`
}

export function CoordinatePlot({ title, marks, heatmap, area, onArea }: {
  title: string; marks: Mark[]; heatmap?: boolean; area?: string; onArea?: (name: string) => void
}) {
  const mapKey = mapKeys.get(title.trim().toLowerCase())
  const locations = mapKey && callouts.get(mapKey)
  const [showCallouts, setShowCallouts] = useState(false)
  const [localSelection, setLocalSelection] = useState('')
  const selected = onArea ? area ?? '' : localSelection
  const setSelected = onArea ?? setLocalSelection
  const visible = showCallouts || Boolean(selected)
  const [cell, setCell] = useState<{ anchor: SVGPolygonElement; mark: Mark } | null>(null)
  const [showPoints, setShowPoints] = useState(false)
  const [min, max] = marks.reduce(([low, high], { u, v }) => [
    Math.min(low, u - 0.04, v - 0.04), Math.max(high, u + 0.04, v + 0.04),
  ], [-0.04, 1.04])
  const scale = max - min
  const peak = marks.reduce((highest, mark) => Math.max(highest, mark.count ?? 1), 1)
  return (
    <Paper variant="outlined" sx={{ p: { xs: 2, sm: 3 } }}>
      <Typography variant="h6" component="h2">{title}</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        {!marks.length ? '' : mapKey ? (heatmap ? 'Brighter cells show more casts · Select a hexagon to see abilities' : 'Kill positions')
          : 'Normalized map coordinates'}
      </Typography>
      {heatmap && marks.length > 0 && (
        <FormControlLabel label="Show cast positions" control={
          <Checkbox checked={showPoints} onChange={event => setShowPoints(event.target.checked)} />
        } />
      )}
      {locations && marks.length > 0 && (
        <FormControlLabel label="Show callouts" control={
          <Checkbox checked={visible} onChange={event => {
            setShowCallouts(event.target.checked)
            if (!event.target.checked) setSelected('')
          }} />
        } />
      )}
      {locations && visible && marks.length > 0 && (
        <TextField select fullWidth size="small" label="Callout" value={selected}
          slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
          onChange={event => setSelected(event.target.value)} sx={{ my: 1 }}
          helperText="Locations are approximate. Select a name to pinpoint it.">
          <option value="">Auto · Fit labels to map</option>
          {locations.map(({ name }) => <option key={name} value={name}>{name}</option>)}
        </TextField>
      )}
      {marks.length ? (
        <Box sx={{
          bgcolor: '#10191c', border: '1px solid #2b393e', borderRadius: 2, overflow: 'hidden',
          backgroundImage: mapKey ? 'none' : 'linear-gradient(#243338 1px, transparent 1px), linear-gradient(90deg, #243338 1px, transparent 1px)',
          backgroundSize: '10% 10%',
        }}>
          <Box component="svg" viewBox={`${100 * min} ${100 * min} ${100 * scale} ${100 * scale}`} role="group" aria-label={title}
            sx={{ width: '100%', display: 'block', '& [tabindex]:focus, & polygon:hover': { stroke: '#fff', opacity: 1, outline: 'none' } }}>
            {mapKey && (
              <image href={`/maps/${mapKey}.png`} aria-hidden="true" pointerEvents="none"
                width="100" height="100" opacity={0.65} />
            )}
            {marks.map((mark, index) => {
              const x = 100 * mark.u
              const y = 100 * mark.v
              return heatmap ? (
                <polygon key={`${x},${y}`} transform={`translate(${x} ${y})`}
                  points={hexagon(100 * (mark.radius ?? 0.035))}
                  fill="#78ead1" stroke="#16483f" opacity={0.25 + 0.75 * (mark.count ?? 1) / peak}
                  strokeWidth="0.7" tabIndex={0} role="button" aria-haspopup="dialog"
                  aria-label={`${mark.label}. Show abilities`} style={{ cursor: 'pointer' }}
                  onClick={event => setCell({ anchor: event.currentTarget, mark })}
                  onKeyDown={event => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      setCell({ anchor: event.currentTarget, mark })
                    }
                  }}>
                  <title>{mark.label}</title>
                </polygon>
              ) : (
                <circle key={index} cx={x} cy={y} r="1.45" fill="#ffb685" stroke="#392216"
                  strokeWidth="0.7" tabIndex={0} role="img" aria-label={mark.label}>
                  <title>{mark.label}</title>
                </circle>
              )
            })}
            {heatmap && showPoints && (
              <g aria-hidden="true" pointerEvents="none" fill="#fff" stroke="#10191c" strokeWidth="0.2">
                {marks.flatMap(mark => mark.points ?? []).map(([u, v], index) => (
                  <circle key={index} cx={100 * u} cy={100 * v} r="0.48" />
                ))}
              </g>
            )}
            {locations && visible && (
              <CalloutOverlay points={locations} selected={selected} min={min} scale={scale} />
            )}
          </Box>
        </Box>
      ) : <Typography color="text.secondary">No mapped observations match these filters.</Typography>}
      <Popover open={Boolean(cell)} anchorEl={cell?.anchor} onClose={() => setCell(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
        transformOrigin={{ vertical: 'top', horizontal: 'center' }}
        slotProps={{ paper: { role: 'dialog', 'aria-label': 'Abilities in selected hexagon',
          sx: { width: 320, maxHeight: '65vh', p: 2 } } }}>
        <Stack direction="row" sx={{ alignItems: "center", justifyContent: "space-between" }}>
          <Typography sx={{ fontWeight: 700 }}>Abilities in this hex</Typography>
          <Button size="small" onClick={() => setCell(null)}>Close</Button>
        </Stack>
        <Typography variant="body2" color="text.secondary">{title} · {cell?.mark.label}</Typography>
        {cell && !cell.mark.abilities?.length && (
          <Typography variant="body2" color="warning.main" sx={{ mt: 1 }}>
            The API returned counts without ability names. Restart the local API with <code>python main.py serve --reload</code> and refresh the page.
          </Typography>
        )}
        {cell?.mark.abilities?.map(({ ability, agent, casts }) => (
          <Stack key={JSON.stringify([ability, agent])} direction="row"
            sx={{ alignItems: "center", gap: 2, justifyContent: 'space-between', borderTop: 1, borderColor: 'divider', mt: 1, pt: 1 }}>
            <Box>
              <Typography sx={{ textTransform: 'capitalize' }}>{ability.replace(/[-_]/g, ' ')}</Typography>
              {agent && <Typography variant="body2" color="text.secondary">{agent}</Typography>}
            </Box>
            <Typography color="primary" noWrap>{casts} {casts === 1 ? 'cast' : 'casts'}</Typography>
          </Stack>
        ))}
      </Popover>
    </Paper>
  )
}
