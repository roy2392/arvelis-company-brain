// Editable Fabric engineering deck. Root controls the live Artifact Session.
// Load assets/attribution.json, then pass an asset-key → unchanged SVG text map.
export function buildSlides(presentation, spec, assets) {
  const required=['fabric','data-factory','eventhouse','kql-database','lakehouse','pipeline','notebook','onelake','data-agent','mirrored-database','graph-model'];
  for (const key of required) if (typeof assets?.[key] !== 'string' || !assets[key].includes('<svg')) throw new Error(`Missing official Fabric SVG: ${key}`);
  if (spec.slides.length !== 19 || spec.durationMinutes !== 60) throw new Error('Expected the reviewed 19-slide, 60-minute narrative');
  presentation.slides.keep([]);
  const C={ink:'#242424',muted:'#5D6264',green:'#117865',deep:'#063B37',aqua:'#0C9D8B',pale:'#F2FAF7',line:'#C7DCD5',white:'#FFFFFF'};
  const font=spec.font || 'Segoe UI';
  function block(s,x,y,w,h,fill) {return s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill,line:{fill:'none',width:0}});}
  function text(s,value,x,y,w,h,size=28,color=C.ink,bold=false) {
    const shape=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
    shape.text=value;shape.text.insets=0;shape.text.style={typeface:font,fontSize:size,color,bold};return shape;
  }
  function line(s,x,y,w,h=2,color=C.line) {return block(s,x,y,w,h,color);}
  function arrow(s,x,y,w=40,h=14,dir='right',color=C.green) {return s.shapes.add({geometry:dir+'Arrow',position:{left:x,top:y,width:w,height:h},fill:color,line:{fill:'none',width:0}});}
  function icon(s,key,x,y,size=72) {return s.images.add({svg:assets[key],alt:`Microsoft Fabric ${key.replaceAll('-',' ')} official icon`,fit:'contain',position:{left:x,top:y,width:size,height:size}});}
  function item(s,key,title,body,x,y,w=230,size=64) {
    icon(s,key,x,y,size);text(s,title,x,y+size+15,w,58,27,C.ink,true);
    if(body)text(s,body,x,y+size+79,w,70,22,C.muted);
  }
  function footer(s,d,i,dark=false) {
    const color=dark?'#C2E9DE':C.muted;
    if(d.footer)text(s,d.footer,64,620,1152,45,20,dark?'#DBF6ED':C.green);
    text(s,`${d.time} min`,64,681,230,22,15,color);
    text(s,String(i+1).padStart(2,'0'),1172,679,44,24,17,color);
  }
  function title(s,d) {text(s,d.title,64,62,1152,110,48,C.ink,false);}
  function entity(s,name,key,x,y,w=286) {
    block(s,x,y,w,140,C.pale);line(s,x,y,w,3,C.green);
    text(s,name,x+20,y+22,w-40,42,29,C.deep,true);text(s,key,x+20,y+86,w-40,34,22,C.muted);
  }
  spec.slides.forEach((d,i)=>{
    const dark=d.kind.startsWith('demo-');
    const s=presentation.slides.add({width:1280,height:720,background:{fill:dark?C.deep:C.white}});
    s.speakerNotes.text=d.notes;
    if(d.kind==='cover') {
      text(s,'Microsoft Fabric',64,72,720,42,30,C.green);
      text(s,d.title,64,192,775,178,68,C.ink,false);
      text(s,d.caption,67,407,700,84,30,C.muted);
      icon(s,'fabric',907,208,280);
      text(s,'Independent reference implementation',64,601,800,34,23,C.green);
      text(s,'60-minute engineering deep dive',64,653,800,26,20,C.muted);
      text(s,'November 2026',1020,653,196,26,18,C.muted);
      return;
    }
    if(dark) {
      text(s,'Live demonstration',64,70,780,38,25,'#80E2C6');
      text(s,d.title,64,154,720,170,65,C.white,false);
      if(d.kind==='demo-engineering') {
        icon(s,'lakehouse',965,92,160);
        text(s,'One Lakehouse and shortcut targets',70,370,830,42,30,C.white);
        text(s,'Mirror progress and raw availability',70,432,830,42,30,C.white);
        text(s,'Batch pipeline and notebook contract',70,494,830,42,30,C.white);
        text(s,'6',984,372,170,148,118,'#80E2C6');text(s,'minutes',990,520,170,35,25,'#C2E9DE');
      } else {
        icon(s,'data-agent',965,92,160);
        text(s,'Entity and relationship bindings',70,370,770,42,30,C.white);
        text(s,'One published source and returned evidence',70,432,830,42,30,C.white);
        text(s,'Deployment and Terraform boundaries',70,494,830,42,30,C.white);
        text(s,'5',984,372,170,148,118,'#80E2C6');text(s,'minutes',990,520,170,35,25,'#C2E9DE');
      }
      footer(s,d,i,true);return;
    }
    title(s,d);
    if(d.kind==='inventory') {
      text(s,'8',64,200,260,172,138,C.green);text(s,'authored\ntarget items',70,382,290,98,34,C.ink);
      const rows=[['eventhouse','Eventhouse and KQL database','Engineering staging and raw availability'],['lakehouse','One Lakehouse and native mirror','17 semantic tables on one Lakehouse surface'],['pipeline','One pipeline and one notebook','Five batch activities with explicit normalization'],['data-agent','Ontology and data agent','Semantic bindings and published access']];
      rows.forEach(([k,t,b],j)=>{const y=184+j*103;icon(s,k,440,y,63);text(s,t,532,y+1,680,39,28,C.ink,true);text(s,b,532,y+45,680,36,23,C.muted);});
    } else if(d.kind==='topology') {
      icon(s,'notebook',64,232,58);text(s,'Batch normalization',140,220,295,42,27,C.ink,true);
      text(s,'Jira / generated GitHub\nKQL and approved CRM',140,269,290,72,22,C.muted);arrow(s,414,290,35,14);
      icon(s,'mirrored-database',64,367,58);text(s,'Snowflake mirror',140,357,295,42,27,C.ink,true);
      text(s,'Snapshot and changes',140,406,290,43,22,C.muted);arrow(s,414,415,35,14);
      icon(s,'kql-database',64,503,58);text(s,'KQL raw availability',140,492,295,42,27,C.ink,true);
      text(s,'5-minute export target',140,541,290,43,22,C.muted);arrow(s,414,545,35,14);
      block(s,465,184,365,405,C.pale);line(s,465,184,365,3,C.green);
      icon(s,'lakehouse',487,204,56);text(s,'One Lakehouse',560,213,250,45,29,C.deep,true);
      text(s,'Tables / dbo',487,290,315,39,27,C.ink,true);text(s,'11 managed Delta tables',487,335,315,38,22,C.muted);
      line(s,487,382,321,1,C.line);
      text(s,'Tables / snowflake',487,402,321,39,27,C.ink,true);text(s,'6 internal table shortcuts',487,447,321,38,22,C.muted);
      line(s,487,494,321,1,C.line);
      text(s,'Files / raw',487,510,321,39,27,C.ink,true);text(s,'4 inspection shortcuts',487,552,321,32,22,C.muted);
      text(s,'bindings',842,249,90,28,18,C.green);arrow(s,846,285,66,14);
      item(s,'fabric','Ontology','15 entities / 17 tables',944,198,270,60);
      text(s,'context',1041,378,150,28,20,C.green);arrow(s,988,375,14,28,'down');
      text(s,'queries',842,450,90,28,18,C.green);arrow(s,846,486,66,14,'left');
      item(s,'data-agent','Published agent','One selected source',944,414,270,54);
    } else if(d.kind==='orchestration') {
      icon(s,'pipeline',64,190,86);text(s,'RefreshCompanyBrain',176,205,940,45,32,C.ink,true);
      text(s,'Jira Copy',64,320,220,45,30,C.ink);arrow(s,272,333,65);
      text(s,'Generated GitHub',368,300,380,45,30,C.ink);text(s,'Three sequential activities',368,351,395,38,23,C.muted);arrow(s,769,333,65);
      icon(s,'notebook',876,294,60);text(s,'Normalization',951,303,265,42,29,C.ink,true);
      line(s,64,421,1152,2,C.line);
      icon(s,'mirrored-database',64,464,70);text(s,'Snowflake CDC',158,461,430,45,30,C.ink,true);text(s,'Independent replication',158,514,430,38,23,C.muted);
      icon(s,'kql-database',664,464,70);text(s,'KQL OneLake export',758,461,458,45,30,C.ink,true);text(s,'5-minute target latency',758,514,458,38,23,C.muted);
    } else if(d.kind==='normalization') {
      icon(s,'notebook',64,205,98);text(s,'11 engineering\nDelta tables',64,346,414,112,42,C.green);text(s,'Explicit schemas and keys',64,493,440,74,25,C.muted);
      const rows=[['Read','Latest Jira row per issue key and approved input snapshots'],['Normalize','Typed fields, stable identifiers and explicit bridge rows'],['Write','Overwrite each declared table, then read it back']];
      rows.forEach(([t,b],j)=>{const y=200+j*128;text(s,t,563,y,620,43,32,C.ink,true);text(s,b,563,y+52,620,68,27,C.muted);});
      text(s,'Mirror shortcuts are read-only.',64,572,440,32,22,C.green);
    } else if(d.kind==='readiness') {
      const stages=[['Sources','Source state and progress'],['Tables','Types, keys and row content'],['Bindings','17 tables and ontology context'],['Consumer','Access and evidence in the intended client']];
      line(s,89,244,1030,3,C.line);
      stages.forEach(([t,b],j)=>{const x=64+j*294;block(s,x,210,70,70,C.white);text(s,String(j+1),x,207,70,68,52,C.green);text(s,t,x,312,270,52,32,C.ink,true);text(s,b,x,384,260,104,28,C.muted);});
      text(s,'Each boundary has its own owner and observed time.',64,545,1135,45,28,C.ink);
    } else if(d.kind==='snowflake') {
      const cols=[['mirrored-database','Native mirror','Source replication','Snapshot and changes\nSix selected tables\nSource prerequisites'],['onelake','Internal shortcut','Common Lakehouse','OneLake target\nTables / snowflake\nNo additional copy'],['lakehouse','Compatible Iceberg','Different source setup','Eligible table files\nStorage permissions\nMetadata access']];
      cols.forEach(([k,t,state,b],j)=>{const x=64+j*397;icon(s,k,x,192,86);text(s,t,x,308,365,48,32,C.ink,true);text(s,state,x,372,360,36,24,j<2?C.green:C.muted,j<2);text(s,b,x,435,365,140,26,C.muted);});
    } else if(d.kind==='ontology') {
      entity(s,'CustomerAccount','Key  AccountId',64,253,300);entity(s,'SupportCase','Key  CaseId',490,253,300);entity(s,'JiraIssue','Key  IssueKey',916,253,300);
      arrow(s,383,309,84,17,'left');arrow(s,809,309,84,17);
      text(s,'AccountId',385,220,115,30,20,C.green);text(s,'Bridge keys',800,220,124,30,20,C.green);
      text(s,'15',64,458,150,85,62,C.green);text(s,'entity types',64,539,290,42,26,C.muted);
      text(s,'19',490,458,150,85,62,C.green);text(s,'semantic relationships',490,539,340,42,26,C.muted);
      text(s,'17',916,458,150,85,62,C.green);text(s,'bound tables',916,539,300,42,26,C.muted);
    } else if(d.kind==='binding') {
      icon(s,'lakehouse',64,194,70);text(s,'dbo.customer_accounts',154,212,495,44,31,C.ink,true);
      line(s,64,285,482,2,C.line);text(s,'AccountId',64,313,260,42,28,C.ink);text(s,'Key column',336,317,210,37,23,C.muted);line(s,64,370,482,1,C.line);
      text(s,'AccountName',64,400,270,42,28,C.ink);text(s,'Typed column',336,405,210,37,23,C.muted);line(s,64,457,482,1,C.line);
      arrow(s,588,335,72,17);
      text(s,'CustomerAccount',720,209,496,47,34,C.green,true);text(s,'Key property',720,313,496,42,28,C.ink);text(s,'AccountName property',720,400,496,42,28,C.ink);
      line(s,64,507,1152);text(s,'dbo.case_issues bridge',64,540,490,42,27,C.ink,true);arrow(s,588,550,72,17);text(s,'CaseEscalatesToIssue',720,540,496,42,27,C.green,true);
    } else if(d.kind==='lifecycle') {
      const rows=[['lakehouse','Data','Mirror progress, raw export and batch writes'],['data-agent','Ontology context','Publish definitions; refresh context on its own clock'],['graph-model','Optional graph','Eligible bindings, materialization and explicit refresh']];
      rows.forEach(([k,a,b],j)=>{const y=205+j*132;icon(s,k,64,y,64);text(s,a,154,y+8,330,48,31,j<2?C.green:C.ink,true);text(s,b,536,y+9,680,84,28,C.muted);if(j<2)line(s,64,y+106,1152);});
    } else if(d.kind==='querypaths') {
      text(s,'Question',64,277,225,51,35,C.ink);text(s,'Approved client',64,340,240,50,24,C.muted);arrow(s,296,301,75,17);
      item(s,'data-agent','Published agent','Plans the query',430,222,310,90);arrow(s,758,301,78,17);
      item(s,'lakehouse','One Lakehouse','SQL over 17 selected tables',899,222,317,90);
      text(s,'Ontology context',430,490,420,47,30,C.green,true);text(s,'Entities, keys and relationships',430,544,700,42,25,C.muted);arrow(s,470,424,15,46,'up');
    } else if(d.kind==='prerequisites') {
      text(s,'The customer owns\nthe environment',64,209,495,160,46,C.green);text(s,'Deployment consumes\nreviewed inputs',64,425,495,105,30,C.muted);
      const r=[['Capacity','Region, workload eligibility and tenant settings'],['Identities','Deployment authority and consumer access'],['Connections','Approved source access and credential custody'],['Data contracts','Schemas, exact keys and an approved input bundle']];
      r.forEach(([a,b],j)=>{const y=197+j*98;text(s,a,643,y,570,37,28,C.ink,true);text(s,b,643,y+43,570,55,24,C.muted);});
    } else if(d.kind==='deploy') {
      const stages=[['Capture','Definitions, contracts and ownership'],['Prepare sources','Six-table mirror and four raw exports'],['Create shortcuts','Exact paths, no conflicting overwrite'],['Verify data','All 17 source and table contracts'],['Switch consumers','Bind, publish and rehearse'],['Adopt + retire','Review state and legacy dependencies']];
      stages.forEach(([t,b],j)=>{const x=64+(j%3)*405,y=196+Math.floor(j/3)*203;text(s,String(j+1).padStart(2,'0'),x,y,100,66,48,C.green);text(s,t,x,y+79,342,50,30,C.ink,true);text(s,b,x,y+137,330,59,24,C.muted);if(j%3<2)arrow(s,x+279,y+27,69,14);});
    } else if(d.kind==='ownership') {
      const r=[['Fabric REST workflow','Bind and publish Generation 2 definitions'],['Fabric Terraform','Adopt retained items, mirror and shortcut bindings'],['Snowflake Terraform','Manage scoped source objects and CDC prerequisites'],['Azure Terraform','Manage serving infrastructure and runtime bindings']];
      r.forEach(([a,b],j)=>{const y=190+j*100;text(s,a,64,y,425,48,29,C.green,true);text(s,b,540,y,676,70,27,C.ink);if(j<3)line(s,64,y+83,1152);});
    } else if(d.kind==='access') {
      const r=[['Ingestion','Source connection','Reads approved source tables'],['Deployment','Operator identity','Creates and publishes Fabric items'],['Query','Requesting user','Reads permitted Fabric data'],['Hosting','Managed identity','Reads Azure service dependencies']];
      r.forEach(([verb,actor,detail],j)=>{const y=193+j*98;text(s,verb,64,y,255,44,31,C.green);text(s,actor,368,y,375,44,29,C.ink,true);text(s,detail,780,y+2,436,62,25,C.muted);});
    } else if(d.kind==='operations') {
      icon(s,'pipeline',64,195,82);text(s,'Source or schema change',190,207,985,45,32,C.ink,true);text(s,'Update the contract, transformation and binding',190,260,1000,45,28,C.muted);
      icon(s,'notebook',64,336,82);text(s,'Partial refresh or interrupted deployment',190,346,985,45,32,C.ink,true);text(s,'Inspect state, resume known work and reconcile unknown outcomes',190,400,1000,80,28,C.muted);
      icon(s,'data-agent',64,484,82);text(s,'New users or greater demand',190,490,985,45,32,C.ink,true);text(s,'Recheck access, capacity, freshness and monitoring',190,544,1000,45,28,C.muted);
    } else if(d.kind==='decisions') {
      text(s,'Source strategy',64,211,540,55,36,C.green,true);text(s,'Access pattern and freshness target',64,280,540,81,29,C.ink);
      text(s,'Entity model',704,211,510,55,36,C.green,true);text(s,'Authoritative keys and relationship rules',704,280,510,81,29,C.ink);
      text(s,'Environment',64,409,540,55,36,C.green,true);text(s,'Capacity, identities and permissions',64,478,540,81,29,C.ink);
      text(s,'Operating owner',704,409,510,55,36,C.green,true);text(s,'Monitoring, recovery and schema changes',704,478,510,81,29,C.ink);
    } else throw new Error(`Unknown reviewed slide layout: ${d.kind}`);
    footer(s,d,i);
  });
  return presentation.slides.items.map((slide,i)=>({index:i+1,id:slide.id,title:spec.slides[i].title}));
}
