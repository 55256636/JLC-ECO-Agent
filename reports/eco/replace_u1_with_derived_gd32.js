const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const current = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
const candidate = (await eda.lib_Device.search('ECO_GD32F103C8T6_DRAWING_W150_KEEP_LQFP48', project.uuid, undefined, undefined, 20, 1))
  .find(item => item.name === 'ECO_GD32F103C8T6_DRAWING_W150_KEEP_LQFP48');
if (!current?.value || !candidate) throw new Error('U1 or the exact derived GD32 project candidate is missing.');
const sourceMpn = current.value.properties['Manufacturer Part'];
if (sourceMpn !== 'STM32F103C8T6') throw new Error(`Refusing replacement: current U1 manufacturer part is ${sourceMpn}.`);
if (candidate.otherProperty?.['Manufacturer Part'] !== 'GD32F103C8T6' || candidate.otherProperty?.['Supplier Part'] !== 'C77994') {
  throw new Error('Refusing replacement: candidate is not the exact GD32F103C8T6 C77994 device.');
}
if (candidate.footprintUuid !== current.value.properties.Footprint || candidate.symbolUuid !== 'ecf3429f9b7fec7c') {
  throw new Error('Refusing replacement: candidate no longer uses the derived symbol and original U1 footprint.');
}
const symbolGeometry = await eda.lib_Symbol.getGeometry(candidate.symbolUuid, 'project', 'GD32F103C8T6.1');
const footprintGeometry = await eda.lib_Footprint.getGeometry(candidate.footprintUuid, 'project');
if (!symbolGeometry || symbolGeometry.bodyBBox.maxX-symbolGeometry.bodyBBox.minX !== 150 || symbolGeometry.pins.length !== 48 ||
    !footprintGeometry || footprintGeometry.pads.length !== 48) throw new Error('Derived symbol or retained footprint failed final live preflight.');

out.projectId = project.uuid;
out.schematicName = 'Schematic1';
out.pageName = page.name;
out.candidate = candidate;
out.before = current.value;
out.beforeSchematicNetlist = await eda.sch_Netlist.getNetlist('JLCEDA');
out.derivedSymbolGeometryPreflight = symbolGeometry;
out.retainedFootprintGeometryPreflight = footprintGeometry;
out.replaceOperation = await eda.sch_SourcePrimitiveComponent.replace({
  projectId: project.uuid,
  schematicName: 'Schematic1',
  pageName: page.name,
  primitiveId: current.value.primitiveId,
  libraryUuid: project.uuid,
  name: candidate.name,
});
if (!out.replaceOperation?.ok) {
  out.status = out.replaceOperation?.error?.code ?? 'REPLACE_FAILED_WITHOUT_CODE';
  return out;
}
out.status = 'REPLACE_ACCEPTED';
out.persist = await eda.sch_SourceDocument.waitForPersistReady({projectId: project.uuid, timeoutMs: 120000});
out.consistent = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 120000});
out.save = await eda.sch_Document.save();
out.after = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
out.afterSchematicNetlist = await eda.sch_Netlist.getNetlist('JLCEDA');
out.afterSymbolGeometry = await eda.lib_Symbol.getGeometry(out.after.value.properties.Symbol, 'project', out.after.value.subPartName);
return out;
