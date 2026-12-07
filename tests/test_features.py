"""Tests des fonctions stock / agents / tickets (GLPI simulé en mémoire, IA simulée)."""
import io, itertools, json, os, re, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
os.environ['APP_ENV_FILE'] = '/nonexistent.env'
os.environ['APP_SECRET_KEY'] = 'x' * 48
import app as module

_ip = itertools.count(1)

class FakeGlpi:
    """Imite les parties de l'API REST GLPI utilisées par l'application."""
    def __init__(s):
        s.ent = [{'id': 0, 'name': 'Root', 'completename': 'Root', 'entities_id': None}]; s.items = []; s.cons = []; s.fu = []; s.sol = []
        s.cats = [{'id': 1, 'name': 'Réseau', 'completename': 'Réseau', 'is_helpdeskvisible': 1}, {'id': 2, 'name': 'Interne', 'completename': 'Interne', 'is_helpdeskvisible': 0}, {'id': 3, 'name': 'Imprimantes', 'completename': 'Matériel > Imprimantes', 'is_helpdeskvisible': 1}]; s.created = []
        s.tickets = {101: {'id': 101, 'name': 'Imprimante', 'status': 1, 'users_id_recipient': 5, 'content': '&lt;p&gt;desc&lt;/p&gt;', 'date': '2026-11-10'}}
    def _page(s, lst, path):
        m = re.search(r'range=(\d+)-(\d+)', path); a, b = (int(m.group(1)), int(m.group(2))) if m else (0, 199); return lst[a:b + 1]
    def __call__(s, method, path, payload=None):
        base = path.split('?')[0]; inp = (payload or {}).get('input')
        if method == 'GET' and base == '/Entity': return s._page(s.ent, path)
        if method == 'GET' and base == '/ITILCategory': return s._page(s.cats, path)
        if method == 'POST' and base == '/Ticket': s.created.append(inp); return {'id': 200 + len(s.created)}
        if method == 'POST' and base == '/Entity': i = len(s.ent) + 5; s.ent.append({'id': i, 'name': inp['name'], 'completename': 'Root > ' + inp['name'], 'entities_id': inp.get('entities_id')}); return {'id': i}
        if method == 'GET' and base == '/ConsumableItem': return s._page(s.items, path)
        if method == 'GET' and base == '/Consumable': return s._page(s.cons, path)
        if method == 'POST' and base == '/ConsumableItem': i = len(s.items) + 1; s.items.append({'id': i, **inp}); return {'id': i}
        if method == 'POST' and base == '/Consumable':
            for u in (inp if isinstance(inp, list) else [inp]): s.cons.append({'id': len(s.cons) + 1, 'consumableitems_id': u['consumableitems_id'], 'entities_id': u['entities_id'], 'date_out': None})
            return [{'id': 1}]
        if method == 'PUT' and base == '/Consumable':
            for u in inp:
                for c in s.cons:
                    if c['id'] == u['id']: c.update(itemtype=u['itemtype'], items_id=u['items_id'], date_out=u['date_out'])
            return [{}]
        m = re.match(r'/User/(\d+)$', base)
        if m and method == 'GET':
            if int(m.group(1)) >= 1000: raise module.AppError(404, 'GLPI resource not found')
            return {'id': int(m.group(1)), 'is_active': 0 if int(m.group(1)) == 77 else 1, 'is_deleted': 0}
        m = re.match(r'/ConsumableItem/(\d+)$', base)
        if m and method == 'PUT': next(i for i in s.items if i['id'] == int(m.group(1))).update(inp); return [{}]
        if m and method == 'DELETE': s.items = [i for i in s.items if i['id'] != int(m.group(1))]; return [{}]
        m = re.match(r'/Ticket/(\d+)(/ITILFollowup|/ITILSolution)?$', base)
        if m:
            t = s.tickets.get(int(m.group(1)))
            if not t: raise module.AppError(404, 'GLPI resource not found')
            if m.group(2) == '/ITILFollowup': return [f for f in s.fu if f['items_id'] == t['id']]
            if m.group(2) == '/ITILSolution': return [f for f in s.sol if f['items_id'] == t['id']]
            if method == 'PUT': t.update(inp); return [{}]
            return dict(t)
        if method == 'POST' and base == '/ITILFollowup': s.fu.append({**inp, 'id': len(s.fu) + 1, 'users_id': 'glpi', 'date': '2026-11-14 10:00:00'}); return {'id': 1}
        if method == 'POST' and base == '/ITILSolution': s.sol.append({**inp, 'date_creation': '2026-11-14 12:00:00'}); s.tickets[inp['items_id']]['status'] = 5; return {'id': 1}
        raise AssertionError(f'appel GLPI non prévu: {method} {path}')

