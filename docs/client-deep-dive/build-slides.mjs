// Editable Fabric technical deck. Call in a dedicated Artifact Session.
export function buildSlides(presentation, spec) {
  presentation.slides.keep([]);
  const navy='#102D35', teal='#087D70', gray='#455B61', pale='#EDF5F3', line='#C5D8D4';
  function rect(s,x,y,w,h,fill=pale) {
    return s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill,line:{fill:'none',width:0}});
  }
  function text(s,v,x,y,w,h,size=26,color=navy,bold=false) {
    const shape=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
    shape.text=v; shape.text.insets=0;
    shape.text.style={typeface:spec.font,fontSize:size,color,bold};
    return shape;
  }
  function arrow(s,x,y,w=40,h=24,direction='right') {
    s.shapes.add({geometry:direction+'Arrow',position:{left:x,top:y,width:w,height:h},fill:teal,line:{fill:'none',width:0}});
  }
  function node(s,title,body,x,y,w=250,h=110) {
    rect(s,x,y,w,h); rect(s,x,y,5,h,teal);
    text(s,title,x+18,y+14,w-36,60,24,navy,true);
    if(body) text(s,body,x+18,y+73,w-36,h-77,20,gray);
  }
  function numberedRows(s,rows) {
    rows.forEach(([title,body],j)=>{
      const y=188+j*100;
      text(s,String(j+1).padStart(2,'0'),72,y,60,60,38,teal,true);
      text(s,title,155,y+2,370,72,27,navy,true);
      text(s,body,550,y+3,640,75,27,gray);
      if(j<rows.length-1) rect(s,155,y+83,1035,1,line);
    });
  }
  spec.slides.forEach((d,i)=>{
    const s=presentation.slides.add({width:1280,height:720,background:{fill:'#FFFFFF'}});
    s.speakerNotes.text=d.notes;
    if(d.kind==='cover') {
      text(s,'ARVELIS COMPANY BRAIN',72,64,1000,32,22,teal,true);
      text(s,d.title,72,160,1136,170,64,navy,true);
      text(s,d.subtitle,72,365,1040,100,32,gray);
      text(s,d.caption,72,535,1100,42,27,navy);
      rect(s,72,605,1136,2,line);
      text(s,'Fabric reference implementation',72,637,800,30,20,gray);
      text(s,'November 2026',980,637,228,30,20,gray);
      return;
    }
    text(s,d.title,72,60,1136,102,44,navy,true);
    text(s,`${d.time} min`,72,672,350,24,17,gray);
    text(s,String(i+1).padStart(2,'0'),1160,669,48,26,18,gray);
    if(d.kind==='table') {
      const values=[d.columns,...d.rows], rowH=d.rows.length===3?105:80;
      const table=s.tables.add({rows:values.length,columns:d.columns.length,left:72,top:180,width:1136,height:values.length*rowH,columnWidths:d.widths,values});
      table.borders.assign({fill:line,width:0.6,style:'solid'});
      table.cells.block({row:0,column:0,rowCount:values.length,columnCount:d.columns.length}).assign({fill:'#FFFFFF',textStyle:{typeface:spec.font,fontSize:25,color:navy},margins:{left:16,right:16,top:15,bottom:10}});
      table.cells.block({row:0,column:0,rowCount:1,columnCount:d.columns.length}).assign({fill:navy,textStyle:{typeface:spec.font,fontSize:25,color:'#FFFFFF',bold:true}});
      table.cells.block({row:1,column:0,rowCount:d.rows.length,columnCount:1}).assign({fill:pale,textStyle:{typeface:spec.font,fontSize:25,color:navy,bold:true}});
    } else if(d.kind==='steps'||d.kind==='demo') {
      numberedRows(s,d.steps);
    } else if(d.kind==='columns') {
      d.columns.forEach((col,k)=>{
        const x=72+k*596;
        text(s,col.title,x,192,540,50,32,teal,true);
        rect(s,x,250,520,2,line);
        col.body.forEach((v,j)=>text(s,v,x,285+j*73,530,60,28,navy));
      });
    } else if(d.kind==='topology') {
      node(s,'Jira source','REST records',72,185,220,112);
      node(s,'Data Factory','Copy activity',350,185,220,112);
      node(s,'Eventhouse','KQL staging',628,185,220,112);
      node(s,'Spark notebook','Normalization',906,185,278,112);
      [300,578,856].forEach(x=>arrow(s,x,229,40,23));
      node(s,'Snowflake','Source tables',72,365,220,112);
      node(s,'Data Factory','Six Copy activities',350,365,220,112);
      node(s,'Landing lakehouse','Six Delta tables',628,365,250,112);
      node(s,'Engineering lakehouse','Eleven Delta tables',906,365,278,112);
      arrow(s,300,409); arrow(s,578,409); arrow(s,1030,312,24,37,'down');
      arrow(s,741,489,24,30,'down'); arrow(s,1030,489,24,30,'down');
      rect(s,628,532,556,54,navy);
      text(s,'Ontology context and data-agent sources',646,545,520,36,24,'#FFFFFF',true);
      text(s,'Sources and refresh',72,534,510,45,25,gray);
    } else if(d.kind==='orchestration') {
      node(s,'Jira Copy','REST into KQL',72,205,270,115);
      node(s,'Generated GitHub','Three sequential activities',410,205,340,115);
      arrow(s,356,250,40,23);
      node(s,'Snowflake Copy','Six independent table copies',72,420,678,115);
      rect(s,785,260,3,220,teal); rect(s,750,260,36,3,teal); rect(s,750,478,36,3,teal);
      arrow(s,788,358,55,24);
      node(s,'Normalization notebook','Waits for both branches',870,314,338,130);
      text(s,'Successful upstream activities unlock the notebook.',72,557,1136,42,25,gray);
    } else if(d.kind==='ontology') {
      node(s,'CustomerAccount','Key: AccountId',72,225,300,125);
      node(s,'SupportCase','Key: CaseId',490,225,300,125);
      node(s,'JiraIssue','Key: IssueKey',908,225,300,125);
      arrow(s,399,275,64,24,'left'); arrow(s,817,275,64,24);
      text(s,'CaseForCustomer matches AccountId.',72,392,1136,44,28,navy);
      text(s,'CaseEscalatesToIssue uses an explicit bridge.',72,447,1136,44,28,navy);
      text(s,'15 entity types',72,535,340,42,30,teal,true);
      text(s,'19 relationships',475,535,340,42,30,teal,true);
      text(s,'17 bound tables',875,535,340,42,30,teal,true);
    } else if(d.kind==='querypaths') {
      node(s,'Question','Approved MCP client',72,215,260,130);
      node(s,'Published data agent','Plans and executes queries',432,215,340,130);
      node(s,'Lakehouse sources','SQL over prepared tables',900,215,308,130);
      arrow(s,355,267,54,24); arrow(s,801,267,65,24);
      node(s,'Ontology context','Entities, keys and relationships',432,457,340,118);
      arrow(s,587,374,24,60,'up');
      text(s,'Read-only semantics',640,391,440,40,24,gray);
      text(s,'Source refresh and optional graph refresh have separate lifecycles.',72,591,1136,35,23,gray);
    } else if(d.kind==='deploy') {
      const stages=[['1  Plan','Validate inputs and target'],['2  Create','Workspace and nine items'],['3  Initialize','Stage inputs and KQL schemas'],['4  Refresh + verify','Run and compare source tables'],['5  Bind + publish','Ontology and data agent'],['6  Adopt + connect','Terraform and client access']];
      stages.forEach(([title,body],j)=>{
        const x=72+(j%3)*400, y=205+Math.floor(j/3)*220;
        node(s,title,body,x,y,336,135);
        if(j%3<2)arrow(s,x+351,y+53,34,23);
      });
      text(s,'Provisioning',72,171,1136,30,19,gray);
      text(s,'Readiness and handoff',72,390,1136,30,19,gray);
    }
    if(d.footer) text(s,d.footer,72,622,1136,42,22,teal);
  });
  return presentation.slides.items.map((s,i)=>({index:i+1,id:s.id,title:spec.slides[i].title}));
}
