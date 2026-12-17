const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const current = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
const candidate = (await eda.lib_Device.search('ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48', project.uuid, undefined, undefined, 20, 1))
  .find(item => item.name === 'ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48');
if (!current?.value || !candidate) throw new Error('U1 or mapped GD32 project-library candidate is missing.');
if (candidate.footprintUuid !== current.value.properties.Footprint) {
  throw new Error('Mapped device no longer references the exact original U1 PCB footprint; refusing replacement.');
}
out.projectId = project.uuid;
out.pageName = page.name;
out.before = current.value;
out.candidate = candidate;
out.replacement = await eda.sch_SourcePrimitiveComponent.replace({
  projectId: project.uuid,
  schematicName: 'Schematic1',
  pageName: page.name,
  primitiveId: current.value.primitiveId,
  libraryUuid: candidate.libraryUuid,
  name: candidate.name,
});
if (out.replacement?.ok) {
  out.persist = await eda.sch_SourceDocument.waitForPersistReady({projectId: project.uuid, timeoutMs: 120000});
  out.consistent = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 120000});
  out.after = await eda.sch_SourcePrimitiveComponent.get({
    projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
  });
}
return out;
