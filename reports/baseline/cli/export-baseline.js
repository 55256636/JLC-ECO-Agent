const result = {project: await eda.dmt_Project.getCurrentProjectInfo(), pages: await eda.dmt_Schematic.getAllSchematicPagesInfo(), pcbs: await eda.dmt_Pcb.getAllPcbsInfo(), schematic: {}, pcb: {}};
const page = result.pages[0];
if (!page) throw new Error('No schematic page found');
const schTab = await eda.dmt_EditorControl.openDocument(page.uuid);
result.schematic.tabId = schTab;
result.schematic.ready = await eda.dmt_EditorControl.waitForDocumentReady(schTab, 60000);
result.schematic.netlistJlc = await eda.sch_Netlist.getNetlist('JLCEDA');
result.schematic.netlistProtel2 = await eda.sch_Netlist.getNetlist('Protel2');
try {
  const f = await eda.sch_ManufactureData.getBomFile('baseline-bom', 'csv');
  result.schematic.bom = {name: f?.name, size: f?.size, type: f?.type, text: f ? await f.text() : null};
} catch (e) { result.schematic.bomError = String(e?.stack || e); }
try { result.schematic.drcVerbose = await eda.sch_Drc.check(true, false, true); } catch (e) { result.schematic.drcError = String(e?.stack || e); }
try { result.schematic.drcPassed = await eda.sch_Drc.check(true, false, false); } catch (e) { result.schematic.drcBooleanError = String(e?.stack || e); }
const pcb = result.pcbs[0];
if (pcb) {
  const pcbTab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
  result.pcb.tabId = pcbTab;
  result.pcb.ready = await eda.dmt_EditorControl.waitForDocumentReady(pcbTab, 60000);
  try { result.pcb.layers = await eda.pcb_Layer.getAllLayers(); } catch (e) { result.pcb.layerError = String(e?.stack || e); }
  try { result.pcb.drcVerbose = await eda.pcb_Drc.check(true, false, true); } catch (e) { result.pcb.drcError = String(e?.stack || e); }
  try { result.pcb.drcPassed = await eda.pcb_Drc.check(true, false, false); } catch (e) { result.pcb.drcBooleanError = String(e?.stack || e); }
  try { result.pcb.drcDetailed = await eda.pcb_Drc.checkDetailed({includeGroups: true}); } catch (e) { result.pcb.drcDetailedError = String(e?.stack || e); }
  try { result.pcb.drcResult = await eda.pcb_Drc.getDrcResult(); } catch (e) { result.pcb.drcResultError = String(e?.stack || e); }
}
return result;

