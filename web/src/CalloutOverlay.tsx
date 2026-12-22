import { useLayoutEffect, useRef, useState } from 'react'
import { layoutCallouts, type Callout } from './callouts'

type Props = { points: Callout[]; min: number; scale: number; selected: string }

export function CalloutOverlay({ points, min, scale, selected }: Props) {
  const layer = useRef<SVGGElement>(null)
  const [size, setSize] = useState(0)
  useLayoutEffect(() => {
    const svg = layer.current?.ownerSVGElement
    if (!svg) return
    const observer = new ResizeObserver(([entry]) => setSize(entry.contentRect.width))
    observer.observe(svg)
    return () => observer.disconnect()
  }, [])

  const visible = selected ? points.filter(point => point.name === selected) : points
  const labels = layoutCallouts(visible, min, scale, size)
  return (
    <g ref={layer} pointerEvents="none" role="group" aria-label="Approximate callouts">
      {size > 0 && (
        <g transform={`translate(${100 * min} ${100 * min}) scale(${100 * scale / size})`}>
          {labels.map(({ x, y, width, point }) => {
            const accent = point.site || selected ? '#ffda93' : '#f2f6f7'
            const anchorX = (point.u - min) * size / scale
            const anchorY = (point.v - min) * size / scale
            const labelY = selected ? (anchorY < 36 ? anchorY + 25 : anchorY - 25) : y
            return (
              <g key={point.name}>
                {selected && <>
                  <line x1={anchorX} y1={anchorY} x2={x} y2={labelY} stroke={accent} strokeWidth={2} />
                  <circle cx={anchorX} cy={anchorY} r={6} fill="#10191c" stroke={accent} strokeWidth={3} />
                </>}
                <rect x={x - width / 2} y={labelY - 10} width={width} height={20} rx={5}
                  fill="#071014" fillOpacity={0.85} stroke={point.site ? accent : 'none'} />
                <text x={x} y={labelY + 4} textAnchor="middle" fontFamily="monospace"
                  fontSize={12} fontWeight={600} fill={accent}>{point.name}</text>
              </g>
            )
          })}
        </g>
      )}
    </g>
  )
}
