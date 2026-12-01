export const chapters = [
  {
    id: 'beans', title: 'Beans', start: 0, landing: 0,
    cue: 'Weigh out 15 grams of whole beans for a single pour-over.',
    label: 'Roast', detail: 'Medium',
    alt: 'A roasted coffee bean seen close up, with a deep crease across its surface.',
    icon: '<path d="M26 4c5 3 4 11-2 17s-13 8-17 5-3-11 3-17S22 1 26 4Z"/><path d="M26 4c-7 1-5 8-11 12-3 2-6 4-8 9"/>',
  },
  {
    id: 'grind', title: 'Grind', start: 22, landing: 33,
    cue: 'Turn the crank for an even, sand-like grind.',
    label: 'Grind size', detail: 'Medium-fine',
    alt: 'A walnut-handled steel grinder turns as ground coffee collects in its glass catch cup.',
    icon: '<path d="M9 11h14v12l-2 5H11l-2-5Zm0 3h14M10 22h12M16 11V7l8-3h3"/><ellipse cx="27" cy="4" rx="2.8" ry="1.8"/><path d="M13 15v5m3-5v5m3-5v5"/>',
  },
  {
    id: 'prepare', title: 'Prepare', start: 44, landing: 53,
    cue: 'Set the dripper on the server. Nest the paper filter inside and add the grounds.',
    label: 'Brewer', detail: 'Cone dripper',
    alt: 'An exploded glass server, ribbed cone and folded paper filter move together as the grounds tip into the cone.',
    icon: '<ellipse cx="16" cy="7" rx="12" ry="3"/><path d="m4 7 9 15h6L28 7M9 10l6 12m7-12-5 12m-2-12 1 12M8 24h16M11 27h10"/>',
  },
  {
    id: 'drip', title: 'Drip', start: 68, landing: 88,
    cue: 'Wet the grounds, pause for the bloom, then pour in small circles to 250 grams.',
    label: 'Water temp.', detail: '94 °C',
    alt: 'A gooseneck kettle pours a narrow stream over blooming grounds as amber coffee fills the glass server.',
    icon: '<path d="M12 10h10l2 15q-7 3-15 0l2-8c-5-1-6-7-8-9 4 0 5 5 9 5m11-1c7-4 8 7 1 8M12 9q5-6 10 0m-7-4h4"/><path d="M11 23h11"/>',
  },
  {
    id: 'sip', title: 'Sip', start: 101, landing: 109,
    cue: 'Lift the cup. Take a small sip as the coffee cools.',
    label: 'Serving', detail: 'One cup',
    alt: 'Coffee flows from the glass server into a terracotta cup. The cup lifts toward the viewer.',
    icon: '<ellipse cx="14" cy="10" rx="10" ry="3"/><path d="M4 10c0 9 2 15 10 15s10-6 10-15m0 3c9-4 9 7-1 8M5 28h19"/>',
  },
] as const

export type Chapter = (typeof chapters)[number]
export const frameCount = 120
export function frameChapter(frame: number) {
  const next = chapters.findIndex(chapter => chapter.start > frame)
  return next === -1 ? chapters.length - 1 : Math.max(0, next - 1)
}
export const ordinal = (index: number) => String(index + 1).padStart(2, '0')
export const icon = (chapter: Chapter) =>
  '<svg class="chapter-icon" viewBox="0 0 32 32" aria-hidden="true">' + chapter.icon + '</svg>'
