"""Electraco operational ERP pilot. Start: python server.py --bootstrap; python server.py."""
import argparse,base64,copy,hashlib,hmac,json,math,os,re,secrets,sqlite3,tempfile,time
from datetime import datetime,timezone
from decimal import Decimal,InvalidOperation
from pathlib import Path
import access as acl
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
ROOT=Path(__file__).parent
DATA=Path(os.environ.get('ELECTRA_DATA_DIR',str(ROOT/'data'))).resolve();DATA.mkdir(parents=True,exist_ok=True);os.chmod(DATA,0o700)
DB=DATA/'electraco.sqlite3'
ROLES=['Management','Sales','Engineering','Planner','Warehouse','Quality','Operator','Finance','HR']
RULES={
'quote':{'Management','Sales'},'quote-request':{'Management','Sales'},'approve-quote':{'Management'},
'output':{'Management','Planner','Operator'},'toggle-running':{'Management','Planner','Operator'},
'operation':{'Management','Planner'},'inspect':{'Management','Quality'},'inspect-held':{'Management','Quality'},
'dispatch':{'Management','Warehouse','Planner'},'invoice':{'Management','Finance'},'payment':{'Management','Finance'},
'stock':{'Management','Warehouse'},'publish':{'Management','Planner'},'schedule':{'Management','Planner'},
'service-machine':{'Management','Planner'},'change':{'Management','Engineering'},'approve-change':{'Management'},'problem':set(ROLES),'release-order':{'Management','Engineering'}}
SCHEMAS={
 'tasks':(['name','owner','due','status'],{'status':['Open','In progress','Done']}),
 'customers':(['name','contact','email','status'],{'status':['Active','Inactive']}),
 'opportunities':(['name','customer','value','status'],{'status':['Qualification','Quotation','Negotiation','Won','Lost']}),
 'employees':(['name','team','shift','status'],{'status':['Present','Leave','Absent','Unconfirmed']}),
 'campaigns':(['name','channel','owner','status'],{'status':['Draft','Active','Completed']}),
 'cases':(['name','customer','owner','status'],{'status':['Open','Investigating','Resolved','Closed']}),
 'maintenance':(['name','machine','owner','status'],{'status':['Scheduled','In repair','Completed']})}
RECORD_ROLES={'tasks':set(ROLES)-{'Operator'},'customers':{'Management','Sales'},'opportunities':{'Management','Sales'},'employees':{'Management','HR'},'campaigns':{'Management','Sales'},'cases':{'Management','Sales'},'maintenance':{'Management','Planner'}}
DOC_ROLES={'Management','Engineering','Planner','Quality','Operator'}
def now():return datetime.now(timezone.utc).isoformat()
def conn():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');return c

SHARED=['steel','received','issued','machineReady','published','schedule']
def initial_store():
 seed=json.loads((ROOT/'seed.json').read_text());records=seed.pop('records');shared={k:seed.pop(k) for k in SHARED};seed.update(orderRef='SO-1048',customer='Cedar Systems',due='24 Jun / sample commitment',technicalReleased=True,acceptance='QT-2084 R03 / accepted')
 return {'version':0,'orders':{'SO-1048':seed},'records':records,'shared':shared}
def init():
 with conn() as c:
  c.executescript('''PRAGMA journal_mode=WAL;
 CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,username TEXT UNIQUE COLLATE NOCASE NOT NULL,name TEXT NOT NULL,role TEXT NOT NULL,salt TEXT NOT NULL,password TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,account_type TEXT NOT NULL DEFAULT 'employee');
 CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),csrf TEXT NOT NULL,expires REAL NOT NULL);
 CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL,data TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at TEXT NOT NULL,user_id TEXT,action TEXT NOT NULL,detail TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,name TEXT NOT NULL,mime TEXT NOT NULL,path TEXT NOT NULL,order_ref TEXT NOT NULL,created_at TEXT NOT NULL,created_by TEXT NOT NULL);
 ''')
  if 'policy' not in [r[1] for r in c.execute('PRAGMA table_info(users)')]:
   c.execute("ALTER TABLE users ADD COLUMN policy TEXT NOT NULL DEFAULT ''")
  if 'account_type' not in [r[1] for r in c.execute('PRAGMA table_info(users)')]:
   c.execute("ALTER TABLE users ADD COLUMN account_type TEXT NOT NULL DEFAULT 'employee'")
   c.execute("UPDATE users SET account_type='superadmin' WHERE username='admin' AND role='Management'")
  if not c.execute('SELECT 1 FROM state WHERE id=1').fetchone():
   seed=initial_store();c.execute('INSERT INTO state VALUES(1,0,?)',(json.dumps(seed),))
 with conn() as c:
  previous=json.loads(c.execute('SELECT data FROM state WHERE id=1').fetchone()['data'])
  # Upgrade legacy operation counters without changing completed quantities or audit history.
  for order in previous.get('orders', {'single':previous}).values():
   if 'welded' in order:order.setdefault('folded',order.pop('welded'))
  for job in previous.get('shared',previous).get('schedule',[]):
   if job.get('centre') in ('Welding','Forming'):job['centre']='Folding'
  c.execute('UPDATE state SET data=? WHERE id=1',(json.dumps(previous),))
  if 'orders' not in previous:
   migrated=initial_store();migrated['orders']['SO-1048'].update({k:v for k,v in previous.items() if k not in SHARED+['records','version']});migrated['records']=previous['records'];migrated['shared'].update({k:previous[k] for k in SHARED});migrated['version']=previous['version'];c.execute('UPDATE state SET data=? WHERE id=1',(json.dumps(migrated),))
 os.chmod(DB,0o600)
