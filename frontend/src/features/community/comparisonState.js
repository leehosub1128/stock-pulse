const STORAGE_KEY = 'stockpulse.comparison-state.v1'

function clean(value) {
  if (!value || typeof value !== 'object') return null
  const integer = (n, minimum, fallback) => Number.isInteger(n) && n >= minimum && n <= 16000 ? n : fallback
  return {
    query: typeof value.query === 'string' ? value.query.slice(0, 4000) : '',
    scope: value.scope === 'all' ? 'all' : 'changes',
    searchTarget: ['both', 'current', 'previous'].includes(value.searchTarget) ? value.searchTarget : 'both',
    selectedResult: integer(value.selectedResult, -1, -1),
    active: integer(value.active, 0, 0),
    resultPage: integer(value.resultPage, 0, 0),
    onlyChanges: value.onlyChanges === true,
  }
}

export function readComparisonState(key, storage) {
  try {
    const target = storage || window.localStorage
    const value = clean(entriesFrom(target).find(entry => entry[0] === key)?.[1])
    if (value || storage) return value
    const legacy = clean(entriesFrom(window.sessionStorage).find(entry => entry[0] === key)?.[1])
    if (legacy) {
      writeComparisonState(key, legacy, target)
      removeComparisonState(key, window.sessionStorage)
    }
    return legacy
  } catch {return null}
}

function entriesFrom(storage) {
  try {
    const parsed = JSON.parse(storage.getItem(STORAGE_KEY) || '[]')
    return Array.isArray(parsed) ? parsed.filter(entry => Array.isArray(entry) && typeof entry[0] === 'string') : []
  } catch {return []}
}

export function removeComparisonState(key, storage) {
  try {
    const target = storage || window.localStorage
    target.setItem(STORAGE_KEY, JSON.stringify(entriesFrom(target).filter(entry => entry[0] !== key)))
    if (!storage) removeComparisonState(key, window.sessionStorage)
  } catch { /* Browsers can restrict storage. */ }
}

export function writeComparisonState(key, value, storage) {
  try {
    const target = storage || window.localStorage
    const state = clean(value)
    if (!state.query && state.scope === 'changes' && state.searchTarget === 'both' && state.selectedResult === -1 && state.active === 0 && state.resultPage === 0 && !state.onlyChanges) {
      removeComparisonState(key, storage)
      return
    }
    const entries = entriesFrom(target).filter(entry => entry[0] !== key)
    entries.push([key, state])
    // Keep only navigation preferences, never copies of private post contents.
    target.setItem(STORAGE_KEY, JSON.stringify(entries.slice(-40)))
  } catch { /* Storage restrictions must not prevent comparison or searching. */ }
}
