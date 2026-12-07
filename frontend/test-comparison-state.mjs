import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readComparisonState, writeComparisonState, removeComparisonState} from './src/features/community/comparisonState.js'
function storage() {let raw = null; return {getItem: () => raw, setItem: (_, value) => {raw = value}}}

test('persists search and selected location, isolated by account and comparison version', () => {
  const store = storage()
  const value = {query: '공통 문장', scope: 'all', searchTarget: 'previous', selectedResult: 22, active: 3, resultPage: 1, onlyChanges: false}
  const key = JSON.stringify([1,'post',5,10,'time1'])
  writeComparisonState(key, {...value, body: 'Do not store private post contents'}, store)
  assert.deepEqual(readComparisonState(key, store), value)
  assert.equal(readComparisonState(JSON.stringify([2,'post',5,10,'time1']), store), null)
  assert.equal(readComparisonState(JSON.stringify([1,'post',5,10,'time2']), store), null)
  assert.equal(readComparisonState(JSON.stringify([1,'comment',5,10,'time1']), store), null)
  assert.ok(!store.getItem().includes('private post contents'))
})

test('bounds retained entries and tolerates unavailable or malformed storage', () => {
  const store = storage()
  for (let i = 0; i < 45; i++) writeComparisonState(String(i), {query: String(i)}, store)
  assert.equal(JSON.parse(store.getItem()).length, 40)
  assert.equal(readComparisonState('0', store), null)
  writeComparisonState('bad', {query: 7, scope:'invalid', searchTarget:'invalid', active:-1, selectedResult:Infinity}, store)
  assert.equal(readComparisonState('bad', store), null)
  store.setItem('', '{broken')
  assert.equal(readComparisonState('bad', store), null)
  const blocked = {getItem() {throw new Error('blocked')}}
  assert.equal(readComparisonState('key', blocked), null)
  assert.doesNotThrow(() => writeComparisonState('key', {}, blocked))
})

test('uses persistent storage across sessions, migrates old state and resets only this comparison', () => {
  const original = globalThis.window
  const localStorage = storage(), sessionStorage = storage()
  try {
    globalThis.window = {localStorage, sessionStorage}
    writeComparisonState('old', {query:'기존 검색', scope:'all'}, sessionStorage)
    assert.equal(readComparisonState('old').query, '기존 검색')
    assert.equal(readComparisonState('old', sessionStorage), null)
    writeComparisonState('new', {query:'새 검색', selectedResult:22, resultPage:1, searchTarget:'previous'})
    globalThis.window = {localStorage, sessionStorage: storage()}
    assert.equal(readComparisonState('new').selectedResult, 22)
    assert.equal(readComparisonState('old').query, '기존 검색')
    removeComparisonState('new')
    assert.equal(readComparisonState('new'), null)
    assert.equal(readComparisonState('old').query, '기존 검색')
    writeComparisonState('new', {})
    assert.equal(readComparisonState('new'), null)
  } finally {globalThis.window = original}
})
