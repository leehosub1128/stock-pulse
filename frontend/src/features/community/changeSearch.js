// Match complete phrases on each side, including unchanged text between edits.
export function searchChanges(fields, query, scope = 'changes', target = 'both') {
  const highlights = {remove: new Map(), add: new Map()}
  const indices = new Set()
  const matches = []
  if (!query.trim()) return {indices: [], highlights, matches}
  const pattern = query.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const sides = target === 'current' ? ['remove'] : target === 'previous' ? ['add'] : ['remove', 'add']
  for (const field of fields) for (const side of sides) {
    let offset = 0
    const segments = field.parts.filter(p => p.type === 'same' || p.type === side).map(part => {
      const start = offset
      offset += part.text.length
      return {part, start, end: offset}
    })
    const text = segments.map(s => s.part.text).join('')
    for (const match of text.matchAll(new RegExp(pattern, 'giu'))) {
      const start = match.index, end = start + match[0].length
      const touched = segments.filter(s => s.start < end && s.end > start)
      const changed = touched.filter(s => field.indices.has(s.part))
      if (scope !== 'all' && !changed.length) continue
      const resultIndex = matches.length
      matches.push({label: field.label, side, start, end, changeIndex: changed.length ? field.indices.get(changed[0].part) : null,
        before: Array.from(text.slice(0, start).split('\n').at(-1)).slice(-40).join(''),
        hit: Array.from(match[0]).slice(0, 120).join('') + (Array.from(match[0]).length > 120 ? '…' : ''),
        after: Array.from(text.slice(end).split('\n')[0]).slice(0, 60).join('')})
      for (const segment of changed) indices.add(field.indices.get(segment.part))
      for (const segment of touched) {
        const ranges = highlights[side].get(segment.part) || []
        ranges.push([Math.max(start, segment.start) - segment.start, Math.min(end, segment.end) - segment.start, resultIndex, segment === touched[0]])
        highlights[side].set(segment.part, ranges)
      }
    }
  }
  return {indices: [...indices].sort((a, b) => a - b), highlights, matches}
}