class FeatureTest(unittest.TestCase):
    def setUp(self):
        module._RATE.clear(); module._CAT.update(t=0.0, v=[]); module.clear_glpi_read_cache(); self.tmp = tempfile.TemporaryDirectory(); self.old = module.DB; module.DB = Path(self.tmp.name) / 't.sqlite3'; module.init_db()
        self.glpi = FakeGlpi(); self.ip = f'10.0.{next(_ip)}.1'
        def fake_glpi(method, path, payload=None):
            result=self.glpi(method,path,payload)
            if method.upper()!='GET': module.clear_glpi_read_cache()
            return result
        self.patches = [patch('app.glpi_request', fake_glpi), patch.dict(os.environ, {'APP_SECRET_KEY': 'x' * 48, 'ALLOW_ADMIN_SETUP': 'true'})]
        for p in self.patches: p.start()
        self.admin = self.api('/api/auth/setup', 'POST', {'username': 'boss', 'password': 'A_secure_test_password!'}, '')[2]
        self.api('/api/admin/users/update', 'POST', {'id': 1, 'glpi_user_id': '2'}, self.admin)
        self.api('/api/admin/entities/sync', 'POST', {}, self.admin)
    def tearDown(self):
        for p in self.patches: p.stop()
        module.DB = self.old; self.tmp.cleanup()
    def api(self, path, method='GET', data=None, cookie=''):
        raw = json.dumps(data or {}).encode(); qs = ''
        if '?' in path: path, qs = path.split('?', 1)
        env = {'PATH_INFO': path, 'QUERY_STRING': qs, 'REQUEST_METHOD': method, 'CONTENT_TYPE':'application/json','CONTENT_LENGTH': str(len(raw)), 'wsgi.input': io.BytesIO(raw), 'HTTP_COOKIE': cookie, 'REMOTE_ADDR': self.ip}; cap = {}
        body = b''.join(module.app(env, lambda s, h: cap.update(status=s, headers=dict(h)))); code = int(cap['status'].split()[0])
        ck = cap['headers'].get('Set-Cookie', '').split(';', 1)[0]
        try: return code, json.loads(body), ck
        except ValueError: return code, body, ck
    def raw(self, path, method='GET', headers=None, body=b'', remote='127.0.0.1'):
        env = {'PATH_INFO': path, 'QUERY_STRING': '', 'REQUEST_METHOD': method, 'CONTENT_TYPE':'application/json','CONTENT_LENGTH': str(len(body)), 'wsgi.input': io.BytesIO(body), 'REMOTE_ADDR': remote, **(headers or {})}; cap = {}
        out = b''.join(module.app(env, lambda s, h: cap.update(status=s, headers=dict(h))))
        return int(cap['status'].split()[0]), cap['headers'], out

    # ---- mise en production derrière un reverse proxy HTTPS ----
    def test_security_headers_on_page_static_and_api_and_hsts_only_in_production(self):
        need = ('Content-Security-Policy', 'X-Frame-Options', 'X-Content-Type-Options', 'Referrer-Policy')
        for path in ('/', '/static/app.js', '/api/health'):
            c, h, _ = self.raw(path); self.assertEqual(c, 200, path)
            for k in need: self.assertIn(k, h, f'{k} manquant sur {path}')
        self.assertNotIn('Strict-Transport-Security', self.raw('/')[1])

    def test_exact_cors_allowlist_supports_credentialed_api_and_preflight_only(self):
        origin='https://portal.faculty.example.edu'
        with patch.dict(os.environ, {'APP_ENV':'production','CORS_ALLOWED_ORIGINS':origin}):
            c,h,_=self.raw('/api/health',headers={'HTTP_HOST':'api.faculty.example.edu','HTTP_ORIGIN':origin})
            self.assertEqual(c,200)
            self.assertEqual(h.get('Access-Control-Allow-Origin'),origin)
            self.assertEqual(h.get('Access-Control-Allow-Credentials'),'true')
            self.assertIn(origin,h.get('Content-Security-Policy',''))
            c,h,_=self.raw('/api/auth/login','OPTIONS',{
                'HTTP_HOST':'api.faculty.example.edu','HTTP_ORIGIN':origin,
                'HTTP_ACCESS_CONTROL_REQUEST_METHOD':'POST',
                'HTTP_ACCESS_CONTROL_REQUEST_HEADERS':'content-type, x-fss-portal',
            })
            self.assertEqual(c,204)
            self.assertEqual(h.get('Access-Control-Allow-Origin'),origin)
            self.assertIn('POST',h.get('Access-Control-Allow-Methods',''))
            self.assertNotEqual(h.get('Access-Control-Allow-Origin'),'*')
            c,_,_=self.raw('/api/health','OPTIONS',{
                'HTTP_HOST':'api.faculty.example.edu','HTTP_ORIGIN':'https://attacker.example',
                'HTTP_ACCESS_CONTROL_REQUEST_METHOD':'POST',
                'HTTP_ACCESS_CONTROL_REQUEST_HEADERS':'content-type',
            })
            self.assertEqual(c,403)

    def test_cross_site_cookie_attributes_require_explicit_production_opt_in(self):
        origin='https://portal.faculty.example.edu'
        request={'HTTP_HOST':'api.faculty.example.edu','HTTP_ORIGIN':origin}
        body=json.dumps({'username':'boss','password':'A_secure_test_password!'}).encode()
        with patch.dict(os.environ, {'APP_ENV':'production','CORS_ALLOWED_ORIGINS':origin,'CROSS_SITE_COOKIE_AUTH':'true'}):
            c,h,_=self.raw('/api/auth/login','POST',request,body)
            self.assertEqual(c,200)
            self.assertIn('SameSite=None',h.get('Set-Cookie',''))
            self.assertIn('Secure',h.get('Set-Cookie',''))
        with patch.dict(os.environ, {'APP_ENV':'production','CORS_ALLOWED_ORIGINS':origin,'CROSS_SITE_COOKIE_AUTH':'false'}):
            c,h,_=self.raw('/api/auth/login','POST',request,body)
            self.assertEqual(c,200)
            self.assertIn('SameSite=Strict',h.get('Set-Cookie',''))
        with patch.dict(os.environ, {'APP_ENV': 'production'}): self.assertIn('Strict-Transport-Security', self.raw('/')[1])
    def test_client_ip_trusts_the_proxy_only_when_enabled_and_only_from_loopback(self):
        e = {'REMOTE_ADDR': '127.0.0.1', 'HTTP_X_FORWARDED_FOR': '6.6.6.6, 10.1.2.3'}
        self.assertEqual(module.client_ip(e), '127.0.0.1')  # option désactivée
        with patch.dict(os.environ, {'TRUST_PROXY': 'true'}):
            self.assertEqual(module.client_ip(e), '10.1.2.3')  # dernière entrée = celle ajoutée par notre proxy (6.6.6.6 est falsifiable)
            self.assertEqual(module.client_ip({**e, 'REMOTE_ADDR': '192.168.1.9'}), '192.168.1.9')  # un client direct ne peut pas se faire passer pour un autre
    def test_origin_check_works_behind_a_proxy_and_still_rejects_foreign_sites(self):
        h = {'HTTP_HOST': '127.0.0.1:8000', 'HTTP_ORIGIN': 'https://portail.fss.tn', 'HTTP_X_FORWARDED_HOST': 'portail.fss.tn'}; body = json.dumps({'username': 'x', 'password': 'y'}).encode()
        self.assertEqual(self.raw('/api/auth/login', 'POST', h, body)[0], 403)  # proxy non déclaré de confiance
        with patch.dict(os.environ, {'TRUST_PROXY': 'true'}):
            self.assertEqual(self.raw('/api/auth/login', 'POST', h, body)[0], 401)  # origine acceptée, identifiants refusés
            self.assertEqual(self.raw('/api/auth/login', 'POST', {**h, 'HTTP_ORIGIN': 'https://evil.example'}, body)[0], 403)
    def test_login_is_throttled_per_account_without_blocking_other_accounts(self):
        for _ in range(6): self.assertEqual(self.api('/api/auth/login', 'POST', {'username': 'boss', 'password': 'bad'}, '')[0], 401)
        self.assertEqual(self.api('/api/auth/login', 'POST', {'username': 'boss', 'password': 'bad'}, '')[0], 429)
        self.assertEqual(self.api('/api/auth/login', 'POST', {'username': 'other', 'password': 'bad'}, '')[0], 401)
    def test_many_users_behind_one_proxy_are_not_locked_out_together(self):
        with patch.dict(os.environ, {'TRUST_PROXY': 'true'}):
            for i in range(14): self.assertEqual(self.raw('/api/auth/login', 'POST', {'HTTP_X_FORWARDED_FOR': f'10.9.0.{i}', 'HTTP_HOST': 'h'}, json.dumps({'username': f'u{i}', 'password': 'x'}).encode())[0], 401)

    def user(self, name, stock, glpi_id='5'):
        self.api('/api/admin/users', 'POST', {'username': name, 'password': 'Magasin_password_12!', 'role': 'user', 'stock_entity_code': stock, 'glpi_user_id': glpi_id}, self.admin)
        return self.api('/api/auth/login', 'POST', {'username': name, 'password': 'Magasin_password_12!'}, '')[2]
    def item(self, code, name, qty, th=5):
        c, b, _ = self.api('/api/stock/items', 'POST', {'code': code, 'name': name, 'quantity': qty, 'threshold': th}, self.admin); self.assertEqual(c, 201, b)
        return next(i['id'] for i in b['items'] if i['name'] == name)
    def qty(self, code, name):
        return next(i['quantity'] for i in self.api('/api/stock/items?code=' + code, 'GET', None, self.admin)[1]['items'] if i['name'] == name)

    def test_magasin_login_page_is_available_without_a_session(self):
        code, headers, body = self.raw('/magasin/login')
        self.assertEqual(code, 200)
        self.assertIn(b'Espace magasinier', body)
        self.assertIn(b'/static/magasin-login.js', body)

    def test_magasin_login_accepts_only_assigned_storekeeper_accounts(self):
        self.user('storelogin', 'STOCK-03')
        code, data, cookie = self.api('/api/auth/magasin-login', 'POST', {'username': 'storelogin', 'password': 'Magasin_password_12!'}, '')
        self.assertEqual(code, 200)
        self.assertEqual(data['user']['stock_entity_code'], 'STOCK-03')
        self.assertTrue(cookie)
        code, data, _ = self.api('/api/auth/magasin-login', 'POST', {'username': 'boss', 'password': 'A_secure_test_password!'}, '')
        self.assertEqual(code, 403)

    def test_entity_sync_creates_the_seven_entities_in_glpi(self):
        self.assertEqual(len([e for e in self.glpi.ent if e['id'] != 0]), 7)
        c, b, _ = self.api('/api/admin/entities/sync', 'POST', {}, self.admin); self.assertEqual(len(b['report']['already_ok']), 7)  # idempotent
    def test_stock_flow_and_movement_journal(self):
        i = self.item('STOCK-01', 'Papier A4', 5, 6); self.assertTrue(self.api('/api/stock/items?code=STOCK-01', 'GET', None, self.admin)[1]['items'][0]['low'])
        self.api('/api/stock/entry', 'POST', {'code': 'STOCK-01', 'item_id': i, 'quantity': 3}, self.admin); self.assertEqual(self.qty('STOCK-01', 'Papier A4'), 8)
        self.api('/api/stock/exit', 'POST', {'code': 'STOCK-01', 'item_id': i, 'quantity': 2}, self.admin); self.assertEqual(self.qty('STOCK-01', 'Papier A4'), 6)
        kinds = [m['kind'] for m in self.api('/api/stock/movements?code=STOCK-01', 'GET', None, self.admin)[1]['movements']]; self.assertEqual(kinds, ['exit', 'entry', 'create'])
    def test_exit_refused_when_not_enough_units(self):
        i = self.item('STOCK-01', 'Stylos', 3); self.assertEqual(self.api('/api/stock/exit', 'POST', {'code': 'STOCK-01', 'item_id': i, 'quantity': 10}, self.admin)[0], 400)
        self.assertEqual(self.qty('STOCK-01', 'Stylos'), 3)
    def test_storekeeper_is_confined_to_own_stock(self):
        self.item('STOCK-01', 'Papier A4', 5); ck = self.user('mag2', 'STOCK-02')
        self.assertEqual(self.api('/api/stock/items?code=STOCK-01', 'GET', None, ck)[0], 403)
        self.assertEqual(self.api('/api/stock/movements?code=STOCK-01', 'GET', None, ck)[0], 403)
        self.assertEqual(self.api('/api/agents/chat', 'POST', {'agent': 'STOCK-01', 'message': 'stock'}, ck)[0], 403)
        self.assertEqual(self.api('/api/agents/chat', 'POST', {'agent': 'ADMIN', 'message': 'stock'}, ck)[0], 403)
        self.assertEqual(self.api('/api/agents/round', 'POST', {}, ck)[0], 403); self.assertEqual(self.api('/api/admin/users', 'GET', None, ck)[0], 403)
        self.assertEqual([s['code'] for s in self.api('/api/stocks/overview', 'GET', None, ck)[1]['stocks']], ['STOCK-02'])
    def test_storekeeper_cannot_read_other_stock_via_exports_or_department_list(self):
        self.item('STOCK-01', 'Papier A4', 5); ck = self.user('mag3', 'STOCK-03')
        self.assertEqual(self.api('/api/stock/export.csv?kind=stock&code=STOCK-01', 'GET', None, ck)[0], 403)
        self.assertEqual(self.api('/api/stock/export.csv?kind=reorder&code=STOCK-01', 'GET', None, ck)[0], 403)
        self.assertEqual(self.api('/api/stock/movements?code=STOCK-01', 'GET', None, ck)[0], 403)
        self.assertEqual([d['code'] for d in self.api('/api/stock/departments', 'GET', None, ck)[1]['departments']], ['STOCK-03'])
        self.assertEqual(self.api('/api/stock/request', 'POST', {'code':'STOCK-01','item_name':'Papier A4','quantity':1}, ck)[0], 403)
        self.assertEqual(self.api('/api/transfers/propose', 'POST', {'code':'STOCK-01','to_code':'STOCK-03','item_name':'Papier A4','quantity':1}, ck)[0], 403)

    def test_transfer_needs_human_approval_and_moves_units(self):
        self.item('STOCK-01', 'Papier A4', 3); self.item('STOCK-02', 'Papier A4', 40)
        tid = module.propose_transfer('STOCK-02', 'STOCK-01', 'papier a4', 10, 1)
        self.assertEqual(self.qty('STOCK-02', 'Papier A4'), 40)  # rien ne bouge avant approbation
        self.assertEqual(self.api('/api/transfers/decide', 'POST', {'id': tid, 'decision': 'approve'}, self.user('mag', 'STOCK-01'))[0], 403)
        self.assertEqual(self.api('/api/transfers/decide', 'POST', {'id': tid, 'decision': 'approve'}, self.admin)[0], 200)
        self.assertEqual((self.qty('STOCK-02', 'Papier A4'), self.qty('STOCK-01', 'Papier A4')), (30, 13))
        self.assertEqual(self.api('/api/transfers/decide', 'POST', {'id': tid, 'decision': 'approve'}, self.admin)[0], 400)  # pas de double exécution
    def test_auto_approval_guard_rails(self):
        self.item('STOCK-01', 'Papier A4', 3); self.item('STOCK-02', 'Papier A4', 40); self.item('STOCK-03', 'Papier A4', 8)
        self.assertEqual(self.api('/api/admin/settings', 'POST', {'auto_max_qty': 10, 'auto_glpi_user_id': '', 'round_interval_min': 0}, self.admin)[0], 400)  # id GLPI obligatoire
        self.assertEqual(self.api('/api/admin/settings', 'POST', {'auto_max_qty': 10, 'auto_glpi_user_id': '2', 'round_interval_min': 0}, self.admin)[0], 200)
        t = lambda f, to, q: module.maybe_auto_approve(module.propose_transfer(f, to, 'Papier A4', q, 1))
        self.assertEqual(t('STOCK-02', 'STOCK-01', 10), 'approved'); self.assertEqual(self.qty('STOCK-02', 'Papier A4'), 30)
        self.assertEqual(t('STOCK-02', 'STOCK-01', 15), 'pending')   # au-dessus de la limite
        self.assertEqual(t('STOCK-03', 'STOCK-01', 4), 'pending')    # laisserait la source sous son seuil (8-4 < 5)
        self.api('/api/admin/settings', 'POST', {'auto_max_qty': 0, 'auto_glpi_user_id': '2', 'round_interval_min': 0}, self.admin); self.assertEqual(t('STOCK-02', 'STOCK-01', 2), 'pending')
    def test_settings_validation(self):
        for bad in ({'auto_max_qty': 99}, {'auto_max_qty': -1}, {'round_interval_min': 5}, {'round_interval_min': 5000}, {'auto_glpi_user_id': 'abc'}):
            self.assertEqual(self.api('/api/admin/settings', 'POST', bad, self.admin)[0], 400, bad)
    def test_ticket_status_is_admin_only_logged_and_verified(self):
        ck = self.user('simple', None)
        self.assertEqual(self.api('/api/admin/tickets/status', 'POST', {'ticket_id': 101, 'status': 2}, ck)[0], 403)
        self.assertEqual(self.api('/api/admin/tickets/status', 'POST', {'ticket_id': 101, 'status': 9}, self.admin)[0], 400)
        c, b, _ = self.api('/api/admin/tickets/status', 'POST', {'ticket_id': 101, 'status': 4, 'comment': 'attente budget'}, self.admin); self.assertEqual((c, b['status']), (200, 4))
        self.assertEqual(self.api('/api/admin/tickets/status', 'POST', {'ticket_id': 101, 'status': 4}, self.admin)[0], 400)  # déjà dans cet état
        self.api('/api/admin/tickets/status', 'POST', {'ticket_id': 101, 'status': 5}, self.admin); self.assertEqual(len(self.glpi.sol), 1)  # Résolu => solution GLPI
        ev = self.api('/api/admin/tickets/history?ticket_id=101', 'GET', None, self.admin)[1]['events']; self.assertEqual([(e['from_status'], e['to_status']) for e in ev], [(4, 5), (1, 4)])
    def test_ticket_detail_scope_and_private_followups(self):
        self.glpi.fu += [{'id': 1, 'items_id': 101, 'content': 'public', 'users_id': 'tech', 'date': '2026-11-11', 'is_private': 0}, {'id': 2, 'items_id': 101, 'content': 'note interne', 'users_id': 'tech', 'date': '2026-11-12', 'is_private': 1}]
        owner = self.user('owner', None, '5'); other = self.user('other', None, '9')
        self.assertEqual(self.api('/api/ticket/detail?id=101', 'GET', None, other)[0], 404)  # pas son ticket
        texts = [f['content'] for f in self.api('/api/ticket/detail?id=101', 'GET', None, owner)[1]['followups']]; self.assertEqual(texts, ['public'])
        self.assertEqual(len(self.api('/api/ticket/detail?id=101', 'GET', None, self.admin)[1]['followups']), 2)
    def test_followup_is_escaped_and_attributed(self):
        owner = self.user('owner', None, '5'); self.assertEqual(self.api('/api/ticket/followup', 'POST', {'ticket_id': 101, 'content': '<script>alert(1)</script>'}, owner)[0], 201)
        self.assertNotIn('<script>', self.glpi.fu[0]['content']); d = self.api('/api/ticket/detail?id=101', 'GET', None, owner)[1]['followups'][0]; self.assertEqual(d['author'], 'owner · portail')
        self.assertEqual(self.api('/api/ticket/followup', 'POST', {'ticket_id': 101, 'content': 'x'}, owner)[0], 400)
    def test_password_change(self):
        self.assertEqual(self.api('/api/auth/password', 'POST', {'current': 'faux', 'new': 'Another_password_123'}, self.admin)[0], 400)
        self.assertEqual(self.api('/api/auth/password', 'POST', {'current': 'A_secure_test_password!', 'new': 'court'}, self.admin)[0], 400)
        self.assertEqual(self.api('/api/auth/password', 'POST', {'current': 'A_secure_test_password!', 'new': 'Another_password_123'}, self.admin)[0], 200)
        self.assertEqual(self.api('/api/auth/login', 'POST', {'username': 'boss', 'password': 'A_secure_test_password!'}, '')[0], 401)
        self.assertEqual(self.api('/api/auth/login', 'POST', {'username': 'boss', 'password': 'Another_password_123'}, '')[0], 200)
    def test_csv_export_neutralises_formulas(self):
        self.item('STOCK-01', '=HYPERLINK("http://x")', 2); c, b, _ = self.api('/api/stock/export.csv?kind=stock', 'GET', None, self.admin)
        txt = b.decode('utf-8'); self.assertEqual(c, 200); self.assertIn("'=HYPERLINK", txt); self.assertTrue(txt.startswith('\ufeffStock;'))
        self.assertEqual(self.api('/api/stock/export.csv?kind=nope', 'GET', None, self.admin)[0], 400)
    def test_backup_creates_a_readable_copy(self):
        c, b, _ = self.api('/api/admin/backup', 'POST', {}, self.admin); self.assertEqual(c, 201)
        import sqlite3; con = sqlite3.connect(str(module.DB.parent / 'backups' / b['file'])); self.assertEqual(con.execute('select count(*) from users').fetchone()[0], 1); con.close()
        self.assertEqual(self.api('/api/admin/backup', 'POST', {}, self.user('mag', 'STOCK-01'))[0], 403)
    def test_assistant_status_change_is_a_proposal_for_admins_only(self):
        call = {'id': 'c1', 'type': 'function', 'function': {'name': 'propose_status_change', 'arguments': json.dumps({'ticket_id': 101, 'status': 4, 'comment': 'bloqué'})}}
        script = lambda: iter([{'content': None, 'tool_calls': [call]}, {'content': 'Je prépare le changement.'}])
        with patch('app.ai_chat', side_effect=script()):
            c, b, _ = self.api('/api/assistant/chat', 'POST', {'message': 'mets le ticket 101 en bloqué'}, self.admin)
        self.assertEqual(b['status_draft']['status'], 4); self.assertEqual(self.glpi.tickets[101]['status'], 1)  # rien modifié sans confirmation
        with patch('app.ai_chat', side_effect=script()):
            c, b, _ = self.api('/api/assistant/chat', 'POST', {'message': 'mets le ticket 101 en bloqué'}, self.user('simple', None))
        self.assertNotIn('status_draft', b)
    def test_agent_tools_cannot_cross_stocks(self):
        self.item('STOCK-01', 'Papier A4', 3); self.item('STOCK-02', 'Colle', 9)
        r = module.exec_tool('STOCK-02', 'get_my_stock', {}, {'id': 1, 'role': 'admin'}); self.assertEqual([i['name'] for i in r['items']], ['Colle'])
        self.assertIn('error', module.exec_tool('STOCK-02', 'get_all_stock', {}, {'id': 1, 'role': 'admin'}))  # outil réservé à l'agent ADMIN
        self.assertEqual(module.exec_tool('STOCK-02', 'propose_transfer', {'to_code': 'STOCK-02', 'item_name': 'Colle', 'quantity': 1}, None).get('error'), 'Invalid destination stock')

    # ---- v4: tickets enrichis, prévisions de stock, liste de commande ----
    def test_ticket_creation_forwards_type_urgency_category_and_place(self):
        c, b, _ = self.api('/api/tickets', 'POST', {'name': 'Projecteur HS', 'content': 'Ne s allume plus', 'type': '2', 'urgency': '4', 'category_id': '3', 'place': 'Labo 1'}, self.admin); self.assertEqual(c, 201, b)
        i = self.glpi.created[0]; self.assertEqual((i['type'], i['urgency'], i['itilcategories_id']), (2, 4, 3)); self.assertTrue(i['content'].startswith('Lieu : Labo 1'))
        self.api('/api/tickets', 'POST', {'name': 'Simple', 'content': 'sans options'}, self.admin); self.assertNotIn('urgency', self.glpi.created[1])  # rétrocompatible
    def test_ticket_creation_rejects_out_of_range_values(self):
        for bad in ({'urgency': '9'}, {'urgency': 'haute'}, {'type': '3'}, {'category_id': '0'}):
            self.assertEqual(self.api('/api/tickets', 'POST', {'name': 'Titre valide', 'content': 'contenu valide', **bad}, self.admin)[0], 400, bad)
        self.assertEqual(self.glpi.created, [])
    def test_ticket_options_lists_helpdesk_categories_only_and_degrades_gracefully(self):
        names = [c['name'] for c in self.api('/api/ticket/options', 'GET', None, self.admin)[1]['categories']]; self.assertEqual(names, ['Matériel > Imprimantes', 'Réseau'])  # catégorie interne masquée, tri alphabétique
        module._CAT.update(t=0.0, v=[]); module.clear_glpi_read_cache()
        with patch('app.glpi_request', side_effect=module.AppError(503, 'GLPI is unreachable')):
            c, b, _ = self.api('/api/ticket/options', 'GET', None, self.admin); self.assertEqual((c, b['categories']), (200, []))
    def _history(self, code, name, exits, first_days=20):
        with module.db() as c:
            c.execute("INSERT INTO stock_movements(user_id,stock_code,item_name,kind,qty,created_at) VALUES(1,?,?,'create',0,datetime('now',?))", (code, name, f'-{first_days} days'))
            for d, q in exits: c.execute("INSERT INTO stock_movements(user_id,stock_code,item_name,kind,qty,created_at) VALUES(1,?,?,'exit',?,datetime('now',?))", (code, name, q, f'-{d} days'))
    def test_insights_estimate_days_left_and_suggested_order(self):
        self.item('STOCK-01', 'Papier', 9); self.item('STOCK-01', 'Colle', 2); self.item('STOCK-01', 'Stylos', 100)
        self._history('STOCK-01', 'Papier', [(10, 10), (6, 10), (2, 10)])  # 30 sorties sur 20 jours = 1,5 / jour
        c, b, _ = self.api('/api/stock/insights', 'GET', None, self.admin); rows = {r['article']: r for r in b['rows']}
        p = rows['Papier']; self.assertEqual((p['priority'], p['days_left'], p['consumption_30d'], p['reliable']), ('critical', 6.0, 30, True)); self.assertEqual(p['suggested_order'], 41)  # ceil(1,5*30)+5-9
        k = rows['Colle']; self.assertEqual((k['priority'], k['days_left'], k['suggested_order']), ('soon', None, 8))  # sous le seuil, sans historique: viser 2 x seuil
        self.assertEqual((rows['Stylos']['priority'], rows['Stylos']['suggested_order']), ('ok', 0))
        self.assertEqual([r['article'] for r in b['rows']], ['Papier', 'Colle', 'Stylos']); self.assertEqual((b['summary']['critical'], b['summary']['soon'], b['summary']['to_order_units']), (1, 1, 49))
    def test_insights_flags_soon_when_under_two_weeks_even_above_the_threshold(self):
        self.item('STOCK-01', 'Encre', 15, 5); self._history('STOCK-01', 'Encre', [(10, 10), (6, 10), (2, 10)])  # 1,5 / jour, reste 10 jours, mais 15 > seuil 5
        r = self.api('/api/stock/insights?code=STOCK-01', 'GET', None, self.admin)[1]['rows'][0]; self.assertEqual((r['priority'], r['days_left']), ('soon', 10.0)); self.assertFalse(r['quantity'] <= r['threshold'])
    def test_insights_window_is_damped_for_a_young_stock(self):
        self.item('STOCK-01', 'Papier', 10); self._history('STOCK-01', 'Papier', [(0, 14)], first_days=1)  # 14 sorties le jour même ne doivent pas valoir 14 / jour
        r = self.api('/api/stock/insights?code=STOCK-01', 'GET', None, self.admin)[1]['rows'][0]; self.assertEqual(r['days_left'], 5.0); self.assertFalse(r['reliable'])  # 14 / 7 jours = 2 par jour
    def test_insights_scope_and_reorder_csv(self):
        self.item('STOCK-01', 'Papier', 9); self.item('STOCK-01', 'Stylos', 100); self.item('STOCK-02', 'Craie', 50); self._history('STOCK-01', 'Papier', [(10, 10), (6, 10), (2, 10)])
        ck = self.user('mag2', 'STOCK-02')
        self.assertEqual(self.api('/api/stock/insights?code=STOCK-01', 'GET', None, ck)[0], 403)
        self.assertEqual([r['stock'] for r in self.api('/api/stock/insights', 'GET', None, ck)[1]['rows']], ['STOCK-02'])
        c, body, _ = self.api('/api/stock/export.csv?kind=reorder', 'GET', None, self.admin); txt = body.decode('utf-8')
        self.assertEqual(c, 200); self.assertIn('Papier', txt); self.assertIn('Critique', txt); self.assertIn(';6,0;', txt); self.assertNotIn('Stylos', txt); self.assertNotIn('Craie', txt)  # seuls les articles à commander
        self.assertEqual(self.api('/api/stock/export.csv?kind=reorder&code=STOCK-01', 'GET', None, ck)[0], 403)
    def test_assistant_ticket_draft_keeps_a_valid_urgency_only(self):
        def call(u): return {'id': 'c', 'type': 'function', 'function': {'name': 'propose_ticket', 'arguments': json.dumps({'title': 'Wifi coupé', 'description': 'Plus de réseau en salle 3', 'urgency': u})}}
        for urg, expected in ((4, 4), (9, None)):
            with patch('app.ai_chat', side_effect=iter([{'content': None, 'tool_calls': [call(urg)]}, {'content': 'ok'}])):
                b = self.api('/api/assistant/chat', 'POST', {'message': 'wifi'}, self.admin)[1]
            self.assertEqual(b['ticket_draft'].get('urgency'), expected)

    # ---- v5: espace magasin (page dédiée par département) ----
    def test_magasin_page_is_served_with_security_headers(self):
        ck = self.user('magpage', 'STOCK-01').replace('fss_session=', 'fss_magasin_session=')
        c, h, body = self.raw('/magasin', headers={'HTTP_COOKIE': ck}); self.assertEqual(c, 200); self.assertIn(b'magasin.js', body)
        for k in ('Content-Security-Policy', 'X-Frame-Options', 'X-Content-Type-Options'): self.assertIn(k, h)
        self.assertEqual(self.raw('/magasin/', headers={'HTTP_COOKIE': ck})[0], 200); self.assertEqual(self.raw('/static/magasin.js')[0], 200)
        self.assertEqual(self.raw('/magasin')[0], 303)
        # A magasinier cookie is not an administration session.
        self.assertEqual(self.raw('/', headers={'HTTP_COOKIE': ck})[0], 200)
        # The legacy/admin cookie cannot enter the isolated magasinier UI.
        legacy = self.user('magpage2', 'STOCK-01')
        self.assertEqual(self.raw('/magasin', headers={'HTTP_COOKIE': legacy})[0], 303)
    def test_admin_and_magasinier_sessions_are_independent(self):
        mag = self.user('isolated_mag', 'STOCK-03').replace('fss_session=', 'fss_magasin_session=')
        # Keep both cookies in the browser: each portal reads only its own cookie.
        both = self.admin + '; ' + mag
        self.assertEqual(self.raw('/magasin', headers={'HTTP_COOKIE': both})[0], 200)
        self.assertEqual(self.raw('/', headers={'HTTP_COOKIE': both})[0], 200)
        # Logging out of the magasinier portal expires only its own cookie.
        env = {'PATH_INFO':'/api/auth/logout','REQUEST_METHOD':'POST','CONTENT_TYPE':'application/json','CONTENT_LENGTH':'2','wsgi.input':io.BytesIO(b'{}'),'HTTP_COOKIE':both,'HTTP_X_FSS_PORTAL':'magasin','REMOTE_ADDR':self.ip}; cap={}
        b''.join(module.app(env, lambda st, hs: cap.update(status=st, headers=dict(hs))))
        self.assertIn('fss_magasin_session=', cap['headers']['Set-Cookie'])

    def test_departments_are_listed_only_for_accounts_that_have_a_stock(self):
        ck = self.user('mag1', 'STOCK-01'); d = self.api('/api/stock/departments', 'GET', None, ck)[1]['departments']; self.assertEqual([x['code'] for x in d], ['STOCK-01'])
        nostock = self.user('simple', None); self.assertEqual(self.api('/api/stock/departments', 'GET', None, nostock)[0], 403)
    def test_stock_request_reaches_admin_and_the_target_department_only(self):
        ck = self.user('mag1', 'STOCK-01')
        c, b, _ = self.api('/api/stock/request', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 10, 'note': 'urgent'}, ck); self.assertEqual((c, b['sent_to']), (201, 2))
        for agent in ('ADMIN', 'STOCK-02'): self.assertTrue(any('10 × Papier A4' in m['body'] and m['from_code'] == 'STOCK-01' for m in self.api(f'/api/agents/inbox?agent={agent}', 'GET', None, self.admin)[1]['messages']), agent)
        self.assertEqual(self.api('/api/agents/inbox?agent=STOCK-03', 'GET', None, self.admin)[1]['messages'], [])  # les autres départements ne reçoivent rien
        self.assertEqual(self.api('/api/stock/request', 'POST', {'code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 1}, ck)[0], 403)  # pas au nom d'un autre département
        self.assertEqual(self.api('/api/stock/request', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-01', 'item_name': 'Papier A4', 'quantity': 1}, ck)[0], 400)
        self.assertEqual(self.api('/api/stock/request', 'POST', {'code': 'STOCK-01', 'item_name': 'Papier A4', 'quantity': 0}, ck)[0], 400)
    def test_storekeeper_can_offer_stock_only_from_his_own_department(self):
        self.item('STOCK-01', 'Papier A4', 40); self.item('STOCK-02', 'Papier A4', 5); ck = self.user('mag1', 'STOCK-01')
        c, b, _ = self.api('/api/transfers/propose', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 10}, ck); self.assertEqual((c, b['status']), (201, 'pending'))
        self.assertEqual(self.qty('STOCK-01', 'Papier A4'), 40)  # rien ne bouge avant la décision de l'administrateur
        self.assertEqual(self.api('/api/transfers/propose', 'POST', {'code': 'STOCK-02', 'to_code': 'STOCK-01', 'item_name': 'Papier A4', 'quantity': 1}, ck)[0], 403)
        self.assertEqual(self.api('/api/transfers/propose', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 999}, ck)[0], 400)
        self.assertEqual([(t['from_code'], t['to_code']) for t in self.api('/api/transfers', 'GET', None, ck)[1]['transfers']], [('STOCK-01', 'STOCK-02')])
        self.api('/api/admin/settings', 'POST', {'auto_max_qty': 10, 'auto_glpi_user_id': '2', 'round_interval_min': 0}, self.admin)
        c, b, _ = self.api('/api/transfers/propose', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 4}, ck); self.assertEqual(b['status'], 'approved'); self.assertEqual(self.qty('STOCK-01', 'Papier A4'), 36)


    def test_last_administrator_cannot_be_demoted(self):
        c, b, _ = self.api('/api/admin/users/update', 'POST', {'id': 1, 'role': 'user'}, self.admin)
        self.assertEqual(c, 400)
        with module.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0], 1)

    def test_concurrent_admin_deletions_cannot_remove_every_administrator(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        self.api('/api/admin/users', 'POST', {'username': 'second_admin', 'password': 'Second_secure_password_2026!', 'role': 'admin'}, self.admin)
        second = self.api('/api/auth/login', 'POST', {'username': 'second_admin', 'password': 'Second_secure_password_2026!'}, '')[2]
        gate = threading.Barrier(2)
        def remove(cookie, target_id):
            gate.wait()
            return self.api('/api/admin/users/delete', 'POST', {'id': target_id}, cookie)[0]
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda pair: remove(*pair), [(self.admin, 2), (second, 1)]))
        with module.db() as con:
            admins = con.execute("SELECT id FROM users WHERE role='admin'").fetchall()
        self.assertEqual(len(admins), 1, outcomes)
        self.assertIn(200, outcomes)
        self.assertTrue(all(code in (200, 400, 401) for code in outcomes), outcomes)
        remaining_id = admins[0]['id']
        remaining_cookie = self.admin if remaining_id == 1 else second
        # The only remaining admin cannot delete its own account.
        self.assertEqual(self.api('/api/admin/users/delete', 'POST', {'id': remaining_id}, remaining_cookie)[0], 400)
        with module.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0], 1)

    def test_password_reset_revokes_existing_sessions_immediately(self):
        old_cookie = self.user('reset_target', 'STOCK-01')
        target_id = self.api('/api/admin/users', 'GET', None, self.admin)[1]['users'][1]['id']
        c, _, _ = self.api('/api/admin/users/update', 'POST', {'id': target_id, 'password': 'New_store_password_2026!'}, self.admin)
        self.assertEqual(c, 200)
        self.assertEqual(self.api('/api/auth/me', 'GET', None, old_cookie)[0], 401)
        new_cookie = self.api('/api/auth/login', 'POST', {'username': 'reset_target', 'password': 'New_store_password_2026!'}, '')[2]
        self.assertEqual(self.api('/api/auth/me', 'GET', None, new_cookie)[0], 200)

    def test_magasinier_password_reset_revokes_the_magasin_session(self):
        self.user('mag_session_reset', 'STOCK-01')
        code, _, mag_cookie = self.api('/api/auth/magasin-login', 'POST', {'username': 'mag_session_reset', 'password': 'Magasin_password_12!'}, '')
        self.assertEqual(code, 200)
        users = self.api('/api/admin/users', 'GET', None, self.admin)[1]['users']
        target = next(u for u in users if u['username'] == 'mag_session_reset')
        self.assertEqual(self.api('/api/admin/users/update', 'POST', {'id': target['id'], 'password': 'New_store_password_2026!'}, self.admin)[0], 200)
        raw_cookie = mag_cookie
        env={'PATH_INFO':'/api/auth/me','REQUEST_METHOD':'GET','CONTENT_TYPE':'application/json','CONTENT_LENGTH':'0','wsgi.input':io.BytesIO(b''),'HTTP_COOKIE':raw_cookie,'HTTP_X_FSS_PORTAL':'magasin','REMOTE_ADDR':self.ip}; cap={}
        b''.join(module.app(env,lambda st,hs:cap.update(status=st,headers=dict(hs))))
        self.assertTrue(cap['status'].startswith('401'))

    def test_transfer_partial_glpi_failure_enters_manual_review_and_can_be_reconciled(self):
        self.item('STOCK-01', 'Papier A4', 20)
        self.item('STOCK-02', 'Papier A4', 0)
        magasin = self.user('saga_mag', 'STOCK-01')
        code, body, _ = self.api('/api/transfers/propose', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 4}, magasin)
        self.assertEqual((code, body['status']), (201, 'pending'))
        with patch.object(module, 'glpi_add_units', side_effect=module.AppError(503, 'simulated credit failure')):
            c, err, _ = self.api('/api/transfers/decide', 'POST', {'id': body['id'], 'decision': 'approve'}, self.admin)
        self.assertEqual(c, 502)
        transfers = self.api('/api/transfers', 'GET', None, self.admin)[1]['transfers']
        transfer = next(t for t in transfers if t['id'] == body['id'])
        self.assertEqual(transfer['status'], 'needs_review')
        self.assertEqual(transfer['execution_phase'], 'credit_started')
        self.assertIn('Vérification manuelle GLPI', transfer['note'])
        self.assertEqual(self.qty('STOCK-01', 'Papier A4'), 16)  # source debit happened
        self.assertEqual(self.qty('STOCK-02', 'Papier A4'), 0)   # destination credit did not
        store_view = self.api('/api/transfers', 'GET', None, magasin)[1]['transfers']
        store_transfer = next(t for t in store_view if t['id'] == body['id'])
        self.assertEqual(store_transfer['status'], 'needs_review')
        self.assertNotIn('last_error', store_transfer)
        self.assertNotIn('reconciliation_note', store_transfer)
        self.assertNotIn('simulated credit failure', store_transfer['note'])
        self.assertEqual(self.api('/api/transfers/reconcile', 'POST', {'id': body['id'], 'note': 'GLPI source and destination counts checked manually.'}, magasin)[0], 403)
        c, result, _ = self.api('/api/transfers/reconcile', 'POST', {'id': body['id'], 'note': 'GLPI source and destination counts checked manually; no duplicate retry.'}, self.admin)
        self.assertEqual((c, result['status']), (200, 'reconciled'))
        reconciled = next(t for t in self.api('/api/transfers', 'GET', None, self.admin)[1]['transfers'] if t['id'] == body['id'])
        self.assertEqual(reconciled['status'], 'reconciled')

    def test_startup_marks_interrupted_running_transfers_for_manual_review(self):
        with module.db() as con:
            con.execute("INSERT INTO transfers(from_code,to_code,item_name,qty,status,execution_phase) VALUES('STOCK-01','STOCK-02','Papier',3,'running','credit_started')")
            tid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
        module.init_db()
        with module.db() as con:
            row = dict(con.execute('SELECT status,execution_phase,last_error FROM transfers WHERE id=?',(tid,)).fetchone())
        self.assertEqual(row['status'], 'needs_review')
        self.assertEqual(row['execution_phase'], 'interrupted_credit_started')
        self.assertIn('Process restarted', row['last_error'])

    def test_transfer_failure_before_debit_is_failed_not_manual_review(self):
        self.item('STOCK-01', 'Papier A4', 5)
        self.item('STOCK-02', 'Papier A4', 0)
        magasin = self.user('pre_debit_mag', 'STOCK-01')
        _, body, _ = self.api('/api/transfers/propose', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 2}, magasin)
        with patch.object(module, 'glpi_paged', side_effect=module.AppError(503, 'simulated read outage')):
            c, _, _ = self.api('/api/transfers/decide', 'POST', {'id': body['id'], 'decision': 'approve'}, self.admin)
        transfer = next(t for t in self.api('/api/transfers', 'GET', None, self.admin)[1]['transfers'] if t['id'] == body['id'])
        self.assertEqual((c, transfer['status'], transfer['execution_phase']), (503, 'failed', 'preparing'))

    def test_boolean_values_are_rejected_for_stock_mutations_and_transfer_ids(self):
        item_id = self.item('STOCK-01', 'Validation paper', 10)
        cases = [
            ('/api/stock/items', {'code': 'STOCK-01', 'name': 'Boolean quantity', 'quantity': True, 'threshold': 2}),
            ('/api/stock/items', {'code': 'STOCK-01', 'name': 'Boolean threshold', 'quantity': 2, 'threshold': False}),
            ('/api/stock/items/update', {'code': 'STOCK-01', 'item_id': True, 'threshold': 3}),
            ('/api/stock/items/delete', {'code': 'STOCK-01', 'item_id': True}),
            ('/api/stock/entry', {'code': 'STOCK-01', 'item_id': item_id, 'quantity': True}),
            ('/api/stock/exit', {'code': 'STOCK-01', 'item_id': True, 'quantity': 1}),
        ]
        for path, payload in cases:
            self.assertEqual(self.api(path, 'POST', payload, self.admin)[0], 400, (path, payload))
        self.assertEqual(self.api('/api/transfers/decide', 'POST', {'id': True, 'decision': 'reject'}, self.admin)[0], 400)
        self.assertEqual(self.qty('STOCK-01', 'Validation paper'), 10)

    def test_self_password_change_revokes_session_and_requires_login_again(self):
        old_session = self.admin
        code, _, _ = self.api('/api/auth/password', 'POST', {'current': 'A_secure_test_password!', 'new': 'A_new_secure_password_2026!'}, old_session)
        self.assertEqual(code, 200)
        self.assertEqual(self.api('/api/auth/me', 'GET', None, old_session)[0], 401)
        new_session = self.api('/api/auth/login', 'POST', {'username': 'boss', 'password': 'A_new_secure_password_2026!'}, '')[2]
        self.assertEqual(self.api('/api/auth/me', 'GET', None, new_session)[0], 200)

    def test_readiness_requires_glpi_configuration_but_liveness_does_not(self):
        with patch.dict(os.environ, {'GLPI_BASE_URL': '', 'GLPI_APP_TOKEN': '', 'GLPI_USER_TOKEN': ''}):
            self.assertEqual(self.raw('/api/health')[0], 200)
            code, _, body = self.raw('/api/ready')
            self.assertEqual(code, 503)
            self.assertIn(b'degraded', body); self.assertNotIn(b'configuration_required', body)  # anonymous callers only get the verdict
            code, _, body = self.raw('/api/ready', headers={'HTTP_COOKIE': self.admin})
            self.assertIn(b'configuration_required', body)  # administrators get the details
        with patch.dict(os.environ, {'GLPI_BASE_URL': 'https://glpi.example', 'GLPI_APP_TOKEN': 'a', 'GLPI_USER_TOKEN': 'u'}):
            self.assertEqual(self.raw('/api/ready')[0], 200)  # checks configuration, not live reachability
        with patch.dict(os.environ, {'GLPI_BASE_URL': 'http://glpi.local', 'GLPI_APP_TOKEN': '', 'GLPI_USER_TOKEN': '', 'GLPI_USERNAME': 'glpi', 'GLPI_PASSWORD': 'glpi'}):
            self.assertEqual(self.raw('/api/ready')[0], 200)  # Basic auth counts as configured; no live probe

    def test_request_diagnostics_and_additional_browser_security_headers(self):
        code, headers, body = self.raw('/api/health')
        self.assertEqual(code, 200)
        self.assertRegex(headers.get('X-Request-ID', ''), r'^[0-9a-f]{16}$')
        self.assertRegex(headers.get('Server-Timing', ''), r'^app;dur=\d+\.\d+$')
        for name in ('Permissions-Policy', 'Cross-Origin-Opener-Policy', 'X-Permitted-Cross-Domain-Policies'):
            self.assertIn(name, headers)

    def test_manual_review_is_visible_in_stock_overview_totals(self):
        self.item('STOCK-01', 'Papier A4', 20)
        self.item('STOCK-02', 'Papier A4', 0)
        magasin = self.user('overview_saga_mag', 'STOCK-01')
        _, proposal, _ = self.api('/api/transfers/propose', 'POST', {'code': 'STOCK-01', 'to_code': 'STOCK-02', 'item_name': 'Papier A4', 'quantity': 2}, magasin)
        with patch.object(module, 'glpi_add_units', side_effect=module.AppError(503, 'simulated credit failure')):
            self.api('/api/transfers/decide', 'POST', {'id': proposal['id'], 'decision': 'approve'}, self.admin)
        overview = self.api('/api/stocks/overview', 'GET', None, self.admin)[1]
        by_code = {stock['code']: stock for stock in overview['stocks']}
        self.assertEqual(overview['totals']['review_transfers'], 1)
        self.assertEqual(by_code['STOCK-01']['transfers_review_out'], 1)
        self.assertEqual(by_code['STOCK-02']['transfers_review_in'], 1)

    def test_secret_key_placeholder_and_short_keys_are_refused(self):
        good = 'k3Jd8sLqPz1vW9xYb4Nc7TgHa2MeRu5QoXiFl6ZyVt0AwBnCs8DjEhGp'
        with patch.object(module, 'SECRET', good): self.assertIsNone(module.secret_error())
        for bad in ('', 'court', 'change-me-with-at-least-32-random-characters', 'my-example-secret-key-that-is-long-enough-123'):
            with patch.object(module, 'SECRET', bad): self.assertIsNotNone(module.secret_error(), bad); self.assertEqual(self.raw('/api/health')[0], 503, bad)

if __name__ == '__main__': unittest.main()
