// User-authorized project-local drawing/pin-layout change. No device replacement here.
const out={};
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(project.uuid!=='0047f4b4413763fd63a0b9355bd01c41b03620b8946be1315ceb0a42c6f597d3') throw new Error('Wrong isolated project.');
const page=(await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const u1=await eda.sch_SourcePrimitiveComponent.get({projectId:project.uuid,schematicName:'Schematic1',pageName:page.name,designator:'U1'});
if(u1?.value?.properties?.['Manufacturer Part']!=='STM32F103C8T6') throw new Error('Unexpected U1 before layout change.');
const systemUuid=await eda.lib_LibrariesList.getSystemLibraryUuid();
const systemSymbol='0f7b4420d18b4dab9a5bf5e3f83965f1';
const systemBefore=await eda.lib_Symbol.getDocumentSource(systemSymbol,systemUuid);
const systemGeometryBefore=await eda.lib_Symbol.getGeometry(systemSymbol,systemUuid,'GD32F103C8T6.1');
const originalSource=await eda.lib_Symbol.getDocumentSource(u1.value.properties.Symbol,'project');
const priorDerivedSource=await eda.lib_Symbol.getDocumentSource('ecf3429f9b7fec7c','project');
const footprintBefore=await eda.lib_Footprint.getGeometry(u1.value.properties.Footprint,'project');
function parse(source){return source.split(/\r?\n/).filter(x=>x.trim()).map(x=>{const i=x.indexOf('||');return {h:JSON.parse(x.slice(0,i)),d:JSON.parse(x.slice(i+2).replace(/\|$/,''))};});}
function stable(v){if(Array.isArray(v))return '['+v.map(stable).join(',')+']';if(v&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';return JSON.stringify(v);}
function pins(rows){return rows.filter(r=>r.h.type==='PIN').map(r=>{const attrs=rows.filter(a=>a.h.type==='ATTR'&&a.d.parentId===r.h.id);const attr=k=>attrs.find(a=>a.d.key===k)?.d.value;return {row:r,attrs,number:String(attr('Pin Number')),name:attr('Pin Name'),type:attr('Pin Type')};}).sort((a,b)=>+a.number-+b.number);}
function semantic(rows){return pins(rows).map(p=>({number:p.number,name:p.name,type:p.type,pinFields:Object.fromEntries(Object.entries(p.row.d).filter(([k])=>!['x','y','rotation','partId','zIndex'].includes(k))),attrs:p.attrs.map(a=>Object.fromEntries(Object.entries(a.d).filter(([k])=>!['x','y','rotation','align','partId','parentId','zIndex'].includes(k)))).sort((a,b)=>a.key.localeCompare(b.key))}));}
const referencePins=pins(parse(originalSource));
const priorSemantic=semantic(parse(priorDerivedSource));
if(referencePins.length!==48||priorSemantic.length!==48)throw new Error('Need 48 source and target pins.');
const name='ECO_GD32F103C8T6_PINLAYOUT_W150';
const existing=(await eda.lib_Symbol.search('', 'project', [], undefined,200,1)).find(x=>x.name===name);
if(existing)throw new Error('Layout symbol already exists; refusing to overwrite the previous experiment.');
const symbolUuid=await eda.lib_Symbol.copy('0f7b4420d18b4dab9a5bf5e3f83965f1',systemUuid,project.uuid,[],name);
if(!symbolUuid)throw new Error('Project-local derived symbol copy failed.');
if(!await eda.lib_Symbol.modify(symbolUuid,'project',name,[],'Project-local GD32 pin layout: STM32 row order, x coordinates inward by 10, exact electrical semantics preserved.'))throw new Error('Rename failed.');
out.projectId=project.uuid;out.symbolUuid=symbolUuid;out.symbolName=name;out.priorDerivedSource=priorDerivedSource;out.originalSource=originalSource;
out.originalGeometry=await eda.lib_Symbol.getGeometry(u1.value.properties.Symbol,'project',u1.value.subPartName);
out.beforeGeometry=await eda.lib_Symbol.getGeometry(symbolUuid,'project','GD32F103C8T6.1');
out.systemBefore=systemBefore;out.systemGeometryBefore=systemGeometryBefore;out.footprintBefore=footprintBefore;
const tab=await eda.lib_Symbol.openInEditor(symbolUuid,project.uuid);
if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(tab,60000)||!await eda.dmt_EditorControl.activateDocument(tab))throw new Error('Project-local symbol editor not ready.');
const editorBefore=await eda.sys_FileManager.getDocumentSource();
out.editorBefore=editorBefore;
const rows=parse(editorBefore);const derivedPins=pins(rows);
if(stable(priorSemantic)!==stable(semantic(rows)))throw new Error('Official GD32 copy differs from preserved derived pin semantics.');
const layout=[];
for(const p of derivedPins){
 const src=referencePins.find(x=>x.number===p.number);if(!src)throw new Error('Missing pin reference '+p.number);
 const shift=src.row.d.x<0?10:-10;
 const before={...p.row.d};
 p.row.d.x=src.row.d.x+shift;p.row.d.y=src.row.d.y;p.row.d.rotation=src.row.d.rotation;
 if(p.row.d.length!==src.row.d.length)throw new Error('Pin length mismatch; not authorized to change length.');
 for(const a of p.attrs){const sa=src.attrs.find(x=>x.d.key===a.d.key);if(sa){a.d.x=sa.d.x===null?null:sa.d.x+shift;a.d.y=sa.d.y;a.d.rotation=sa.d.rotation;a.d.align=sa.d.align;}else{const dx=p.row.d.x-before.x,dy=p.row.d.y-before.y;if(typeof a.d.x==='number')a.d.x+=dx;if(typeof a.d.y==='number')a.d.y+=dy;}}
 layout.push({number:p.number,name:p.name,type:p.type,reference:{...src.row.d},before,after:{...p.row.d}});
}
const rect=rows.find(r=>r.h.type==='RECT'&&r.h.id==='e3');
const ellipse=rows.find(r=>r.h.type==='ELLIPSE'&&r.h.id==='e4');
if(!rect||!ellipse)throw new Error('Expected drawing primitives missing.');
out.drawingBefore={rectangle:{...rect.d},marker:{...ellipse.d}};
rect.d.dotX1=-65;rect.d.dotX2=65;rect.d.dotY1=-125;rect.d.dotY2=125;
ellipse.d.centerX=-62;ellipse.d.centerY=-120;
// Do not insert a synthetic PART.BBOX: actual drawing and pin extents must determine geometry.
for(const r of rows.filter(r=>r.h.type==='PART'))delete r.d.BBOX;
out.drawingAfter={rectangle:{...rect.d},marker:{...ellipse.d}};
if(stable(priorSemantic)!==stable(semantic(rows)))throw new Error('Layout editing changed pin identity, electrical type or function values.');
const edited=rows.map((r,i)=>JSON.stringify(r.h)+'||'+JSON.stringify(r.d)+(i<rows.length-1?'|':'')).join('\n');
out.setSource=await eda.sys_FileManager.setDocumentSource(edited);
if(!out.setSource)throw new Error('EDA rejected layout source.');
const actual=await eda.sys_FileManager.getDocumentSource();
out.updateSource=await eda.lib_Symbol.updateDocumentSource(symbolUuid,'project',actual);
out.save=await eda.sch_Document.save();
if(!out.updateSource||out.save!==true)throw new Error('Explicit project-local symbol save failed.');
out.close=await eda.dmt_EditorControl.closeDocument(tab);
out.afterSource=await eda.lib_Symbol.getDocumentSource(symbolUuid,'project');
out.afterGeometry=await eda.lib_Symbol.getGeometry(symbolUuid,'project','GD32F103C8T6.1');
out.systemAfter=await eda.lib_Symbol.getDocumentSource(systemSymbol,systemUuid);
out.systemGeometryAfter=await eda.lib_Symbol.getGeometry(systemSymbol,systemUuid,'GD32F103C8T6.1');
out.footprintAfter=await eda.lib_Footprint.getGeometry(u1.value.properties.Footprint,'project');
out.pinLayout=layout;out.semanticBefore=priorSemantic;out.semanticAfter=semantic(parse(out.afterSource));
out.checks={pinCount48:out.afterGeometry?.pins?.length===48,pinSemanticsIdentical:stable(priorSemantic)===stable(out.semanticAfter),systemGeometryIdentical:stable(systemGeometryBefore)===stable(out.systemGeometryAfter),systemSourceIdentical:systemBefore===out.systemAfter,footprintIdentical:stable(footprintBefore)===stable(out.footprintAfter)};
out.effectiveWidth=out.afterGeometry.fullBBox.maxX-out.afterGeometry.fullBBox.minX;
out.bodyWidth=out.afterGeometry.bodyBBox.maxX-out.afterGeometry.bodyBBox.minX;
out.widthDeviationPercent=Math.abs(out.effectiveWidth-150)/150*100;
out.checks.effectiveWidthInAuthorizedRange=out.effectiveWidth>=142.5&&out.effectiveWidth<=157.5;
out.status=Object.values(out.checks).every(Boolean)?'LAYOUT_VERIFIED_NOT_REPLACED':'LAYOUT_CHECK_FAILED';
return out;