def password_hash(password,salt):return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000).hex()
def create_user(c,username,name,role,password,account_type=None):
 if not re.fullmatch(r'[A-Za-z0-9_.-]{3,64}',username):raise ValueError('Username must be 3–64 letters, numbers, dots, dashes or underscores.')
 if role not in ROLES:raise ValueError('Invalid role.')
 if not name.strip() or len(name)>120:raise ValueError('Display name is required and must be under 120 characters.')
 if len(password)<5 or len(password)>256:raise ValueError('Password must be 5–256 characters.')
 salt=secrets.token_hex(16)
 try:c.execute('INSERT INTO users(id,username,name,role,salt,password,active,account_type) VALUES(?,?,?,?,?,?,1,?)',(secrets.token_hex(16),username,name,role,salt,password_hash(password,salt),account_type or ('superadmin' if role=='Management' else 'employee')))
 except sqlite3.IntegrityError:raise ValueError('Username already exists.')
def bootstrap(path):
 init()
 with conn() as c:
  if c.execute('SELECT 1 FROM users').fetchone():raise SystemExit('Users already exist; bootstrap does not replace them.')
  lines=['ELECTRACO LOCAL ACCOUNTS — keep private; never commit this file.','']
  for role in ROLES:
   username='admin' if role=='Management' else ('humanresources' if role=='HR' else role.lower());password=secrets.token_urlsafe(18)
   create_user(c,username,role+' user',role,password);lines.append(f'{role}: username={username} password={password}')
 path=Path(path);fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w') as f:f.write('\n'.join(lines)+'\n')
 print('Local account credentials saved to',path)

def positive_int(value,label,maximum=100000):
 if isinstance(value,bool):raise ValueError(label+' must be a positive whole number.')
 try:d=Decimal(str(value))
 except InvalidOperation:raise ValueError(label+' must be a positive whole number.')
 if not d.is_finite() or d!=d.to_integral_value() or d<1 or d>maximum:raise ValueError(f'{label} must be a whole number from 1 to {maximum}.')
 return int(d)
def cents(value):
 try:d=Decimal(str(value))
 except InvalidOperation:raise ValueError('Amount must be a valid number.')
 if not d.is_finite() or d<=0 or d>10000000 or d*100!=(d*100).to_integral_value():raise ValueError('Amount must be positive with at most two decimal places.')
 return int(d*100)
def text(d,key,label=None,limit=2000):
 v=d.get(key,'')
 if not isinstance(v,str) or not v.strip() or len(v)>limit:raise ValueError((label or key)+' is required and must be under '+str(limit)+' characters.')
 return v.strip()
def event(s,user,action,detail,extra=None):
 e={'kind':action,'text':detail,'at':now(),'actor':user['name'],'orderRef':s.get('orderRef','SO-1048')};e.update(extra or {});s['events'].append(e)

