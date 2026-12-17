const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
out.projectId = project.uuid;
out.schematicU1 = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
out.schematicNetlist = await eda.sch_Netlist.getNetlist('JLCEDA');
const items = project.data.flatMap(board => [board.schematic, board.pcb].filter(Boolean));
const pcbInfo = items.find(item => item.itemType === 'PCB');
const tab = await eda.dmt_EditorControl.openDocument(pcbInfo.uuid);
if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000)) || !(await eda.dmt_EditorControl.activateDocument(tab))) {
  throw new Error('Could not open isolated PCB for read-only rejection verification.');
}
out.pcbNetlistRaw = await eda.pcb_Net.getNetlist();
const pcbNetlist = typeof out.pcbNetlistRaw === 'string' ? JSON.parse(out.pcbNetlistRaw) : out.pcbNetlistRaw;
out.pcbU1 = Object.values(pcbNetlist.components ?? {}).find(item => item.props?.Designator === 'U1') ?? null;
out.pcbU1FootprintGeometry = out.pcbU1
  ? await eda.lib_Footprint.getGeometry(out.pcbU1.props.Footprint, 'project')
  : null;
out.footprintGeometryAfter = await eda.lib_Footprint.getGeometry(out.schematicU1.value.properties.Footprint, 'project');
return out;
