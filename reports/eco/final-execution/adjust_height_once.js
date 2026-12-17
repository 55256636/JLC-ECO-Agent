// Last user-authorized geometry change; never changes pin records or system libraries.
const out={};const p=await eda.dmt_Project.getCurrentProjectInfo();
const uuid='f1dc793e8f511a89';const part='GD32F103C8T6.1';
function parse(s){return s.split(/\r?\n/).filter(x=>x.trim()).map(x=>{const i=x.indexOf('||');return {h:JSON.parse(x.slice(0,i)),d:JSON.parse(x.slice(i+2).replace(/\|$/,''))};});}
function stable(v){if(Array.isArray(v))return '['+v.map(stable).join(',')+']';if(v&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';return JSON.stringify(v);}
function pins(rows){const pp=rows.filter(r=>r.h.type==='PIN');const ids=new Set(pp.map(r=>r.h.id));return rows.filter(r=>r.h.type==='PIN'||r.h.type==='ATTR'&&ids.has(r.d.parentId)).map(r=>({type:r.h.type,id:r.h.id,data:r.d}));}
const sys=await eda.lib_LibrariesList.getSystemLibraryUuid();const systemUuid='0f7b4420d18b4dab9a5bf5e3f83965f1';
out.systemGeometryBefore=await eda.lib_Symbol.getGeometry(systemUuid,sys,part);
out.footprintBefore=await eda.lib_Footprint.getGeometry('b54faa56988440b3bc8f4ec657d1dca3','project');
out.sourceBefore=await eda.lib_Symbol.getDocumentSource(uuid,'project');out.geometryBefore=await eda.lib_Symbol.getGeometry(uuid,'project',part);
if(out.geometryBefore.fullBBox.maxX-out.geometryBefore.fullBBox.minX!==150||out.geometryBefore.fullBBox.maxY-out.geometryBefore.fullBBox.minY!==250)throw new Error('Expected preserved W150 H250 derived symbol.');
const tab=await eda.lib_Symbol.openInEditor(uuid,p.uuid);
if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(tab,60000)||!await eda.dmt_EditorControl.activateDocument(tab))throw new Error('Isolated derived symbol editor unavailable.');
out.editorBefore=await eda.sys_FileManager.getDocumentSource();
const rows=parse(out.editorBefore);out.pinRecordsBefore=pins(rows);
const rect=rows.find(r=>r.h.type==='RECT'&&r.h.id==='e3');const mark=rows.find(r=>r.h.type==='ELLIPSE'&&r.h.id==='e4');
if(!rect||!mark)throw new Error('Drawing rectangle or marker missing.');
out.drawingBefore={rect:{...rect.d},marker:{...mark.d}};
rect.d.dotY1=-115;rect.d.dotY2=115;mark.d.centerY=-110;
out.drawingAfter={rect:{...rect.d},marker:{...mark.d}};
if(stable(out.pinRecordsBefore)!==stable(pins(rows)))throw new Error('Height adjustment changed a pin or its attribute.');
const source=rows.map((r,i)=>JSON.stringify(r.h)+'||'+JSON.stringify(r.d)+(i<rows.length-1?'|':'')).join('\n');
out.setSource=await eda.sys_FileManager.setDocumentSource(source);
if(!out.setSource)throw new Error('EDA rejected project-local source.');
out.updateSource=await eda.lib_Symbol.updateDocumentSource(uuid,'project',await eda.sys_FileManager.getDocumentSource());
out.save=await eda.sch_Document.save();if(!out.updateSource||out.save!==true)throw new Error('Explicit local save failed.');
out.close=await eda.dmt_EditorControl.closeDocument(tab);
out.sourceAfter=await eda.lib_Symbol.getDocumentSource(uuid,'project');out.geometryAfter=await eda.lib_Symbol.getGeometry(uuid,'project',part);
out.pinRecordsAfter=pins(parse(out.sourceAfter));
out.systemGeometryAfter=await eda.lib_Symbol.getGeometry(systemUuid,sys,part);
out.footprintAfter=await eda.lib_Footprint.getGeometry('b54faa56988440b3bc8f4ec657d1dca3','project');
out.checks={width150:out.geometryAfter.fullBBox.maxX-out.geometryAfter.fullBBox.minX===150,height230:out.geometryAfter.fullBBox.maxY-out.geometryAfter.fullBBox.minY===230,pins48:out.geometryAfter.pins.length===48,pinAndAttributeRecordsUnchanged:stable(out.pinRecordsBefore)===stable(out.pinRecordsAfter),systemGeometryUnchanged:stable(out.systemGeometryBefore)===stable(out.systemGeometryAfter),footprintUnchanged:stable(out.footprintBefore)===stable(out.footprintAfter)};
out.projectId=p.uuid;out.symbolUuid=uuid;out.status=Object.values(out.checks).every(Boolean)?'HEIGHT_ADJUSTMENT_VERIFIED':'HEIGHT_ADJUSTMENT_CHECK_FAILED';return out;