def apply(s,action,d,user):
 if action=='record':
  kind=d.get('kind');defs=SCHEMAS.get(kind)
  if not defs:raise ValueError('Unknown record type.')
  module=acl.RECORDS[kind]
  verb='delete' if d.get('delete') else 'edit' if d.get('id') else 'create'
  acl.require(user,module+'.'+verb)
  if verb!='create':
   row=next((r for r in s['records'][kind] if r['id']==d.get('id')),None)
   acl.ensure(row is not None and acl.visible(user,kind,row))
   if verb=='delete':
    s['records'][kind].remove(row)
    return kind+' removed: '+row['id']
 elif action in RULES:
  acl.require(user,'stock-move' if action=='stock' else action)
  if action not in ('stock','service-machine'):acl.ensure(acl.order_access(user,s))
  if action=='service-machine':acl.ensure(acl.visible(user,'maintenance',s['records']['maintenance'][0]))
 else:raise PermissionError('Unknown action.')
 detail='Saved'
 if action=='quote':
  qty=positive_int(d.get('qty'),'Quantity');price=cents(d.get('price'));cost=d.get('cost')
  try:cost=Decimal(str(cost))
  except InvalidOperation:raise ValueError('Estimated cost must be a valid number.')
  if not cost.is_finite() or cost<0 or cost>100000000:raise ValueError('Estimated cost must be zero or positive.')
  s['quote']={'qty':qty,'price':price/100,'cost':float(cost),'status':'Draft'};detail='Quotation amendment saved; accepted order unchanged'
 elif action=='release-order':
  note=text(d,'note','Release evidence')
  if d.get('verified') is not True:raise ValueError('Confirm drawing, specification and material readiness before release.')
  s['technicalReleased']=True;detail='Engineering released order: '+note
 elif action=='quote-request':
  if s['quote']['status']!='Draft':raise ValueError('Only a draft can be submitted.')
  s['quote']['status']='Pending approval';detail='Quotation submitted for approval'
 elif action=='approve-quote':
  if s['quote']['status']!='Pending approval':raise ValueError('No pending quotation.')
  s['quote']['status']='Approved to send';detail='Quotation approved to send'
 elif action=='output':
  if not s.get('technicalReleased',True):raise ValueError('Engineering must release this order first.')
  if not s['running']:raise ValueError('Resume the operation before recording output.')
  n=positive_int(d.get('qty'),'Good units',s['ordered']-s['folded']);s['folded']+=n;detail=f'{n} good units recorded in folding'
 elif action=='operation':
  op=d.get('operation')
  if not s.get('technicalReleased',True):raise ValueError('Engineering must release this order first.')
  if op not in ('finish','assemble'):raise ValueError('Invalid operation.')
  source,target=('folded','finished') if op=='finish' else ('finished','assembled')
  n=positive_int(d.get('qty'),'Completed quantity',s[source]-s[target]);s[target]+=n;detail=f'{n} units completed in {op}'
 elif action in ('inspect','inspect-held'):
  ready=s['held'] if action=='inspect-held' else s['assembled']-s['released']-s['held'];n=positive_int(d.get('qty'),'Inspected quantity',ready)
  if d.get('decision')=='release':
   for k,expected in [('height',800),('width',600),('depth',250)]:
    try:measure=Decimal(str(d.get(k)))
    except InvalidOperation:raise ValueError('Measurement is required.')
    if not measure.is_finite() or abs(measure-expected)>1:raise ValueError('Measurement outside sample tolerance; hold the batch.')
   if d.get('finish') is not True or d.get('hardware') is not True:raise ValueError('Finish and hardware checks must pass.')
   s['released']+=n
   if action=='inspect-held':s['held']-=n
   detail=f'{n} units released after inspection'
  elif d.get('decision')=='hold' and action=='inspect':s['held']+=n;detail=f'{n} units placed on quality hold'
  else:raise ValueError('Invalid inspection decision.')
 elif action=='dispatch':
  n=positive_int(d.get('qty'),'Dispatch quantity',s['released']-s['delivered']);evidence=text(d,'evidence','Recipient / receipt evidence');s['delivered']+=n
  detail=f'{n} units dispatched to Cedar Systems';ref='DN-'+str(313+sum(e['kind']=='dispatch' for e in s['events'])).zfill(4)
  event(s,user,action,detail,{'qty':n,'ref':ref,'note':evidence});return detail
 elif action=='invoice':
  n=s['delivered']*s['price']-s['invoiced']
  if n<=0:raise ValueError('No delivered quantity remains to invoice.')
  s['invoiced']+=n;detail=f'Invoice issued for USD {n/100:.2f}'
 elif action=='payment':
  amount=cents(d.get('amount'));ref=text(d,'ref','Receipt reference',100)
  if ref.upper()=='DEP-0088' or any(p['ref'].casefold()==ref.casefold() for p in s['payments']):raise ValueError('Receipt reference already allocated.')
  if amount>s['invoiced']-s['deposit']-s['paid']:raise ValueError('Receipt exceeds the outstanding invoice balance.')
  s['paid']+=amount;s['payments'].append({'ref':ref,'amount':amount});detail=f'Payment {ref} allocated: USD {amount/100:.2f}'
 elif action=='stock':
  n=positive_int(d.get('qty'),'Quantity')
  if d.get('movement')=='receive':
   if n>20-s['received']:raise ValueError('Receipt exceeds remaining PO-0720 quantity.')
   s['received']+=n;s['steel']+=n;detail=f'PO-0720: received {n} steel sheets'
  elif d.get('movement')=='issue':
   if n>s['steel']:raise ValueError('Insufficient available stock.')
   if n>12-s['issued']:raise ValueError('Issue exceeds remaining MO-3056 demand.')
   s['steel']-=n;s['issued']+=n;detail=f'MO-3056: issued {n} steel sheets'
  else:raise ValueError('Invalid stock movement.')
 elif action=='toggle-running':s['running']=not s['running'];detail='Operation resumed' if s['running'] else 'Operation paused'
 elif action=='publish':s['published']=True;detail='Schedule published'
 elif action=='schedule':
  job=text(d,'job','Job reference',80);centre=text(d,'centre','Work centre',80);start=text(d,'start','Start time',5)
  if centre not in ['Cutting','Folding','Finishing','Assembly']:raise ValueError('Invalid work centre.')
  if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d',start):raise ValueError('Invalid start time.')
  s['schedule'].append({'_order':s['orderRef'],'job':job,'centre':centre,'start':start});s['published']=False;detail='Job assignment added'
 elif action=='service-machine':
  note=text(d,'note','Repair and verification evidence');s['machineReady']=True;s['records']['maintenance'][0]['status']='Completed';detail='Press brake returned to service: '+note
 elif action=='change':
  reason=text(d,'reason','Change reason');revision=text(d,'revision','Revision',30)
  if revision.upper()=='B':raise ValueError('Propose a new revision.')
  s['changes'].append({'id':'CHG-'+str(len(s['changes'])+1).zfill(4),'reason':reason,'revision':revision,'status':'Pending review'});detail='Change submitted; active manufacturing remains on B'
 elif action=='approve-change':
  try:r=s['changes'][int(d['id'])]
  except (KeyError,IndexError,ValueError,TypeError):raise ValueError('Unknown change request.')
  if int(d['id'])<0 or r['status']!='Pending review':raise ValueError('No pending change request.')
  r['status']='Reviewed / implementation pending';detail='Change reviewed; active manufacturing remains on B'
 elif action=='problem':
  note=text(d,'note','Problem description');s['records']['tasks'].append({**acl.owner(user),'id':'TASK-'+secrets.token_hex(4),'name':note,'owner':'Shift lead','due':'Today','status':'Open'});detail='Problem reported to shift lead'
 elif action=='record':
  fields,options=SCHEMAS[kind];record={}
  for k in fields:
   record[k]='' if k=='email' and not d.get(k) else text(d,k)
   if k in options and record[k] not in options[k]:raise ValueError('Invalid '+k)
  if kind=='customers' and record['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',record['email']):raise ValueError('Invalid email address.')
  if kind=='opportunities':cents(record['value'])
  records=s['records'][kind]
  if d.get('id'):
   target=next((r for r in records if r['id']==d['id']),None)
   if target is None:raise ValueError('Record not found.')
   target.update(record)
  else:records.append({**acl.owner(user),'id':kind[:3].upper()+'-'+secrets.token_hex(4),**record})
  detail=kind.title()+' record saved'
 event(s,user,action,detail);return detail

