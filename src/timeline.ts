// Each knot pairs native scroll distance in CSS pixels with Blender scene time.
// The fixed slope over the grind gives equal finger travel to every crank angle.
const knots = [
  { scroll: 0, time: 0 },
  { scroll: 1320, time: 22 },
  { scroll: 3240, time: 42 },
  { scroll: 3360, time: 44 },
  { scroll: 5088, time: 68 },
  { scroll: 7464, time: 101 },
  { scroll: 8544, time: 119 },
] as const

export const scrollDistance = knots[knots.length - 1].scroll

function interpolate(value: number, from: 'scroll' | 'time', to: 'scroll' | 'time') {
  if (value <= knots[0][from]) return knots[0][to]
  for (let i = 1; i < knots.length; i++) {
    const end = knots[i]
    if (value > end[from]) continue
    const start = knots[i - 1]
    const fraction = (value - start[from]) / (end[from] - start[from])
    return start[to] + fraction * (end[to] - start[to])
  }
  return knots[knots.length - 1][to]
}

export const timeAtScroll = (pixels: number) => interpolate(pixels, 'scroll', 'time')
export const scrollAtTime = (time: number) => interpolate(time, 'time', 'scroll')
