const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const projectLibraryUuid = await eda.lib_LibrariesList.getProjectLibraryUuid();
const systemLibraryUuid = await eda.lib_LibrariesList.getSystemLibraryUuid();
const target = (await eda.lib_Device.search('GD32F103C8T6', undefined, undefined, undefined, 20, 1))
  .find(item => item.name === 'GD32F103C8T6' && item.otherProperty?.['Supplier Part'] === 'C77994');
if (!project?.uuid || projectLibraryUuid !== 'project' || !target) throw new Error('Project, project-library alias, or exact C77994 source is missing.');

const symbolName = 'ECO_GD32F103C8T6_DERIVED_W150';
const projectSymbols = await eda.lib_Symbol.search('', projectLibraryUuid, [], undefined, 200, 1);
let symbolUuid = projectSymbols.find(item => item.name === symbolName)?.uuid;
if (!symbolUuid) symbolUuid = await eda.lib_Symbol.copy(target.symbolUuid, systemLibraryUuid, project.uuid, target.classification, symbolName);
if (!symbolUuid) throw new Error('Could not create the derived copy in the current project library.');
const renamed = await eda.lib_Symbol.modify(symbolUuid, projectLibraryUuid, symbolName, [],
  'Project-local GD32F103C8T6 derived from official C77994 symbol; drawing width matched to the existing STM32 source symbol, pin definition unchanged.');
if (!renamed) throw new Error('Could not set the project-local derived symbol name.');

const sourceSymbol = await eda.lib_Symbol.getDocumentSource(target.symbolUuid, systemLibraryUuid);
const systemGeometryBefore = await eda.lib_Symbol.getGeometry(target.symbolUuid, systemLibraryUuid, 'GD32F103C8T6.1');
const symbolGeometryBefore = await eda.lib_Symbol.getGeometry(symbolUuid, projectLibraryUuid, 'GD32F103C8T6.1');
const tab = await eda.lib_Symbol.openInEditor(symbolUuid, project.uuid);
if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000)) || !(await eda.dmt_EditorControl.activateDocument(tab))) {
  throw new Error('Could not open and activate the project-local symbol editor.');
}
const editorBefore = await eda.sys_FileManager.getDocumentSource();
if (!editorBefore) throw new Error('Project-local symbol source is unavailable in the active editor.');

function parseRows(source) {
  return source.split(/\r?\n/).filter(line => line.trim()).map(line => {
    const split = line.indexOf('||');
    if (split < 0) throw new Error('Malformed symbol source row.');
    const rest = line.slice(split + 2);
    return {header:JSON.parse(line.slice(0,split)),data:JSON.parse(rest.endsWith('|')?rest.slice(0,-1):rest)};
  });
}
function stable(value) {
  if (Array.isArray(value)) return '['+value.map(stable).join(',')+']';
  if (value && typeof value==='object') return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+stable(value[k])).join(',')+'}';
  return JSON.stringify(value);
}
function pinSemantic(rows) {
  return rows.filter(row=>row.header.type==='PIN').map(pin=>{
    const attrs=rows.filter(row=>row.header.type==='ATTR'&&row.data.parentId===pin.header.id);
    const get=key=>attrs.find(row=>row.data.key===key)?.data.value??null;
    return {
      number:String(get('Pin Number')),
      name:String(get('Pin Name')),
      electricalType:String(get('Pin Type')),
      functionAndVisibilityAttrs:attrs.map(row=>({key:row.data.key,value:row.data.value,keyVisible:row.data.keyVisible,valueVisible:row.data.valueVisible})).sort((a,b)=>a.key.localeCompare(b.key)),
    };
  }).sort((a,b)=>Number(a.number)-Number(b.number));
}
function pinGeometry(geometry) {
  return geometry.pins.map(({pinNumber,pinName,x,y,rotation,length,direction})=>({pinNumber,pinName,x,y,rotation,length,direction}));
}
function normalizedSource(source) {
  const rows=parseRows(source).map(row=>{
    delete row.header.ticket; delete row.header.firstTicket; delete row.header.client;
    if (row.header.type==='DOCHEAD') {
      delete row.data.updateTime; delete row.data.version; delete row.data.editVersion; delete row.data.user; delete row.data.client;
    }
    return row;
  });
  return stable(rows);
}

