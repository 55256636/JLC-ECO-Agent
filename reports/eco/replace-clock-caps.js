const out={};
const p=await eda.dmt_Project.getCurrentProjectInfo();
const page=(await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
const lib="0819f05c4eef4c71ace90d822a990e87";
const targets={C5:"CC0603JRNPO9BN300",C6:"CC0603JRNPO9BN300",C7:"CC0603JRNPO9BN100",C8:"CC0603JRNPO9BN100"};
out.context={projectId:p.uuid,page:page.name,targets};
out.before={};
for(const d of Object.keys(targets)) out.before[d]=(await eda.sch_SourcePrimitiveComponent.get({projectId:p.uuid,schematicName:"Schematic1",pageName:page.name,designator:d})).value;
out.replacements={};
for(const [d,name] of Object.entries(targets)){
 const c=out.before[d];
 out.replacements[d]=await eda.sch_SourcePrimitiveComponent.replace({projectId:p.uuid,schematicName:"Schematic1",pageName:page.name,primitiveId:c.primitiveId,libraryUuid:lib,name});
}
out.persist=await eda.sch_SourceDocument.waitForPersistReady({projectId:p.uuid,timeoutMs:120000});
out.consistent=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:120000});
out.after={};
for(const d of Object.keys(targets)) out.after[d]=(await eda.sch_SourcePrimitiveComponent.get({projectId:p.uuid,schematicName:"Schematic1",pageName:page.name,designator:d})).value;
return out;
