export type FrameVariant = 'desktop' | 'portrait'

interface PlaybackOptions {
  canvas: HTMLCanvasElement
  frameCount: number
  source: (frame: number, variant: FrameVariant) => string
  onFrame?: (frame: number, variant: FrameVariant) => void
  onError?: (error: Error, frame: number, variant: FrameVariant) => void
  portraitQuery?: string
}

type DecodedFrame = ImageBitmap | HTMLImageElement

const CACHE_BYTES = 48 * 1024 * 1024
const MAX_FRAMES = 12
const MAX_REQUESTS = 3

function release(frame: DecodedFrame) {
  if ('close' in frame) frame.close()
  else frame.removeAttribute('src')
}

async function decodeFrame(url: string, signal: AbortSignal, priority: RequestPriority): Promise<DecodedFrame> {
  const response = await fetch(url, { signal, priority })
  if (!response.ok) throw new Error(`Frame request failed (${response.status}): ${url}`)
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

export function initPlayback(options: PlaybackOptions) {
  const { canvas, frameCount, source, onFrame, onError } = options
  if (!Number.isInteger(frameCount) || frameCount < 1) {
    throw new RangeError('frameCount must be a positive integer')
  }
  const drawingContext = canvas.getContext('2d', { alpha: true })
  if (!drawingContext) throw new Error('Canvas playback requires a 2D rendering context')
  const context = drawingContext
  const media = matchMedia(options.portraitQuery ?? '(max-width: 760px) and (orientation: portrait)')
  const getVariant = (): FrameVariant => media.matches ? 'portrait' : 'desktop'
  const cache = new Map<number, DecodedFrame>()
  const requests = new Map<number, AbortController>()
  const failures = new Map<number, number>()
  let variant = getVariant()
  let capacity = MAX_FRAMES
  let desired = 0
  let displayed = -1
  let direction = 1
  let scheduled = 0
  let disposed = false
  let layoutChanged = true

  function schedule() {
    if (!disposed && !scheduled) scheduled = requestAnimationFrame(update)
  }

  function store(index: number, frame: DecodedFrame) {
    capacity = Math.max(1, Math.min(MAX_FRAMES, Math.floor(CACHE_BYTES / (frame.width * frame.height * 4))))
    cache.set(index, frame)
    if (cache.size <= capacity) return
    // Evict outside the active scrub window first. A pending jump can leave
    // the previous chapter in cache while its final requests are finishing.
    const distant = [...cache.keys()].sort((a, b) => Math.abs(b - desired) - Math.abs(a - desired))
    for (const key of distant) {
      if (cache.size <= capacity) break
      const removed = cache.get(key)
      if (removed) release(removed)
      cache.delete(key)
    }
  }

  function requestFrame(index: number) {
    const controller = new AbortController()
    requests.set(index, controller)
    const frameVariant = variant
    const priority = index === desired ? 'high' : 'low'
    void decodeFrame(source(index, frameVariant), controller.signal, priority)
      .then(frame => {
        if (controller.signal.aborted) release(frame)
        else store(index, frame)
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return
        const error = cause instanceof Error ? cause : new Error(String(cause))
        // A speculative failure receives a fresh attempt when explicitly sought.
        const attempts = index === desired ? (failures.get(index) ?? 0) + 1 : 0
        failures.set(index, attempts)
        if (attempts === 2) {
          if (onError) onError(error, index, frameVariant)
          else console.error(error)
        }
      })
      .finally(() => {
        if (requests.get(index) === controller) requests.delete(index)
        schedule()
      })
  }

  function draw(frame: DecodedFrame) {
    const width = canvas.clientWidth
    const height = canvas.clientHeight
    if (width < 1 || height < 1) return
    const density = Math.min(window.devicePixelRatio || 1, 2)
    const pixelWidth = Math.max(1, Math.round(width * density))
    const pixelHeight = Math.max(1, Math.round(height * density))
    if (canvas.width !== pixelWidth) canvas.width = pixelWidth
    if (canvas.height !== pixelHeight) canvas.height = pixelHeight
    const scale = Math.min(pixelWidth / frame.width, pixelHeight / frame.height)
    const w = frame.width * scale
    const h = frame.height * scale
    context.clearRect(0, 0, pixelWidth, pixelHeight)
    context.drawImage(frame, (pixelWidth - w) / 2, (pixelHeight - h) / 2, w, h)
    displayed = desired
    layoutChanged = false
    onFrame?.(displayed, variant)
  }

  function update() {
    scheduled = 0
    const frame = cache.get(desired)
    if (frame && (displayed !== desired || layoutChanged)) draw(frame)
    const nearby = [desired]
    const windowSize = Math.min(capacity, document.hidden ? 1 : 7)
    for (let distance = 1; nearby.length < Math.min(frameCount, windowSize); distance++) {
      for (const index of [desired + distance * direction, desired - distance * direction]) {
        if (index >= 0 && index < frameCount && nearby.length < windowSize) nearby.push(index)
      }
    }
    for (const [index, request] of requests) {
      if (!nearby.includes(index)) {
        request.abort()
        requests.delete(index)
      }
    }
    for (const index of nearby) {
      if (requests.size >= MAX_REQUESTS) break
      const attempts = failures.get(index)
      if (attempts !== undefined && (index !== desired || attempts >= 2)) continue
      if (!cache.has(index) && !requests.has(index)) requestFrame(index)
    }
  }

  function clear() {
    requests.forEach(controller => controller.abort())
    requests.clear()
    cache.forEach(release)
    cache.clear()
    failures.clear()
  }

  function changeVariant() {
    const next = getVariant()
    if (next === variant) return
    clear()
    variant = next
    displayed = -1
    capacity = MAX_FRAMES
    schedule()
  }

  function resize() {
    layoutChanged = true
    schedule()
  }

  function retryAfterConnection() {
    failures.clear()
    schedule()
  }

  const resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(canvas)
  media.addEventListener('change', changeVariant)
  window.addEventListener('resize', resize)
  window.addEventListener('online', retryAfterConnection)
  document.addEventListener('visibilitychange', schedule)
  schedule()

  return {
    setProgress(progress: number) {
      if (!Number.isFinite(progress)) throw new RangeError('Playback progress must be finite')
      const next = Math.round(Math.max(0, Math.min(1, progress)) * (frameCount - 1))
      if (next === desired) return
      direction = next > desired ? 1 : -1
      desired = next
      schedule()
    },
    destroy() {
      disposed = true
      cancelAnimationFrame(scheduled)
      resizeObserver.disconnect()
      media.removeEventListener('change', changeVariant)
      window.removeEventListener('resize', resize)
      window.removeEventListener('online', retryAfterConnection)
      document.removeEventListener('visibilitychange', schedule)
      clear()
    },
  }
}
