const out = {};
out.project = await eda.dmt_Project.getCurrentProjectInfo();
out.pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const page = out.pages[0];
out.page = page;
out.u1 = await eda.sch_SourcePrimitiveComponent.get({projectId: out.project.uuid, schematicName: "Schematic1", pageName: page.name, designator: "U1"});
const u = out.u1.value;
out.systemLibraryUuid = await eda.lib_LibrariesList.getSystemLibraryUuid();
out.target = (await eda.lib_Device.search("GD32F103C8T6", undefined, undefined, undefined, 20, 1)).find(x => x.name === "GD32F103C8T6" && x.otherProperty?.["Supplier Part"] === "C77994");
out.sourceFp = await eda.lib_Footprint.getGeometry(u.properties.Footprint, "project");
out.targetFp = await eda.lib_Footprint.getGeometry(out.target.footprintUuid, out.target.libraryUuid);
out.sourceSym = await eda.lib_Symbol.getGeometry(u.properties.Symbol, "project", u.subPartName);
out.targetSym = await eda.lib_Symbol.getGeometry(out.target.symbolUuid, out.target.libraryUuid, "GD32F103C8T6.1");
out.api = {};
for (const [cls,method] of [["LIB_Device","copy"],["LIB_Device","create"],["LIB_Device","modify"],["LIB_Device","get"],["LIB_Device","getByLcscIds"],["LIB_Device","search"],["LIB_Device","getState"],["LIB_Device","getAll"]]) {
  try { out.api[cls+"."+method] = await eda.doc.api({className: cls, methodName: method}); }
  catch(e) { out.api[cls+"."+method] = String(e); }
}
return out;
