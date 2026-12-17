const out = {};
const project = await eda.dmt_Project.getCurrentProjectInfo();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const u1 = await eda.sch_SourcePrimitiveComponent.get({
  projectId: project.uuid, schematicName: 'Schematic1', pageName: page.name, designator: 'U1',
});
const sysLib = await eda.lib_LibrariesList.getSystemLibraryUuid();
const projectLib = await eda.lib_LibrariesList.getProjectLibraryUuid();
const sysDevice = (await eda.lib_Device.search('GD32F103C8T6', undefined, undefined, undefined, 20, 1))
  .find(item => item.name === 'GD32F103C8T6' && item.otherProperty?.['Supplier Part'] === 'C77994');
out.project = { uuid: project.uuid, projectLibraryUuid: projectLib, systemLibraryUuid: sysLib };
out.u1 = { ok: u1.ok, value: u1.value };
try { out.originalDeviceFromProject = await eda.lib_Device.get(u1.value.properties.Device, project.uuid); }
catch (error) { out.originalDeviceFromProjectError = { message: error?.message ?? String(error), name: error?.name }; }
try { out.originalDeviceFromProjectLibrary = await eda.lib_Device.get(u1.value.properties.Device, projectLib); }
catch (error) { out.originalDeviceFromProjectLibraryError = { message: error?.message ?? String(error), name: error?.name }; }
out.targetSystem = sysDevice;
try { out.projectDevices = await eda.lib_Device.search('', projectLib, undefined, undefined, 100, 1); }
catch (error) { out.projectDevicesError = { message: error?.message ?? String(error), name: error?.name }; }
out.allLibraries = await eda.lib_LibrariesList.getAllLibrariesList();
return out;
