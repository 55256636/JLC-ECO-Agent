const out = {};
out.project = await eda.dmt_Project.getCurrentProjectInfo();
out.pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
if (!out.project?.uuid || !out.pages?.length) throw new Error('Project or schematic pages are unavailable.');
const page = out.pages[0];
const schematicName = 'Schematic1';
out.pageIdentity = { projectId: out.project.uuid, schematicName, pageName: page.name, pageUuid: page.uuid };
out.components = {};
for (const designator of ['U1', 'C5', 'C6', 'C7', 'C8']) {
  out.components[designator] = await eda.sch_SourcePrimitiveComponent.get({
    projectId: out.project.uuid, schematicName, pageName: page.name, designator,
  });
}
const sourceU1 = out.components.U1.value;
out.systemLibraryUuid = await eda.lib_LibrariesList.getSystemLibraryUuid();
out.libraries = await eda.lib_LibrariesList.getAllLibrariesList();
out.libraryParts = {};
for (const lcsc of ['C113797', 'C106245']) {
  out.libraryParts[lcsc] = await eda.lib_Device.getByLcscIds(lcsc, undefined, true);
}
for (const term of ['GD32F103C8T6', 'CC0603JRNPO9BN300', 'CC0603JRNPO9BN100']) {
  out.librarySearch = out.librarySearch || {};
  out.librarySearch[term] = await eda.lib_Device.search(term, undefined, undefined, undefined, 20, 1);
}
const targetMcu = out.librarySearch.GD32F103C8T6[0];
if (!targetMcu || targetMcu.name !== 'GD32F103C8T6' || targetMcu.otherProperty?.['Supplier Part'] !== 'C77994') {
  throw new Error('Could not uniquely identify the exact GD32F103C8T6 library candidate (C77994).');
}
out.sourceMcuSymbol = await eda.lib_Symbol.getDocumentSource(sourceU1.properties.Symbol, 'project');
out.targetMcuSymbol = await eda.lib_Symbol.getDocumentSource(targetMcu.symbolUuid, targetMcu.libraryUuid);
out.sourceMcuSymbolGeometry = await eda.lib_Symbol.getGeometry(sourceU1.properties.Symbol, 'project', sourceU1.subPartName);
out.targetMcuSymbolGeometry = await eda.lib_Symbol.getGeometry(targetMcu.symbolUuid, targetMcu.libraryUuid, 'GD32F103C8T6.1');
out.sourceFootprintGeometry = await eda.lib_Footprint.getGeometry(sourceU1.properties.Footprint, 'project');
out.targetFootprintGeometry = await eda.lib_Footprint.getGeometry(targetMcu.footprintUuid, targetMcu.libraryUuid);
const pagesInfo = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const schematicTab = await eda.dmt_EditorControl.openDocument(pagesInfo[0].uuid);
if (!schematicTab || !(await eda.dmt_EditorControl.waitForDocumentReady(schematicTab, 60000))) throw new Error('Schematic page not ready.');
if (!(await eda.dmt_EditorControl.activateDocument(schematicTab))) throw new Error('Could not activate schematic page.');
out.schematicNetlistBefore = await eda.sch_Netlist.getNetlist('JLCEDA');
const schematicBomFile = await eda.sch_ManufactureData.getBomFile('eco-before-schematic-bom', 'csv');
out.schematicBomBefore = schematicBomFile ? await schematicBomFile.text() : null;
out.schematicDrcBefore = await eda.sch_Drc.check(true, false, true);
const projectItems = out.project.data.flatMap(board => [board.schematic, board.pcb].filter(Boolean));
const pcbInfo = projectItems.find(item => item.itemType === 'PCB');
if (!pcbInfo) throw new Error('PCB not found in project tree.');
const pcbTab = await eda.dmt_EditorControl.openDocument(pcbInfo.uuid);
if (!pcbTab || !(await eda.dmt_EditorControl.waitForDocumentReady(pcbTab, 60000))) throw new Error('PCB not ready.');
if (!(await eda.dmt_EditorControl.activateDocument(pcbTab))) throw new Error('Could not activate PCB.');
out.pcbNetlistBefore = await eda.pcb_Net.getNetlist();
const pcbBomFile = await eda.pcb_ManufactureData.getBomFile('eco-before-pcb-bom', 'csv');
out.pcbBomBefore = pcbBomFile ? await pcbBomFile.text() : null;
out.pcbDrcBefore = await eda.pcb_Drc.checkDetailed({ includeGroups: true });
return out;
