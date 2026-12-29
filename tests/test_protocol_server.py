"""Phase 1 protocol, room-token, heartbeat, backpressure, and LAN updater tests."""
import hashlib
import http.client
import json
from pathlib import Path
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
import invite
import network_utils as net
import protocol
import server as srv
import web_client
from websockets.sync.client import connect as ws_connect


def start_test_server(token='', ping_interval=15.0, dead_timeout=35.0, outbox_limit=64):
    s = srv.Server(('127.0.0.1', 0), srv.Peer, token=token)
    s.PING_INTERVAL = ping_interval
    s.DEAD_TIMEOUT = dead_timeout
    s.OUTBOX_LIMIT = outbox_limit
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    return s, t


def connect_raw(port, timeout=2.0):
    sock = socket.create_connection(('127.0.0.1', port), timeout=timeout)
    sock.settimeout(timeout)
    return sock


def join_raw(port, name, token='', timeout=2.0):
    sock = connect_raw(port, timeout=timeout)
    payload = f'{name};{token}'.encode() if token else name.encode()
    net.send_msg(sock, net.MSG_TYPE_JOIN, payload)
    return sock


class InviteTests(unittest.TestCase):
    def test_invite_url_and_token_validation(self):
        self.assertEqual(
            invite.invite_url('192.168.43.125'),
            f'http://192.168.43.125:{protocol.PORT}/',
        )
        self.assertEqual(
            invite.invite_url('192.168.43.125', 'A7F3C2'),
            f'http://192.168.43.125:{protocol.PORT}/?t=A7F3C2',
        )
        for bad_ip in ('8.8.8.8', '127.0.0.1', 'not-an-ip'):
            with self.assertRaises(ValueError):
                invite.invite_url(bad_ip, 'ABC123')
        for bad_tok in ('has space', 'bad;semi', 'x' * 33, '../evil'):
            with self.assertRaises(ValueError):
                invite.invite_url('192.168.43.125', bad_tok)


