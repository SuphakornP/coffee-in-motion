export type FrameVariant = 'desktop' | 'portrait'

interface Crop {
  x: number
  y: number
  w: number
  h: number
  n: number
}

export interface MotionAtlas {
  size: number
  groupSize: number
  times: number[]
  crankAngles: number[]
  portraitHeights: number[]
  desktopCenterYs: number[]
  groups: Crop[]
}

export async function loadAtlas(signal: AbortSignal): Promise<MotionAtlas> {
  const response = await fetch('/motion/index.json', { signal, priority: 'high' })
  if (!response.ok) throw new Error('Motion index request failed (' + response.status + ')')
  const atlas: MotionAtlas = await response.json()
  if (atlas.groupSize !== 4 || atlas.size <= 0 || !atlas.times?.length
      || atlas.times.length !== atlas.portraitHeights?.length
      || atlas.times.length !== atlas.crankAngles?.length
      || atlas.times.length !== atlas.desktopCenterYs?.length
      || atlas.groups?.length !== Math.ceil(atlas.times.length / atlas.groupSize)) {
    throw new Error('Invalid Coffee in Motion atlas index')
  }
  return atlas
}

export function closestPose(times: number[], time: number) {
  let lo = 0
  let hi = times.length - 1
  while (lo < hi) {
    const mid = (lo + hi) >>> 1
    if (times[mid] < time) lo = mid + 1
    else hi = mid
  }
  return lo > 0 && time - times[lo - 1] < times[lo] - time ? lo - 1 : lo
}

export function paintPose(
  context: CanvasRenderingContext2D, image: CanvasImageSource, atlas: MotionAtlas,
  pose: number, variant: FrameVariant,
) {
  const canvas = context.canvas
  const density = Math.min(window.devicePixelRatio || 1, 2)
  const width = Math.round(canvas.clientWidth * density)
  const height = Math.round(canvas.clientHeight * density)
  if (width < 1 || height < 1) return false
  if (canvas.width !== width) canvas.width = width
  if (canvas.height !== height) canvas.height = height

  const portrait = variant === 'portrait'
  const viewH = portrait ? atlas.portraitHeights[pose] : atlas.size * .75
  const viewW = portrait ? viewH * .9 : atlas.size
  const scale = Math.min(width / viewW, height / viewH)
  const left = (width - viewW * scale) / 2
  const top = (height - viewH * scale) / 2
  const centerY = portrait ? atlas.size / 2 : atlas.desktopCenterYs[pose]
  const crop = atlas.groups[Math.floor(pose / atlas.groupSize)]
  const slot = pose % atlas.groupSize
  const x = left + (crop.x - (atlas.size - viewW) / 2) * scale
  const y = top + (crop.y - (centerY - viewH / 2)) * scale

  context.clearRect(0, 0, width, height)
  context.save()
  context.beginPath()
  context.rect(left, top, viewW * scale, viewH * scale)
  context.clip()
  context.drawImage(image, (slot % 2) * crop.w, Math.floor(slot / 2) * crop.h, crop.w, crop.h,
    x, y, crop.w * scale, crop.h * scale)
  context.restore()
  return true
}
