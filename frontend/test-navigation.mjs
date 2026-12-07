import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readNavigation} from './src/hooks/useMarketNavigation.js'

test('restore Korean query, page, type and independent overseas state', () => {
  const url = '?krQuery=삼성전자&krPage=2&krKind=etf&usMarket=NYSE&usPage=12'
  assert.deepEqual(readNavigation(url, 'kr', 'KOSPI'), {query:'삼성전자',page:2,kind:'etf',market:'KOSPI'})
  assert.deepEqual(readNavigation(url, 'us', 'NASDAQ'), {query:'',page:12,kind:'all',market:'NYSE'})
})
test('invalid URL state is bounded', () => {
  for (const page of ['-1', '1.5', 'Infinity', '1001', 'bad']) {
    assert.equal(readNavigation('?krPage='+page+'&krKind=bad&krMarket=NYSE','kr','KOSPI').page,1)
  }
  const state = readNavigation('?krKind=bad&krMarket=NYSE&krQuery='+'x'.repeat(100),'kr','KOSPI')
  assert.equal(state.kind,'all')
  assert.equal(state.market,'KOSPI')
  assert.equal(state.query.length,80)
})
