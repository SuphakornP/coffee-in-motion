import { chapters, frameChapter, icon, ordinal } from './chapters'
import { initPlayback } from './playback'
import type { FrameVariant } from './atlas'
import { scrollAtTime, scrollDistance, timeAtScroll } from './timeline'

function select<T extends Element>(selector: string) {
  const node = document.querySelector<T>(selector)
  if (!node) throw new Error('Missing experience element ' + selector)
  return node
}

const rail = select<HTMLElement>('.rail')
const viewport = select<HTMLElement>('.viewport')
const dialog = select<HTMLDialogElement>('#chapter-index')
const dialogLinks = select<HTMLElement>('.index-links')
const advance = select<HTMLButtonElement>('#advance')
const title = select('#chapter-title')
const cue = select('#cue')
const number = select('#ordinal')
const detailLabel = select('#detail-label')
const detail = select('#detail')
const advanceLabel = select('#advance-label')
const advancePath = select('#advance path')
const art = select('#art')
const source = select<HTMLSourceElement>('#poster source')
const poster = select<HTMLImageElement>('#poster img')
const announcement = select('#announcement')
const stills = select<HTMLElement>('#stills')
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const portraitQuery = '(max-width: 760px) and (orientation: portrait)'
const portrait = matchMedia(portraitQuery)
select<HTMLElement>('#track').style.setProperty('--scrub-distance', scrollDistance + 'px')
history.scrollRestoration = 'manual'
let active = -1
let pendingScroll = 0
let playback: ReturnType<typeof initPlayback> | undefined
let motion = true
let previousRange = 0
let progress = 0
let paintedChapter = -1
let paintedVariant: FrameVariant | undefined

function showMatchingPose() {
  art.classList.toggle('ready', paintedChapter === active &&
    paintedVariant === (portrait.matches ? 'portrait' : 'desktop'))
}

rail.innerHTML = chapters.map((chapter, index) =>
  `<a href="#${chapter.id}">${icon(chapter)}<span class="step-name">${chapter.title}</span><span class="step-num" aria-hidden="true">${ordinal(index)}</span></a>`
).join('')
dialogLinks.innerHTML = chapters.map((chapter, index) =>
  `<a href="#${chapter.id}"><small>${ordinal(index)}</small><strong>${chapter.title}</strong>${icon(chapter)}</a>`
).join('')

function setChapter(index: number) {
  if (active === index) return
  active = index
  const chapter = chapters[index]
  const last = index === chapters.length - 1
  viewport.dataset.chapter = chapter.id
  title.textContent = chapter.title
  number.textContent = ordinal(index)
  cue.textContent = chapter.cue
  detailLabel.textContent = chapter.label
  detail.textContent = chapter.detail
  art.setAttribute('aria-label', chapter.alt)
  if (motion) {
    source.srcset = `/posters/portrait-${chapter.id}.webp`
    poster.src = `/posters/desktop-${chapter.id}.webp`
  }
  advanceLabel.textContent = last ? 'Brew again' : index === 0 ? 'Scroll to brew' : 'Keep scrolling'
  advance.setAttribute('aria-label', last ? 'Brew again' : 'Go to ' + chapters[index + 1].title)
  advancePath.setAttribute('d', last ? 'M5 10a7.5 7.5 0 1 1 .8 7M5 4v6h6' : 'M12 4v15m-6-6 6 6 6-6')
  for (const nav of [rail, dialogLinks]) {
    Array.from(nav.querySelectorAll('a')).forEach((link, position) => {
      if (position === index) link.setAttribute('aria-current', 'step')
      else link.removeAttribute('aria-current')
    })
  }
  announcement.textContent = 'Chapter ' + (index + 1) + ' of 5. ' + chapter.title + '. ' + chapter.cue
}

function scrollRange() {
  return Math.max(1, document.documentElement.scrollHeight - document.documentElement.clientHeight)
}

function syncScroll() {
  pendingScroll = 0
  if (motion) {
    const range = scrollRange()
    // Keep the same moment on screen when rotating a phone changes the scroll track height.
    if (previousRange && previousRange !== range) {
      window.scrollTo({ top: progress * range, behavior: 'instant' })
    }
    previousRange = range
    progress = Math.min(1, Math.max(0, window.scrollY / range))
    const time = timeAtScroll(progress * scrollDistance)
    const sampleTime = playback?.seek(time) ?? time
    setChapter(frameChapter(sampleTime))
    showMatchingPose()
  } else {
    const sections = Array.from(stills.children)
    const next = sections.findIndex(el => el.getBoundingClientRect().top > innerHeight * .42)
    const index = next < 0 ? sections.length - 1 : Math.max(0, next - 1)
    setChapter(index)
  }
}

