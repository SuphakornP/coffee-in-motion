import { closestPose, loadAtlas, paintPose, type FrameVariant, type MotionAtlas } from './atlas'

interface PlaybackOptions {
  canvas: HTMLCanvasElement
  portraitQuery: string
  onFrame: (time: number, variant: FrameVariant) => void
  onError: (error: Error) => void
}

type DecodedStrip = ImageBitmap | HTMLImageElement
const CACHE_BYTES = 64 * 1024 * 1024
const MAX_REQUESTS = 3

function release(image: DecodedStrip) {
  if ('close' in image) image.close()
  else image.removeAttribute('src')
}

async function decodeStrip(group: number, signal: AbortSignal, priority: RequestPriority): Promise<DecodedStrip> {
  const url = '/motion/' + String(group).padStart(3, '0') + '.webp'
  const response = await fetch(url, { signal, priority })
  if (!response.ok) throw new Error('Motion strip request failed (' + response.status + '): ' + url)
  const blob = await response.blob()
  if (typeof createImageBitmap === 'function') return createImageBitmap(blob)
  const objectUrl = URL.createObjectURL(blob)
  try {
    const image = new Image()
    image.src = objectUrl
    await image.decode()
    return image
  } finally {
    URL.revokeObjectURL(objectUrl)
  }
}

export function initPlayback({ canvas, portraitQuery, onFrame, onError }: PlaybackOptions) {
  const context = canvas.getContext('2d', { alpha: true })
  if (!context) throw new Error('Canvas playback requires a 2D rendering context')
  const media = matchMedia(portraitQuery)
  const lifetime = new AbortController()
  const cache = new Map<number, DecodedStrip>()
  const requests = new Map<number, AbortController>()
  const failures = new Map<number, number>()
  let atlas: MotionAtlas | undefined
  let loadingIndex = false
  let indexFailed = false
  let requestedTime = 0
  let target = 0
  let shown = -1
  let direction = 1
  let scheduled = 0

  function schedule() {
    if (!lifetime.signal.aborted && !scheduled) scheduled = requestAnimationFrame(update)
  }

  function requestIndex() {
    if (loadingIndex || indexFailed) return
    loadingIndex = true
    void loadAtlas(lifetime.signal).then(index => {
      if (lifetime.signal.aborted) return
      atlas = index
      target = closestPose(index.times, requestedTime)
      schedule()
    }).catch((error: Error) => {
      if (!lifetime.signal.aborted) {
        indexFailed = true
        onError(error)
      }
    }).finally(() => { loadingIndex = false })
  }

  function requestGroup(group: number, urgent: boolean) {
    const controller = new AbortController()
    requests.set(group, controller)
    void decodeStrip(group, controller.signal, urgent ? 'high' : 'low')
      .then(image => {
        if (controller.signal.aborted) release(image)
        else cache.set(group, image)
      })
      .catch((error: Error) => {
        if (controller.signal.aborted) return
        const attempts = (failures.get(group) ?? 0) + 1
        failures.set(group, attempts)
        if (attempts >= 2 && atlas && group === Math.floor(target / atlas.groupSize)) onError(error)
      })
      .finally(() => {
        if (requests.get(group) === controller) requests.delete(group)
        schedule()
      })
  }

  function draw() {
    if (!atlas || target === shown || !context) return
    const strip = cache.get(Math.floor(target / atlas.groupSize))
    if (!strip) return
    const variant = media.matches ? 'portrait' : 'desktop'
    if (!paintPose(context, strip, atlas, target, variant)) return
    shown = target
    const time = atlas.times[shown]
    canvas.dataset.pose = String(shown)
    canvas.dataset.time = String(time)
    canvas.dataset.variant = variant
    canvas.dataset.crankAngle = String(atlas.crankAngles[shown])
    onFrame(time, variant)
  }

  function update() {
    scheduled = 0
    if (!atlas) {
      requestIndex()
      return
    }
    draw()
    const group = Math.floor(target / atlas.groupSize)
    const nearby: number[] = []
    let bytes = 0
    const span = document.hidden ? 0 : 4
    for (let distance = 0; distance <= span; distance++) {
      const candidates = distance === 0 ? [group] : [group + distance * direction, group - distance * direction]
      for (const i of candidates) {
        const crop = atlas.groups[i]
        if (!crop) continue
        // Every strip is a 2×2 grid of cropped RGBA cells.
        const size = crop.w * crop.h * 16
        if (distance && bytes + size > CACHE_BYTES) continue
        nearby.push(i)
        bytes += size
      }
    }
    for (const [i, request] of requests) {
      if (nearby.includes(i)) continue
      request.abort()
      requests.delete(i)
    }
    for (const [i, image] of cache) {
      if (nearby.includes(i)) continue
      release(image)
      cache.delete(i)
    }
    for (const i of nearby) {
      if (requests.size >= MAX_REQUESTS) break
      if ((failures.get(i) ?? 0) >= (i === group ? 2 : 1)) continue
      if (!cache.has(i) && !requests.has(i)) requestGroup(i, i === group)
    }
  }

  function redraw() {
    shown = -1
    schedule()
  }

  function retry() {
    failures.clear()
    indexFailed = false
    schedule()
  }

  const observer = new ResizeObserver(redraw)
  observer.observe(canvas)
  media.addEventListener('change', redraw)
  window.addEventListener('online', retry)
  document.addEventListener('visibilitychange', schedule)
  schedule()

  return {
    seek(time: number) {
      requestedTime = time
      if (!atlas) return time
      const next = closestPose(atlas.times, time)
      if (next !== target) {
        direction = next > target ? 1 : -1
        const group = Math.floor(next / atlas.groupSize)
        if (group !== Math.floor(target / atlas.groupSize)) failures.delete(group)
        target = next
        // A cached pose paints in the scroll event's animation frame, including reversals.
        if (target === shown) onFrame(atlas.times[shown], media.matches ? 'portrait' : 'desktop')
        else draw()
        schedule()
      }
      return atlas.times[target]
    },
    destroy() {
      lifetime.abort()
      cancelAnimationFrame(scheduled)
      observer.disconnect()
      media.removeEventListener('change', redraw)
      window.removeEventListener('online', retry)
      document.removeEventListener('visibilitychange', schedule)
      requests.forEach(controller => controller.abort())
      cache.forEach(release)
      cache.clear()
    },
  }
}
