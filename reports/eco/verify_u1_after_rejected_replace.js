const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
out.projectId = project.uuid;
out.u1 = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
const projectItems = project.data.flatMap(board => [board.schematic, board.pcb].filter(Boolean));
const pcbInfo = projectItems.find(item => item.itemType === 'PCB');
const tab = await eda.dmt_EditorControl.openDocument(pcbInfo.uuid);
if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000))) throw new Error('PCB not ready for read-only verification.');
if (!(await eda.dmt_EditorControl.activateDocument(tab))) throw new Error('Could not activate PCB.');
const netlist = JSON.parse(await eda.pcb_Net.getNetlist());
out.pcbU1 = Object.values(netlist.components).find(item => item.props?.Designator === 'U1');
out.pcbU1FootprintGeometry = out.pcbU1
  ? await eda.lib_Footprint.getGeometry(out.pcbU1.props.Footprint, 'project')
  : null;
return out;
