const project=await eda.dmt_Project.getCurrentProjectInfo();
const pages=await eda.dmt_Schematic.getAllSchematicPagesInfo();
const u1=await eda.sch_SourcePrimitiveComponent.get({projectId:project.uuid,schematicName:'Schematic1',pageName:pages[0].name,designator:'U1'});
const system=await eda.lib_LibrariesList.getSystemLibraryUuid();
const derivedUuid='ecf3429f9b7fec7c';
return {
  projectId:project.uuid, u1,
  originalSource:await eda.lib_Symbol.getDocumentSource(u1.value.properties.Symbol,'project'),
  originalGeometry:await eda.lib_Symbol.getGeometry(u1.value.properties.Symbol,'project',u1.value.subPartName),
  derivedSource:await eda.lib_Symbol.getDocumentSource(derivedUuid,'project'),
  derivedGeometry:await eda.lib_Symbol.getGeometry(derivedUuid,'project','GD32F103C8T6.1'),
  systemLibraryUuid:system,
  systemSource:await eda.lib_Symbol.getDocumentSource('0f7b4420d18b4dab9a5bf5e3f83965f1',system),
  systemGeometry:await eda.lib_Symbol.getGeometry('0f7b4420d18b4dab9a5bf5e3f83965f1',system,'GD32F103C8T6.1'),
  footprintGeometry:await eda.lib_Footprint.getGeometry(u1.value.properties.Footprint,'project'),
};
