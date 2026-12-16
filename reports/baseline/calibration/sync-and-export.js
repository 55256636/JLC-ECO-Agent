const out = {commands: [], before: {pcb:{}}, sync: {}, after: {pcb:{}}};
const project = await eda.dmt_Project.getCurrentProjectInfo();
out.project = {uuid: project?.uuid, name: project?.name};
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
if (!pages?.length || !pcbs?.length) throw new Error('Expected schematic and PCB in calibrated copy');
const schTab = await eda.dmt_EditorControl.openDocument(pages[0].uuid);
if (!schTab || !(await eda.dmt_EditorControl.waitForDocumentReady(schTab, 60000))) throw new Error('Schematic did not become ready');
await eda.dmt_EditorControl.activateDocument(schTab);
try { out.before.schematicDrcVerbose = await eda.sch_Drc.check(true, false, true); } catch (e) { out.before.schematicDrcError = String(e?.stack || e); }
try { out.before.schematicDrcPassed = await eda.sch_Drc.check(true, false, false); } catch (e) { out.before.schematicDrcBooleanError = String(e?.stack || e); }
const pcbTab = await eda.dmt_EditorControl.openDocument(pcbs[0].uuid);
if (!pcbTab || !(await eda.dmt_EditorControl.waitForDocumentReady(pcbTab, 60000))) throw new Error('PCB did not become ready');
if (!(await eda.dmt_EditorControl.activateDocument(pcbTab))) throw new Error('PCB activation failed');
async function exportState(target) {
  const nf = await eda.pcb_ManufactureData.getNetlistFile('calibration-pcb-netlist', 'JLCEDA');
  const bf = await eda.pcb_ManufactureData.getBomFile('calibration-pcb-bom', 'csv');
  target.netlist = {name:nf?.name,size:nf?.size,type:nf?.type,text:nf ? await nf.text() : null};
  target.bom = {name:bf?.name,size:bf?.size,type:bf?.type,text:bf ? await bf.text() : null};
  target.netlistParsed = await eda.pcb_Net.getNetlist();
}
await exportState(out.before.pcb);
try { out.before.pcbDrcVerbose = await eda.pcb_Drc.check(true, false, true); } catch (e) { out.before.pcbDrcError = String(e?.stack || e); }
try { out.before.pcbDrcPassed = await eda.pcb_Drc.check(true, false, false); } catch (e) { out.before.pcbDrcBooleanError = String(e?.stack || e); }
try { out.before.pcbDrcDetailed = await eda.pcb_Drc.checkDetailed({includeGroups:true}); } catch (e) { out.before.pcbDrcDetailedError = String(e?.stack || e); }
out.sync.called = true;
try { out.sync.returnValue = await eda.pcb_Document.importChanges(undefined, true); }
catch (e) { out.sync.error = String(e?.stack || e); }
if (out.sync.returnValue === true) {
  out.sync.saveReturn = await eda.pcb_Document.save();
  await exportState(out.after.pcb);
  try { out.after.pcbDrcVerbose = await eda.pcb_Drc.check(true, false, true); } catch (e) { out.after.pcbDrcError = String(e?.stack || e); }
  try { out.after.pcbDrcPassed = await eda.pcb_Drc.check(true, false, false); } catch (e) { out.after.pcbDrcBooleanError = String(e?.stack || e); }
  try { out.after.pcbDrcDetailed = await eda.pcb_Drc.checkDetailed({includeGroups:true}); } catch (e) { out.after.pcbDrcDetailedError = String(e?.stack || e); }
}
return out;

