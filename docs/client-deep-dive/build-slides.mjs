// Reproducible editable slide authoring for an Artifact Tool presentation.
// Call only inside an Artifact Session transaction for live delivery.
export function buildSlides(presentation, spec) {
  presentation.slides.keep([]);
  const navy = '#102D35', teal = '#087D70', gray = '#455B61';
  function text(slide, value, x, y, w, h, size = 26, color = navy, bold = false) {
    const shape = slide.shapes.add({geometry:'textbox', position:{left:x,top:y,width:w,height:h}, fill:'none', line:{fill:'none',width:0}});
    shape.text = value;
    shape.text.insets = 0;
    shape.text.style = {fontFamily:spec.font,fontSize:size,color,bold};
    return shape;
  }
  function flow(slide, labels, y) {
    labels.forEach((label,i)=>{
      const x = 72 + i*400;
      slide.shapes.add({geometry:'rect',position:{left:x,top:y,width:336,height:112},fill:'#EDF5F3',line:{fill:'#B9D4CF',width:1}});
      text(slide,label,x+20,y+23,296,78,27,navy,true);
      if(i<labels.length-1) slide.shapes.add({geometry:'rightArrow',position:{left:x+352,top:y+44,width:34,height:23},fill:teal,line:{fill:'none',width:0}});
    });
  }
  spec.slides.forEach((data,i)=>{
    const slide=presentation.slides.add({width:1280,height:720,background:{fill:'#FFFFFF'}});
    slide.speakerNotes.text=data.notes;
    if(data.kind==='cover') {
      text(slide,'ARVELIS',72,64,460,30,22,teal,true);
      text(slide,data.title,72,165,1136,175,58,navy,true);
      text(slide,data.subtitle,72,390,1020,55,30,gray);
      text(slide,'Fabric · Snowflake · Jira · generated GitHub scenarios',72,485,1136,42,25,gray);
      text(slide,'Reference implementation · November 2026',72,620,1050,32,20,gray);
      return;
    }
    text(slide,data.title,72,60,1136,108,44,navy,true);
    text(slide,'ARVELIS COMPANY BRAIN',72,667,780,24,16,gray);
    text(slide,`${data.time} min   ·   ${i+1}`,1000,667,208,24,16,gray);
    if(data.rows) {
      const table=slide.tables.add({rows:data.rows.length,columns:2,left:72,top:192,width:1136,height:data.rows.length*75,columnWidths:[330,806],values:data.rows});
      table.borders.assign({fill:'#D7E1E0',width:0.6,style:'solid'});
      table.cells.block({row:0,column:0,rowCount:data.rows.length,columnCount:2}).assign({fill:'#FFFFFF',textStyle:{fontFamily:spec.font,fontSize:25,color:navy},margins:{left:16,right:18,top:14,bottom:12}});
      table.cells.block({row:0,column:0,rowCount:data.rows.length,columnCount:1}).assign({fill:'#EDF5F3',textStyle:{fontFamily:spec.font,fontSize:25,color:navy,bold:true}});
    } else if(data.kind==='flow') {
      flow(slide,data.nodes,200);
      if(data.secondFlow) flow(slide,data.secondFlow,374);
      if(data.bullets) data.bullets.forEach((s,j)=>text(slide,s,88,365+j*72,1100,62,26,gray));
    } else if(data.kind==='demo') {
      text(slide,data.prompt,72,190,1136,190,30,navy);
      data.steps.forEach((s,j)=>text(slide,`${j+1}   ${s}`,88,407+j*48,1100,43,25,gray));
    } else if(data.bullets) {
      data.bullets.forEach((s,j)=>text(slide,s,88,205+j*99,1100,85,30,navy));
    }
    if(data.footer) text(slide,data.footer,72,606,1136,48,22,teal);
  });
  return presentation.slides.items.map((slide,i)=>({index:i+1,id:slide.id,title:spec.slides[i].title}));
}
