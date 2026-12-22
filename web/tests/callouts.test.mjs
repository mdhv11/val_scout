import assert from 'node:assert/strict'
import test from 'node:test'
import catalog from '../../valscout/static/maps.json' with { type: 'json' }
import { layoutCallouts, mapCallouts } from '../src/callouts.ts'

test('Ascent A Tree matches the backend transform', () => {
  const tree = mapCallouts(catalog.maps.ascent).find(point => point.name === 'A Tree')
  assert.ok(Math.abs(tree.u - 0.39818194) < 1e-8)
  assert.ok(Math.abs(tree.v - 0.294578566) < 1e-8)
})

for (const map of Object.values(catalog.maps)) {
  test(map.name + ' labels fit without overlap', () => {
    const points = mapCallouts(map)
    for (const size of [240, 340, 640, 960]) {
      const labels = layoutCallouts(points, -0.04, 1.08, size)
      assert.equal(labels.filter(label => label.point.site).length, Object.keys(map.site_anchors).length)
      for (const [i, label] of labels.entries()) {
        assert.ok(label.x >= label.width / 2 && label.x <= size - label.width / 2)
        assert.ok(label.y >= 10 && label.y <= size - 10)
        for (const other of labels.slice(0, i)) {
          assert.ok(Math.abs(label.x - other.x) >= (label.width + other.width) / 2 ||
            Math.abs(label.y - other.y) >= 20)
        }
      }
    }
  })
}
