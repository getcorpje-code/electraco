"""Explicit capabilities for the Python service. Unknown operations fail closed."""
from fastapi import HTTPException
import json

GROUPS={
 'overview':('Dashboard',''),
 'mywork':('Tasks','create edit delete'),
 'crm':('Customers & opportunities','create edit delete'),
 'quotes':('Quotations','quote quote-request approve-quote'),
 'saleslist':('Sales orders','new-order'),
 'orders':('Order details',''),
 'engineering':('Engineering','change approve-change release-order'),
 'documents':('Order documents','upload-document'),
 'planning':('Production planning','schedule publish operation'),
 'operator':('Folding workstation','output toggle-running problem'),
 'stock':('Inventory','stock-move'),
 'buying':('Purchasing',''),
 'quality':('Quality','inspect inspect-held'),
 'maintenance':('Maintenance','create edit service-machine'),
 'delivery':('Dispatch','dispatch'),
 'finance':('Finance','invoice payment'),
 'people':('Employees & shifts','create edit delete'),
 'growth':('Campaigns','create edit delete'),
 'service':('Service cases','create edit delete'),
 'approvals':('Approvals',''),
 'reports':('Reports','export'),
 'settings':('Administration','directory provision profile deactivate reset-password audit backup')}
RECORDS=dict(tasks='mywork',customers='crm',opportunities='crm',employees='people',campaigns='growth',cases='service',maintenance='maintenance')
ORDER_MODULES=set('overview quotes saleslist orders engineering documents planning operator quality delivery finance approvals reports'.split())
SCOPES=['orders',*RECORDS]
OPTIONS=['all','own','assigned','department']
COMMON={'create','edit','delete'}
PARENT={(m+'.'+a if a in COMMON else a):m for m,(_,actions) in GROUPS.items() for a in actions.split()}
EXTRA={'prices','costs','margin','balances'}
ALL=set(GROUPS)|set(PARENT)|EXTRA
ADMIN={'directory','provision','profile','deactivate','reset-password','audit','backup'}
ROLES={
 'Management':ALL-ADMIN,
 'Sales':set('mywork mywork.create mywork.edit crm crm.create crm.edit quotes quote quote-request saleslist orders new-order growth growth.create growth.edit service service.create service.edit prices costs margin'.split()),
 'Engineering':set('mywork orders engineering change release-order quality documents upload-document'.split()),
 'Planner':set('mywork orders stock buying planning maintenance delivery quality documents operator output toggle-running operation schedule publish dispatch service-machine maintenance.create maintenance.edit problem'.split()),
 'Warehouse':set('mywork orders stock stock-move buying delivery dispatch'.split()),
 'Quality':set('mywork orders engineering quality inspect inspect-held documents'.split()),
 'Operator':set('operator output toggle-running problem documents'.split()),
 'Finance':set('mywork orders finance reports prices balances invoice payment export'.split()),
 'HR':set('mywork people people.create people.edit'.split())}
for role,rights in ROLES.items():
 if 'mywork' in rights:rights.update(['mywork.create','mywork.edit'])
TEMPLATES={
 'General Manager':'Management','Sales Manager':'Sales','Sales Representative':'Sales',
 'Production Manager':'Planner','Mechanical Engineer':'Engineering','Folding Machine Operator':'Operator',
 'Warehouse Manager':'Warehouse','Purchasing Officer':'Warehouse','Quality Inspector':'Quality',
 'Accountant':'Finance','HR Manager':'HR','Maintenance Technician':'Planner','Custom':'Operator'}
def template(name):
 rights=set(ROLES[TEMPLATES[name]])
 if name=='General Manager':rights-={k for k in rights if k.endswith('.delete')}
 if name=='Sales Manager':rights.update(['approve-quote','approvals'])
 if name=='Sales Representative':rights-={'costs','margin','quote'}
 if name=='Purchasing Officer':rights=set('mywork stock buying stock-move'.split())
 if name=='Maintenance Technician':rights=set('mywork maintenance maintenance.create maintenance.edit service-machine'.split())
 if name=='Custom':rights=set()
 return sorted(rights)