def frame_ancestors():
 configured=os.environ.get('ELECTRA_FRAME_ANCESTORS',"'none'").split()
 if not configured:return "'none'"
 for origin in configured:
  if origin in ("'self'","'none'"):continue
  if not re.fullmatch(r'https://(?:\*\.)?[A-Za-z0-9.-]+(?::[0-9]+)?',origin) and not re.fullmatch(r'http://(?:localhost|127\.0\.0\.1):[0-9]+',origin):return "'none'"
 if "'none'" in configured:return "'none'"
 return ' '.join(configured)
def cookie_settings():
 same_site=os.environ.get('ELECTRA_COOKIE_SAMESITE','strict').lower()
 if same_site not in ('strict','lax','none'):same_site='strict'
 secure=same_site=='none' or os.environ.get('ELECTRA_SECURE_COOKIE')=='1'
 return same_site,secure
app=FastAPI(docs_url=None,redoc_url=None);failures={}
@app.exception_handler(HTTPException)
async def http_error(request,exc):return JSONResponse({'error':exc.detail},status_code=exc.status_code)
@app.middleware('http')
async def headers(request,call_next):
 if request.method not in ('GET','HEAD','OPTIONS'):
  origin=request.headers.get('origin')
  if origin:
   from urllib.parse import urlparse
   trusted={str(request.base_url).rstrip('/')}
   public_origin=os.environ.get('ELECTRA_PUBLIC_ORIGIN','').rstrip('/')
   if public_origin:trusted.add(public_origin)
   if origin not in trusted:return JSONResponse({'error':'Cross-origin writes are not allowed.'},status_code=403)
 try:response=await call_next(request)
 except Exception:raise
 ancestors=frame_ancestors()
 response.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin','Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors "+ancestors+"; base-uri 'none'; form-action 'self'"})
 if ancestors=="'none'":response.headers['X-Frame-Options']='DENY'
 elif ancestors=="'self'":response.headers['X-Frame-Options']='SAMEORIGIN'
 if request.url.path.startswith('/api'):response.headers['Cache-Control']='no-store'
 return response
