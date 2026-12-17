const result = {};
const p = await eda.dmt_Project.getCurrentProjectInfo();
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const page = pages[0];
const u1r = await eda.sch_SourcePrimitiveComponent.get({projectId:p.uuid,schematicName:"Schematic1",pageName:page.name,designator:"U1"});
const u1 = u1r.value;
const projectLib = await eda.lib_LibrariesList.getProjectLibraryUuid();
const target = (await eda.lib_Device.search("GD32F103C8T6", undefined, undefined, undefined, 20, 1)).find(x=>x.name==="GD32F103C8T6" && x.otherProperty?.["Supplier Part"]==="C77994");
result.context={projectId:p.uuid, projectLib, sourceFootprint:u1.properties.Footprint, sourceFootprintName:u1.properties["Supplier Footprint"], targetUuid:target.uuid, targetLibrary:target.libraryUuid, targetSymbol:target.symbolUuid, targetFootprint:target.footprintUuid};
const name="ECO_GD32F103C8T6_LQFP48_LOCKED";
try {
  const copyUuid=await eda.lib_Device.copy(target.uuid,target.libraryUuid,projectLib,target.classification,name);
  result.copyUuid=copyUuid;
  if (!copyUuid) throw new Error("copy returned no UUID");
  const copied=await eda.lib_Device.get(copyUuid,projectLib);
  result.afterCopy=copied;
  result.modified=await eda.lib_Device.modify(copyUuid,projectLib,undefined,undefined,{
    footprint:{uuid:u1.properties.Footprint,libraryUuid:projectLib},
    model3D:{uuid:target.model3DUuid,libraryUuid:target.libraryUuid}
  });
  result.afterModify=await eda.lib_Device.get(copyUuid,projectLib);
} catch(e) {
  result.error={message:e?.message??String(e),name:e?.name,stack:e?.stack,ownKeys:Object.keys(e??{}),json:(()=>{try{return JSON.stringify(e)}catch{return null}})()};
}
return result;
