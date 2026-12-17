"""Regenerate the editable HyperFrames composition. Original source shots have already been trimmed and privacy cropped."""
from pathlib import Path
import json,os
os.chdir(Path(__file__).resolve().parent)
css="""
@font-face{font-family:Book;src:url('assets/roman.ttf');font-weight:400 800}
@font-face{font-family:Book;src:url('assets/italic.ttf');font-style:italic;font-weight:400 800}
@font-face{font-family:Body;src:url('assets/sans.ttf');font-weight:100 900}
*{box-sizing:border-box}html,body{margin:0;width:1920px;height:1080px;background:#faf8f3;color:#171813;overflow:hidden}
#film{position:relative;width:1920px;height:1080px;overflow:hidden;font-family:Body,sans-serif}section,.plate{position:absolute;inset:0}
.at,video{position:absolute}img{display:block}h1,h2,p{padding:0;margin:0}
h1,h2,.serif{font:450 99px/1.02 Book;letter-spacing:-.04em}h2{font-size:78px}i{color:#176c57;font-weight:470}
p,.body{font:425 33px/1.46 Body;letter-spacing:-.025em;color:#585952}
.kicker{font:520 27px/1.4 Body;color:#545953;display:flex;gap:17px;align-items:center;letter-spacing:-.02em}
.kicker img{width:45px;height:45px;object-fit:contain}.kicker img.wide{width:94px}
.card{background:#fff;border-radius:26px;box-shadow:0 20px 52px #3a43331a,0 2px 7px #342a1d08}
video{border-radius:22px;box-shadow:0 18px 55px #222d2328;z-index:4}
.tag{display:flex;align-items:center;gap:20px;padding:24px 33px;font:570 30px/1.3 Body;letter-spacing:-.026em}
.tag img{height:52px;width:52px;object-fit:contain}.tag small{display:block;color:#545c56;font-size:28px;font-weight:420;letter-spacing:-.01em;margin-top:3px}
.center{text-align:center}.sub{color:#716e65;font:440 40px Book;letter-spacing:-.02em}
.pair{border-top:1px solid #deded6;padding-top:25px;font:440 29px/1.35 Body;color:#536155;letter-spacing:-.02em}
.brand{font:570 156px/1 Book;letter-spacing:-.06em}.tiny{font:440 23px/1.34 Body;color:#5a615b;letter-spacing:-.01em}
.ink{color:#176c57}.doc{padding:32px 22px 20px}.doc img{width:100%;height:auto}.doc footer{padding:19px 26px 7px;border-top:1px solid #e5eae4;display:flex;align-items:center;gap:14px;font:490 23px Body;color:#166b54}.doc footer img{width:32px}
svg{position:absolute;inset:0;width:1920px;height:1080px;overflow:visible}
"""
scenes=[]; vids=[]; moves=[]
def start(name,t):
 global s
 s=dict(name=name,t=t,items=[]);scenes.append(s)
def put(x,y,w,markup,delay=0,kind='',style='',after=None,effect='rise'):
 n=s['name']+str(len(s['items']));s['items'].append(f'<div id="{n}" class="at {kind}" style="left:{x}px;top:{y}px;width:{w}px;{style}">{markup}</div>')
 at=round(s['t']+delay,3)
 extra={'rise':'y:35','float':'y:56,scale:.953','fade':'y:0','left':'x:-45','right':'x:45','big':'scale:1.04'}[effect]
 moves.append(f'tl.from("#{n}",{{opacity:0,{extra},duration:.83,ease:"power3.out"}},{at});')
 if after is not None:moves.append(f'tl.to("#{n}",{{opacity:0,y:-22,duration:.35}},{after+s["t"]});')
 return n
def drift(n,at,length,dy=12):
 moves.append(f'tl.to("#{n}",{{y:{dy},duration:{length},ease:"sine.inOut"}},{at});')
