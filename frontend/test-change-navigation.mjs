import {test} from 'node:test'
import assert from 'node:assert/strict'
import {changeIndex, shortcutDirection} from './src/features/community/changeNavigation.js'

test('change number accepts only integers within the available range', () => {
  assert.equal(changeIndex('1', 12), 0)
  assert.equal(changeIndex('12', 12), 11)
  for (const value of ['', '0', '-1', '13', '1.5', '1e1', 'NaN', '999999999999999999']) assert.equal(changeIndex(value, 12), null)
  assert.equal(changeIndex('1', 0), null)
})

test('shortcuts support both directions without interfering with typing or IME', () => {
  const event = {key: 'ArrowDown', altKey: true, target: {tagName: 'SECTION'}}
  assert.equal(shortcutDirection(event), 1)
  assert.equal(shortcutDirection({...event, key: 'ArrowUp'}), -1)
  for (const override of [{altKey: false}, {ctrlKey: true}, {metaKey: true}, {shiftKey: true}, {isComposing: true}, {nativeEvent: {isComposing: true}}, {key: 'ArrowLeft'}]) assert.equal(shortcutDirection({...event, ...override}), 0)
  for (const tagName of ['INPUT', 'TEXTAREA', 'SELECT']) assert.equal(shortcutDirection({...event, target: {tagName}}), 0)
  assert.equal(shortcutDirection({...event, target: {isContentEditable: true}}), 0)
})
