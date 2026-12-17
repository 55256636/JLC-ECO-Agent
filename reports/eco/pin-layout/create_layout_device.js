const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const projectLibraryUuid = await eda.lib_LibrariesList.getProjectLibraryUuid();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const u1 = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
const target = (await eda.lib_Device.search('GD32F103C8T6', undefined, undefined, undefined, 20, 1))
  .find(item => item.name === 'GD32F103C8T6' && item.otherProperty?.['Supplier Part'] === 'C77994');
const symbolUuid = 'f1dc793e8f511a89';
const symbol = await eda.lib_Symbol.getGeometry(symbolUuid, projectLibraryUuid, 'GD32F103C8T6.1');
const footprintUuid = u1?.value?.properties?.Footprint;
const footprint = await eda.lib_Footprint.getGeometry(footprintUuid, 'project');
if (!project?.uuid || !u1?.value || u1.value.properties?.['Manufacturer Part'] !== 'STM32F103C8T6' || !target || !footprintUuid || !footprint) {
  throw new Error('Project, original U1, exact GD32 source device, or original footprint is missing.');
}
if (!symbol || symbol.fullBBox.maxX - symbol.fullBBox.minX !== 150 || symbol.pins.length !== 48) {
  throw new Error('The project-local derived symbol does not read back as width 150 with 48 pins.');
}
const deviceName = 'ECO_GD32F103C8T6_PINLAYOUT_W150_KEEP_LQFP48';
const existing = await eda.lib_Device.search(deviceName, project.uuid, undefined, undefined, 20, 1);
if (existing.some(item => item.name === deviceName)) throw new Error('A mapped candidate with this exact name already exists; refusing a second create.');

out.before = {
  projectId: project.uuid,
  pageName: page.name,
  u1Designator: 'U1',
  u1ManufacturerPart: u1.value.properties['Manufacturer Part'],
  sourceSymbolUuid: u1.value.properties.Symbol,
  retainedFootprintUuid: footprintUuid,
  retainedFootprint: u1.value.properties.FootprintName,
  targetPart: target.name,
  targetSupplierPart: target.otherProperty['Supplier Part'],
  derivedSymbolUuid: symbolUuid,
  derivedSymbolName: 'ECO_GD32F103C8T6_PINLAYOUT_W150',
  projectLibraryUuid,
  derivedSymbolBodyBBox: symbol.bodyBBox,
  derivedSymbolFullBBox: symbol.fullBBox,
  derivedSymbolPins: symbol.pins,
  footprintGeometry: footprint,
};
try { out.createResult = await eda.lib_Device.create(
  project.uuid,
  deviceName,
  target.classification,
  {
    symbol: {uuid: symbolUuid, libraryUuid: project.uuid},
    footprint: {uuid: footprintUuid, libraryUuid: project.uuid},
  },
    'Isolated ECO project-local GD32 symbol using the existing calibrated STM32 LQFP-48 footprint. Authorized drawing and pin-coordinate layout tolerance adaptation; preserve 48 physical pin numbers, PCB geometry, and all net associations.',
  {
    designator: 'U', addIntoBom: true, addIntoPcb: true,
    manufacturer: 'GigaDevice', manufacturerId: 'GD32F103C8T6', supplier: 'LCSC', supplierId: 'C77994',
    otherProperty: {
      'Manufacturer': 'GigaDevice(兆易创新)',
      'Manufacturer Part': 'GD32F103C8T6',
      'Supplier': 'LCSC',
      'Supplier Part': 'C77994',
      'Supplier Footprint': 'LQFP-48(7x7)',
      'Datasheet': 'https://www.gd32mcu.com/data/documents/datasheet/GD32F103xx%20Datasheet_Rev3.4.pdf',
      'ECO Footprint Mapping': 'Exact existing calibrated STM32 LQFP-48 project footprint; retain original geometry SHA256 a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6',
    },
  },
); } catch (error) {
  out.createError = {name:error?.name,message:error?.message,code:error?.code,serialized:JSON.stringify(error)};
  return out;
}
if (!out.createResult) throw new Error('lib_Device.create returned no candidate UUID.');
out.candidateSearch = await eda.lib_Device.search(deviceName, project.uuid, undefined, undefined, 20, 1);
out.createdCandidate = out.candidateSearch.find(item => item.name === deviceName) ?? null;
out.afterFootprintGeometry = await eda.lib_Footprint.getGeometry(footprintUuid, 'project');
out.afterSymbolGeometry = await eda.lib_Symbol.getGeometry(symbolUuid, 'project', 'GD32F103C8T6.1');
out.persist = await eda.sch_SourceDocument.waitForPersistReady({projectId: project.uuid, timeoutMs: 120000});
if (!out.createdCandidate) throw new Error('Project library search could not read back the mapped candidate.');
if (JSON.stringify(out.afterFootprintGeometry) !== JSON.stringify(footprint)) throw new Error('Creating the mapped device changed footprint geometry.');
if (out.createdCandidate.symbolUuid !== symbolUuid || out.createdCandidate.footprintUuid !== footprintUuid) {
  throw new Error('Mapped candidate readback does not reference the derived symbol and the exact existing footprint.');
}
return out;