def tag(x,y,w,icon,name,note,d=.12,dy=-10):
 n=put(x,y,w,f'<img src="assets/{icon}.png"><div>{name}<small>{note}</small></div>',d,'tag card',effect='float');drift(n,s['t']+d+.9,3.1,dy)
def kicker(x,y,icon,text,d=.08,w=780):
 put(x,y,w,f'<img class="{"wide" if icon=="foundry" else ""}" src="assets/{icon}.png">{text}',d,'kicker')
def title(x,y,w,txt,d=.3,size=95,c=False):
 return put(x,y,w,f'<h1 style="font-size:{size}px">{txt}</h1>',d,'center' if c else '')
def body(x,y,w,txt,d=.82):
 return put(x,y,w,f'<p>{txt}</p>',d)
def mid(y,text,d=.12,size=96):
 return title(100,y,1720,text,d,size,True)
def line(d,path):
 n=s['name']+'path'+str(len(s['items']))
 s['items'].append(f'<svg viewBox="0 0 1920 1080"><path id="{n}" d="{path}" fill="none" stroke="#90b3a3" stroke-width="2.5" pathLength="100" stroke-dasharray="100"/></svg>')
 moves.append(f'tl.from("#{n}",{{strokeDashoffset:100,duration:1.03,ease:"power2.inOut"}},{d+s["t"]});')
def video(key,x,y,w,duration,delay=0):
 at=s['t']+delay
 vids.append(f'<video class="clip" id="{key}" muted playsinline preload="auto" data-start="{at}" data-duration="{duration}" data-track-index="5" src="assets/{key}.mp4" style="left:{x}px;top:{y}px;width:{w}px"></video>')
 moves.append(f'tl.fromTo("#{key}",{{opacity:0,y:38,scale:.96}},{{opacity:1,y:0,scale:1,duration:.72,ease:"power3.out"}},{at}).to("#{key}",{{scale:1.025,duration:{duration-.95},ease:"sine.inOut"}},{at+.72}).to("#{key}",{{opacity:0,duration:.22}},{at+duration-.22});')
def side(icon,k,h,b):
 kicker(156,280,icon,k);title(156,377,686,h,.28,85);body(159,617,628,b,.8)
def plate(icon,label,txt,x,d):
 put(x,402,467,f'<img src="assets/{icon}.png" style="width:86px;height:82px;object-fit:contain;margin:0 auto 40px"><h2 style="font-size:52px">{label}</h2><p style="font-size:28px;margin-top:22px">{txt}</p>',d,'center card','padding:59px 24px 48px;height:390px',effect='float')
def img(key,x,y,w,delay=.1):
 return put(x,y,w,f'<img src="assets/{key}.png" style="width:100%">',delay,'card','padding:18px;overflow:hidden',effect='float')
def foot(txt,d=.5,y=969):
 put(100,y,1720,txt,d,'center tiny','font-size:28px')
def big(txt,d=0,y=392):
 put(50,y,1820,txt,d,'center serif','font-size:120px',effect='big')
def rule(x,y,w,d=.3):
 n=put(x,y,w,'',d,'','height:2px;background:#98bbaa;transform-origin:0 50%')
 moves.append(f'tl.from("#{n}",{{scaleX:0,duration:.88,ease:"power2.out"}},{s["t"]+d});')
def live(k,cap,x,y,w,d,h,delay=.03):
 kicker(x,y-72,'foundry',cap,delay,w)
 video(k,x,y,w,d,delay)
def note(x,y,w,text,d=.6):
 put(x,y,w,text,d,'pair')
def fv(key,x,y,width,seconds):
 at=s['t'];length=round(seconds-.04,2)
 vids.append(f'<video class="clip" id="v-{key}" muted playsinline preload="auto" data-start="{at}" data-duration="{length}" data-track-index="5" src="assets/{key}.mp4" style="left:{x}px;top:{y}px;width:{width}px;box-shadow:0 18px 54px #222d2321,0 0 0 1px #e7e7df"></video>')
 moves.append(f'tl.fromTo("#v-{key}",{{opacity:0,y:17}},{{opacity:1,y:0,duration:.42,ease:"power2.out"}},{at}).to("#v-{key}",{{opacity:0,duration:.17}},{at+length-.17});')
