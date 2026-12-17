const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const source = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: 'P1', designator: 'U1',
});
const candidate = (await eda.lib_Device.search('ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48', project.uuid, undefined, undefined, 20, 1))
  .find(item => item.name === 'ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48');
if (!candidate) throw new Error('Mapped project-library device not found.');
out.sourceFootprintUuid = source.value.properties.Footprint;
out.candidateFootprintUuid = candidate.footprintUuid;
out.candidateDevice = candidate;
out.geometries = {};
for (const libraryUuid of ['project', project.uuid]) {
  const key = libraryUuid === 'project' ? 'projectAlias' : 'projectUuid';
  try {
    out.geometries[key] = {
      libraryUuid,
      source: await eda.lib_Footprint.getGeometry(source.value.properties.Footprint, libraryUuid),
      candidate: await eda.lib_Footprint.getGeometry(candidate.footprintUuid, libraryUuid),
      symbol: await eda.lib_Symbol.getGeometry(candidate.symbolUuid, libraryUuid, 'ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48.1'),
    };
  } catch (error) {
    out.geometries[key] = { libraryUuid, error: { name: error?.name, message: error?.message ?? String(error) } };
  }
}
return out;