async def body(request):
 raw=await request.body()
 if len(raw)>65536:raise HTTPException(413,'Request too large.')
 try:d=json.loads(raw)
 except (ValueError,UnicodeDecodeError):raise HTTPException(400,'Invalid JSON.')
 if not isinstance(d,dict):raise HTTPException(400,'Expected a JSON object.')
 return d

def auth(request,write=False):
 token=request.cookies.get('electra_session','')
 if not token:raise HTTPException(401,'Sign in required.')
 with conn() as c:r=c.execute('SELECT u.*,s.csrf,s.expires FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
 if not r or not r['active'] or r['expires']<time.time():raise HTTPException(401,'Session expired; sign in again.')
 if write and not hmac.compare_digest(request.headers.get('X-CSRF-Token',''),r['csrf']):raise HTTPException(403,'Invalid request token. Reload and try again.')
 return dict(r)
def public_user(u):return {'grants':acl.policy(u)['grants'],**{k:u[k] for k in ['id','username','name','role','account_type']}}
def store(c):return json.loads(c.execute('SELECT data FROM state WHERE id=1').fetchone()['data'])
def get_state(c,ref='SO-1048'):
 root=store(c)
 if ref not in root['orders']:raise HTTPException(404,'Order not found.')
 selected=copy.deepcopy(root['orders'][ref]);selected.update(root['shared']);selected.update(version=root['version'],records=root['records']);return selected
def save_state(c,s):
 root=store(c);root['version']+=1;root['records']=s['records'];root['shared']={k:s[k] for k in SHARED};root['orders'][s['orderRef']]={k:v for k,v in s.items() if k not in SHARED+['version','records']};s['version']=root['version'];c.execute('UPDATE state SET version=?,data=? WHERE id=1',(root['version'],json.dumps(root,allow_nan=False)))
@app.get('/api/health')
def health():return {'status':'ok'}
@app.post('/api/login')
async def login(request:Request):
 d=await body(request);username=str(d.get('username','')).strip();password=str(d.get('password',''));key=(request.client.host,username.casefold());limit=failures.get(key,[]);limit=[t for t in limit if t>time.time()-900]
 if len(limit)>=8:raise HTTPException(429,'Too many attempts. Try again in 15 minutes.')
 with conn() as c:
  u=c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone()
  salt=u['salt'] if u else '00'*16;computed=password_hash(password[:257],salt)
  if not u or not u['active'] or not hmac.compare_digest(computed,u['password']):
   failures[key]=limit+[time.time()];raise HTTPException(401,'Invalid username or password.')
  failures.pop(key,None);token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(32)
  c.execute('DELETE FROM sessions WHERE expires<?',(time.time(),));c.execute('INSERT INTO sessions VALUES(?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),u['id'],csrf,time.time()+8*3600))
  c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],'login','Successful sign-in'))
 same_site,secure=cookie_settings()
 r=JSONResponse({'user':public_user(u),'csrf':csrf});r.set_cookie('electra_session',token,httponly=True,secure=secure,samesite=same_site,max_age=8*3600,path='/')
 if same_site=='none' and os.environ.get('ELECTRA_PARTITIONED_COOKIE')=='1':r.headers['set-cookie']+='; Partitioned'
 return r
@app.post('/api/logout')
def logout(request:Request):
 auth(request,True)
 with conn() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(request.cookies['electra_session'].encode()).hexdigest(),))
 r=JSONResponse({'ok':True});same_site,secure=cookie_settings();r.delete_cookie('electra_session',secure=secure,httponly=True,samesite=same_site)
 if same_site=='none' and os.environ.get('ELECTRA_PARTITIONED_COOKIE')=='1':r.headers['set-cookie']+='; Partitioned'
 return r