function scheduleScroll() {
  if (!pendingScroll) pendingScroll = requestAnimationFrame(syncScroll)
}

function goTo(index: number, updateHistory = true) {
  const chapter = chapters[index]
  if (motion) {
    previousRange = scrollRange()
    window.scrollTo({ top: scrollAtTime(chapter.landing) / scrollDistance * previousRange, behavior: 'instant' })
  } else {
    document.getElementById('still-' + chapter.id)?.scrollIntoView({ behavior: 'instant' })
  }
  if (updateHistory && location.hash !== '#' + chapter.id) history.pushState(null, '', '#' + chapter.id)
  syncScroll()
}

function fromHash() {
  if (!location.hash) {
    goTo(0, false)
    return
  }
  const index = chapters.findIndex(chapter => '#' + chapter.id === location.hash)
  if (index >= 0) goTo(index, false)
}

function showStills() {
  if (stills.childElementCount) return
  stills.innerHTML = chapters.map((chapter, index) => `
    <section class="still-chapter" id="still-${chapter.id}" aria-labelledby="title-${chapter.id}">
      <div><div class="chapter-kicker"><span class="chapter-rule"></span>Chapter ${ordinal(index)} / 05</div>
        <h2 id="title-${chapter.id}">${chapter.title}</h2><p>${chapter.cue}</p>
        <p class="still-detail">${chapter.label} · ${chapter.detail}</p>
        ${index === chapters.length - 1 ? '<a class="replay" href="#beans">Brew again</a>' : ''}
      </div>
      <picture><source media="${portraitQuery}" srcset="/posters/portrait-${chapter.id}.webp">
        <img loading="${index ? 'lazy' : 'eager'}" src="/posters/desktop-${chapter.id}.webp" alt="${chapter.alt}">
      </picture>
    </section>`).join('')
}

function setMode() {
  const previous = active
  playback?.destroy()
  playback = undefined
  previousRange = 0
  paintedChapter = -1
  motion = !reduced.matches && !!select<HTMLCanvasElement>('#sequence').getContext('2d')
  document.documentElement.dataset.mode = motion ? 'motion' : 'stills'
  const navigationHost = motion ? viewport : select('#still-nav')
  navigationHost.appendChild(rail)
  if (motion) {
    art.classList.remove('ready')
    playback = initPlayback({
      canvas: select<HTMLCanvasElement>('#sequence'),
      portraitQuery,
      onFrame(time, variant) {
        viewport.dataset.frame = String(time)
        paintedChapter = frameChapter(time)
        paintedVariant = variant
        setChapter(paintedChapter)
        showMatchingPose()
      },
      onError(error) {
        console.error(error)
        paintedChapter = -1
        showMatchingPose()
      },
    })
  } else showStills()
  active = -1
  if (previous >= 0) goTo(previous, false)
  else if (chapters.some(chapter => location.hash === '#' + chapter.id)) fromHash()
  else syncScroll()
}

document.addEventListener('click', event => {
  if (!(event.target instanceof Element) || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return
  const link = event.target.closest<HTMLAnchorElement>('a[href^="#"]')
  if (!link) return
  const index = chapters.findIndex(chapter => '#' + chapter.id === link.hash)
  if (index < 0) return
  event.preventDefault()
  if (dialog.open) dialog.close()
  goTo(index)
})
advance.addEventListener('click', () => goTo((active + 1) % chapters.length))
select('#index-toggle').addEventListener('click', () => dialog.showModal())
select('#index-close').addEventListener('click', () => dialog.close())
dialog.addEventListener('click', event => {
  if (event.target === dialog) dialog.close()
})
rail.addEventListener('keydown', event => {
  const focused = Array.from(rail.children).indexOf(document.activeElement as Element)
  if (focused < 0) return
  const destinations: Record<string, number> = {
    ArrowLeft: Math.max(0, focused - 1), ArrowRight: Math.min(chapters.length - 1, focused + 1),
    Home: 0, End: chapters.length - 1,
  }
  const index = destinations[event.key]
  if (index === undefined) return
  event.preventDefault()
  rail.querySelectorAll('a')[index].focus({ preventScroll: true })
  goTo(index)
})
window.addEventListener('scroll', scheduleScroll, { passive: true })
window.addEventListener('resize', scheduleScroll)
window.addEventListener('hashchange', fromHash)
portrait.addEventListener('change', () => art.classList.remove('ready'))
reduced.addEventListener('change', setMode)
setMode()
