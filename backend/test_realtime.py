"""Protocol fixtures exist only in tests; no simulated prices in the app."""
import json
import os
import unittest
from unittest.mock import Mock, patch
from app.errors import APIError
from app.providers.realtime import RealtimeHub, parse_ticks, subscription, symbols_from_query, TR_ID


def frame(symbol='005930', price='70000', sign='5'):
    row = ['0'] * 47
    for i, value in {0: symbol, 1: '091501', 2: price, 3: sign, 4: '1000', 5: '1.41',
                     13: '100', 14: '7000000', 33: '20261015'}.items():
        row[i] = value
    return '^'.join(row)


class RealtimeTest(unittest.TestCase):
    def test_parse_multiple_ticks_and_sign(self):
        ticks = parse_ticks(f'0|{TR_ID}|002|{frame()}^{frame("000660", "90000", "2")}')
        self.assertEqual(len(ticks), 2)
        self.assertEqual(ticks[0]['change'], -1.41)
        self.assertEqual(ticks[0]['previousClose'], 71000)
        self.assertEqual(ticks[0]['volume'], 100)
        self.assertEqual(ticks[0]['value'], 7000000)
        self.assertEqual(ticks[0]['asOf'], '2026-10-15T09:15:01+09:00')
        self.assertEqual(ticks[1]['change'], 1.41)
        self.assertEqual(parse_ticks('1|H0STCNI0|001|encrypted'), [])
        for raw in [f'0|{TR_ID}|000|x', f'0|{TR_ID}|001|short', f'0|{TR_ID}|001|{frame(price="nan")}']:
            with self.assertRaises(ValueError):
                parse_ticks(raw)

    def test_validation_and_subscription(self):
        self.assertEqual(symbols_from_query('005930,005930,0126Z0'), {'005930', '0126Z0'})
        for symbols in ['../../', 'AAPL', ','.join(f'{i:06}' for i in range(32))]:
            with self.assertRaises(APIError):
                symbols_from_query(symbols)
        message = json.loads(subscription('test-approval', '005930', False))
        self.assertEqual(message['header']['tr_type'], '2')
        self.assertEqual(message['body']['input']['tr_id'], TR_ID)
        self.assertNotIn('appsecret', json.dumps(message))

    @patch.dict(os.environ, {'KIS_APP_KEY': '', 'KIS_APP_SECRET': ''})
    def test_missing_key_and_shared_limit_cleanup(self):
        hub = RealtimeHub()
        a = hub.attach({'005930'})
        b = hub.attach({'005930', '000660'})
        self.assertIsNone(hub.worker)
        self.assertEqual(hub.snapshot({'005930'})['state'], 'unconfigured')
        self.assertEqual(hub.snapshot({'005930'})['quotes'], {})
        self.assertEqual(hub.desired(), {'005930', '000660'})
        hub.detach(a)
        self.assertEqual(hub.desired(), {'005930', '000660'})
        with self.assertRaises(APIError):
            hub.attach({f'{i:06}' for i in range(31)})
        hub.detach(b)
        self.assertFalse(hub.desired())

    @patch.dict(os.environ, {'KIS_APP_KEY': '', 'KIS_APP_SECRET': ''})
    def test_ping_rejection_filter_and_disconnect(self):
        hub, ws = RealtimeHub(), Mock()
        client = hub.attach({'005930'})
        hub.handle(ws, json.dumps({'header': {'tr_id': 'PINGPONG'}}))
        ws.pong.assert_called_once()
        hub.handle(ws, f'0|{TR_ID}|002|{frame()}^{frame("000660")}')
        self.assertEqual(set(hub.quotes), {'005930'})
        rejected = {'header': {'tr_id': TR_ID, 'tr_key': '005930'}, 'body': {'rt_cd': '1', 'msg1': 'secret-response'}}
        hub.handle(ws, json.dumps(rejected))
        self.assertFalse(hub.quotes)
        self.assertNotIn('secret-response', str(hub.snapshot({'005930'})))
        rejected['body']['rt_cd'] = '0'
        hub.handle(ws, json.dumps(rejected))
        self.assertEqual(hub.accepted, {'005930'})
        hub.status('reconnecting', 'disconnected')
        self.assertFalse(hub.accepted)
        hub.detach(client)

    def test_worker_reconnects_and_resubscribes(self):
        hub = RealtimeHub()
        client = object()
        hub.clients[client] = {'005930'}
        first, second = Mock(), Mock()
        first.__enter__ = Mock(return_value=first)
        first.__exit__ = Mock(return_value=False)
        second.__enter__ = Mock(return_value=second)
        second.__exit__ = Mock(return_value=False)
        first.recv.side_effect = OSError('connection lost')
        def receive(**kwargs):
            hub.stop.set()
            return f'0|{TR_ID}|001|{frame()}'
        second.recv.side_effect = receive
        with patch('websockets.sync.client.connect', side_effect=[first, second]), \
             patch('app.providers.realtime.approval', return_value='test-approval') as approve, \
             patch.object(hub.stop, 'wait', return_value=False):
            hub.run()
        approve.assert_called_once()
        for socket in (first, second):
            self.assertEqual(json.loads(socket.send.call_args.args[0])['body']['input']['tr_key'], '005930')
        self.assertFalse(hub.quotes)


if __name__ == '__main__':
    unittest.main()
