import {test} from 'node:test'
import assert from 'node:assert/strict'
import {textDiff, changeGroups} from './src/features/community/textDiff.js'

test('highlights separate Korean changes and preserves shared text', () => {
  const parts = textDiff('오늘 삼성 매수\n가격 100원', '오늘 삼성 매도\n가격 200원')
  assert.equal(parts.filter(p => p.type === 'remove').map(p => p.text).join(''), '수1')
  assert.equal(parts.filter(p => p.type === 'add').map(p => p.text).join(''), '도2')
})

test('exactly reconstructs both versions including emoji, whitespace and HTML text', () => {
  const samples = ['', '한글', '한글\n  본문', '📈📉👨‍👩‍👧', '<script>alert(1)</script>', 'aaaaabaaaa', ' \t\n', '다른 문장']
  for (const current of samples) for (const previous of samples) {
    const parts = textDiff(current, previous)
    assert.equal(parts.filter(p => p.type !== 'add').map(p => p.text).join(''), current)
    assert.equal(parts.filter(p => p.type !== 'remove').map(p => p.text).join(''), previous)
    if (current === previous) assert.ok(parts.every(p => p.type === 'same'))
  }
})

test('handles full 4000-character replacement without truncation', () => {
  const parts = textDiff('가'.repeat(4000), '나'.repeat(4000))
  assert.deepEqual(parts, [{type: 'remove', text: '가'.repeat(4000)}, {type: 'add', text: '나'.repeat(4000)}])
})

test('groups replacements once and separates distant changes for navigation', () => {
  const shared = '\n유지할 긴 문단\n'.repeat(60)
  const parts = textDiff('가' + shared + '나' + shared + '다', 'A' + shared + 'B' + shared + 'C')
  const groups = changeGroups(parts)
  assert.equal(groups.length, 3)
  assert.deepEqual(groups.map(g => g.map(p => p.text).join('')), ['가A', '나B', '다C'])
  assert.ok(groups.flat().every(p => p.type !== 'same'))
  assert.equal(changeGroups(textDiff('동일', '동일')).length, 0)
  assert.equal(changeGroups(textDiff('', '추가')).length, 1)
  assert.equal(changeGroups(textDiff('삭제', '')).length, 1)
})
