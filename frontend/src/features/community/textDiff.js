export function changeGroups(parts) {
  const groups = []
  let current = null
  for (const part of parts) {
    if (part.type === 'same') {current = null; continue}
    if (!current) {current = []; groups.push(current)}
    current.push(part)
  }
  return groups
}

// Code-point comparison preserves Korean text, whitespace and emoji.
export function textDiff(current, previous) {
  const a = Array.from(current), b = Array.from(previous)
  let start = 0, end = 0
  while (start < a.length && start < b.length && a[start] === b[start]) start++
  while (end < a.length - start && end < b.length - start && a[a.length - 1 - end] === b[b.length - 1 - end]) end++
  const left = a.slice(start, a.length - end), right = b.slice(start, b.length - end)
  const width = right.length + 1
  const lengths = new Uint16Array((left.length + 1) * width)
  for (let i = left.length - 1; i >= 0; i--) {
    for (let j = right.length - 1; j >= 0; j--) {
      lengths[i * width + j] = left[i] === right[j] ? 1 + lengths[(i + 1) * width + j + 1]
        : Math.max(lengths[(i + 1) * width + j], lengths[i * width + j + 1])
    }
  }
  const result = []
  function append(type, text) {
    if (!text) return
    if (result.at(-1)?.type === type) result.at(-1).text += text
    else result.push({type, text})
  }
  append('same', a.slice(0, start).join(''))
  let i = 0, j = 0
  while (i < left.length || j < right.length) {
    if (i < left.length && j < right.length && left[i] === right[j]) {append('same', left[i]); i++; j++}
    else if (i < left.length && (j === right.length || lengths[(i + 1) * width + j] >= lengths[i * width + j + 1])) append('remove', left[i++])
    else append('add', right[j++])
  }
  append('same', a.slice(a.length - end).join(''))
  return result
}
