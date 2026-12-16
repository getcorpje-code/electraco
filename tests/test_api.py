import os,tempfile,unittest,json,sys,sqlite3
from unittest.mock import patch
from pathlib import Path
TEST_DATA=tempfile.TemporaryDirectory();os.environ['ELECTRA_DATA_DIR']=TEST_DATA.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from fastapi.testclient import TestClient
PASS='Test-only-password-2026'
class PlatformTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  server.init()
  with server.conn() as c:
   for role in server.ROLES:server.create_user(c,('humanresources' if role=='HR' else role.lower()),role+' test',role,PASS)
 def setUp(self):
  with server.conn() as c:
   c.execute('UPDATE state SET version=0,data=? WHERE id=1',(json.dumps(server.initial_store()),));c.execute('DELETE FROM documents')
  self.client=TestClient(server.app);self.csrf='';self.order='SO-1048';self.login('Management')
 def tearDown(self):self.client.close()
 def login(self,role):
  r=self.client.post('/api/login',json={'username':('humanresources' if role=='HR' else role.lower()),'password':PASS});self.assertEqual(r.status_code,200,r.text);self.csrf=r.json()['csrf'];return r
 def state(self):
  r=self.client.get('/api/state',params={'order':self.order});self.assertEqual(r.status_code,200,r.text);return r.json()['state']
 def act(self,action,data=None,expected=200,version=None):
  v=self.state()['version'] if version is None else version
  r=self.client.post('/api/actions',json={'action':action,'data':data or {},'version':v,'order':self.order},headers={'X-CSRF-Token':self.csrf});self.assertEqual(r.status_code,expected,r.text);return r
 def make_remaining(self):
  self.act('output',{'qty':20});self.act('operation',{'operation':'finish','qty':20});self.act('operation',{'operation':'assemble','qty':20})
 def inspect(self,qty=20,decision='release',expected=200,**extra):
  return self.act('inspect',{'qty':qty,'decision':decision,'height':800,'width':600,'depth':250,'finish':True,'hardware':True,**extra},expected)
 def test_unauthenticated_access(self):
  with TestClient(server.app) as anon:
   for p in ['/api/state','/api/users','/api/documents','/api/backup','/api/audit','/api/orders']:self.assertEqual(anon.get(p).status_code,401,p)
 def test_csrf_and_origin(self):
  v=self.state()['version'];p={'action':'output','data':{'qty':1},'version':v}
  self.assertEqual(self.client.post('/api/actions',json=p).status_code,403)
  self.assertEqual(self.client.post('/api/actions',json=p,headers={'X-CSRF-Token':self.csrf,'Origin':'https://other.example'}).status_code,403)
 def test_operator_filters_and_authorization(self):
  self.login('Operator');s=self.state()
  for k in ['quote','records','invoiced','paid','deposit','payments','customer','price']:self.assertNotIn(k,s)
  self.act('payment',{'amount':1,'ref':'ATTEMPT'},403);self.act('record',{'kind':'employees'},403)
  self.assertEqual(self.client.get('/api/users').status_code,403)
  self.act('output',{'qty':1});self.assertEqual(self.state()['folded'],31)
 def test_role_specific_mutations(self):
  self.login('Sales');self.act('output',{'qty':1},403);self.act('quote',{'qty':55,'price':'250.25','cost':'8000'});self.act('quote-request');self.act('approve-quote',expected=403)
  self.login('Management');self.act('approve-quote');self.assertEqual(self.state()['quote']['status'],'Approved to send')
 def test_end_to_end_and_idempotency(self):
  self.make_remaining();self.inspect();self.act('dispatch',{'qty':20,'evidence':'Signed by receiving team'});self.act('invoice');self.act('invoice',expected=400)
  self.act('payment',{'amount':'8400','ref':'BANK-42'});self.act('payment',{'amount':'1','ref':'bank-42'},400)
  s=self.state();self.assertEqual((s['delivered'],s['released'],s['invoiced'],s['paid']),(50,50,1200000,840000));self.assertEqual(s['invoiced']-s['paid']-s['deposit'],0)
 def test_operation_sequence_and_quantity_validation(self):
  self.act('output',{'qty':21},400);self.act('output',{'qty':-1},400);self.act('output',{'qty':True},400);self.act('output',{'qty':'NaN'},400)
  self.act('operation',{'operation':'finish','qty':1},400);self.act('output',{'qty':4});self.act('operation',{'operation':'assemble','qty':4},400)
  self.assertEqual(self.state()['folded'],34)
 def test_pause_prevents_output(self):
  self.act('toggle-running');self.act('output',{'qty':1},400);self.act('toggle-running');self.act('output',{'qty':1})
 def test_inspection_measurements_and_hold(self):
  self.make_remaining();self.inspect(height=805,expected=400);self.inspect(finish=False,expected=400);self.inspect(decision='hold')
  self.act('dispatch',{'qty':1,'evidence':'receipt'},400)
  self.act('inspect-held',{'qty':20,'decision':'release','height':800,'width':600,'depth':250,'finish':True,'hardware':True});self.assertEqual(self.state()['held'],0)
 def test_stock_receipt_issue_and_duplicate_prevention(self):
  self.act('stock',{'movement':'issue','qty':1},400);self.act('stock',{'movement':'receive','qty':20});self.act('stock',{'movement':'receive','qty':1},400)
  self.act('stock',{'movement':'issue','qty':13},400);self.act('stock',{'movement':'issue','qty':12});self.assertEqual(self.state()['steel'],8)
 def test_optimistic_concurrency(self):
  old=self.state()['version'];self.act('output',{'qty':1});self.act('output',{'qty':1},409,version=old);self.assertEqual(self.state()['folded'],31)
 def test_receipt_values(self):
  for amount in ['0','-1','1.001','NaN','Infinity','4000']:self.act('payment',{'amount':amount,'ref':'R1'},400)
  self.act('payment',{'amount':1,'ref':'DEP-0088'},400)
 def test_persistent_records_and_escaping_payload(self):
  self.act('record',{'kind':'customers','name':'<img src=x onerror=alert(1)>','contact':'Buyer','email':'buyer@example.test','status':'Active'})
  with server.conn() as c:s=server.get_state(c)
  self.assertEqual(len(s['records']['customers']),2)
  self.login('HR');s=self.state();self.assertIn('employees',s['records']);self.assertNotIn('customers',s['records']);self.assertNotIn('invoiced',s)
 def test_new_order_release_and_isolation(self):
  r=self.client.post('/api/orders',json={'customer':'Second customer','qty':5,'price':'100','acceptance':'PO-CUSTOMER-02'},headers={'X-CSRF-Token':self.csrf});self.assertEqual(r.status_code,200,r.text)
  self.order=r.json()['id'];self.assertEqual(self.state()['ordered'],5);self.act('output',{'qty':1},400)
  self.act('release-order',{'note':'Approved drawing and ready material','verified':True});self.act('output',{'qty':5});self.act('output',{'qty':1},400)
  self.order='SO-1048';self.assertEqual(self.state()['folded'],30)
 def test_technical_change_preserves_current_work(self):
  self.act('change',{'revision':'C','reason':'Customer requested cutout'});self.act('approve-change',{'id':0});self.assertTrue(self.state()['technicalReleased']);self.assertEqual(self.state()['changes'][0]['status'],'Reviewed / implementation pending')
 def test_users_and_disable(self):
  p={'username':'temporary','name':'Temporary account','role':'Operator','password':PASS};r=self.client.post('/api/users',json=p,headers={'X-CSRF-Token':self.csrf});self.assertEqual(r.status_code,200,r.text)
  users=self.client.get('/api/users').json()['users'];target=next(x for x in users if x['username']=='temporary')
  r=self.client.post('/api/users/status',json={'id':target['id'],'active':False},headers={'X-CSRF-Token':self.csrf});self.assertEqual(r.status_code,200)
  self.assertEqual(self.client.post('/api/login',json={'username':'temporary','password':PASS}).status_code,401)
 def test_document_upload_download_and_permissions(self):
  content=b'%PDF-1.4\n%test';r=self.client.post('/api/documents',content=content,headers={'X-CSRF-Token':self.csrf,'X-Filename':'drawing.pdf','Content-Type':'application/pdf'});self.assertEqual(r.status_code,200,r.text);docid=r.json()['id']
  self.login('Operator');r=self.client.get('/api/documents/'+docid);self.assertEqual(r.content,content)
  self.assertEqual(self.client.post('/api/documents',content=content,headers={'X-CSRF-Token':self.csrf,'Content-Type':'application/pdf'}).status_code,403)
  self.login('Finance');self.assertEqual(self.client.get('/api/documents/'+docid).status_code,403)
 def test_backup_restore_and_audit(self):
  self.act('output',{'qty':2});r=self.client.get('/api/backup');self.assertEqual(r.status_code,200)
  path=Path(TEST_DATA.name)/'restore.sqlite3';path.write_bytes(r.content)
  with sqlite3.connect(path) as c:s=json.loads(c.execute('SELECT data FROM state WHERE id=1').fetchone()[0])
  self.assertEqual(s['orders']['SO-1048']['folded'],32);self.assertTrue(any(a['action']=='output' for a in self.client.get('/api/audit').json()['audit']))
 def test_default_blocks_embedding(self):
  with patch.dict(os.environ,{'ELECTRA_FRAME_ANCESTORS':"'none'"}):
   r=self.client.get('/');self.assertEqual(r.headers['x-frame-options'],'DENY');self.assertIn("frame-ancestors 'none'",r.headers['content-security-policy'])
 def test_preview_allows_only_configured_ancestors(self):
  with patch.dict(os.environ,{'ELECTRA_FRAME_ANCESTORS':"'self' https://chatgpt.com https://*.chatgpt.site"}):
   r=self.client.get('/');self.assertNotIn('x-frame-options',r.headers);self.assertIn("frame-ancestors 'self' https://chatgpt.com https://*.chatgpt.site;",r.headers['content-security-policy'])
  with patch.dict(os.environ,{'ELECTRA_FRAME_ANCESTORS':"https://example.test; script-src *"}):
   r=self.client.get('/');self.assertEqual(r.headers['x-frame-options'],'DENY')
 def test_partitioned_preview_session_cookie(self):
  with patch.dict(os.environ,{'ELECTRA_COOKIE_SAMESITE':'none','ELECTRA_PARTITIONED_COOKIE':'1'}):
   r=self.client.post('/api/login',json={'username':'management','password':PASS});self.assertEqual(r.status_code,200);cookie=r.headers['set-cookie'];self.assertIn('SameSite=none',cookie);self.assertIn('Secure',cookie);self.assertIn('HttpOnly',cookie);self.assertIn('Partitioned',cookie)
 def test_explicit_reverse_proxy_origin(self):
  with patch.dict(os.environ,{'ELECTRA_PUBLIC_ORIGIN':'https://company.example'}):
   r=self.client.post('/api/login',json={'username':'management','password':PASS},headers={'Origin':'https://company.example'});self.assertEqual(r.status_code,200)
   r=self.client.post('/api/login',json={'username':'management','password':PASS},headers={'Origin':'https://different.example'});self.assertEqual(r.status_code,403)
 def test_bad_json(self):
  r=self.client.post('/api/actions',content='not-json',headers={'X-CSRF-Token':self.csrf,'Content-Type':'application/json'});self.assertEqual(r.status_code,400)
 def add_account(self,name,role='Sales'):
  r=self.client.post('/api/users',json={'name':name,'username':name,'role':role,'password':PASS,'blank':True},headers={'X-CSRF-Token':self.csrf})
  self.assertEqual(r.status_code,200,r.text)
  uid=next(x['id'] for x in self.client.get('/api/users').json()['users'] if x['username']==name)
  return '/api/users/'+uid+'/permissions'
 def save_policy(self,url,grants,**options):
  p=self.client.get(url).json()['policy'];p.update(grants=grants,**options)
  r=self.client.post(url,json=p,headers={'X-CSRF-Token':self.csrf});self.assertEqual(r.status_code,200,r.text)
  return p
 def other_account(self,name):
  c=TestClient(server.app)
  r=c.post('/api/login',json={'username':name,'password':PASS});self.assertEqual(r.status_code,200)
  c.headers.update({'X-CSRF-Token':r.json()['csrf']});self.addCleanup(c.close)
  return c
 def test_custom_rights_and_revocation(self):
  url=self.add_account('limitedadmin','Management')
  c=self.other_account('limitedadmin')
  self.assertEqual(c.get('/api/orders').status_code,403)
  self.assertEqual(c.post(url,json={}).status_code,403)
  self.assertEqual(c.get('/api/backup').status_code,403)
  old=self.save_policy(url,['operator','output','documents','reports'])
  self.assertEqual(c.get('/api/me').status_code,401)
  self.assertEqual(self.client.post(url,json=old,headers={'X-CSRF-Token':self.csrf}).status_code,409)
  c=self.other_account('limitedadmin')
  self.assertEqual(c.get('/api/export').status_code,403)
  self.assertEqual(c.post('/api/actions',json={'version':0,'action':'output','data':{'qty':1}}).status_code,200)
  self.assertEqual(c.post('/api/actions',json={'version':1,'action':'invoice'}).status_code,403)
  self.save_policy(url,['operator','toggle-running','output'],scopes={'orders':'assigned'})
  c=self.other_account('limitedadmin');self.assertEqual(c.get('/api/orders').json()['orders'],[])
  self.assertNotIn('folded',c.get('/api/state').json()['state'])
  self.assertEqual(c.post('/api/actions',json={'version':1,'action':'output','data':{'qty':1}}).status_code,403)
  self.save_policy(url,['reports','export'],assigned=['orders:SO-1048'])
  c=self.other_account('limitedadmin');self.assertEqual(c.get('/api/export').status_code,200)
  self.assertNotIn('USD',c.get('/api/export').text)
  self.assertTrue(any(x['action']=='permissions' for x in self.client.get('/api/audit').json()['audit']))
 def test_restricted_records(self):
  url=self.add_account('ownrecords');self.save_policy(url,['crm','crm.create','crm.edit','crm.delete'],scopes={'customers':'own'},department='Sales')
  c=self.other_account('ownrecords')
  def read():return c.get('/api/state').json()['state']['records']['customers']
  self.assertFalse(read())
  def change(**extra):
   return c.post('/api/actions',json={'version':self.state()['version'],'action':'record','data':dict(kind='customers',name='New',contact='Team',status='Active',**extra)})
  self.assertEqual(change(id='CUS-001').status_code,403)
  self.assertEqual(change().status_code,200);self.assertEqual(len(read()),1)
  uid=read()[0]['id']
  url2=self.add_account('colleague')
  self.save_policy(url2,['crm'],scopes={'customers':'department'},department='Sales')
  peer=self.other_account('colleague');self.assertEqual(peer.get('/api/state').json()['state']['records']['customers'][0]['id'],uid)
  self.assertEqual(change(id=uid,delete=True).status_code,200);self.assertFalse(read())
 def test_protection_and_sensitive_fields(self):
  url=self.add_account('pricecheck','Management')
  self.save_policy(url,['orders','quotes','finance','prices','invoice','quote','settings','directory','deactivate'])
  c=self.other_account('pricecheck');s=c.get('/api/state').json()['state']
  self.assertIn('price',s);self.assertNotIn('cost',s['quote']);self.assertNotIn('payments',s)
  self.assertEqual(c.post('/api/actions',json={'action':'invoice','version':0}).status_code,403)
  self.assertEqual(c.get(url).status_code,403)
  uid=self.client.get('/api/me').json()['user']['id']
  self.assertEqual(c.post('/api/users/status',json={'id':uid,'active':False}).status_code,403)
  self.assertEqual(c.post('/api/users/'+uid+'/profile',json={'password':PASS}).status_code,403)
  d=self.client.get(url).json()['policy'];d['grants']=['unknown-access']
  self.assertEqual(self.client.post(url,json=d,headers={'X-CSRF-Token':self.csrf}).status_code,400)

if __name__=='__main__':unittest.main()
