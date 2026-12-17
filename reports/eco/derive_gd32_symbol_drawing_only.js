const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const systemLibraryUuid = await eda.lib_LibrariesList.getSystemLibraryUuid();
const target = (await eda.lib_Device.search('GD32F103C8T6', undefined, undefined, undefined, 20, 1))
  .find(item => item.name === 'GD32F103C8T6' && item.otherProperty?.['Supplier Part'] === 'C77994');
if (!project?.uuid || !target) throw new Error('Project or exact GD32F103C8T6 C77994 source was not found.');

const symbolName = 'ECO_GD32F103C8T6_DRAWING_W150_R2';
const existingSymbols = await eda.lib_Symbol.search(symbolName, project.uuid, undefined, undefined, 20, 1);
let symbolUuid = existingSymbols.find(item => item.name === symbolName)?.uuid;
if (!symbolUuid) symbolUuid = await eda.lib_Symbol.copy(
  target.symbolUuid, systemLibraryUuid, project.uuid, target.classification, symbolName,
);
if (!symbolUuid) throw new Error('Copying the system symbol into the project library failed.');
const sourceSymbol = await eda.lib_Symbol.getDocumentSource(target.symbolUuid, target.libraryUuid);
const sourceGeometry = await eda.lib_Symbol.getGeometry(target.symbolUuid, target.libraryUuid, 'GD32F103C8T6.1');
const tab = await eda.lib_Symbol.openInEditor(symbolUuid, project.uuid);
if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000))) throw new Error('Derived symbol editor did not become ready.');
const editorBefore = await eda.sys_FileManager.getDocumentSource();
if (!editorBefore) throw new Error('Could not read project-local derived symbol source.');

function parseRows(source) {
  return source.split(/\r?\n/).filter(line => line.trim()).map(line => {
    const split = line.indexOf('||');
    if (split < 0) throw new Error('Malformed symbol source row.');
    const rest = line.slice(split + 2);
    return { header: JSON.parse(line.slice(0, split)), data: JSON.parse(rest.endsWith('|') ? rest.slice(0, -1) : rest) };
  });
}
function stable(value) {
  if (Array.isArray(value)) return '[' + value.map(stable).join(',') + ']';
  if (value && typeof value === 'object') return '{' + Object.keys(value).sort().map(k => JSON.stringify(k) + ':' + stable(value[k])).join(',') + '}';
  return JSON.stringify(value);
}
function pinSemantic(rows) {
  const pins = rows.filter(row => row.header.type === 'PIN');
  return pins.map(pin => {
    const attrs = rows.filter(row => row.header.type === 'ATTR' && row.data.parentId === pin.header.id);
    const attr = key => attrs.find(row => row.data.key === key)?.data.value ?? null;
    return {
      number: String(attr('Pin Number')),
      name: String(attr('Pin Name')),
      electricalType: String(attr('Pin Type')),
      functionAndVisibilityAttrs: attrs.map(row => ({key: row.data.key, value: row.data.value, keyVisible: row.data.keyVisible, valueVisible: row.data.valueVisible})).sort((a,b) => a.key.localeCompare(b.key)),
    };
  }).sort((a,b) => Number(a.number) - Number(b.number));
}
function pinRows(rows) {
  return rows.filter(row => row.header.type === 'PIN' || (row.header.type === 'ATTR' && ['Pin Number','Pin Name','Pin Type'].includes(row.data.key)))
    .map(row => ({type:row.header.type,id:row.header.id,data:row.data}));
}
const rowsBefore = parseRows(editorBefore);
const body = rowsBefore.filter(row => row.header.type === 'RECT' && row.header.id === 'e3');
if (body.length !== 1 || body[0].data.dotX1 !== -135 || body[0].data.dotX2 !== 135) {
  throw new Error('Expected the unmodified GD32 body frame [-135,135]; refusing a broader geometry rewrite.');
}
const pin1Marker = rowsBefore.filter(row => row.header.type === 'ELLIPSE' && row.header.id === 'e4');
if (pin1Marker.length !== 1 || pin1Marker[0].data.centerX !== -130) {
  throw new Error('Expected the unmodified pin-1 drawing marker at x=-130; refusing a broader geometry rewrite.');
}
const originalPinSemantics = pinSemantic(parseRows(sourceSymbol));
const localPinSemanticsBefore = pinSemantic(rowsBefore);
if (originalPinSemantics.length !== 48 || stable(originalPinSemantics) !== stable(localPinSemanticsBefore)) {
  throw new Error('Project-local symbol copy differs from system pin number/name/type/function labels before editing.');
}
const originalRowsStable = rowsBefore.map(stable);
const pinRowsBefore = stable(pinRows(rowsBefore));

