const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const current = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: 'P1', designator: 'U1',
});
out.projectId = project.uuid;
out.currentU1 = current.value;
out.candidates = await eda.lib_Device.search('ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48', project.uuid, undefined, undefined, 20, 1);
const candidate = out.candidates.find(item => item.name === 'ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48');
if (candidate) {
  out.candidate = candidate;
  try { out.detail = await eda.lib_Device.get(candidate.uuid, candidate.libraryUuid); }
  catch (error) { out.detailError = { name: error?.name, message: error?.message ?? String(error) }; }
  out.candidateFootprintGeometry = await eda.lib_Footprint.getGeometry(candidate.footprintUuid, candidate.libraryUuid);
  out.sourceFootprintGeometry = await eda.lib_Footprint.getGeometry(current.value.properties.Footprint, project.uuid);
  out.candidateSymbolGeometry = await eda.lib_Symbol.getGeometry(candidate.symbolUuid, candidate.libraryUuid, 'ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48.1');
}
return out;