def superuser(u):return u['account_type']=='superadmin'
def defaults(u):
 return dict(grants=sorted(ALL if superuser(u) else ROLES[u['role']]-{k for k in ROLES[u['role']] if k.endswith('.delete')}),
             scopes={},department='',assigned=[],template='',revision=0)
def policy(u):
 result=defaults(u)
 if not superuser(u) and u['policy']:result.update(json.loads(u['policy']))
 return result
def can(u,key):
 if superuser(u):return True
 rights=policy(u)['grants']
 return key in ALL and key in rights and PARENT.get(key,key) in rights
def require(u,key):
 if not can(u,key):raise HTTPException(403,'Permission required: '+key)
def ensure(condition):
 if not condition:raise HTTPException(403,'Access restricted.')
def validate(d):
 g=d.get('grants');sc=d.get('scopes');assigned=d.get('assigned');dep=d.get('department')
 if not (isinstance(g,list) and all(isinstance(k,str) and k in ALL for k in g)
         and isinstance(sc,dict) and all(k in SCOPES and v in OPTIONS for k,v in sc.items())
         and isinstance(dep,str) and len(dep)<=80 and isinstance(assigned,list)
         and all(isinstance(a,str) and len(a)<=120 for a in assigned)
         and d.get('template','') in [*TEMPLATES,'']):
  raise HTTPException(400,'Invalid permissions or visibility.')
 rights=set(g)
 for key in list(rights):
  if PARENT.get(key,key) not in rights:rights.discard(key)
 for key,needs in {'margin':{'prices','costs'},'quote':{'prices','costs'},'approve-quote':{'prices'},'new-order':{'prices'},'invoice':{'prices','balances'},'payment':{'balances'}}.items():
  if not needs<=rights:rights.discard(key)
 return dict(grants=sorted(rights),scopes=sc,assigned=sorted(set(assigned)),department=dep.strip(),template=d.get('template',''))
def visible(u,kind,row):
 p=policy(u);scope=p['scopes'].get(kind,'all')
 if superuser(u) or scope=='all':return True
 if scope=='own':return row.get('_owner')==u['id']
 if scope=='department':return bool(p['department']) and row.get('_dept')==p['department']
 return kind+':'+str(row.get('orderRef') if kind=='orders' else row.get('id')) in p['assigned']
def order_access(u,o):
 return any(can(u,m) for m in ORDER_MODULES) and visible(u,'orders',o)
def owner(u):return {'_owner':u['id'],'_dept':policy(u)['department'] or ('Management' if superuser(u) else '')}
def clean(r):return {k:v for k,v in r.items() if not k.startswith('_')}
def project(s,u):
 if superuser(u):return s
 rights=set(policy(u)['grants'])
 view={'version':s['version'],'events':[]}
 regs={k:[clean(r) for r in rows if visible(u,k,r)] for k,rows in s['records'].items() if k in RECORDS and RECORDS[k] in rights}
 if regs:view['records']=regs
 def include(keys):view.update({k:s[k] for k in keys.split() if k in s})
 if rights & {'stock','buying','overview'}:include('steel received issued')
 if rights & {'maintenance','planning','overview'}:include('machineReady')
 if not order_access(u,s):return view
 include('ordered orderRef technicalReleased')
 if rights & (ORDER_MODULES-{'operator','documents'}):include('customer delivered due')
 if rights & {'orders','overview','reports','planning','operator','quality','delivery'}:include('folded finished assembled released held')
 if 'operator' in rights:include('running')
 if 'planning' in rights:
  include('published')
  view['schedule']=[a for a in s['schedule'] if policy(u)['scopes'].get('orders','all')=='all' or a.get('_order')==s['orderRef']]
 if 'engineering' in rights:include('changes')
 if 'quotes' in rights:
  view['quote']={k:v for k,v in s['quote'].items() if k in ('status','qty') or (k=='price' and 'prices' in rights) or (k=='cost' and 'costs' in rights)}
 if 'prices' in rights and rights & {'orders','quotes','finance','saleslist','reports'}:include('price')
 if 'balances' in rights and rights & {'overview','finance','reports'}:include('invoiced paid deposit')
 if can(u,'finance') and can(u,'balances'):include('payments')
 if 'delivery' in rights:view['events']=[e for e in s['events'] if e['kind']=='dispatch']
 return view
