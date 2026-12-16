// Direct Cloudflare REST deployment. No ChatGPT/Sites services are used.
import fs from 'node:fs';import path from 'node:path';import {pbkdf2Sync,randomBytes,randomUUID,createHash} from 'node:crypto';import {spawnSync} from 'node:child_process';
const root=path.resolve(import.meta.dirname,'..');
const token=process.env.CLOUDFLARE_API_TOKEN,account=process.env.CLOUDFLARE_ACCOUNT_ID;
if(!token||!account){console.error('Direct Cloudflare account access is required: configure CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID as environment secrets.');process.exit(2)}
const credentialsFile=process.env.ELECTRA_CREDENTIALS_FILE;if(!credentialsFile){console.error('Set ELECTRA_CREDENTIALS_FILE to the private initial-accounts file.');process.exit(2)}
const rows=fs.readFileSync(credentialsFile,'utf8').split('\n');const definitions=[['Sadmin','Management','superadmin'],['Admin1','Management','admin'],['Admin2','Management','admin'],['User1','Operator','employee'],['User2','Operator','employee'],['User3','Operator','employee']];
const passwords=new Map();for(const row of rows){const m=row.match(/username=(\S+) password=(\S+)/);if(m)passwords.set(m[1],m[2])}
const users=definitions.map(([username,role,type])=>{const password=passwords.get(username);if(!password)throw Error('Initial account missing: '+username);const salt=randomBytes(16).toString('hex');return {id:randomUUID(),username,name:username==='Sadmin'?'Super Admin':username,role,account_type:type,salt,password:pbkdf2Sync(password,Buffer.from(salt,'hex'),100000,32,'sha256').toString('hex'),iterations:100000}});
const apiRoot='https://api.cloudflare.com/client/v4/accounts/'+encodeURIComponent(account);
async function api(suffix,method='GET',data){const headers={Authorization:'Bearer '+token};if(!(data instanceof FormData)&&data!==undefined)headers['Content-Type']='application/json';const r=await fetch(apiRoot+suffix,{method,headers,body:data===undefined?undefined:data instanceof FormData?data:JSON.stringify(data)});let d;try{d=await r.json()}catch{throw Error('Cloudflare returned an invalid response ('+r.status+').')}if(!r.ok||d.success===false)throw Error('Cloudflare '+suffix+': '+JSON.stringify(d.errors||{status:r.status}));return d.result}
const dbs=await api('/d1/database?per_page=100');let db=dbs.find(d=>d.name==='electraco-db');if(!db)db=await api('/d1/database','POST',{name:'electraco-db'});
const bucketName='electraco-documents';const list=await api('/r2/buckets');if(!(list.buckets||[]).some(b=>b.name===bucketName))await api('/r2/buckets','POST',{name:bucketName});
const query=async(sql,params=[])=>api('/d1/database/'+db.uuid+'/query','POST',{sql,params});
await query('CREATE TABLE IF NOT EXISTS electraco_migrations(name TEXT PRIMARY KEY,checksum TEXT NOT NULL)');
for(const filename of fs.readdirSync(path.join(root,'drizzle')).filter(n=>n.endsWith('.sql')).sort()){
 const sql=fs.readFileSync(path.join(root,'drizzle',filename),'utf8'),checksum=createHash('sha256').update(sql).digest('hex');const applied=await query('SELECT checksum FROM electraco_migrations WHERE name=?',[filename]);const previous=applied[0]?.results?.[0];
 if(previous){if(previous.checksum!==checksum)throw Error('Applied migration changed: '+filename);continue}
 for(const statement of sql.split('--> statement-breakpoint').map(s=>s.trim()).filter(Boolean))await query(statement);
 await query('INSERT INTO electraco_migrations(name,checksum) VALUES(?,?)',[filename,checksum]);
}
const subdomain=await api('/workers/subdomain');if(!subdomain.subdomain)throw Error('Enable a Workers subdomain in this Cloudflare account.');
const origin='https://electraco.'+subdomain.subdomain+'.workers.dev';
const build=spawnSync('python',[path.join(root,'tools/build.py')],{stdio:'inherit'});if(build.status)process.exit(build.status);
const form=new FormData();form.set('metadata',new Blob([JSON.stringify({main_module:'index.js',compatibility_date:'2026-01-01',bindings:[{type:'d1',name:'DB',id:db.uuid},{type:'r2_bucket',name:'BUCKET',bucket_name:bucketName},{type:'secret_text',name:'BOOTSTRAP_USERS',text:JSON.stringify(users)},{type:'secret_text',name:'DEFAULT_ADMIN_PASSWORD',text:passwords.get('Admin1')},{type:'secret_text',name:'DEFAULT_EMPLOYEE_PASSWORD',text:passwords.get('User1')},{type:'plain_text',name:'PUBLIC_ORIGIN',text:origin}]})],{type:'application/json'}));form.set('index.js',new Blob([fs.readFileSync(path.join(root,'dist/index.js'))],{type:'application/javascript+module'}),'index.js');
await api('/workers/scripts/electraco','PUT',form);await api('/workers/scripts/electraco/subdomain','POST',{enabled:true,previews_enabled:false});
const config=JSON.parse(fs.readFileSync(path.join(root,'wrangler.jsonc'),'utf8'));config.account_id=account;config.d1_databases[0].database_id=db.uuid;config.vars={PUBLIC_ORIGIN:origin};fs.writeFileSync(path.join(root,'wrangler.jsonc'),JSON.stringify(config,null,2)+'\n');
console.log(JSON.stringify({deployed:true,url:origin,database:db.name,bucket:bucketName}));