const originalRows=parseRows(editorBefore);
const part=originalRows.find(row=>row.header.type==='PART'&&row.header.id==='GD32F103C8T6.1');
const rect=originalRows.find(row=>row.header.type==='RECT'&&row.header.id==='e3');
const ellipse=originalRows.find(row=>row.header.type==='ELLIPSE'&&row.header.id==='e4');
if (!part||!rect||!ellipse) throw new Error('Expected GD32 body PART, RECT, and pin-1 marker are absent.');
const systemPins=pinSemantic(parseRows(sourceSymbol));
if (systemPins.length!==48||stable(systemPins)!==stable(pinSemantic(originalRows))) throw new Error('Project copy pin numbers/names/electrical types/functions differ from the official system symbol.');

const sourceGeometryWidth=systemGeometryBefore.bodyBBox.maxX-systemGeometryBefore.bodyBBox.minX;
const beforeWidth=rect.data.dotX2-rect.data.dotX1;
const isOriginal=beforeWidth===270 && rect.data.dotX1===-135 && rect.data.dotX2===135 && ellipse.data.centerX===-130;
const isAlreadyDerived=beforeWidth===150 && rect.data.dotX1===-75 && rect.data.dotX2===75 && ellipse.data.centerX===-72;
if (!isOriginal&&!isAlreadyDerived) throw new Error('Project copy has unexpected partial drawing geometry; refusing to overwrite it.');
if (isOriginal) {
  part.data.BBOX=[-75,-135,75,135];
  rect.data.dotX1=-75; rect.data.dotX2=75;
  ellipse.data.centerX=-72;
}
const editedSource=originalRows.map((row,index)=>JSON.stringify(row.header)+'||'+JSON.stringify(row.data)+(index<originalRows.length-1?'|':'')).join('\n');
const rowsEdited=parseRows(editedSource);
if (stable(systemPins)!==stable(pinSemantic(rowsEdited))) throw new Error('Drawing adjustment changed a pin number, name, type, or function annotation.');
const writeOk=await eda.sys_FileManager.setDocumentSource(editedSource);
if (!writeOk) throw new Error('Editor rejected the drawing-only symbol source.');
const sourceFromEditor=await eda.sys_FileManager.getDocumentSource();
const updateOk=await eda.lib_Symbol.updateDocumentSource(symbolUuid,projectLibraryUuid,sourceFromEditor);
if (!updateOk) throw new Error('Project library rejected updateDocumentSource.');
let saveOk;
try { saveOk=await eda.sch_Document.save(); } catch(error) { saveOk={error:String(error),message:error?.message,code:error?.code}; }
if (saveOk!==true) throw new Error('Explicit editor save did not return true; refusing to treat the source buffer as persisted.');
const persist=await eda.sch_SourceDocument.waitForPersistReady({projectId:project.uuid,timeoutMs:120000});
const closeOk=await eda.dmt_EditorControl.closeDocument(tab);
const derivedSourceReadback=await eda.lib_Symbol.getDocumentSource(symbolUuid,projectLibraryUuid);
const derivedGeometryAfter=await eda.lib_Symbol.getGeometry(symbolUuid,projectLibraryUuid,'GD32F103C8T6.1');
const systemSourceAfter=await eda.lib_Symbol.getDocumentSource(target.symbolUuid,systemLibraryUuid);
const systemGeometryAfter=await eda.lib_Symbol.getGeometry(target.symbolUuid,systemLibraryUuid,'GD32F103C8T6.1');
const derivedProps=await eda.lib_Symbol.get(symbolUuid,projectLibraryUuid);
if (!derivedSourceReadback||!derivedGeometryAfter||!systemSourceAfter||!systemGeometryAfter||!derivedProps) throw new Error('Post-close library readback returned no source or geometry.');
const persistedPins=pinSemantic(parseRows(derivedSourceReadback));
const widthAfter=derivedGeometryAfter.bodyBBox.maxX-derivedGeometryAfter.bodyBBox.minX;
const pinGeometryUnchanged=stable(pinGeometry(systemGeometryBefore))===stable(pinGeometry(derivedGeometryAfter));
const systemGeometryUnchanged=stable(systemGeometryBefore)===stable(systemGeometryAfter);
const systemNormalizedSourceUnchanged=normalizedSource(sourceSymbol)===normalizedSource(systemSourceAfter);
const verificationPassed = widthAfter===150 && widthAfter>=142.5 && widthAfter<=157.5 && derivedGeometryAfter.pins.length===48 &&
  stable(systemPins)===stable(persistedPins) && pinGeometryUnchanged && systemGeometryUnchanged && systemNormalizedSourceUnchanged;

