import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

// An incomplete bake would otherwise build successfully and leave gaps when scrubbing.
const directory = new URL('../public/motion/', import.meta.url)
const { times, groups, groupSize, portraitHeights, desktopCenterYs, crankAngles } =
  JSON.parse(readFileSync(new URL('index.json', directory), 'utf8'))
assert.equal(groupSize, 4)
assert.equal(times[0], 0)
assert.equal(times.at(-1), 119)
assert.equal(groups.length, Math.ceil(times.length / groupSize))
for (const framing of [portraitHeights, desktopCenterYs]) {
  assert.equal(framing.length, times.length)
  assert.ok(framing.every(value => Number.isFinite(value) && value > 0))
}
assert.equal(crankAngles.length, times.length)
const start = times.indexOf(22)
const end = times.indexOf(42)
assert.ok(start >= 0 && end > start)
const grind = crankAngles.slice(start, end + 1)
assert.ok(Math.abs(grind[0]) < .001 && Math.abs(grind.at(-1) - 360) < .001, 'Expected one full revolution')
assert.ok(times.every((time, i) => !i || time > times[i - 1]), 'Pose times must increase')
const steps = grind.slice(1).map((angle, i) => angle - grind[i])
assert.ok(steps.every(step => step > 0), 'Each successive crank image must advance')
const maxStep = Math.max(...steps)
assert.ok(maxStep <= 2, 'A missing or coarse grinder pose exceeds 2 degrees')

for (const [i, crop] of groups.entries()) {
  const filename = String(i).padStart(3, '0') + '.webp'
  assert.ok(crop, 'Missing atlas layout for ' + filename)
  assert.equal(crop.n, Math.min(groupSize, times.length - i * groupSize))
  const file = readFileSync(new URL(filename, directory))
  assert.equal(file.toString('ascii', 8, 16), 'WEBPVP8X', filename + ' must be an extended WebP')
  assert.equal(file.readUInt32LE(4) + 8, file.length, filename + ' is incomplete')
  assert.equal(file.readUIntLE(24, 3) + 1, 2 * crop.w, filename + ' width differs from its crop')
  assert.equal(file.readUIntLE(27, 3) + 1, 2 * crop.h, filename + ' height differs from its crop')
}
console.log(`Verified ${times.length} poses, ${groups.length} atlases, maximum crank step ${maxStep.toFixed(3)}°.`)
