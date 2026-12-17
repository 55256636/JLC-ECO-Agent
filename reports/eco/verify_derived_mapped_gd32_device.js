const project = await eda.dmt_Project.getCurrentProjectInfo();
const projectLibraryUuid = await eda.lib_LibrariesList.getProjectLibraryUuid();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const u1 = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
const matches = await eda.lib_Device.search('ECO_GD32F103C8T6_DRAWING_W150_KEEP_LQFP48', project.uuid, undefined, undefined, 20, 1);
const candidate = matches.find(item => item.name === 'ECO_GD32F103C8T6_DRAWING_W150_KEEP_LQFP48');
if (!candidate) throw new Error('Project-local mapped GD32 candidate was not found.');
const symbol = await eda.lib_Symbol.getGeometry(candidate.symbolUuid, projectLibraryUuid, 'GD32F103C8T6.1');
const footprint = await eda.lib_Footprint.getGeometry(candidate.footprintUuid, projectLibraryUuid);
const sourceFootprint = u1?.value?.properties?.Footprint;
const sourceSymbol = u1?.value?.properties?.Symbol;
const sourcePart = u1?.value?.properties?.['Manufacturer Part'];
const target = (await eda.lib_Device.search('GD32F103C8T6', undefined, undefined, undefined, 20, 1))
  .find(item => item.name === 'GD32F103C8T6' && item.otherProperty?.['Supplier Part'] === 'C77994');
if (!symbol || !footprint || !target) throw new Error('Candidate symbol, retained footprint, or official GD32 target could not be read back.');
const pass = sourcePart === 'STM32F103C8T6' &&
  candidate.otherProperty?.['Manufacturer Part'] === 'GD32F103C8T6' &&
  candidate.symbolUuid === 'ecf3429f9b7fec7c' &&
  candidate.footprintUuid === sourceFootprint &&
  symbol.bodyBBox.maxX - symbol.bodyBBox.minX === 150 &&
  symbol.pins.length === 48 && footprint.pads.length === 48;
return {
  projectId: project.uuid,
  projectLibraryUuid,
  candidate,
  symbolGeometry: symbol,
  footprintGeometry: footprint,
  currentU1: {
    manufacturerPart: sourcePart,
    symbolUuid: sourceSymbol,
    footprintUuid: sourceFootprint,
    primitiveId: u1.value.primitiveId,
  },
  officialTargetDevice: {
    uuid: target.uuid,
    name: target.name,
    supplierPart: target.otherProperty['Supplier Part'],
    systemSymbolUuid: target.symbolUuid,
    officialFootprintUuid: target.footprintUuid,
  },
  verificationPassed: pass,
};