@app.get('/api/me')
def me(request:Request):
 u=auth(request);return {'user':public_user(u),'csrf':u['csrf']}
@app.get('/api/state')
def read_state(request:Request):
 u=auth(request)
 with conn() as c:s=get_state(c,request.query_params.get('order','SO-1048'))
 return {'state':acl.project(s,u)}
@app.post('/api/actions')
async def actions(request:Request):
 u=auth(request,True);d=await body(request)
 if not isinstance(d.get('data',{}),dict):raise HTTPException(400,'Action data must be an object.')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');s=get_state(c,d.get('order','SO-1048'))
  if d.get('version')!=s['version']:raise HTTPException(409,'Records changed. Reload before saving.')
  try:message=apply(s,d.get('action'),d.get('data',{}),u)
  except PermissionError as e:raise HTTPException(403,str(e))
  except (ValueError,TypeError,KeyError) as e:raise HTTPException(400,str(e))
  save_state(c,s)
  c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],d['action'],message))
 return {'state':acl.project(s,u),'message':message}
@app.post('/api/users')
async def users_create(request:Request):
 u=auth(request,True)
 acl.require(u,'provision')
 d=await body(request)
 try:
  with conn() as c:
   account=d.get('account_type','admin' if d.get('role')=='Management' else 'employee')
   if account not in ('admin','employee'):raise ValueError('Select Admin or Employee.')
   if not acl.superuser(u):acl.ensure(account=='employee' and d.get('role')!='Management')
   create_user(c,str(d.get('username','')),str(d.get('name','')),d.get('role'),str(d.get('password','')),account)
   row=c.execute('SELECT * FROM users WHERE username=?',(d['username'],)).fetchone()
   config=acl.defaults(row)
   config['grants']=[]
   c.execute('UPDATE users SET policy=? WHERE id=?',(json.dumps(config),row['id']))
   c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],'user-created','Created account '+str(d.get('username'))))
 except ValueError as e:raise HTTPException(400,str(e))
 return {'ok':True}

@app.get('/api/orders')
def orders_list(request:Request):
 u=auth(request)
 acl.ensure(any(acl.can(u,k) for k in acl.ORDER_MODULES))
 with conn() as c:root=store(c)
 rows=[]
 for ref,o in root['orders'].items():
  if not acl.order_access(u,o):continue
  row={'id':ref,'ordered':o['ordered'],'delivered':o['delivered'],'technicalReleased':o.get('technicalReleased',True)}
  if any(acl.can(u,k) for k in acl.ORDER_MODULES-{'operator','documents'}):row['customer']=o['customer']
  rows.append(row)
 return {'orders':rows}
@app.post('/api/orders')
async def orders_create(request:Request):
 u=auth(request,True)
 acl.require(u,'new-order')
 d=await body(request)
 try:qty=positive_int(d.get('qty'),'Quantity');price=cents(d.get('price'));customer=text(d,'customer','Customer',120);acceptance=text(d,'acceptance','Customer acceptance reference',200);due=str(d.get('due','')).strip()
 except ValueError as e:raise HTTPException(400,str(e))
 try:
  if due:datetime.strptime(due,'%Y-%m-%d')
 except ValueError as e:raise HTTPException(400,str(e))
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');root=store(c);n=1049
  while 'SO-'+str(n) in root['orders']:n+=1
  ref='SO-'+str(n);s=copy.deepcopy(root['orders']['SO-1048'])
  for key in ['folded','finished','assembled','released','held','delivered','invoiced','paid','deposit']:s[key]=0
  s.update(**acl.owner(u),orderRef=ref,customer=customer,due=due or 'Not set',ordered=qty,price=price,acceptance=acceptance,technicalReleased=False,running=True,events=[],payments=[],changes=[],quote={'qty':qty,'price':price/100,'cost':0,'status':'Draft'})
  root['orders'][ref]=s;root['version']+=1;c.execute('UPDATE state SET version=?,data=? WHERE id=1',(root['version'],json.dumps(root)))
  c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],'order-created',ref+' / '+customer))
 return {'id':ref}

@app.get('/api/users')
def user_list(request:Request):
 u=auth(request)
 acl.require(u,'directory')
 with conn() as c:rows=c.execute('SELECT id,username,name,role,account_type,active FROM users ORDER BY username').fetchall()
 return {'users':[dict(r) for r in rows if acl.superuser(u) or r['account_type']=='employee']}
