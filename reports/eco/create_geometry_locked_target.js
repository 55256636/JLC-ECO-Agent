const out = {};
const p = await eda.dmt_Project.getCurrentProjectInfo();
const page = (await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const u1 = (await eda.sch_SourcePrimitiveComponent.get({projectId:p.uuid, schematicName:"Schematic1", pageName:page.name, designator:"U1"})).value;
const libUuid = await eda.lib_LibrariesList.getProjectLibraryUuid();
const target = (await eda.lib_Device.search("GD32F103C8T6", undefined, undefined, undefined, 20, 1)).find(x=>x.name==="GD32F103C8T6" && x.otherProperty?.["Supplier Part"]==="C77994");
if (!p.uuid || !libUuid || !u1 || !target) throw new Error("Missing project, project library, U1 or exact GD32 target.");
const deviceName = "ECO_GD32F103C8T6_LQFP48_LOCKED";
const existing = await eda.lib_Device.search(deviceName, libUuid, undefined, undefined, 20, 1);
if (existing.some(x=>x.name===deviceName)) throw new Error("Custom ECO device already exists; stop to avoid overwrite.");
const createdUuid = await eda.lib_Device.create(
  libUuid,
  deviceName,
  target.classification,
  {
    symbol: {uuid: target.symbolUuid, libraryUuid: target.libraryUuid},
    footprint: {uuid: u1.properties.Footprint, libraryUuid: libUuid},
    model3D: {uuid: target.model3DUuid, libraryUuid: target.libraryUuid}
  },
  "Isolated ECO mapping clone: official GD32F103C8T6 symbol with original project LQFP-48 footprint geometry to preserve PCB geometry.",
  {
    designator: "U",
    addIntoBom: true,
    addIntoPcb: true,
    manufacturer: "GigaDevice",
    manufacturerId: "GD32F103C8T6",
    supplier: "LCSC",
    supplierId: "C77994",
    otherProperty: {
      "Manufacturer": "GigaDevice",
      "Manufacturer Part": "GD32F103C8T6",
      "Supplier": "LCSC",
      "Supplier Part": "C77994",
      "Supplier Footprint": "LQFP-48(7x7)",
      "Datasheet": "https://www.gd32mcu.com/data/documents/datasheet/GD32F103xx%20Datasheet_Rev3.4.pdf"
    }
  }
);
if (!createdUuid) throw new Error("LIB_Device.create returned no UUID.");
const readback = await eda.lib_Device.get(createdUuid, libUuid);
out = {projectId:p.uuid, projectLibraryUuid:libUuid, sourceFootprintUuid:u1.properties.Footprint, targetSymbolUuid:target.symbolUuid, targetModel3DUuid:target.model3DUuid, createdUuid, device:readback};
return out;