def caption(text,d=.33,y=900,sz=45):
 put(91,y,1738,text,d,'serif center',f'font-size:{sz}px;line-height:1.12;letter-spacing:-.017em')
def underline(x,y,w,t):
 n=put(x,y,w,'',t,'','height:5px;background:#16785f;transform-origin:0 50%;border-radius:2px;z-index:15')
 moves.append(f'tl.from("#{n}",{{scaleX:0,duration:.58,ease:"power3.out"}},{s["t"]+t});')
c=json.loads(Path('cuts.json').read_text());D=c[-1]
def scene(n,name,j=0):
 start(name,round(c[n]+j,3))
def film(key,x,y,width,length=None):
 d=round(min(t for t in c if t>s['t'])-s['t'],3) if length is None else length
 fv(key,x,y,width,d)
def top(icon,where,scope='Caldova   /   Proof of concept'):
 kicker(97,67,icon,where,.01,1180)
 put(1150,77,666,scope,.12,'tiny','font-size:26px;text-align:right;')

def frame(k,y,w,d=None):film(k,(1920-w)//2,y,w,d)
scene(0,'start')
put(100,246,1720,'Caldova &nbsp; / &nbsp; The Checkout release',.01,'center sub')
mid(378,'A refund test <i>goes wrong.</i>',.07,132)
rule(745,592,430,.38)
foot('Company Brain &nbsp; · &nbsp; A proof of concept with synthetic release records',1.16,724)
scene(1,'retry')
kicker(107,219,'ado','Caldova   /   Checkout')
title(100,330,640,'The receipt<br><i>never arrives.</i>',.14,86)
body(107,622,516,'The service issued it. The app lost the connection.',1.44)
film('incident',750,248,1070)
scene(2,'again')
mid(189,'The app <i>tries again.</i>',.05,115)
mid(431,'Same order. Same request. <i>Another receipt.</i>',1.18,78)
rule(680,631,560,2.08)
caption('Did the customer get refunded twice?',3.71,754,66)
scene(3,'people')
mid(157,'Who can clear <i>the release?</i>',.04,104)
for x,who,role,ask,detail,d in [(157,'Aisha','Developer','Is the fix ready?','Check the change and its review status.',.32),(1030,'Kim','Product owner','Can I sign off?','Verify that a retry leaves a single entry in the ledger.',3.34)]:
 kicker(x,430,'entra',who+' &nbsp; / &nbsp; '+role,d,732)
 title(x,538,773,ask,d+.13,81)
 note(x,704,693,detail,d+.34)
scene(4,'question')
put(100,250,1720,'Caldova &nbsp; / &nbsp; Release review',.04,'center sub')
mid(385,'Can we ship <i>Checkout?</i>',.34,136)
rule(746,607,428,.62)
foot('Aisha needs the code review. Kim needs the acceptance decision.',1.6,737)
scene(5,'personal')
mid(131,'Each person brings <i>their own agent.</i>',.02,95)
for x,who,what,d in [(158,'Aisha’s agent','Developer’s own harness',.26),(1032,'Kim’s agent','Product owner’s own harness',.78)]:
 tag(x,369,724,'agent',who,what,d)
line(1.1,'M 520 486 L 520 579 L 1403 579 L 1403 486 M 960 579 L 960 620')
put(673,551,574,'Authenticated MCP',1.3,'center tiny','font-size:30px;background:#faf8f3;padding:8px')
put(535,631,850,'Microsoft Copilot Harness &nbsp; · &nbsp; Foundry',1.49,'center sub','font-size:42px;color:#176c57')
for x,ic,name,d in [(293,'copilot','Microsoft 365 Copilot',1.67),(882,'claude','Claude',1.94),(1339,'chatgpt','ChatGPT',2.24)]:
 kicker(x,797,ic,name,d+.5,480)
foot('Client examples from HLD-MSFT &nbsp; · &nbsp; Target architecture',2.66,924)
scene(6,'mcp')
kicker(85,181,'entra','HLD-MSFT   /   Target architecture')
title(82,289,566,'A <i>shared</i><br>harness in<br>Foundry.',.2,86)
body(89,656,482,'MCP carries the request. Entra identifies the caller.',1.75)
img('clients',655,93,1180,.12)
scene(7,'harness')
kicker(139,165,'foundry','Microsoft Foundry   /   Architecture')
title(134,276,911,'Microsoft<br><i>Copilot Harness</i>',.23,102)
body(141,568,757,'The release skill checks the evidence each caller can access.',.78)
note(141,799,738,'The answer and its sources return to the caller’s own agent.',3.4)
img('harness',1174,71,554,.11)
scene(8,'developer')
kicker(100,200,'entra','AishaW   /   Developer')
title(96,305,635,'Review the<br><i>proposed fix.</i>',.18,89)
body(103,570,565,'The pilot uses a private Foundry Playground for each person.',.7)
note(104,769,538,'Aisha approves a read of the bug and draft pull request.',4.86)
kicker(748,114,'foundry','Foundry Playground')
film('aread',746,193,1056)
scene(9,'gateway')
mid(129,'What does <i>Aisha’s approval</i> cover?',.03,90)
line(.44,'M 392 524 L 1520 524')
for x,ic,label,detail,d in [(117,'entra','Microsoft Entra','Identify the caller.',.45),(727,'gateway','API Management','Check the allowed reads.',1.45),(1337,'fabric','Fabric','Look up current records.',3.4)]:
 put(x,341,462,f'<img src="assets/{ic}.png" style="width:94px;height:85px;object-fit:contain;margin:0 auto 37px"><h2 style="font-size:49px">{label}</h2><p style="font-size:27px;margin-top:26px">{detail}</p>',d,'card center','padding:59px 14px;height:366px',effect='float')
caption('This approval covers <i>reading evidence</i> for the current request.',4.75,856,48)
scene(10,'workspace')
kicker(100,195,'fabric','Microsoft Fabric   /   Caldova')
title(97,310,813,'Follow the fix<br><i>through Fabric.</i>',.16,97)
body(102,630,717,'How does a release lead to the right pull request?',.45)
note(103,817,639,'Administrator view',1.3)
film('workspace',1016,94,788)
scene(11,'lake')
top('fabric','Lakehouse &nbsp; / &nbsp; work_items')
mid(175,'A shared <i>release key.</i>',.03,85)
frame('shared',326,1720)
caption('The story, the <i>bug</i> and the acceptance task belong to Checkout.',.84,876,49)
underline(251,698,138,4.5)
scene(12,'pr')
top('fabric','Lakehouse &nbsp; / &nbsp; pull_requests')
mid(175,'Which change <i>fixes the bug?</i>',.05,85)
frame('draft',330,1720)
caption('The <i>work item key</i> connects the draft pull request to the bug.',1.1,880,48)
underline(663,666,151,2.23)
scene(13,'model')
top('onto','Fabric IQ &nbsp; / &nbsp; CheckoutSDLCModel','Ontology &nbsp; · &nbsp; Administrator view')
frame('inside',149,1532)
scene(14,'links')
kicker(90,181,'onto','Fabric IQ   /   Neighborhood')
title(88,287,650,'Follow the<br><i>pull request.</i>',.18,88)
for j,txt in enumerate(['Targets a repository','Includes code changes','Fixes the reported bug']):note(94,606+j*93,522,txt,1.35+1.39*j)
film('relations',741,146,1090)
scene(15,'bindings')
kicker(97,240,'onto','Fabric IQ   /   Properties')
title(93,346,543,'Lakehouse<br><i>bindings.</i>',.11,85)
film('mapping',650,205,1179,2.87)
scene(15,'instance',2.87)
top('onto','Fabric IQ &nbsp; / &nbsp; PullRequest instances')
mid(203,'How should the agent <i>read this?</i>',.06,82)
frame('prinstance',405,1766)
caption('Access tag &nbsp; <i>Developer</i> &nbsp; &nbsp; · &nbsp; &nbsp; Read route &nbsp; <i>read_pull_request</i>',.51,815,49)
scene(16,'event')
kicker(92,172,'fabric','Fabric   /   Eventhouse')
title(89,296,536,'The gateway<br>reads the<br><i>live index.</i>',.08,83)
note(96,715,483,'The pilot users cannot query the ontology directly.',.57)
film('runtime',642,169,1184)
scene(17,'metadata')
top('fabric','Eventhouse &nbsp; / &nbsp; ReleaseMetadata')
frame('route',178,1710)
caption('Source and version &nbsp; · &nbsp; <i>Relationships</i> &nbsp; · &nbsp; Access tag &nbsp; · &nbsp; Expiry',.42,892,51)
scene(18,'query')
kicker(93,200,'fabric','Fabric   /   KQL queryset')
title(90,335,541,'Which records<br><i>are current?</i>',.06,78)
note(98,640,475,'Administrator view of both roles',.35)
film('request',622,201,1211,2.62)
scene(18,'evidence',2.62)
top('fabric','Eventhouse &nbsp; / &nbsp; ReleaseMetadata','Administrator query &nbsp; · &nbsp; Both roles')
mid(155,'Where should <i>each agent</i> look?',.12,86)
frame('access',327,1512)
put(197,845,702,'<i>Developer</i> &nbsp; / &nbsp; Bug and proposed fix',.43,'serif','font-size:45px')
put(897,845,833,'<i>Product owner</i> &nbsp; / &nbsp; Story and acceptance',3.23,'serif','font-size:45px;text-align:right')
scene(19,'source')
top('ado','Azure DevOps &nbsp; / &nbsp; Checkout-Release')
title(95,241,783,'The code stays in<br><i>Azure DevOps.</i>',.14,90)
body(104,540,663,'The gateway uses Aisha’s delegated access to fetch the evidence.',1.7)
note(105,785,650,'Read-only MCP &nbsp; · &nbsp; Source permissions apply',3.71)
film('repo',982,153,797)
scene(20,'aisha')
kicker(94,225,'entra','AishaW   /   Developer')
title(90,348,560,'<i>Hold.</i>',.34,135)
body(99,555,486,'The bug confirms a duplicate receipt. A duplicate payment is unproven.',1.3)
note(98,793,464,'Bug report &nbsp; → &nbsp; Draft fix',3.16)
kicker(648,158,'foundry','Foundry Playground   /   Cited evidence')
film('a-result',648,238,1180)
scene(21,'pull')
kicker(90,180,'ado','Azure Repos   /   refunds-api')
title(89,308,663,'Reuse the<br><i>first receipt.</i>',.23,92)
body(96,604,574,'The change is still a draft. A reviewer needs to check the fix.',1.53)
film('pull',765,159,1044)
scene(22,'kim')
kicker(100,205,'entra','KimR   /   Product owner')
title(97,329,638,'Same question.<br><i>Different evidence.</i>',.23,76)
body(103,596,539,'Kim reviews the story and the acceptance task.',1.93)
note(104,799,530,'Board access only &nbsp; · &nbsp; No repository read',3.31)
kicker(746,117,'foundry','Foundry Playground')
film('kread',746,190,1056)
scene(23,'product')
kicker(94,215,'entra','KimR   /   Product owner')
title(91,335,559,'<i>Hold.</i>',.24,128)
body(98,535,499,'A retry should leave a single ledger entry. Separate refunds must still work.',1.64)
kicker(648,147,'foundry','Foundry Playground   /   Cited evidence')
film('k-result',648,223,1180)

scene(24,'pending')
mid(80,'Product acceptance <i>is open.</i>',.1,80)
frame('task',221,1310)
scene(25,'scope')
kicker(99,189,'cf','Fabric   /   ConfluenceFixture')
title(94,306,720,'Synthetic<br><i>Confluence pages.</i>',.15,83)
note(103,644,585,'Offline runbook and release checklist',1.05)
film('fixtures',799,270,1048)
put(821,733,1000,'Only Azure DevOps supplies evidence here.',2.43,'sub center')
foot('The Confluence pages are offline examples.',3.01,940)
scene(26,'dreaming')
put(100,106,1720,'Caldova &nbsp; / &nbsp; HLD-MSFT',.03,'center sub')
mid(199,'What should <i>the next review</i> do better?',.14,86)
img('loop',160,362,1600,.47)
caption('Nightly dreaming is the design. <i>This run was started by hand.</i>',2.21,875,45)
scene(27,'optimize')
top('foundry','Microsoft Foundry &nbsp; / &nbsp; Agent Optimizer','Developer &nbsp; · &nbsp; Checkout')
mid(157,'Learn from <i>past activity.</i>',.1,95)
frame('experiment',323,1736)
caption('The developer and product owner have <i>separate projects.</i>',1.14,909,47)
scene(28,'analysis')
kicker(94,200,'foundry','Run activity   /   Checkout')
title(91,317,575,'What did the<br>agent <i>see?</i>',.13,82)
body(99,596,511,'Trace the request when the user approves the read and when they decline.',1.05)
film('seek',697,284,1128)
scene(29,'findings')
top('foundry','Agent Optimizer &nbsp; / &nbsp; Findings','Developer &nbsp; · &nbsp; Model assessment')
title(89,276,586,'Start with<br><i>the answer.</i>',.18,83)
body(96,563,499,'Plans appeared before the read. Denials varied.',1.13)
film('observed',699,236,1135)
foot('The findings describe recorded traces. Candidate behavior still needs testing.',2.65,917)
scene(30,'active')
top('foundry','Skill preview &nbsp; / &nbsp; checkout-release-evidence','Before &nbsp; · &nbsp; Active')
mid(166,'What if the read <i>fails?</i>',.1,91)
frame('activepolicy',310,1440)
caption('The current rule says to <i>withhold the answer.</i>',1.08,938,47)
scene(31,'candidate')
top('foundry','Skill preview &nbsp; / &nbsp; Developer','Proposed &nbsp; · &nbsp; Inactive')
mid(161,'Wait for the <i>authorized read.</i>',.12,85)
frame('candidatepolicy',302,1470)
caption('On failure &nbsp; · &nbsp; <i>“Authorized review unavailable.”</i>',4.5,910,52)
scene(32,'developerchange')
kicker(86,210,'foundry','Aisha   /   Proposed skill')
title(87,326,589,'What did we<br><i>observe?</i>',.12,84)
body(98,618,485,'A second receipt alone cannot confirm a second payment.',1.34)
film('devpolicy',684,300,1140)
scene(33,'productchange')
kicker(89,198,'foundry','Kim   /   Proposed skill')
title(87,328,580,'What needs<br><i>acceptance?</i>',.14,79)
body(94,607,487,'The story and the task define what Kim still has to verify.',1.1)
film('productpolicy',667,192,1162)
scene(34,'check')
top('foundry','Agent Optimizer &nbsp; / &nbsp; View checks','Human review &nbsp; · &nbsp; Pending')
mid(157,'Why <i>pause</i> here?',.05,92)
kicker(170,323,'entra','Developer   /   Scan incomplete',.3,1350)
frame('incomplete',422,1580)
kicker(170,663,'entra','Product owner   /   Low-severity finding',3.83,1350)
put(170,747,1580,'',0)
fv('warning',170,755,1580,3.99)
vids[-1]=vids[-1].replace(f'data-start="{s["t"]}"',f'data-start="{s["t"]+4.01}"').replace('data-track-index="5"','data-track-index="6"')
moves.pop()
moves.append(f'tl.fromTo("#v-warning",{{opacity:0,y:16}},{{opacity:1,y:0,duration:.4}},{s["t"]+4.01}).to("#v-warning",{{opacity:0,duration:.17}},{c[35]-.18});')
scene(35,'contradiction')
kicker(87,182,'foundry','Developer   /   Worked examples')
title(84,313,640,'A record Aisha<br><i>can’t see.</i>',.12,82)
body(93,596,540,'The example expects an acceptance record. Her review returns the bug and fix.',1.11)
film('mismatch',744,176,1087)
scene(36,'review')
top('gh','GitHub &nbsp; / &nbsp; Private review','Draft &nbsp; · &nbsp; No approval recorded')
mid(165,'Review <i>both proposals.</i>',.1,86)
frame('draftreview',324,1570,4.0)
caption('Read the skill changes and regression tests in <i>Files changed.</i>',1.29,897,46)
scene(36,'reviewrequirements',4.0)
kicker(96,192,'gh','GitHub   /   Review checklist')
title(89,324,560,'Before<br><i>promotion.</i>',.17,88)
for j,txt in enumerate(['Resolve the findings.','Replay both roles.','Get the owner’s approval.']):note(96,596+j*94,483,txt,.59+j*1.48)
film('checklist',641,218,1200)
scene(37,'promotion')
top('foundry','Microsoft Foundry &nbsp; / &nbsp; Promotion','Pending explicit owner approval')
mid(199,'The original skill <i>stays active.</i>',.04,95)
frame('gate',419,964)
caption('A successful optimization run <i>still needs a decision.</i>',1.27,840,51)
scene(38,'return')
mid(167,'What gets <i>Checkout</i> moving?',.08,101)
for x,n,roleName,action,refs,d in [(157,'Aisha','Developer','Review the fix.','Bug report and draft pull request',.86),(1030,'Kim','Product owner','Verify the retry.','Test distinct refunds and record acceptance.',2.54)]:
 kicker(x,450,'entra',n+'   /   '+roleName,d,712)
 title(x,554,775,action,d+.17,76)
 note(x,709,676,refs,d+.39)
scene(39,'end')
put(80,225,1760,'Caldova Checkout',.06,'center brand',effect='big')
mid(484,'Release <i>on hold.</i> Next steps <i>clear.</i>',.36,89)
put(80,709,1760,'Company Brain &nbsp; · &nbsp; Microsoft Foundry &nbsp; · &nbsp; Fabric &nbsp; · &nbsp; API Management &nbsp; · &nbsp; Azure DevOps',1.07,'center tiny','font-size:30px')
foot('“Filaments” by Scott Buckley   ·   CC BY 4.0   ·   www.scottbuckley.com.au',1.23,957)
page=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Company Brain | Caldova | The Checkout release</title><style>{css}</style><script src="assets/gsap.min.js"></script></head><body>
<div id="film" data-composition-id="main" data-start="0" data-duration="{D}" data-fps="30" data-width="1920" data-height="1080">
<audio id="narration" class="clip" data-track-index="8" data-start="0" data-duration="{D}" src="assets/narration.wav"></audio>
<audio id="music" class="clip" data-track-index="9" data-start="0" data-duration="{D}" src="assets/music.m4a"></audio>
'''
for i,scene in enumerate(scenes):
 t=scene['t'];e=scenes[i+1]['t'] if i+1<len(scenes) else D; name=scene['name']
 page+=f'<section id="shot-{name}" class="clip" data-start="{t}" data-duration="{round(e-t,3)}" data-track-index="1" data-track-kind="graphics"><div class="plate" id="p-{name}">'+''.join(scene['items'])+'</div></section>\n'
 moves.append(f'tl.to("#p-{name}",{{opacity:0,duration:.26,ease:"power1.in"}},{e-.26});')
page+='\n'.join(vids)+'''</div><script>window.__timelines={};let tl=gsap.timeline({paused:true});\n'''+'\n'.join(moves)+'''\nwindow.__timelines["main"]=tl;</script></body></html>'''
Path('index.html').write_text(page)