@app.post('/api/password')
async def password_change(request:Request):
 u=auth(request,True);d=await body(request);old=str(d.get('current',''));new=str(d.get('password',''))
 if not hmac.compare_digest(password_hash(old,u['salt']),u['password']):raise HTTPException(400,'Current password is incorrect.')
 if not 5<=len(new)<=256:raise HTTPException(400,'New password must contain 5–256 characters.')
 salt=secrets.token_hex(16)
 with conn() as c:
  c.execute('UPDATE users SET salt=?,password=? WHERE id=?',(salt,password_hash(new,salt),u['id']));c.execute('DELETE FROM sessions WHERE user_id=?',(u['id'],))
 return {'ok':True,'message':'Password changed. Sign in again.'}
@app.post('/api/users/status')
async def user_status(request:Request):
 u=auth(request,True)
 acl.require(u,'deactivate')
 d=await body(request)
 if d.get('id')==u['id']:raise HTTPException(400,'You cannot disable your own account.')
 if not isinstance(d.get('active'),bool):raise HTTPException(400,'Active must be true or false.')
 with conn() as c:
  target_account(c,u,d.get('id'))
  c.execute('UPDATE users SET active=? WHERE id=?',(int(d['active']),d['id']));c.execute('DELETE FROM sessions WHERE user_id=?',(d['id'],))
  c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],'user-status',json.dumps({'id':d['id'],'active':d['active']})))
 return {'ok':True}
@app.get('/api/audit')
def audit(request:Request):
 u=auth(request)
 acl.require(u,'audit')
 with conn() as c:r=c.execute('SELECT at,user_id,action,detail FROM audit ORDER BY id DESC LIMIT 300').fetchall()
 return {'audit':[dict(x) for x in r]}
@app.get('/api/documents')
def documents_list(request:Request):
 u=auth(request)
 acl.require(u,'documents')
 with conn() as c:acl.ensure(acl.order_access(u,get_state(c,request.query_params.get('order','SO-1048'))))
 with conn() as c:r=c.execute("SELECT id,name,mime,order_ref,created_at FROM documents WHERE order_ref=? ORDER BY created_at DESC",(request.query_params.get('order','SO-1048'),)).fetchall()
 return {'documents':[dict(x) for x in r]}
@app.post('/api/documents')
async def document_upload(request:Request):
 u=auth(request,True)
 acl.require(u,'upload-document')
 with conn() as c:acl.ensure(acl.order_access(u,get_state(c,request.query_params.get('order','SO-1048'))))
 name=Path(request.headers.get('X-Filename','document')).name[:150];mime=request.headers.get('Content-Type','')
 raw=await request.body()
 if not raw or len(raw)>10*1024*1024:raise HTTPException(413,'File must be 1 byte to 10 MB.')
 valid=(mime=='application/pdf' and raw.startswith(b'%PDF-')) or (mime=='image/png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or (mime=='image/jpeg' and raw.startswith(b'\xff\xd8\xff'))
 if not valid:raise HTTPException(400,'Upload a valid PDF, PNG or JPEG document.')
 docid=secrets.token_hex(16);folder=DATA/'documents';folder.mkdir(mode=0o700,exist_ok=True);path=folder/docid;path.write_bytes(raw);os.chmod(path,0o600)
 with conn() as c:
  c.execute('INSERT INTO documents VALUES(?,?,?,?,?,?,?)',(docid,name,mime,docid,request.query_params.get('order','SO-1048'),now(),u['id']))
  c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],'document-upload',name))
 return {'id':docid,'name':name}
@app.get('/api/documents/{docid}')
def document_download(docid:str,request:Request):
 u=auth(request)
 acl.require(u,'documents')
 with conn() as c:acl.ensure(acl.order_access(u,get_state(c,request.query_params.get('order','SO-1048'))))
 with conn() as c:r=c.execute('SELECT * FROM documents WHERE id=? AND order_ref=?',(docid,request.query_params.get('order','SO-1048'))).fetchone()
 if not r:raise HTTPException(404,'Document not found.')
 return FileResponse(DATA/'documents'/r['path'],media_type=r['mime'],filename=r['name'])
@app.get('/api/backup')
def backup(request:Request):
 u=auth(request)
 acl.require(u,'backup')
 fd,path=tempfile.mkstemp(suffix='.sqlite3');os.close(fd);os.chmod(path,0o600)
 with conn() as source,sqlite3.connect(path) as target:source.backup(target)
 return FileResponse(path,media_type='application/octet-stream',filename='electraco-backup.sqlite3',background=BackgroundTask(lambda:os.unlink(path)))
