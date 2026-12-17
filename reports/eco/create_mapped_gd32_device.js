const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const current = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
const target = (await eda.lib_Device.search('GD32F103C8T6', undefined, undefined, undefined, 20, 1))
  .find(item => item.name === 'GD32F103C8T6' && item.otherProperty?.['Supplier Part'] === 'C77994');
if (!project.uuid || !current?.value || !target) throw new Error('Project, U1, or exact C77994 system device is missing.');
const deviceName = 'ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48';
const existing = await eda.lib_Device.search(deviceName, project.uuid, undefined, undefined, 20, 1);
if (existing.some(item => item.name === deviceName)) throw new Error('Mapped candidate already exists; refusing duplicate creation.');
out.before = {
  projectId: project.uuid,
  sourceFootprintUuid: current.value.properties.Footprint,
  targetSymbolUuid: target.symbolUuid,
  targetSupplierPart: target.otherProperty['Supplier Part'],
};
try {
  out.createdUuid = await eda.lib_Device.create(
    project.uuid,
    deviceName,
    target.classification,
    {
      symbol: { uuid: target.symbolUuid, libraryUuid: target.libraryUuid },
      footprint: { uuid: current.value.properties.Footprint, libraryUuid: project.uuid },
    },
    'Isolated ECO candidate: official GD32F103C8T6 symbol mapped to the calibrated project STM32 LQFP-48 PCB footprint; preserve existing PCB copper geometry.',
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
        'ECO Footprint Mapping': 'Existing calibrated STM32 LQFP-48 footprint retained by approval A',
      },
    },
  );
  if (!out.createdUuid) throw new Error('LIB_Device.create returned no UUID.');
  out.createdDevice = await eda.lib_Device.get(out.createdUuid, project.uuid);
  out.symbolGeometry = await eda.lib_Symbol.getGeometry(target.symbolUuid, target.libraryUuid, 'GD32F103C8T6.1');
  out.footprintGeometry = await eda.lib_Footprint.getGeometry(current.value.properties.Footprint, project.uuid);
} catch (error) {
  out.createError = { name: error?.name, message: error?.message ?? String(error), stack: error?.stack };
}
return out;
