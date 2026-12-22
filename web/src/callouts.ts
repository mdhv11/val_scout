type Definition = {
  callouts: (string | number)[][]
  site_anchors: Record<string, string>
  transform: {
    x_multiplier: number; x_scalar_to_add: number
    y_multiplier: number; y_scalar_to_add: number
  }
}

export function mapCallouts(map: Definition) {
  const sites = Object.values(map.site_anchors)
  const t = map.transform
  // Match game_to_uv in valscout/spatial/maps.py. Image X follows game Y.
  return map.callouts.map(([name, x, y]) => ({
    name: String(name),
    site: sites.includes(String(name)),
    u: Number(y) * t.x_multiplier + t.x_scalar_to_add,
    v: Number(x) * t.y_multiplier + t.y_scalar_to_add,
  })).sort((a, b) => Number(b.site) - Number(a.site) || a.name.localeCompare(b.name))
}

export type Callout = ReturnType<typeof mapCallouts>[number]

export function layoutCallouts(points: Callout[], min: number, scale: number, size: number) {
  // Work in CSS pixels so text stays legible as the plot resizes.
  const labels: { x: number; y: number; width: number; point: Callout }[] = []
  for (const point of points) {
    const width = point.name.length * 7.5 + 12
    const x = Math.max(width / 2 + 2, Math.min(size - width / 2 - 2, (point.u - min) * size / scale))
    const y = Math.max(12, Math.min(size - 12, (point.v - min) * size / scale))
    const overlaps = labels.some(other =>
      Math.abs(x - other.x) < (width + other.width) / 2 + 3 && Math.abs(y - other.y) < 23)
    if (!overlaps) labels.push({ x, y, width, point })
  }
  return labels
}
