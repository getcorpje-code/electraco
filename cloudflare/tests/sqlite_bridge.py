import sys,json,sqlite3
request=json.load(sys.stdin)
with sqlite3.connect(request['file']) as c:
 c.row_factory=sqlite3.Row
 if 'schema' in request:c.executescript(request['schema']);result=[]
 else:
  result=[]
  for q in request['queries']:
   cur=c.execute(q['sql'],q['args']);rows=[dict(r) for r in cur.fetchall()] if cur.description else []
   result.append({'results':rows,'meta':{'changes':max(0,cur.rowcount)},'success':True})
print(json.dumps(result))
