import {readFileSync} from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import {test} from 'node:test'

const source = readFileSync(new URL('./src/hooks/useResource.js', import.meta.url), 'utf8')
  .replace(/^import .*\n/gm, '').replace('export function', 'function')
function mount(api) {
  let cleanup, state, listener
  const timers = new Map()
  const document = {hidden: false, addEventListener: (_, fn) => {listener = fn}, removeEventListener: () => {listener = null}}
  const context = vm.createContext({api, document, AbortController,
    useState: () => [null, value => {state = value}], useEffect: fn => {cleanup = fn()},
    setTimeout: (fn, delay) => {const key = {}; timers.set(key, {fn, delay}); return key}, clearTimeout: key => timers.delete(key)})
  vm.runInContext(source + '\nuseResource("/listed", 60000)', context)
  return {timers, get state() {return state}, cleanup: () => cleanup(), visibility: hidden => {document.hidden = hidden; listener?.()}}
}
const flush = () => new Promise(resolve => setImmediate(resolve))

test('hidden tab pauses polling; return refreshes; cleanup stops polling', async () => {
  let calls = 0
  const hook = mount(async () => {calls++; return {stocks: []}})
  await flush()
  assert.equal(calls, 1)
  assert.equal(hook.timers.size, 1)
  hook.visibility(true)
  assert.equal(hook.timers.size, 0)
  hook.visibility(false)
  await flush()
  assert.equal(calls, 2)
  assert.equal(hook.timers.size, 1)
  hook.cleanup()
  assert.equal(hook.timers.size, 0)
})

test('aborted responses cannot overwrite current data; failures back off', async () => {
  let resolveOld, calls = 0
  const hook = mount(() => ++calls === 1 ? new Promise(resolve => {resolveOld = resolve}) : Promise.resolve({fresh: true}))
  hook.visibility(true)
  hook.visibility(false)
  await flush()
  resolveOld({stale: true})
  await flush()
  assert.equal(hook.state.data.fresh, true)
  assert.equal(hook.timers.size, 1)
  hook.cleanup()
  const failed = mount(async () => {throw new Error('offline')})
  await flush()
  assert.equal([...failed.timers.values()][0].delay, 120000)
  assert.equal(failed.state.error, 'offline')
  failed.cleanup()
})
