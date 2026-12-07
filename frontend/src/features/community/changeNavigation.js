export function changeIndex(value, total) {
  if (!/^\d+$/.test(value)) return null
  const number = Number(value)
  return Number.isSafeInteger(number) && number >= 1 && number <= total ? number - 1 : null
}

export function shortcutDirection(event) {
  if (event.isComposing || event.nativeEvent?.isComposing || !event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return 0
  if (event.target?.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName || '')) return 0
  return event.key === 'ArrowDown' ? 1 : event.key === 'ArrowUp' ? -1 : 0
}
