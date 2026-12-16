"""Build the V2 visual guide from browser captures. ELECTRA_DESIGN_OUTPUT points to captures."""
from pathlib import Path
import json,os
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
SHOTS=Path(os.environ.get('ELECTRA_DESIGN_OUTPUT',str(ROOT/'test-results/designs')))/'screens'
OUT=ROOT/'docs/Electra-V2-User-Guide.pdf'
pdfmetrics.registerFont(TTFont('Body','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
pdfmetrics.registerFont(TTFont('Bold','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))
W,H=1280,1120;INK='#242B28';MUTED='#56624F';ACCENT='#3D5C49';LINE='#DADFD3';WASH='#F2F4ED'
c=canvas.Canvas(str(OUT),pagesize=(W,H));c.setTitle('Electraco | V0.2 interface and user guide');c.setAuthor('Electraco platform project');page=0
S=[]
def add(id,title,role,steps,result):S.append(dict(id=id,title=title,role=role,steps=steps,result=result))
add('overview','Company overview','Management',['Review the selected order, outstanding balance and current exceptions. Use the order selector to change context.','Open the order or relevant department from an exception. Review the source record rather than relying on a headline number.','Export the order report when a reconciled quantity and receivables snapshot is needed.'],'Management sees linked operating data and decisions; no invented company-wide trend is presented as live.')
add('mywork','My work','All office roles',['Open the task register. Add the task, accountable owner, due date and status.','Use Edit to record progress or mark a completed task Done. The role’s quick links lead to permitted workspaces.','Review outstanding tasks during departmental handover. Operator problem reports create shift-lead tasks.'],'Task changes persist in the working platform; the prototype stores them only in the current browser.')
add('crm','Customers and opportunities','Sales / Management',['Create a customer with contact, email and status; use search to filter existing records before adding another.','Switch to Opportunities and record the enquiry, customer, estimated value and commercial stage.','Edit the record as it progresses. A confirmed order is created separately with customer acceptance evidence.'],'Master records and opportunities are editable and persistent. Campaigns and service cases remain distinct.')
add('quotes','Quotation amendment','Sales / Management',['Enter quantity, unit price and estimated cost. The editor recalculates totals and estimated margin while you type.','Save the amendment, inspect its document preview and request approval. Management approves it to send.','The accepted order remains unchanged. Customer acceptance and an approved order change are separate from approval-to-send.'],'Draft R04 is preserved separately from the accepted R03 order; money and quantities have validation.')
add('orders','Order detail','Authorized office roles',['Select a sales order, then use Overview, Specifications, Materials, Production, Quality, Deliveries, Files or Activity.','Review the manufacturing progress and linked records. Financial information appears only for authorized commercial/finance roles.','Create a new accepted order from Commercial / Sales orders. It starts unreleased; Engineering must verify readiness.'],'A central order record connects work without a repeated global tracker. The selector isolates each order’s quantities and finances.')
add('engineering','Engineering release','Engineering / Management',['Review the specification, released drawing and material list. The SVG in this guide is an illustrative drawing.','For a new order, select Release manufacturing and record evidence confirming drawing, specification and material readiness.','Propose later revisions with reason and impact. Management reviews changes; this does not silently replace active revision B.'],'New orders cannot record manufacturing output before explicit release. Authorized users can upload PDF/image documents through Files.')
add('stock','Inventory and movements','Warehouse / Management',['Check on-hand, reserved and available material, including units and location. Filter to find a material.','Receive up to the outstanding quantity on PO-0720. The material balance increases and the event is recorded.','Issue up to the available stock and remaining MO-3056 requirement. Negative stock and excess issues are rejected.'],'The supplied replenishment scenario is working: 20 received minus 12 issued leaves 8 sheets available.')
add('buying','Purchasing and receiving','Warehouse / Planner / Management',['Review PO-0720, its approved 20-sheet quantity and received/remaining quantities.','Warehouse receives the purchase through the movement dialog. Partial receiving is supported within the PO limit.','Follow the demand link into Inventory. SO-1048’s original material has already been issued; this PO replenishes stock.'],'This release implements the supplied purchasing scenario, not a general supplier-bill or landed-cost engine.')
add('planning','Production schedule','Planner / Management',['Review the day timeline, work centres, maintenance window and operation readiness. Week view summarizes the workload.','Schedule a job assignment and publish the schedule. The assignment register records the selected centre and start time.','Record finishing and assembly completion. Each operation is limited to completed good quantities from its predecessor.'],'The timeline is an illustrative plan; assignments, publication and production completion persist. Automatic scheduling optimization is not supplied.')
add('operator','Operator workstation','Operator',['Select a permitted job and read its drawing and work instructions. A new unreleased order cannot record output.','Pause or resume the operation. Record completed good units; the application rejects excess or invalid quantities.','Report machine, material or drawing problems to the shift lead. Completed folding quantities become available to finishing.'],'A focused work surface with no customer prices, invoices, HR records or company sidebar. Server responses are filtered by role.')
add('quality','Final inspection and hold','Quality / Management',['Select an assembled batch. The ready quantity excludes previous releases and held units.','Record inspected quantity, measurements, finish and hardware checks. Sample dimensions must be within the stated tolerance to release.','Hold failed units. Reinspect held units after corrective work, then release accepted quantities.'],'Held or uninspected goods cannot be dispatched. Demonstration tolerances must be validated by Electra.')
add('maintenance','Maintenance and machine availability','Planner / Management',['Create or edit a ticket with issue, machine, owner and status. Keep evidence in its intervention description.','After the physical verification procedure, return Press brake 01 to service with a repair/verification note.','Planning reflects the updated availability. Retain the event and maintenance record for later review.'],'The pilot connects machine release to planning visibility; it does not control machinery or replace site safety procedures.')
add('delivery','Dispatch and delivery evidence','Warehouse / Planner / Management',['Check ordered, released, delivered and dispatchable quantities for the selected order.','Create a dispatch for no more than released quantities and record recipient or receipt evidence.','Partial dispatch leaves the remaining quantity open. Finance can invoice only the cumulative delivered value.'],'Each new dispatch receives a recorded reference and evidence. Quality holds remain excluded.')
add('finance','Invoices and collections','Finance / Management',['Review issued invoices, applied deposit, payment allocations and remaining balance. Amounts are in USD cents internally.','Invoice delivered units. A repeated action cannot invoice the same delivered value again.','Apply a payment with a unique receipt reference. Duplicate references and amounts exceeding the open balance are rejected.'],'Receivables reconcile across partial deliveries and receipts. This is an operational ledger, not statutory accounting.')
add('people','People and shifts','HR / Management',['Add employee, team, shift and attendance status. Search the register to find an existing employee.','Edit attendance or shift information using the controlled form. Preserve a clear team and status.','Review availability with the production lead. Personnel access is restricted; payroll is a separate integration.'],'Employee and availability records persist. HR responses do not include order finances or customer master records.')
add('growth','Campaigns','Sales / Management',['Create a campaign with name, channel, owner and status.','Edit the campaign as activity progresses. Review the opportunity register to follow commercial handovers.','Mark completed campaigns appropriately. External advertising, email sending and attribution integrations are not connected.'],'Campaigns have their own register rather than sharing a mixed campaign/service table.')
add('service','Customer service','Sales / Management',['Create a case with issue, customer, owner and status. Include the order reference and evidence in the description.','Use Investigating while work is ongoing. Record the resolution in the case text and update its status.','Close the case after the customer’s issue has been addressed. Financial credits and returned goods require their own controlled workflow.'],'A persistent, owned service register. Automated warranty policy and credit-note accounting are outside this release.')
add('approvals','Approvals and decisions','Management',['Review the commercial amendment, its current status and linked quotation.','Approve a pending quotation to send. Review engineering change impact and acknowledge the review.','Inspect activity history. Reviewed changes remain implementation-pending; the active manufacturing revision stays B.'],'Decisions are recorded with actor and timestamp. This release uses role authority; monetary approval thresholds require configuration.')
add('reports','Reports and reconciliation','Finance / Management',['Review the selected order’s completed, released, held and delivered quantities.','Compare invoiced amounts, deposit, additional receipts and outstanding balance to the source records.','Export the current order CSV. Define reporting scope and currency before comparing operational results.'],'Reports derive from current records. Financial exports are restricted to permitted roles.')
add('settings','Settings and access','Management',['Create users with an initial password of at least 12 characters. Review accounts and disable access when required.','Review the server audit history. Users can change their own password; existing sessions are then revoked.','Download a database backup. Protect it and back up document files separately or use the full-system backup tool.'],'Credentials and live data stay outside Git. The browser-local prototype has a clearly separate reset action.')

def rect(x,y,w,h,col,r=0):
 c.setFillColor(HexColor(col));c.setStrokeColor(HexColor(col));c.roundRect(x,y,w,h,r,fill=1,stroke=0) if r else c.rect(x,y,w,h,fill=1,stroke=0)
def text(t,x,y,size=12,col=INK,font='Body'):
 c.setFillColor(HexColor(col));c.setFont(font,size);c.drawString(x,y,t)
def para(t,x,top,width,size=13,col=INK,bold=False):
 p=Paragraph(t,ParagraphStyle('p',fontName='Bold' if bold else 'Body',fontSize=size,leading=size*1.5,textColor=HexColor(col)));_,h=p.wrap(width,H);p.drawOn(c,x,top-h);return top-h

def base(k,title,sub='',dest=None):
 global page
 page+=1;rect(0,0,W,H,'#FFFFFF');rect(42,H-42,25,3,ACCENT);text(k.upper(),78,H-43,10,ACCENT,'Bold');text('ELECTRACO / V0.2',W-220,H-43,10,MUTED);text(title,42,H-84,27,INK,'Bold')
 if sub:text(sub,42,H-108,11,MUTED)
 c.setStrokeColor(HexColor(LINE));c.line(42,40,W-42,40);text('ILLUSTRATIVE SEED DATA / VALIDATE COMPANY PROCEDURES BEFORE LIVE OPERATION',42,24,8,MUTED);text(f'{page:02}',W-65,24,10,ACCENT,'Bold')
 if dest:c.bookmarkPage(dest);c.addOutlineEntry(title,dest,level=0)
def end():c.showPage()
def block(top,title,body,height=150):
 rect(42,top-height,1196,height,WASH,4);text(title,64,top-32,17,INK,'Bold');para(body,64,top-55,1148,13,MUTED)

base('Interface and operations guide','Electraco','Electra Industries / manufacturing operations platform / reviewed design direction','cover')
para('A practical interface for<br/>office and factory work.',42,928,1100,41,bold=True)
para('Role-based screens, linked order records and a working order-to-payment workflow.',44,775,1100,18,MUTED)
img=SHOTS/'orders.png';im=Image.open(img);ih=im.height*1040/im.width;c.drawImage(str(img),80,197,width=1040,height=min(540,ih),preserveAspectRatio=True,anchor='c')
para('What this file contains',42,155,1100,14,ACCENT,True)
para('20 screen walkthroughs, user access, new-order setup, production and quality handovers, invoicing, payments and operating notes. Screens show the working application with illustrative data.',42,126,1150,13,MUTED);end()
base('Directory','Workspaces and walkthroughs','Click a workspace below or use PDF bookmarks. Screen pages begin on page 5.','contents')
for i,s in enumerate(S):
 col=i//10;row=i%10;x=42+col*610;y=915-row*66
 text(f'{i+1:02}',x,y,11,ACCENT,'Bold');text(s['title'],x+40,y,15);text(f'{i+5:02}',x+535,y,11,MUTED);text(s['role'],x+40,y-22,10,MUTED);c.linkRect('',s['id'],(x,y-30,x+575,y+22),thickness=0)
para('Two ways to use the delivery',42,218,1150,20,bold=True)
para('<b>Working platform:</b> sign in, share persistent data and perform authorized transactions.<br/><b>Standalone HTML prototype:</b> explore the same design with browser-local sample data and a demo role selector. It does not connect to the working database.',42,174,1150,14,MUTED);end()
base('Getting started','Sign in and find your work','Use assigned accounts in the working platform; the standalone role selector is for review only.','access')
block(920,'1 / Sign in','Use the account created by your administrator. Bootstrap generates random initial passwords in a private credentials file; no universal password is committed to the source code.')
block(740,'2 / Select the relevant order','Authorized production and office roles use the order selector. Commercial / Sales orders opens the order register. New orders start unreleased and cannot record manufacturing output.')
block(560,'3 / Use your role’s workspace','Navigation shows permitted modules. Operators have a separate work surface; HR has personnel records; Finance sees receivables. The server checks permissions even when a URL is entered directly.')
block(380,'4 / Save with clear feedback','Forms validate quantities and required fields. Records persist after reload. If another user changes the data first, a conflict message refreshes the record and asks you to review it before trying again.')
para('Use your own account. Sign out at the end of a session. Management can create or disable accounts; a password change revokes the user’s existing sessions.',42,157,1150,14,ACCENT,True);end()
base('Operating model','The order-to-payment handover','The standard seed order is SO-1048: 50 ordered; 30 delivered; 20 remaining.','journey')
items=[('Commercial','Accepted scope, quantity, price and customer commitment.'),('Engineering','Drawing, specification and material readiness; explicit release.'),('Production','Folding output, then finishing and assembly completion.'),('Quality','Record measurements and checks; release or hold quantities.'),('Dispatch','Ship no more than accepted, quality-released quantities.'),('Finance','Invoice delivered value; allocate unique receipts to open balances.')]
for i,(t,b) in enumerate(items):
 x=42+(i%2)*610;y=925-(i//2)*220;rect(x,y-180,586,180,WASH,4);text(f'0{i+1}',x+20,y-30,12,ACCENT,'Bold');text(t,x+20,y-64,23,INK,'Bold');para(b,x+20,y-92,540,14,MUTED)
para('Seed balances',42,228,1150,21,bold=True)
para('$12,000 accepted order value; $7,200 invoiced; $3,600 deposit applied; $3,600 outstanding invoice balance; $4,800 unbilled order value. These figures are illustrative, before tax. New orders begin with zero deliveries, invoices, deposits and receipts.',42,182,1150,14,MUTED);end()

for i,s in enumerate(S):
 base(f'Workspace {i+1:02}',s['title'],f'Primary access: {s["role"]}',s['id'])
 img=SHOTS/(s['id']+'.png');im=Image.open(img);scale=min(1196/im.width,730/im.height);iw=im.width*scale;ih=im.height*scale
 c.drawImage(str(img),(W-iw)/2,254+(730-ih)/2,width=iw,height=ih)
 for j,step in enumerate(s['steps']):
  x=42+j*408;text(['01 / REVIEW','02 / ACT','03 / HAND OVER'][j],x,226,10,ACCENT,'Bold');bottom=para(step,x,207,374,11)
  assert bottom>90,(s['id'],bottom)
 rect(42,58,1196,50,WASH,4);para('<b>Result:</b> '+s['result'],55,98,1170,10.5)
 end()

base('Tutorial A','Create and release a new order','The browser checks used a separate five-unit order to verify this flow.','tutorial-a')
block(925,'1 / Create the accepted order','Commercial / Sales orders → Create sales order. Enter customer, quantity, accepted unit price, customer acceptance reference and an optional delivery date. Select the new order from the order selector.',155)
block(740,'2 / Verify technical readiness','Engineering → Release manufacturing. Record the release evidence and confirm that drawing, specification and material readiness are verified. The cabinet-family workflow starts at the sheet-metal folding stage.',155)
block(555,'3 / Record folding output','Open the Operator view as an authorized user. Record no more than the remaining good quantity. An unreleased or paused operation cannot record output. Report rejected material or mismatches separately.',155)
block(370,'4 / Complete the next operations','Production planning → Record operation. Complete finishing only up to the folded quantity, then assembly only up to the finished quantity. Review the order detail after each handover.',155)
para('A quotation amendment does not automatically revise accepted order value. The current change register records review and impact; active manufacturing revision replacement requires a separately controlled implementation.',42,149,1150,14,ACCENT,True);end()
base('Tutorial B','Inspect, dispatch, invoice and collect','Example: 5 units at $100 each / no opening deposit on a new order.','tutorial-b')
block(925,'5 / Inspect the assembled units','Quality → Record inspection. For the demo, enter height 800, width 600 and depth 250 mm, then confirm finish and hardware checks. Release 5 acceptable units. A failed measurement must be held; held units cannot ship.',155)
block(740,'6 / Dispatch the released quantity','Dispatch → Create dispatch. Enter 5 units and recipient/receipt evidence. The order updates to 5 delivered. Partial dispatches are also allowed within the released quantity.',155)
block(555,'7 / Issue the invoice','Finance → Invoice delivered units. The new invoice value is $500. A repeated attempt is rejected because there is no additional delivered value left to invoice.',155)
block(370,'8 / Allocate the receipt','Finance → Apply customer payment. Enter a unique receipt reference and $500. The balance becomes zero and remains correct after reload. Duplicate references and overpayments are rejected.',155)
para('For seeded SO-1048, the existing $3,600 deposit is already allocated. Do not enter it again. New customer deposits, credits, refunds, tax posting and general-ledger entries need their own validated accounting scope.',42,149,1150,14,ACCENT,True);end()
base('Roles and controls','Permission boundaries','The working application enforces these roles on its API.','roles')
rolelines=[('Management','All pilot workspaces, account administration, approvals, audit and backups.'),('Sales','Customers, opportunities, quote amendments, orders, campaigns and service.'),('Engineering','Technical documents, change requests and manufacturing release.'),('Planner','Scheduling, next-operation completion, maintenance and dispatch visibility.'),('Warehouse','Material movements, receiving, stock and dispatch.'),('Quality','Inspection, holds, reinspection and release.'),('Operator','Assigned work surface, pause/resume, output and problem reporting; no financial payload.'),('Finance','Invoices, receipt allocations, receivables and reconciled reports.'),('HR','Employee/shift records and tasks; no customer master or order financial payload.')]
y=923
for r,b in rolelines:
 rect(42,y-76,1196,76,WASH,3);text(r,60,y-31,13,ACCENT,'Bold');para(b,250,y-18,960,12);y-=88
para('This pilot grants production roles access to the available order-job queue. Per-employee assignment enforcement, monetary approval thresholds and site-level record restrictions must be configured before broader deployment.',42,104,1150,12,MUTED);end()
base('Operation and recovery','Run, protect and back up the platform','Source code publication is separate from hosting a service.','operations')
block(925,'Start the service','Install requirements, run bootstrap once to generate private credentials, then run python server.py --port 3000. The repository README includes local and container commands. Data lives outside Git.',150)
block(748,'Protect access','Use HTTPS and ELECTRA_SECURE_COOKIE=1 for network deployment. Use individual accounts, review roles, disable leavers and change initial passwords. The current login rate limiter assumes one application process.',150)
block(571,'Back up the data','Settings can download a consistent database snapshot. It does not include document bytes. Pause writes and use tools/backup.py for a full database-and-documents archive; keep the backup private.',150)
block(394,'Restore and reconcile','Stop the service, preserve the current data, restore a trusted snapshot and document folder, confirm ownership, then restart and reconcile users, quantities, balances and attachments. The API tests verify a restored production quantity.',150)
para('Architecture, security settings and restore instructions are in docs/ARCHITECTURE.md. No production credentials or live database files are included in the public source repository.',42,172,1150,14,ACCENT,True);end()
base('Validation and scope','What is working, and what still needs integration','This release is an operational pilot for the illustrated cabinet-family workflow.','scope')
block(925,'Verified software behavior','18 API checks cover authentication, role filtering, CSRF/origin checks, quantity limits, operation sequencing, inspection holds, dispatch, invoice/payment duplication, stock movements, concurrent updates, multiple orders, document permissions and backup restore.',165)
block(730,'Verified browser behavior','The browser completes a new order through release, production, inspection, delivery, invoicing and payment, checks invalid quantity feedback, reload persistence, role redirects and escaped customer text. Desktop, mobile and operator-tablet layouts are checked.',165)
block(535,'Working registers and scenarios','Customers, opportunities, tasks, people, shifts, campaigns, service cases, maintenance and changes have persistent forms. The supplied PO/stock scenario supports limited receipts and issues. Schedule assignments and publishing persist alongside an illustrative timeline.',165)
block(340,'Outside the implemented scope','Full general ledger, statutory tax, payroll, bank feeds, automated messages, general purchasing/landed costs, finite-capacity optimization, machine control and per-employee job permissions are not implemented. Validate real processes, documents and criteria with Electra.',165)
para('Screenshots use illustrative seed records. Successful checks establish the stated behavior; they do not certify local accounting rules, product tolerances or production safety.',42,112,1150,13,ACCENT,True);end()
base('References','Research and delivery files','The company research supports the manufacturer context, not the proposed internal procedures.','references')
para('Official company sources',42,928,1150,22,bold=True)
links=[('Company history','http://www.electraindustries.co/Home/About'),('Product catalogue','http://www.electraindustries.co/Home/Products'),('Custom fabrication','http://www.electraindustries.co/Home/ProductDetails/1'),('Network cabinets','http://www.electraindustries.co/Home/ProductDetails/7')]
y=867
for label,url in links:
 text(label,42,y,13,ACCENT,'Bold');text(url,330,y,12,MUTED);c.linkURL(url,(325,y-6,1220,y+20));y-=53
para('Project files',42,593,1150,22,bold=True)
para('<b>static/index.html</b> — authenticated platform interface.<br/><b>server.py / seed.json</b> — API, persistence, permissions and illustrative starting records.<br/><b>docs/Electra-Platform-V2.html</b> — standalone browser-local design prototype.<br/><b>docs/Electra-V2-User-Guide.pdf</b> — this illustrated tutorial.<br/><b>ui/ and tools/</b> — editable UI sources and build/backup tools.<br/><b>tests/</b> — API and browser checks.<br/><b>README.md / docs/ARCHITECTURE.md</b> — setup, operating scope and deployment notes.',42,543,1150,16,MUTED)
para('Repository',42,286,1150,22,bold=True)
url='https://github.com/getcorpje-code/electraco';text(url,42,239,16,ACCENT);c.linkURL(url,(42,230,900,265))
para('The original version is preserved separately. This V0.2 guide replaces the earlier repeated dashboard layout with task-specific work surfaces and documents the working pilot behavior.',42,161,1150,14,MUTED);end()
assert page==30,page
c.save();(ROOT/'docs/screen-index.json').write_text(json.dumps(S,indent=2));print('Created',OUT,'/',page,'pages')