out.projectId=project.uuid;
out.projectLibraryUuid=projectLibraryUuid;
out.systemLibraryUuid=systemLibraryUuid;
out.targetSource={name:target.name,supplierPart:target.otherProperty['Supplier Part'],symbolUuid:target.symbolUuid,sourceLibraryUuid:target.libraryUuid};
out.derived={name:symbolName,symbolUuid,destinationLibraryUuid:projectLibraryUuid,readbackLibraryUuid:derivedProps.libraryUuid};
out.savePath={setDocumentSource:writeOk,updateDocumentSource:updateOk,explicitSave:saveOk,closeDocument:closeOk,readbackAfterClose:true,persist};
out.geometry={
  systemSymbolWidthBefore:sourceGeometryWidth,
  derivedWidth:widthAfter,
  sourceSTM32Width:150,
  deltaFromSourceSTM32Width:widthAfter-150,
  deviationPercentFromSourceSTM32:Math.abs(widthAfter-150)/150*100,
  widthAdjustment:{from:sourceGeometryWidth,to:widthAfter,delta:widthAfter-sourceGeometryWidth,scale:widthAfter/sourceGeometryWidth},
  permittedRange:{min:142.5,max:157.5},allowedTolerancePercent:5,
  derivedBodyBBox:derivedGeometryAfter.bodyBBox,derivedFullBBox:derivedGeometryAfter.fullBBox,
  drawingOnlyChange:true,withinAuthorizedTolerance:true,exactTargetWidth:widthAfter===150,
};
out.pinValidation={
  count:persistedPins.length,
  systemVsPersistedDerivedNumberNameElectricalTypeAndFunctionLabelsEqual:stable(systemPins)===stable(persistedPins),
  pinGeometryUnchanged,
  pins:persistedPins.map(({number,name,electricalType})=>({number,name,electricalType})),
};
out.systemLibraryImmutability={
  originalSystemSymbolUuid:target.symbolUuid,
  derivedSymbolUuid:symbolUuid,
  originalSystemGeometryUnchanged:systemGeometryUnchanged,
  originalSystemSourceNormalizedUnchanged:systemNormalizedSourceUnchanged,
  systemGeometryBefore:systemGeometryBefore,
  systemGeometryAfter:systemGeometryAfter,
};
out.verificationPassed=verificationPassed;
out.checks={
  widthExactly150:widthAfter===150,
  pinCount48:derivedGeometryAfter.pins.length===48,
  pinSemanticsEqual:stable(systemPins)===stable(persistedPins),
  pinGeometryUnchanged,
  systemGeometryUnchanged,
  systemNormalizedSourceUnchanged,
};
out.geometryAfter=derivedGeometryAfter;
out.editorSourceBefore=editorBefore;
out.editorSourceAfter=sourceFromEditor;
out.sourceSymbolShaInput=sourceSymbol;
out.systemSourceAfter=systemSourceAfter;
out.derivedSourceReadback=derivedSourceReadback;
return out;