class ServerPhase1Tests(unittest.TestCase):
    def test_room_token_enforced(self):
        s, t = start_test_server(token='A7F3C2')
        port = s.server_address[1]
        try:
            # Missing token
            c1 = join_raw(port, 'Alice')
            kind, data = protocol.receive(c1)
            self.assertEqual(kind, net.MSG_TYPE_ERROR)
            self.assertIn(b'room code', data.lower())
            c1.close()

            # Wrong token
            c2 = join_raw(port, 'Alice', 'WRONG1')
            kind, data = protocol.receive(c2)
            self.assertEqual(kind, net.MSG_TYPE_ERROR)
            c2.close()

            # Correct token
            c3 = join_raw(port, 'Alice', 'A7F3C2')
            kind, data = protocol.receive(c3)
            self.assertEqual(kind, net.MSG_TYPE_JOIN)
            self.assertEqual(data, b'ALL;Alice')
            c3.close()
        finally:
            s.shutdown()
            s.server_close()
            t.join(timeout=2)

    def test_open_server_without_token(self):
        s, t = start_test_server(token='')
        port = s.server_address[1]
        try:
            c = join_raw(port, 'Bob')
            kind, data = protocol.receive(c)
            self.assertEqual(kind, net.MSG_TYPE_JOIN)
            self.assertEqual(data, b'ALL;Bob')
            c.close()
        finally:
            s.shutdown()
            s.server_close()
            t.join(timeout=2)

    def test_heartbeat_ping_pong_and_ghost_eviction(self):
        s, t = start_test_server(ping_interval=0.15, dead_timeout=0.45)
        port = s.server_address[1]
        try:
            alive = join_raw(port, 'Alive', timeout=1.0)
            ghost = join_raw(port, 'Ghost', timeout=1.0)
            # Drain initial roster frames
            self.assertEqual(protocol.receive(alive)[0], net.MSG_TYPE_JOIN)
            self.assertEqual(protocol.receive(ghost)[0], net.MSG_TYPE_JOIN)
            # Alive receives updated roster with Ghost
            kind, roster = protocol.receive(alive)
            self.assertEqual(kind, net.MSG_TYPE_JOIN)
            self.assertIn(b'Ghost', roster)

            # Respond to pings on alive for >0.65s while ghost stays silent
            deadline = time.monotonic() + 0.85
            saw_ping = False
            ghost_evicted = False
            while time.monotonic() < deadline:
                try:
                    kind, data = protocol.receive(alive)
                except TimeoutError:
                    continue
                if kind == net.MSG_TYPE_PING:
                    saw_ping = True
                    net.send_msg(alive, net.MSG_TYPE_PONG, b'')
                elif kind == net.MSG_TYPE_JOIN and b'Ghost' not in data:
                    ghost_evicted = True
                    break
            self.assertTrue(saw_ping, 'Expected server PING frame')
            self.assertTrue(ghost_evicted, 'Expected silent ghost peer to be evicted')
            alive.close()
            ghost.close()
        finally:
            s.shutdown()
            s.server_close()
            t.join(timeout=2)

    def test_slow_consumer_does_not_block_healthy_peer(self):
        s, t = start_test_server(outbox_limit=4)
        port = s.server_address[1]
        sender = healthy = slow = None
        try:
            sender = join_raw(port, 'Sender')
            healthy = join_raw(port, 'Healthy')
            slow = join_raw(port, 'Slow')
            # Drain initial join frames on healthy and sender
            for _ in range(3):
                self.assertEqual(protocol.receive(sender)[0], net.MSG_TYPE_JOIN)
            for _ in range(2):
                self.assertEqual(protocol.receive(healthy)[0], net.MSG_TYPE_JOIN)
            self.assertEqual(protocol.receive(slow)[0], net.MSG_TYPE_JOIN)
            # Lower SO_RCVBUF on slow and stop reading from it
            try:
                slow.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
            except OSError:
                pass
            # Read healthy concurrently so only slow is backed up
            received = []
            stop_reader = threading.Event()
            def read_healthy():
                while not stop_reader.is_set() and len(received) < 20:
                    try:
                        kind, data = protocol.receive(healthy)
                    except TimeoutError:
                        continue
                    except (EOFError, OSError):
                        break
                    if kind == net.MSG_TYPE_TEXT:
                        received.append(data)
            reader = threading.Thread(target=read_healthy, daemon=True)
            reader.start()

            # Send 20 moderately sized messages so slow fills socket buffer + outbox
            pad = b'x' * 32768
            for i in range(20):
                net.send_msg(sender, net.MSG_TYPE_TEXT, f'ALL;msg-{i}:'.encode() + pad)
                time.sleep(0.01)

            reader.join(timeout=3.0)
            stop_reader.set()
            self.assertEqual(len(received), 20)
            self.assertTrue(received[0].startswith(b'Sender;ALL;msg-0:'))
            self.assertTrue(received[-1].startswith(b'Sender;ALL;msg-19:'))
        finally:
            for c in (sender, healthy, slow):
                if c is not None:
                    c.close()
            s.shutdown()
            s.server_close()
            t.join(timeout=2)

    def test_http_query_and_ws_join_with_token(self):
        s, t = start_test_server(token='ZX99')
        port = s.server_address[1]
        try:
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
            conn.request('GET', '/?t=ZX99')
            resp = conn.getresponse()
            body = resp.read()
            self.assertEqual(resp.status, 200)
            self.assertIn(b'Hermes', body)
            self.assertIn(b'id="token"', body)
            conn.close()

            with ws_connect(f'ws://127.0.0.1:{port}/socket', origin=f'http://127.0.0.1:{port}') as ws:
                ws.send(bytes([3]) + b'WebUser;ZX99')
                frame = ws.recv(timeout=2)
                self.assertEqual(frame[:1], net.MSG_TYPE_JOIN)
                self.assertEqual(frame[1:], b'ALL;WebUser')
        finally:
            s.shutdown()
            s.server_close()
            t.join(timeout=2)

    def test_update_info_and_streamed_apk(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            apk_bytes = (b'PK\x03\x04hermes-test-apk-' * 10000) + b'END'
            apk_file = tmp_path / 'Hermes.apk'
            apk_file.write_bytes(apk_bytes)
            (tmp_path / 'apk_version.json').write_text(
                json.dumps({'versionCode': 9, 'versionName': '2.0.0'}),
                encoding='utf-8',
            )
            expected_sha = hashlib.sha256(apk_bytes).hexdigest()

            old_dir = web_client.APK_DIR
            web_client.APK_DIR = tmp_path
            s, t = start_test_server()
            port = s.server_address[1]
            try:
                # /update/info returns metadata
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                conn.request('GET', '/update/info')
                resp = conn.getresponse()
                info = json.loads(resp.read().decode('utf-8'))
                self.assertEqual(resp.status, 200)
                self.assertEqual(info['versionCode'], 9)
                self.assertEqual(info['versionName'], '2.0.0')
                self.assertEqual(info['size'], len(apk_bytes))
                self.assertEqual(info['sha256'], expected_sha)
                conn.close()

                # /update/Hermes.apk streams exact bytes
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                conn.request('GET', '/update/Hermes.apk')
                resp = conn.getresponse()
                downloaded = resp.read()
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.getheader('Content-Type'), 'application/vnd.android.package-archive')
                self.assertEqual(hashlib.sha256(downloaded).hexdigest(), expected_sha)
                conn.close()

                # Host header mismatch returns 403
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                conn.request('GET', '/update/Hermes.apk', headers={'Host': 'evil.example:8890'})
                resp = conn.getresponse()
                resp.read()
                self.assertEqual(resp.status, 403)
                conn.close()
            finally:
                web_client.APK_DIR = old_dir
                s.shutdown()
                s.server_close()
                t.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
