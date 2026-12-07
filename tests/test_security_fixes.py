"""Tests de non-régression pour les 9 corrections de sécurité (revue de sécurité du 2026-12-06).

Chaque test porte le numéro de la faiblesse corrigée. GLPI est simulé (FakeGlpi de test_features), aucun accès réseau externe.
"""
import io, json, os, socket, threading, time, unittest
from unittest.mock import patch
from wsgiref.simple_server import make_server

import test_features as tf

module = tf.module


class SecurityFixes(tf.FeatureTest):
    # ---------------------------------------------------------------- helpers
    def login_raw(self, name, password, remote, path='/api/auth/login'):
        body = json.dumps({'username': name, 'password': password}).encode()
        code, headers, out = self.raw(path, 'POST', {'HTTP_HOST': 'h'}, body, remote)
        return code, headers.get('Set-Cookie', '').split(';', 1)[0]

    def me(self, cookie):
        return self.api('/api/auth/me', 'GET', None, cookie)[0]

    def make_item(self, cookie, code, name='Toner', qty=5):
        c, d, _ = self.api('/api/stock/items', 'POST', {'code': code, 'name': name, 'quantity': qty, 'threshold': 1}, cookie)
        self.assertEqual(c, 201 if c == 201 else 200, d)
        return next(i['id'] for i in d['items'] if i['name'] == name)

    # ------------------------------------------------ 1. slow-request DoS
    def test_1_slow_body_is_cut_off_even_when_it_trickles_in(self):
        class Trickle:
            def read(self, n): time.sleep(0.06); return b'x'
        with patch.object(module, 'BODY_DEADLINE', 0.2):
            with self.assertRaises(module.AppError) as cm: module._read_body({'wsgi.input': Trickle()}, 1000)
        self.assertEqual(cm.exception.status, 408)

    def test_1_socket_timeout_during_body_read_is_a_408_not_a_hang(self):
        class Stuck:
            def read(self, n): raise socket.timeout('timed out')
        with self.assertRaises(module.AppError) as cm: module._read_body({'wsgi.input': Stuck()}, 10)
        self.assertEqual(cm.exception.status, 408)

    def test_1_normal_bodies_still_work(self):
        self.assertEqual(module._read_body({'wsgi.input': io.BytesIO(b'abcdef')}, 6), b'abcdef')
        self.assertEqual(module._read_body({'wsgi.input': io.BytesIO(b'')}, 0), b'')

    def test_1_live_server_drops_a_client_that_never_finishes_its_request_and_hides_its_version(self):
        with patch.object(module.FSSRequestHandler, 'timeout', 1):
            srv = make_server('127.0.0.1', 0, module.app, server_class=module.ThreadedServer, handler_class=module.FSSRequestHandler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                port = srv.server_address[1]
                s = socket.create_connection(('127.0.0.1', port)); s.settimeout(6)
                s.sendall(b'POST /api/auth/login HTTP/1.1\r\nHost: x\r\n')  # headers never completed
                t0 = time.time()
                try: data = s.recv(100)
                except socket.timeout: data = None
                self.assertIsNotNone(data, 'the server kept the stalled connection open')
                self.assertLess(time.time() - t0, 5)
                s.close()
                s = socket.create_connection(('127.0.0.1', port)); s.settimeout(5)
                s.sendall(b'GET /api/health HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n')
                head = b''
                while b'\r\n\r\n' not in head:
                    part = s.recv(4096)
                    if not part: break
                    head += part
                self.assertIn(b'Server: FSS', head); self.assertNotIn(b'CPython', head); self.assertNotIn(b'WSGIServer', head)
                s.close()
            finally:
                srv.shutdown(); srv.server_close()

    def test_1_live_trickling_client_is_cut_off_by_the_body_deadline(self):
        # Regression: a buffered rfile.read(n) swallowed a byte-per-0.4s client for the whole body; read1() lets the deadline fire.
        import select
        with patch.object(module, 'BODY_DEADLINE', 1.0), patch.object(module.FSSRequestHandler, 'timeout', 5):
            srv = make_server('127.0.0.1', 0, module.app, server_class=module.ThreadedServer, handler_class=module.FSSRequestHandler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                s = socket.create_connection(('127.0.0.1', srv.server_address[1])); t0 = time.time()
                s.sendall(b'POST /api/auth/login HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: 60\r\n\r\n')
                got = None
                for ch in b'{"username":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}':
                    r, _, _ = select.select([s], [], [], 0.4)
                    if r: got = s.recv(200); break
                    s.sendall(bytes([ch]))
                self.assertIsNotNone(got, 'the server tolerated a trickling body for the whole length of the body')
                self.assertIn(b'408', got.split(b'\r\n', 1)[0]); self.assertLess(time.time() - t0, 4)
                s.close()
            finally:
                srv.shutdown(); srv.server_close()

    # ------------------------------------------------ 2. logout really revokes
    def test_2_logout_revokes_that_session_only(self):
        c1 = self.login_raw('boss', 'A_secure_test_password!', '10.1.1.1')[1]
        c2 = self.login_raw('boss', 'A_secure_test_password!', '10.1.1.2')[1]
        self.assertEqual((self.me(c1), self.me(c2)), (200, 200))
        self.assertEqual(self.api('/api/auth/logout', 'POST', {}, c1)[0], 200)
        self.assertEqual(self.me(c1), 401, 'the stolen/old cookie must be dead after logout')
        self.assertEqual(self.me(c2), 200, 'another device of the same user keeps working')

    def test_2_legacy_cookie_without_jti_is_revoked_by_session_version(self):
        with module.db() as c: sv = c.execute('SELECT session_version FROM users WHERE id=1').fetchone()[0]
        legacy = f'{module.COOKIE}={module.sign({"uid": 1, "sv": sv, "exp": time.time() + 3600})}'
        self.assertEqual(self.me(legacy), 200)
        self.api('/api/auth/logout', 'POST', {}, legacy)
        self.assertEqual(self.me(legacy), 401)

    def test_2_revocation_list_is_purged_of_expired_entries(self):
        with module.db() as c: c.execute('INSERT INTO revoked_sessions(jti,exp) VALUES(?,?)', ('old', time.time() - 10))
        cookie = self.login_raw('boss', 'A_secure_test_password!', '10.1.1.3')[1]
        self.api('/api/auth/logout', 'POST', {}, cookie)
        with module.db() as c: left = [r[0] for r in c.execute('SELECT jti FROM revoked_sessions')]
        self.assertNotIn('old', left); self.assertEqual(len(left), 1)

    # ------------------------------------------------ 3. lockout DoS
    def test_3_an_outsider_cannot_lock_the_real_user_out(self):
        for _ in range(6): self.assertEqual(self.login_raw('boss', 'wrong', '6.6.6.6')[0], 401)
        self.assertEqual(self.login_raw('boss', 'wrong', '6.6.6.6')[0], 429)  # the attacker is throttled...
        code, cookie = self.login_raw('boss', 'A_secure_test_password!', '10.2.2.2')  # ...the owner, elsewhere, is not
        self.assertEqual(code, 200); self.assertTrue(cookie)

    def test_3_distributed_guessing_is_still_stopped_by_the_account_ceiling(self):
        with patch.dict(os.environ, {'LOGIN_ACCOUNT_LIMIT': '10'}):
            codes = [self.login_raw('boss', 'wrong', f'7.7.{i}.1')[0] for i in range(12)]
        self.assertEqual(codes[:10], [401] * 10); self.assertEqual(codes[10:], [429, 429])

    def test_3_magasin_login_uses_the_same_protection(self):
        self.user('mag1', 'STOCK-01', '5')
        for _ in range(6): self.login_raw('mag1', 'bad', '6.6.6.7', '/api/auth/magasin-login')
        self.assertEqual(self.login_raw('mag1', 'bad', '6.6.6.7', '/api/auth/magasin-login')[0], 429)
        self.assertEqual(self.login_raw('mag1', 'Magasin_password_12!', '10.3.3.3', '/api/auth/magasin-login')[0], 200)

    # ------------------------------------------------ 4. static files
    def test_4_bad_static_paths_are_404_never_500(self):
        for p in ('/static/nope.js', '/static/....//app.py', '/static/..\\.env', '/static/%00.js', '/static/\x00', '/static/', '/static/..', '/static/../.env', '/static/sub/dir/x.css'):
            c, _, out = self.raw(p)
            self.assertEqual(c, 404, p); self.assertNotIn(b'Internal', out, p)

    def test_4_real_static_files_still_served(self):
        c, h, out = self.raw('/static/style.css'); self.assertEqual((c, h['Content-Type']), (200, 'text/css'))
        self.assertEqual(self.raw('/static/magasin.js')[0], 200)

    # ------------------------------------------------ 5. CSRF hardening
    def test_5_non_json_posts_are_refused(self):
        body = json.dumps({'username': 'boss', 'password': 'x'}).encode()
        for ctype in ('text/plain', 'application/x-www-form-urlencoded', 'multipart/form-data; boundary=x', ''):
            c, _, _ = self.raw('/api/auth/login', 'POST', {'CONTENT_TYPE': ctype, 'HTTP_HOST': 'h'}, body, '10.5.5.5')
            self.assertEqual(c, 415, repr(ctype))
        env = {'PATH_INFO': '/api/auth/login', 'QUERY_STRING': '', 'REQUEST_METHOD': 'POST', 'CONTENT_LENGTH': '2', 'wsgi.input': io.BytesIO(b'{}'), 'REMOTE_ADDR': '10.5.5.6'}; cap = {}
        module.app(env, lambda s, h, e=None: cap.update(status=s))
        self.assertTrue(cap['status'].startswith('415'), 'a request with no Content-Type at all must be refused too')

    def test_5_json_charset_and_normal_use_still_work(self):
        body = json.dumps({'username': 'boss', 'password': 'bad'}).encode()
        self.assertEqual(self.raw('/api/auth/login', 'POST', {'CONTENT_TYPE': 'application/json; charset=utf-8', 'HTTP_HOST': 'h'}, body, '10.5.5.7')[0], 401)
        self.assertEqual(self.raw('/api/auth/me')[0], 401)  # GET needs no content type

    def test_5_browser_declared_cross_site_request_without_origin_is_refused(self):
        body = b'{}'
        c, _, _ = self.raw('/api/auth/logout', 'POST', {'HTTP_HOST': 'h', 'HTTP_SEC_FETCH_SITE': 'cross-site'}, body, '10.5.5.8'); self.assertEqual(c, 403)
        c, _, _ = self.raw('/api/auth/logout', 'POST', {'HTTP_HOST': 'h', 'HTTP_SEC_FETCH_SITE': 'same-origin'}, body, '10.5.5.8'); self.assertEqual(c, 200)

    # ------------------------------------------------ 6. usernames
    def test_6_usernames_are_unique_regardless_of_case(self):
        self.user('alice', 'STOCK-01', '5')
        for n in ('Alice', 'ALICE', 'aLiCe'):
            c, d, _ = self.api('/api/admin/users', 'POST', {'username': n, 'password': 'Magasin_password_12!', 'role': 'user', 'stock_entity_code': 'STOCK-02'}, self.admin)
            self.assertEqual(c, 400, n); self.assertIn('already exists', d['error'])

    def test_6_database_itself_enforces_it(self):
        self.user('alice', 'STOCK-01', '5')
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            with module.db() as c: c.execute("INSERT INTO users(username,password_hash,role) VALUES('ALICE','x','user')")

    # ------------------------------------------------ 7. information disclosure
    def test_7_anonymous_health_only_gives_the_verdict(self):
        with patch.dict(os.environ, {'GLPI_BASE_URL': '', 'GLPI_APP_TOKEN': '', 'GLPI_USER_TOKEN': '', 'HEALTH_DETAILS_PUBLIC': ''}):
            for p in ('/api/health', '/api/ready'):
                c, _, out = self.raw(p); d = json.loads(out)
                self.assertEqual(set(d), {'application', 'request_id'}, p)
            c, _, out = self.raw('/api/ready', headers={'HTTP_COOKIE': self.admin}); d = json.loads(out)
            self.assertEqual((c, d['glpi'], d['ai']), (503, 'configuration_required', 'configuration_required'))
            self.assertEqual(self.raw('/api/health')[0], 200)  # monitoring still works on the status code

    def test_7_magasinier_does_not_get_the_details_and_operator_can_opt_in(self):
        m = self.user('mag2', 'STOCK-01', '5')
        self.assertNotIn(b'glpi', self.raw('/api/health', headers={'HTTP_COOKIE': m})[2])
        with patch.dict(os.environ, {'HEALTH_DETAILS_PUBLIC': 'true'}): self.assertIn(b'glpi', self.raw('/api/health')[2])

    # ------------------------------------------------ 8. atomic auto-approval cap
    def _pending_transfers(self, n):
        ids = []
        with module.db() as c:
            for _ in range(n):
                c.execute("INSERT INTO transfers(from_code,to_code,item_name,qty,status) VALUES('STOCK-01','STOCK-02','Toner',1,'pending')")
                ids.append(c.execute('SELECT last_insert_rowid()').fetchone()[0])
        return ids

    def test_8_daily_cap_holds_under_concurrency(self):
        ids = self._pending_transfers(25)
        module.put_settings({'auto_max_qty': 5, 'auto_glpi_user_id': '2'})
        results = []
        def one(tid): results.append(module.maybe_auto_approve(tid))
        with patch.object(module, 'glpi_stock', lambda *a, **k: [{'id': 1, 'name': 'Toner', 'quantity': 100, 'threshold': 1}]), patch.object(module, 'execute_transfer', lambda *a, **k: None):
            ts = [threading.Thread(target=one, args=(i,)) for i in ids]
            for t in ts: t.start()
            for t in ts: t.join()
        self.assertEqual(results.count('approved'), module.AUTO_MAX_PER_DAY, results)
        self.assertEqual(results.count('pending'), 25 - module.AUTO_MAX_PER_DAY)

    def test_8_cap_still_blocks_after_it_is_reached(self):
        module.put_settings({'auto_max_qty': 5, 'auto_glpi_user_id': '2'})
        with module.db() as c:
            for _ in range(module.AUTO_MAX_PER_DAY): c.execute("INSERT INTO transfers(from_code,to_code,item_name,qty,status,note) VALUES('STOCK-01','STOCK-02','Toner',1,'approved','auto-approuvé')")
        tid = self._pending_transfers(1)[0]
        with patch.object(module, 'glpi_stock', lambda *a, **k: [{'id': 1, 'name': 'Toner', 'quantity': 100, 'threshold': 1}]), patch.object(module, 'execute_transfer', lambda *a, **k: None):
            self.assertEqual(module.maybe_auto_approve(tid), 'pending')

    # ------------------------------------------------ 9. exit recipient
    def test_9_exit_recipient_must_be_a_real_active_glpi_user(self):
        B = self.user('bob', 'STOCK-02', '6'); item = self.make_item(B, 'STOCK-02', 'Papier', 9)
        def exit_to(to): return self.api('/api/stock/exit', 'POST', {'code': 'STOCK-02', 'item_id': item, 'quantity': 1, 'to_user_id': to}, B)[0]
        self.assertEqual(exit_to(9999), 400)      # does not exist
        self.assertEqual(exit_to(77), 400)        # deactivated
        self.assertEqual(exit_to('12345678901'), 400)  # absurd length
        self.assertEqual(exit_to(True), 400)
        self.assertEqual(exit_to(7), 200)         # real colleague: still allowed (storekeepers hand stock to staff)
        c, _, _ = self.api('/api/stock/exit', 'POST', {'code': 'STOCK-02', 'item_id': item, 'quantity': 1}, B)
        self.assertEqual(c, 200)                  # default recipient = own GLPI id, no extra lookup needed


# SecurityFixes reuses FeatureTest's fixtures (fake GLPI, admin account, helpers) but must not re-run its 49 tests.
for _n in dir(tf.FeatureTest):
    if _n.startswith('test_') and _n not in SecurityFixes.__dict__: setattr(SecurityFixes, _n, None)


if __name__ == '__main__':
    unittest.main()
