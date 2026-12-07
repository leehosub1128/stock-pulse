import {test} from 'node:test'
import assert from 'node:assert/strict'
import {etfName} from './src/features/market/etfName.js'

test('show server translation and preserve exact original', () => {
  const stock = {kind:'etf', symbol:'QQQ', name:'Invesco QQQ Trust  Series 1',displayName:'인베스코 QQQ 트러스트 시리즈 1'}
  assert.deepEqual(etfName(stock),{display:stock.displayName,original:stock.name})
  assert.equal(stock.symbol,'QQQ')
})
test('missing translation is explicit; regular stocks remain unchanged', () => {
  assert.deepEqual(etfName({kind:'etf',symbol:'XYZ',name:'Unrecognized ETF'}),{display:'XYZ 상장지수펀드',original:'Unrecognized ETF'})
  assert.equal(etfName({kind:'stock',name:'Vanguard Corporation'}),null)
})
