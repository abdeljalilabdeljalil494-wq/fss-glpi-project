import io, json, os, tempfile, unittest
from unittest.mock import patch
os.environ['APP_ENV_FILE']='/nonexistent.env'
os.environ['APP_SECRET_KEY']='x'*48
from app import app, DB, init_db

class ApiTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.old=DB
  import app as module; module.DB=__import__('pathlib').Path(self.tmp.name)/'t.sqlite3'; init_db()
 def tearDown(self):
  import app as module; module.DB=self.old; self.tmp.cleanup()
 def request(self,path,method='GET',data=None,cookie=''):
  raw=json.dumps(data or {}).encode(); environ={'PATH_INFO':path,'REQUEST_METHOD':method,'CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(raw)),'wsgi.input':io.BytesIO(raw),'HTTP_COOKIE':cookie,'CONTENT_TYPE':'application/json'}; captured={}
  def start(status,headers):captured.update(status=status,headers=dict(headers))
  body=b''.join(app(environ,start)); return captured,body
 def test_glpi_mutation_requests_are_serialized_by_the_process_lock(self):
  import threading, time
  from concurrent.futures import ThreadPoolExecutor
  import app as module
  state={'active':0,'maximum':0}; guard=threading.Lock()
  def fake_impl(method,path,payload=None):
   with guard:
    state['active']+=1; state['maximum']=max(state['maximum'],state['active'])
   time.sleep(.015)
   with guard: state['active']-=1
   return {'ok':True}
  with patch.object(module,'_glpi_request_impl',side_effect=fake_impl):
   with ThreadPoolExecutor(max_workers=8) as pool:
    results=list(pool.map(lambda i:module.glpi_request('POST',f'/test/{i}',{}),range(8)))
  self.assertEqual(len(results),8); self.assertEqual(state['maximum'],1)
 def test_health_explicitly_reports_unconfigured_integrations(self):
  # integration details are an operator opt-in for anonymous callers (administrators always see them, see test_security_fixes)
  with patch.dict(os.environ,{},clear=True): os.environ['APP_SECRET_KEY']='x'*48; os.environ['HEALTH_DETAILS_PUBLIC']='true'; r,b=self.request('/api/health')
  self.assertTrue(json.loads(b)['database']=='ok'); self.assertEqual(json.loads(b)['glpi'],'configuration_required')
 def test_ticket_endpoint_requires_login(self):
  r,b=self.request('/api/tickets'); self.assertTrue(r['status'].startswith('401'))
 def test_initial_setup_disabled_by_default(self):
  with patch.dict(os.environ,{'APP_SECRET_KEY':'x'*48},clear=True): r,b=self.request('/api/auth/setup','POST',{'username':'admin1','password':'A_secure_test_password!'}); self.assertTrue(r['status'].startswith('403'))
 def test_setup_then_me(self):
  with patch.dict(os.environ,{'APP_SECRET_KEY':'x'*48,'ALLOW_ADMIN_SETUP':'true'}):
   r,b=self.request('/api/auth/setup','POST',{'username':'testadmin','password':'A_secure_test_password!'}); self.assertTrue(r['status'].startswith('201')); cookie=r['headers']['Set-Cookie'].split(';',1)[0]
   r,b=self.request('/api/auth/me',cookie=cookie); self.assertEqual(json.loads(b)['user']['role'],'admin')
 def test_ticket_creation_validates_and_requires_linked_identity(self):
  with patch.dict(os.environ,{'APP_SECRET_KEY':'x'*48,'ALLOW_ADMIN_SETUP':'true'}):
   r,b=self.request('/api/auth/setup','POST',{'username':'testadmin','password':'A_secure_test_password!'}); cookie=r['headers']['Set-Cookie'].split(';',1)[0]
   r,b=self.request('/api/tickets','POST',{'name':'Test ticket','content':'Description valid'},cookie); self.assertTrue(r['status'].startswith('403'))
 def test_invalid_json_is_rejected(self):
  raw=b'{bad'; environ={'PATH_INFO':'/api/auth/login','REQUEST_METHOD':'POST','CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(raw)),'wsgi.input':io.BytesIO(raw),'HTTP_COOKIE':''}; captured={}
  r=b''.join(app(environ,lambda s,h:captured.update(status=s))); self.assertTrue(captured['status'].startswith('400'))
 def test_stock_entities_are_seven_and_unconfigured_by_default(self):
  with patch.dict(os.environ,{'APP_SECRET_KEY':'x'*48,'ALLOW_ADMIN_SETUP':'true'}):
   r,b=self.request('/api/auth/setup','POST',{'username':'testadmin','password':'A_secure_test_password!'}); cookie=r['headers']['Set-Cookie'].split(';',1)[0]
   r,b=self.request('/api/stocks/entities',cookie=cookie); entities=json.loads(b)['entities']
   self.assertEqual([e['code'] for e in entities],[f'STOCK-{i:02d}' for i in range(1,8)])
   self.assertTrue(all(not e['mapped'] for e in entities))
 def test_stock_endpoint_fails_closed_without_real_stock_adapter(self):
  with patch.dict(os.environ,{'APP_SECRET_KEY':'x'*48,'ALLOW_ADMIN_SETUP':'true'}):
   r,b=self.request('/api/auth/setup','POST',{'username':'testadmin','password':'A_secure_test_password!'}); cookie=r['headers']['Set-Cookie'].split(';',1)[0]
   r,b=self.request('/api/stocks','GET',cookie=cookie); self.assertTrue(r['status'].startswith('503')); self.assertIn('GLPI stock module',json.loads(b)['error'])
 def test_nonadmin_sees_only_assigned_stock_entity(self):
  with patch.dict(os.environ,{'APP_SECRET_KEY':'x'*48,'ALLOW_ADMIN_SETUP':'true'}):
   r,b=self.request('/api/auth/setup','POST',{'username':'testadmin','password':'A_secure_test_password!'}); admin=r['headers']['Set-Cookie'].split(';',1)[0]
   r,b=self.request('/api/admin/users','POST',{'username':'store02','password':'Store_account_password!','role':'user','stock_entity_code':'STOCK-02'},admin); self.assertTrue(r['status'].startswith('201'))
   r,b=self.request('/api/auth/login','POST',{'username':'store02','password':'Store_account_password!'}); local=r['headers']['Set-Cookie'].split(';',1)[0]
   r,b=self.request('/api/stocks/entities',cookie=local); entities=json.loads(b)['entities']; self.assertEqual([x['code'] for x in entities],['STOCK-02'])
   r,b=self.request('/api/admin/entities','GET',cookie=local); self.assertTrue(r['status'].startswith('403'))
 def test_stock_entity_map_is_admin_only_and_validated(self):
  with patch.dict(os.environ,{'APP_SECRET_KEY':'x'*48,'ALLOW_ADMIN_SETUP':'true'}):
   r,b=self.request('/api/auth/setup','POST',{'username':'testadmin','password':'A_secure_test_password!'}); cookie=r['headers']['Set-Cookie'].split(';',1)[0]
   r,b=self.request('/api/admin/entities','POST',{'code':'STOCK-01','name':'Site de test','glpi_entity_id':17},cookie); self.assertTrue(r['status'].startswith('200'))
   r,b=self.request('/api/admin/entities','POST',{'code':'STOCK-08','name':'Invalid','glpi_entity_id':99},cookie); self.assertTrue(r['status'].startswith('400'))
   r,b=self.request('/api/admin/entities','GET',cookie=cookie); self.assertEqual(json.loads(b)['entities'][0]['glpi_entity_id'],17)
 def test_glpi_session_is_reused_across_requests(self):
  import app as module
  from app import glpi_request
  class FakeResponse:
   def __init__(self,data): self.data=json.dumps(data).encode()
   def __enter__(self): return self
   def __exit__(self,*a): pass
   def read(self, n=-1): return self.data if n < 0 else self.data[:n]
  module._GLPI_SESSION.update(token=None,expires_at=0.0,fingerprint=None)
  replies=[FakeResponse({'session_token':'session-123'}),FakeResponse({'totalcount':0,'data':[]}),FakeResponse({'ok':True})]
  with patch.dict(os.environ,{'GLPI_BASE_URL':'https://glpi.example','GLPI_APP_TOKEN':'app','GLPI_USER_TOKEN':'user'}), patch('app.urllib.request.urlopen',side_effect=replies) as mocked:
   result=glpi_request('GET','/search/Ticket?range=0-49')
   second=glpi_request('GET','/getFullSession')
  self.assertEqual(result['totalcount'],0); self.assertEqual(second['ok'],True)
  self.assertEqual(mocked.call_count,3)  # one initSession + two API calls, no kill/init churn
  self.assertEqual(mocked.call_args_list[0].args[0].full_url,'https://glpi.example/apirest.php/initSession')
  self.assertIn('session-token', {k.lower() for k in mocked.call_args_list[1].args[0].headers})
  self.assertIn('session-token', {k.lower() for k in mocked.call_args_list[2].args[0].headers})
  module._GLPI_SESSION.update(token=None,expires_at=0.0,fingerprint=None)
 def test_groq_openai_compatible_chat_request_supports_function_tools(self):
  import app as module
  class FakeResponse:
   def __enter__(self): return self
   def __exit__(self,*a): pass
   def read(self,n=-1): return json.dumps({'choices':[{'message':{'role':'assistant','content':'OK','tool_calls':[]}}]}).encode()[:n if n>=0 else None]
  with patch.dict(os.environ,{'AI_BASE_URL':'https://api.groq.com/openai/v1','AI_API_KEY':'test-groq-key','AI_MODEL':'openai/gpt-oss-20b'}), patch('app.urllib.request.urlopen',return_value=FakeResponse()) as mocked:
   result=module.ai_chat([{'role':'user','content':'Test'}],module.TOOLS_STOCK,True)
  req=mocked.call_args.args[0]
  payload=json.loads(req.data)
  self.assertEqual(result['content'],'OK')
  self.assertEqual(req.full_url,'https://api.groq.com/openai/v1/chat/completions')
  self.assertEqual(req.headers['Authorization'],'Bearer test-groq-key')
  self.assertEqual(payload['model'],'openai/gpt-oss-20b')
  self.assertEqual(payload['tool_choice'],'auto')
  self.assertTrue(payload['tools'])

 def test_glpi_basic_auth_works_without_user_or_app_token(self):
  import app as module
  from app import glpi_request
  class FakeResponse:
   def __init__(self,data): self.data=json.dumps(data).encode()
   def __enter__(self): return self
   def __exit__(self,*a): pass
   def read(self,n=-1): return self.data if n<0 else self.data[:n]
  module._GLPI_SESSION.update(token=None,expires_at=0.0,fingerprint=None)
  replies=[FakeResponse({'session_token':'basic-session'}),FakeResponse({'glpiID':1,'glpiactiveprofile':{'name':'Super-Admin'}})]
  with patch.dict(os.environ,{'GLPI_BASE_URL':'http://glpi.local','GLPI_ALLOW_HTTP':'true','GLPI_APP_TOKEN':'','GLPI_USER_TOKEN':'','GLPI_USERNAME':'glpi','GLPI_PASSWORD':'glpi'}), patch('app.urllib.request.urlopen',side_effect=replies) as mocked:
   self.assertEqual(glpi_request('GET','/getFullSession')['glpiID'],1)
  init_headers=mocked.call_args_list[0].args[0].headers
  self.assertEqual(init_headers['Authorization'],'Basic Z2xwaTpnbHBp')
  self.assertNotIn('App-token',init_headers)
  api_headers=mocked.call_args_list[1].args[0].headers
  self.assertEqual(api_headers['Session-token'],'basic-session')
  self.assertNotIn('App-token',api_headers)
  module._GLPI_SESSION.update(token=None,expires_at=0.0,fingerprint=None)

 def test_glpi_paged_caches_short_lived_read_snapshots(self):
  import app as module
  module.clear_glpi_read_cache()
  with patch('app.glpi_request',return_value=[{'id':1}]) as mocked:
   self.assertEqual(module.glpi_paged('/ConsumableItem'),[{'id':1}])
   self.assertEqual(module.glpi_paged('/ConsumableItem'),[{'id':1}])
   self.assertEqual(module.glpi_paged('/ConsumableItem',force_refresh=True),[{'id':1}])
  self.assertEqual(mocked.call_count,2)
  module.clear_glpi_read_cache()
 def test_glpi_session_expiry_is_refreshed_once(self):
  import app as module, urllib.error
  from app import glpi_request
  class FakeResponse:
   def __init__(self,data): self.data=json.dumps(data).encode()
   def __enter__(self): return self
   def __exit__(self,*a): pass
   def read(self, n=-1): return self.data if n < 0 else self.data[:n]
  module._GLPI_SESSION.update(token=None,expires_at=0.0,fingerprint=None)
  expired=urllib.error.HTTPError('https://glpi.example/apirest.php/getFullSession',401,'Expired',{},io.BytesIO(b'expired'))
  replies=[FakeResponse({'session_token':'old-token'}),expired,FakeResponse({'session_token':'new-token'}),FakeResponse({'ok':True})]
  with patch.dict(os.environ,{'GLPI_BASE_URL':'https://glpi.example','GLPI_APP_TOKEN':'app','GLPI_USER_TOKEN':'user'}), patch('app.urllib.request.urlopen',side_effect=replies) as mocked:
   result=glpi_request('GET','/getFullSession')
  self.assertEqual(result,{'ok':True}); self.assertEqual(mocked.call_count,4)
  self.assertEqual(mocked.call_args_list[-1].args[0].headers['Session-token'],'new-token')
  module._GLPI_SESSION.update(token=None,expires_at=0.0,fingerprint=None)
 def test_sqlite_wal_and_hot_path_indexes_are_enabled(self):
  import app as module
  with module.db() as c:
   self.assertEqual(c.execute('PRAGMA journal_mode').fetchone()[0].lower(),'wal')
   names={r['name'] for r in c.execute("SELECT name FROM sqlite_master WHERE type='index'")}
  self.assertIn('idx_stock_movements_stock_created',names)
  self.assertIn('idx_transfers_from_id',names)
 def test_stock_aggregation_handles_multiple_entities_in_one_pass(self):
  import app as module
  items=[{'id':1,'name':'Papier','entities_id':10,'alarm_threshold':2}, {'id':2,'name':'Cahier','entities_id':20,'alarm_threshold':1}]
  cons=[{'id':1,'entities_id':10,'consumableitems_id':1,'date_out':None}, {'id':2,'entities_id':10,'consumableitems_id':1,'date_out':None}, {'id':3,'entities_id':20,'consumableitems_id':2,'date_out':'2026-12-01'}]
  stocks=module.glpi_stock_many({'STOCK-01':10,'STOCK-02':20},items,cons)
  self.assertEqual(stocks['STOCK-01'][0]['quantity'],2)
  self.assertTrue(stocks['STOCK-01'][0]['low'])
  self.assertEqual(stocks['STOCK-02'][0]['quantity'],0)
  self.assertTrue(stocks['STOCK-02'][0]['low'])
 def test_database_initialization_is_not_repeated_per_request(self):
  import app as module
  with patch('app.init_db', wraps=module.init_db) as migration:
   self.request('/api/health')
   self.request('/api/health')
  migration.assert_not_called()
 def test_concurrent_health_requests_remain_stable_with_sqlite_wal(self):
  from concurrent.futures import ThreadPoolExecutor
  def one(_): return self.request('/api/health')[0]['status']
  with ThreadPoolExecutor(max_workers=12) as pool:
   statuses=list(pool.map(one,range(36)))
  self.assertTrue(all(status.startswith('200') for status in statuses))
if __name__=='__main__': unittest.main()
