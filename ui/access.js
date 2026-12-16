// The service returns effective grants. This editor is only loaded by the authenticated UI.
const permitted=k=>user?.account_type==='superadmin'||user?.grants?.includes(k)
const superAdmin=()=>user?.account_type==='superadmin'
const recordModule={tasks:'mywork',customers:'crm',opportunities:'crm',employees:'people',campaigns:'growth',cases:'service',maintenance:'maintenance'}
const orderRoutes=['documents','overview','quotes','orders','engineering','planning','operator','quality','delivery','finance','approvals','reports']
const names={quote:'Edit prices and costs','quote-request':'Submit for approval','approve-quote':'Approve quotation','new-order':'Create order',change:'Propose revision','approve-change':'Review changes','release-order':'Release manufacturing','upload-document':'Upload documents',schedule:'Schedule jobs',publish:'Publish schedule',operation:'Record completion',output:'Record folding output','toggle-running':'Pause or resume',problem:'Report problems','stock-move':'Receive and issue stock',inspect:'Record inspection','inspect-held':'Reinspect holds','service-machine':'Return to service',dispatch:'Create dispatch',invoice:'Issue invoice',payment:'Apply payment',export:'Export CSV',directory:'List accounts',provision:'Create accounts',profile:'Edit names',deactivate:'Enable or disable employees','reset-password':'Reset passwords',audit:'Read full audit history',backup:'Download entire database',prices:'Selling prices',costs:'Estimated job costs',margin:'Margin calculation',balances:'Invoice balances and receipts'}
const rules={quote:['prices','costs'],margin:['prices','costs'],'approve-quote':['prices'],'new-order':['prices'],invoice:['prices','balances'],payment:['balances']}
const hasOrder=()=>!!state.orderRef
const accessible=()=>Object.keys(META).filter(allowed)
async function requestAccess(url,data){
 const r=await fetch('/api/'+url,data?{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(data)}:{})
 const v=await r.json()
 if(!r.ok)throw Error(v.error||'Request failed.')
 return v
}
function settingsPage(){
 return title('Settings','',permitted('provision')?button('Create user','user',true):'')+
 '<div style="margin-top:24px">'+panel('Accounts',`<div class="pad taglist">${permitted('directory')?button('Users','manage-users',true):''}${button('Change my password','password')}${permitted('audit')?button('Audit log','audit'):''}${permitted('backup')?'<a class="btn" href="/api/backup">Download database backup</a>':''}</div>` )+'</div>'
}
let directory=[],targetUser,model,draft
const ctl=(label,op,extra='')=>`<button type="button" class="btn" data-access="${op}" ${extra}>${label}</button>`
async function directoryView(){
 directory=(await requestAccess('users')).users
 openModal('Users',`<div class="access-users">${directory.map((u,i)=>`<div class="listrow"><div><strong>${esc(u.name)}</strong><p>${esc(u.username)} · ${esc(u.role)} · ${u.account_type==='superadmin'?'Super Admin':u.account_type==='admin'?'Admin':'Employee'} · ${u.active?'Active':'Disabled'}</p></div>${ctl('Open profile','open','data-index="'+i+'"')}</div>`).join('')||'No accounts yet.'}</div>`)
}
function tick(key,title){
 return `<label class="acl-check"><input type="checkbox" data-grant="${key}" ${draft.grants.includes(key)?'checked':''}>${esc(title)}</label>`
}
function permissionsPage(){
 const rows=Object.entries(model.modules).filter(([k])=>k!=='settings'||targetUser.account_type==='admin').map(([m,[label]])=>{
  const children=Object.keys(model.parents).filter(k=>model.parents[k]===m)
  return `<div class="acl-row">${tick(m,label)}<div>${children.map(k=>tick(k,names[k]||({create:'Create',edit:'Edit',delete:'Delete'})[k.split('.')[1]])).join('')}</div></div>`
 }).join('')
 return `<div class="acl-tools"><label>Preset <select id="acl-template"><option value="">Choose preset</option>${Object.keys(model.templates).map(n=>`<option ${n===draft.template?'selected':''}>${n}</option>`).join('')}</select></label>${ctl('Reset to role defaults','defaults')}</div>
 <p>Check a module to allow viewing. Select additional actions on the right. Presets replace the current selection when you save.</p>
 <div class="acl-extra">${['prices','costs','margin','balances'].map(k=>tick(k,names[k])).join('')}</div>
 <p>Quotation editing requires prices and costs. Invoices require prices and balances. Audit and backup access can expose data across all departments.</p>
 <div class="acl-row acl-head"><strong>View module</strong><strong>Allowed actions</strong></div>${rows}
 <div class="acl-save">${ctl('Cancel','back')}${ctl('Save permissions','save','data-primary="true"')}</div>`
}
function visibilityPage(){
 return `<label class="acl-field">Department<input id="acl-dept" maxlength="80" value="${esc(draft.department)}" placeholder="Department name"></label>
 <p>Orders share a scope across production, documents, delivery and finance. Department access uses the department at creation. Older records without an owner require explicit assignment or full visibility.</p>
 ${Object.entries(model.records).map(([kind,records])=>{
 const scope=draft.scopes[kind]||'all'
 return `<div class="acl-scope"><label>${esc(kind[0].toUpperCase()+kind.slice(1))}<select data-scope="${kind}">${Object.entries({all:'All records',own:'Created by user',assigned:'Assigned records',department:'Department'}).map(([k,label])=>`<option value="${k}" ${scope===k?'selected':''}>${label}</option>`).join('')}</select></label>
 <div ${scope==='assigned'?'':'hidden'}>${records.map(r=>`<label class="acl-check"><input type="checkbox" data-record="${esc(r.key)}" ${draft.assigned.includes(r.key)?'checked':''}>${esc(r.label)}</label>`).join('')||'No records'}</div></div>`
 }).join('')}<div class="acl-save">${ctl('Cancel','back')}${ctl('Save permissions','save')}</div>`
}
function profilePage(page){
 const u=targetUser,locked=u.account_type==='superadmin'||u.id===user.id
 const sections=['Profile',...(model&&!locked?['Permissions','Visibility']:[]),...(!locked?['Security']:[]),...(model?['Activity']:[])]
 let body=''
 if(page==='Profile')body=`<h3>${esc(u.username)}</h3><p>${esc(u.role)} · ${u.active?'Active':'Disabled'}</p>${locked?'<p>This account is protected.</p>':permitted('profile')?'<label class="acl-field">Display name<input id="acl-name" value="'+esc(u.name)+'"></label>'+ctl('Save name','rename'):''}`
 if(page==='Permissions')body=permissionsPage()
 if(page==='Visibility')body=visibilityPage()
 if(page==='Security')body=`${permitted('deactivate')?ctl(u.active?'Disable account':'Enable account','status'):''}${permitted('reset-password')?'<label class="acl-field">New password (12+ characters)<input autocomplete="new-password" type="password" id="acl-pw"></label>'+ctl('Reset password','reset'):''}`
 if(page==='Activity')body=model.activity.map(a=>`<div class="acl-event"><b>${esc(a.action)}</b> · ${esc(new Date(a.at).toLocaleString())}<p>${esc(a.detail)}</p></div>`).join('')||'No activity yet.'
 openModal(esc(u.name),`<div class="acl-nav">${ctl('← Users','back')}${sections.map(k=>ctl(k,'tab','data-page="'+k+'" aria-pressed="'+(page===k)+'"')).join('')}</div>${body}`)
 overlay.querySelector('.modal').classList.add('acl-dialog')
 if(page==='Permissions')syncChecks()
}
function syncChecks(){
 for(const box of overlay.querySelectorAll('[data-grant]')){
  const k=box.dataset.grant,parent=model.parents[k]
  box.disabled=!!(parent&&!draft.grants.includes(parent))||!!rules[k]?.some(dep=>!draft.grants.includes(dep))
  if(box.disabled)draft.grants=draft.grants.filter(x=>x!==k)
  box.checked=draft.grants.includes(k)
 }
}
overlay.addEventListener('change',e=>{
 const el=e.target,{grant,scope,record}=el.dataset
 if(grant){draft.grants=draft.grants.filter(k=>k!==grant);if(el.checked)draft.grants.push(grant);draft.template='';document.getElementById('acl-template').value='';syncChecks()}
 if(el.id==='acl-template'&&el.value){draft.template=el.value;draft.grants=model.templates[el.value].filter(k=>k!=='settings'||targetUser.account_type==='admin');profilePage('Permissions')}
 if(scope){draft.scopes[scope]=el.value;el.parentElement.nextElementSibling.hidden=el.value!=='assigned'}
 if(record){draft.assigned=draft.assigned.filter(k=>k!==record);if(el.checked)draft.assigned.push(record)}
})
overlay.addEventListener('input',e=>{if(e.target.id==='acl-dept')draft.department=e.target.value})
overlay.addEventListener('click',async e=>{
 const el=e.target.closest('[data-access]');if(!el)return
 const op=el.dataset.access
 el.disabled=true
 try{
  if(op==='back')return await directoryView()
  if(op==='open'){
   targetUser=directory[Number(el.dataset.index)]
   model=superAdmin()?await requestAccess('users/'+targetUser.id+'/permissions'):null
   draft=model?structuredClone(model.policy):null
   return profilePage(model&&targetUser.account_type!=='superadmin'?'Permissions':'Profile')
  }
  if(op==='tab')return profilePage(el.dataset.page)
  if(op==='defaults'){draft.grants=model.defaults.grants.filter(k=>k!=='settings'||targetUser.account_type==='admin');draft.template='';return profilePage('Permissions')}
  const uid=targetUser.id
  if(op==='save')await requestAccess('users/'+uid+'/permissions',draft)
  if(op==='status')await requestAccess('users/status',{id:uid,active:!targetUser.active})
  if(op==='rename')await requestAccess('users/'+uid+'/profile',{name:document.getElementById('acl-name').value})
  if(op==='reset')await requestAccess('users/'+uid+'/profile',{password:document.getElementById('acl-pw').value})
  await directoryView();flash('Saved. The affected user must sign in again.')
 }catch(err){error(err.message);overlay.querySelector('.modal')?.scrollTo(0,0)}finally{el.disabled=false}
})
function restrictScreen(){
 if(!LIVE||!user)return
 for(const a of root.querySelectorAll('a[href^="#"]')){
  if(!allowed(a.hash.slice(1))){
   if(a.matches('.link,.go,.heading a,.subitem,.navitem,.sideclose'))a.remove()
   else{a.removeAttribute('href');a.querySelector('em')?.remove()}
  }
 }
 const controls={stock:'stock-move',user:'provision',documents:'documents','quote-preview':'prices'}
 for(const b of root.querySelectorAll('[data-action]')){
  let key=b.dataset.action
  if(key==='record')key=recordModule[b.dataset.kind]+(b.dataset.id?'.edit':'.create')
  if(['drawing','tab','logout','password','help','audit','job-detail','maintenance-detail','manage-users','delete-record'].includes(key))continue
  if(key==='select-order'){if(!allowed('orders'))b.replaceWith(b.textContent.replace(' →',''));continue}
  if(!permitted(controls[key]||key))b.remove()
 }
 if(route==='quotes'){
  if(!permitted('quote'))root.querySelectorAll('#quote-editor input,#quote-editor button').forEach(el=>el.disabled=true)
  if(!permitted('costs')){root.querySelector('#qt-cost')?.parentElement.remove();root.querySelector('[name=cost]')?.parentElement.remove()}
  if(!permitted('margin'))root.querySelector('#qt-margin')?.parentElement.remove()
 }

 if(route==='reports'&&!permitted('balances'))root.querySelector('.twocol')?.lastElementChild.remove()
 if(route==='approvals'&&!permitted('engineering'))root.querySelectorAll('.panel')[1]?.remove();if(route==='approvals'&&!state.quote)root.querySelector('.panel')?.remove()
 if(route==='overview'&&!permitted('balances'))root.querySelector('.stats')?.lastElementChild.remove()
}
function liveBody(next,view){
 if(next==='settings')return settingsPage()
 if(orderRoutes.includes(next)&&!hasOrder())return title('No accessible orders','Ask your administrator to assign an order or update your scope.')
 if(next==='finance'&&!permitted('balances'))return title('Finance','Balance access is restricted.')
 if(next==='finance'&&!permitted('prices'))return title('Finance','',button('Apply customer payment','payment'))+summary([['Invoiced',money(state.invoiced)],['Balance',money(state.invoiced-state.deposit-state.paid)]])
 if(next==='quotes'&&!permitted('prices'))return title('Quotations','Prices are restricted.')+summary([['Quantity',state.quote.qty],['Status',esc(state.quote.status)]])
 return view()
}
if(LIVE){
 setInterval(async()=>{
  if(!user)return
  try{const r=await fetch('/api/me');if(r.status===401){user=null;state={};orderList=[];closeModal();render();flash('Sign in again to refresh your access.')}}catch{}
 },30000)
}