body[0].data.dotX1 = -75;
body[0].data.dotX2 = 75;
pin1Marker[0].data.centerX = Math.round(-130 * (150 / 270));
const editorAfterRequestedChange = rowsBefore.map((row, index) => JSON.stringify(row.header) + '||' + JSON.stringify(row.data) + (index < rowsBefore.length - 1 ? '|' : '')).join('\n');
const rowsAfter = parseRows(editorAfterRequestedChange);
const allowedChangedRows = rowsBefore.filter((row, i) => originalRowsStable[i] !== stable(rowsAfter[i]));
const changedIds = new Set(allowedChangedRows.map(row => row.header.type + ':' + row.header.id));
if (allowedChangedRows.length !== 2 || !changedIds.has('RECT:e3') || !changedIds.has('ELLIPSE:e4')) {
  throw new Error('Refusing source write: detected changes outside the body frame and pin-1 drawing marker.');
}
const pinSemanticsAfter = pinSemantic(rowsAfter);
if (stable(originalPinSemantics) !== stable(pinSemanticsAfter)) throw new Error('Pin number/name/type, labels, or pin coordinates changed.');
if (pinRowsBefore !== stable(pinRows(rowsAfter))) throw new Error('A pin or pin-attribute record changed during the drawing-only edit.');

const writeOk = await eda.sys_FileManager.setDocumentSource(editorAfterRequestedChange);
if (!writeOk) throw new Error('Editor rejected the project-local symbol source update.');
const editorAfterWrite = await eda.sys_FileManager.getDocumentSource();
if (!editorAfterWrite || stable(pinSemantic(parseRows(editorAfterWrite))) !== stable(originalPinSemantics)) {
  throw new Error('Readback pin semantic verification failed.');
}
const updateOk = await eda.lib_Symbol.updateDocumentSource(symbolUuid, project.uuid, editorAfterWrite);
if (!updateOk) throw new Error('Project-local symbol library rejected the derived source update.');
const geometryAfter = await eda.lib_Symbol.getGeometry(symbolUuid, 'project', 'GD32F103C8T6.1');
const persist = await eda.sch_SourceDocument.waitForPersistReady({projectId: project.uuid, timeoutMs: 120000});
await eda.dmt_EditorControl.closeDocument(tab);

const sourceBody = sourceGeometry?.bodyBBox;
const derivedBody = geometryAfter?.bodyBBox;
const originalWidth = sourceBody.maxX - sourceBody.minX;
const targetWidth = derivedBody.maxX - derivedBody.minX;
const deviationPercent = Math.abs(targetWidth - 150) / 150 * 100;

out.projectId = project.uuid;
out.systemLibraryUuid = systemLibraryUuid;
out.targetSource = {name: target.name, supplierPart: target.otherProperty['Supplier Part'], symbolUuid: target.symbolUuid, sourceLibraryUuid: target.libraryUuid};
out.derived = {name: symbolName, symbolUuid, destinationLibrary: 'project'};
out.geometry = {
  systemSymbolWidthBefore: originalWidth,
  derivedWidth: targetWidth,
  sourceSTM32Width: 150,
  deltaFromSourceSTM32Width: targetWidth - 150,
  deviationPercentFromSourceSTM32: deviationPercent,
  widthAdjustment: {from:originalWidth,to:targetWidth,delta:targetWidth-originalWidth,scale:targetWidth/originalWidth},
  permittedRange: {min:142.5,max:157.5},
  allowedTolerancePercent: 5,
  requestedFrame: [-75, sourceBody.minY, 75, sourceBody.maxY],
  derivedBodyBBox: derivedBody,
  derivedFullBBox: geometryAfter.fullBBox,
  pinCount: geometryAfter.pins.length,
  drawingOnlyChange: true,
  withinAuthorizedTolerance: targetWidth >= 142.5 && targetWidth <= 157.5,
  exactTargetWidth: targetWidth === 150,
};
out.pinValidation = {
  systemVsProjectCopyBefore: true,
  systemVsDerivedAfter: stable(originalPinSemantics) === stable(pinSemanticsAfter),
  count: pinSemanticsAfter.length,
  pins: pinSemanticsAfter.map(({number,name,electricalType}) => ({number,name,electricalType})),
  changedSourceRows: allowedChangedRows.map(row => ({type: row.header.type, id: row.header.id, fields: row.header.type === 'RECT' ? ['dotX1','dotX2'] : ['centerX']})),
};
out.geometryAfter = geometryAfter;
out.editorSourceBefore = editorBefore;
out.editorSourceAfter = editorAfterWrite;
out.sourceSymbolShaInput = sourceSymbol;
out.persist = persist;
return out;
