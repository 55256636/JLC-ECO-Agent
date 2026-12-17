const p=await eda.dmt_Project.getCurrentProjectInfo();
const page=(await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const out={projectId:p.uuid,page:page.name};
try {
 out.failure=await eda.sch_SourcePrimitiveComponent.replace({
   projectId:p.uuid,schematicName:"Schematic1",pageName:page.name,
   primitiveId:"INJECTED_NONEXISTENT_PRIMITIVE",
   libraryUuid:"0819f05c4eef4c71ace90d822a990e87",
   name:"GD32F103C8T6"
 });
} catch(e) { out.failure={thrown:true,message:e?.message??String(e),name:e?.name}; }
return out;
