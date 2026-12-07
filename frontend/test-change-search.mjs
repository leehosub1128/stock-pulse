import {test} from 'node:test'
import assert from 'node:assert/strict'
import {textDiff, changeGroups} from './src/features/community/textDiff.js'
import {searchChanges} from './src/features/community/changeSearch.js'

function fields(a, b) {
  const parts = textDiff(a, b), indices = new Map()
  changeGroups(parts).forEach((group, i) => group.forEach(part => indices.set(part, i)))
  return [{parts, indices}]
}
test('finds a phrase across changed and unchanged fragments with side-specific highlights', () => {
  const data = fields('삼성전자 200원 유지', '삼성전자 100원 유지')
  const result = searchChanges(data, '삼성전자 100원')
  assert.deepEqual(result.indices, [0])
  assert.equal(result.highlights.remove.size, 0)
  const text = data[0].parts.filter(p => p.type !== 'remove').map(p => (result.highlights.add.get(p) || []).map(([s,e]) => p.text.slice(s,e)).join('')).join('')
  assert.equal(text, '삼성전자 100원')
  assert.deepEqual(searchChanges(data, '유지').indices, [])
})
test('search is literal, case-insensitive and deduplicates matching change locations', () => {
  const data = fields('X 가운데 X 마지막 X', 'aapl 가운데 aapl 마지막 aapl')
  assert.deepEqual(searchChanges(data, 'AAPL').indices, [0,1,2])
  assert.deepEqual(searchChanges(fields('원본', '[.*] 📈'), '[.*]').indices, [0])
  assert.deepEqual(searchChanges(fields('원본', '[.*] 📈'), '📈').indices, [0])
  assert.deepEqual(searchChanges(data, '').indices, [])
  assert.deepEqual(searchChanges(data, '없음').indices, [])
})

test('whole-content search enumerates each unchanged occurrence on both sides', () => {
  const data = fields('현재 공통 문장 공통 문장', '이전 공통 문장 공통 문장')
  assert.equal(searchChanges(data, '공통 문장').matches.length, 0)
  const result = searchChanges(data, '공통 문장', 'all')
  assert.equal(result.matches.length, 4)
  assert.deepEqual(result.matches.map(m => m.side), ['remove','remove','add','add'])
  assert.ok(result.matches.every(m => m.changeIndex === null))
  assert.ok(result.matches[0].start < result.matches[1].start)
  const anchors = Object.values(result.highlights).flatMap(map => [...map.values()].flat()).filter(range => range[3])
  assert.deepEqual(anchors.map(range => range[2]), [0,1,2,3])
})

test('multiple hits within one change get separate result numbers', () => {
  const result = searchChanges(fields('가', 'ABC ABC ABC'), 'abc')
  assert.equal(result.matches.length, 3)
  assert.deepEqual(result.indices, [0])
  assert.deepEqual(result.matches.map(m => m.start), [0,4,8])
})

test('current and previous filters isolate highlights, result numbers and contextual previews', () => {
  const data = fields('첫째 공통 문장\n둘째 공통 문장\n현재 전용', '첫째 공통 문장\n둘째 공통 문장\n이전 전용')
  for (const [target, side, hidden] of [['current','remove','add'], ['previous','add','remove']]) {
    const result = searchChanges(data, '공통', 'all', target)
    assert.equal(result.matches.length, 2)
    assert.ok(result.matches.every(m => m.side === side))
    assert.equal(result.highlights[hidden].size, 0)
    assert.equal(result.matches[0].before, '첫째 ')
    assert.equal(result.matches[1].before, '둘째 ')
    assert.equal(result.matches[0].hit, '공통')
    assert.equal(result.matches[0].after, ' 문장')
    assert.deepEqual([...result.highlights[side].values()].flat().filter(r => r[3]).map(r => r[2]), [0,1])
  }
  assert.equal(searchChanges(data, '현재 전용', 'all', 'previous').matches.length, 0)
  assert.equal(searchChanges(data, '이전 전용', 'all', 'current').matches.length, 0)
})