@app.get('/')
def index():return FileResponse(ROOT/'static'/'index.html')
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
def target_account(c,u,uid):
 row=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
 if not row:raise HTTPException(404,'Account not found.')
 acl.ensure(uid!=u['id'] and not acl.superuser(row))
 if not acl.superuser(u):
  acl.ensure(row['account_type']=='employee' and not (set(acl.policy(row)['grants']) & acl.ADMIN))
 return row

@app.get('/api/users/{uid}/permissions')
def permissions(uid:str,request:Request):
 u=auth(request);acl.ensure(acl.superuser(u))
 with conn() as c:
  row=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
  if not row:raise HTTPException(404,'Account not found.')
  data=store(c)
  records={k:[{'key':k+':'+r['id'],'label':r['id']+' · '+r['name']} for r in rows] for k,rows in data['records'].items()}
  records['orders']=[{'key':'orders:'+ref,'label':ref+' · '+o['customer']} for ref,o in data['orders'].items()]
  history=c.execute("SELECT at,user_id,action,detail FROM audit WHERE user_id=? OR (action IN ('permissions','profile','reset-password','user-status') AND instr(detail,?)>0) ORDER BY id DESC LIMIT 60",(uid,uid)).fetchall()
 return {'policy':acl.policy(row),'defaults':acl.defaults(row),'modules':acl.GROUPS,'parents':acl.PARENT,'records':records,
         'templates':{n:acl.template(n) for n in acl.TEMPLATES},'activity':[dict(h) for h in history]}

@app.post('/api/users/{uid}/permissions')
async def save_permissions(uid:str,request:Request):
 u=auth(request,True);acl.ensure(acl.superuser(u));d=await body(request)
 new=acl.validate(d)
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');row=target_account(c,u,uid);old=acl.policy(row)
  if row['account_type']!='admin' and acl.ADMIN.intersection(new['grants']):
   raise HTTPException(400,'Administrative controls require an Admin account.')
  if old['revision']!=d.get('revision'):raise HTTPException(409,'Permissions changed. Reopen this profile.')
  new['revision']=old['revision']+1
  c.execute('UPDATE users SET policy=? WHERE id=?',(json.dumps(new),uid))
  c.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
  c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],'permissions',json.dumps(dict(id=uid,before=old,after=new))))
 return {'ok':True}

@app.post('/api/users/{uid}/profile')
async def edit_profile(uid:str,request:Request):
 u=auth(request,True);d=await body(request)
 reset='password' in d;key='reset-password' if reset else 'profile';acl.require(u,key)
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');row=target_account(c,u,uid)
  if reset:
   # Password reset gives control over the target, so delegation cannot elevate access.
   if not acl.superuser(u):acl.ensure(not acl.policy(row)['grants'])
   password=d['password']
   if not isinstance(password,str) or not 12<=len(password)<=256:raise HTTPException(400,'Use 12–256 characters.')
   salt=secrets.token_hex(16)
   c.execute('UPDATE users SET password=?, salt=? WHERE id=?',(password_hash(password,salt),salt,uid))
  else:
   name=str(d.get('name','')).strip()
   if not 1<=len(name)<=120:raise HTTPException(400,'Enter a display name.')
   c.execute('UPDATE users SET name=? WHERE id=?',(name,uid))
  c.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
  c.execute('INSERT INTO audit(at,user_id,action,detail) VALUES(?,?,?,?)',(now(),u['id'],key,json.dumps({'id':uid})))
 return {'ok':True}

@app.get('/api/export')
def export_order(request:Request):
 u=auth(request);acl.require(u,'export')
 with conn() as c:s=get_state(c,request.query_params.get('order','SO-1048'))
 acl.ensure(acl.order_access(u,s))
 rows=[('Order',s['orderRef'])]+[(k.title(),s[k]) for k in ['ordered','folded','finished','assembled','released','held','delivered']]
 if acl.can(u,'balances'):rows.extend([('Invoiced USD',s['invoiced']/100),('Balance USD',(s['invoiced']-s['deposit']-s['paid'])/100)])
 from fastapi.responses import PlainTextResponse
 return PlainTextResponse('Metric,Value\n'+''.join(f'{k},{v}\n' for k,v in rows),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="{s["orderRef"]}.csv"'})


if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--bootstrap',action='store_true');parser.add_argument('--credentials',default=str(ROOT.parent/'electra-credentials.txt'));parser.add_argument('--port',type=int,default=int(os.environ.get('PORT','3000')));args=parser.parse_args()
 if args.bootstrap:bootstrap(args.credentials)
 else:
  init()
  import uvicorn
  uvicorn.run(app,host='0.0.0.0',port=args.port)
