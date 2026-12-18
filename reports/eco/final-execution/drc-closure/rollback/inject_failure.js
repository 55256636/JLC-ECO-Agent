const out={status:'START',steps:[]};
try {
 const p=await eda.dmt_Project.getCurrentProjectInfo();const page=(await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
 const id={projectId:p.uuid,schematicName:'Schematic1',pageName:page.name};const u=await eda.sch_SourcePrimitiveComponent.get({...id,designator:'U1'});
 if(!u?.ok||u.value.properties?.['Manufacturer Part']!=='GD32F103C8T6')throw new Error('post-repour clone U1 is not GD32F103C8T6');
 const tab=await eda.dmt_EditorControl.openDocument(page.uuid);if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(tab,60000)||!await eda.dmt_EditorControl.activateDocument(tab))throw new Error('schematic not ready');
 const removed=await eda.sch_SourcePrimitiveComponent.remove({...id,primitiveId:u.value.primitiveId,withWires:false});out.steps.push({operation:'sch_SourcePrimitiveComponent.remove',target:u.value.primitiveId,result:removed});
 if(!removed?.ok)throw new Error('real delete failed before injected failure');
 await eda.sch_SourceDocument.waitForPersistReady({projectId:p.uuid,timeoutMs:120000});await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:120000});await eda.dmt_EditorControl.activateDocument(tab);out.steps.push({operation:'sch_Document.save',result:await eda.sch_Document.save()});
 const check=await eda.sch_SourcePrimitiveComponent.get({...id,designator:'U1'});out.afterMutationU1Present=!!check?.ok;
 throw Object.assign(new Error('INJECTED_FAILURE_AFTER_REPOUR_U1_DELETE'),{code:'INJECTED_FAILURE'});
}catch(e){out.status=e?.code==='INJECTED_FAILURE'?'INJECTED_FAILURE_AFTER_REAL_REPOUR_CLONE_MUTATION':'PRECONDITION_OR_MUTATION_FAILED';out.error={message:e?.message??String(e),code:e?.code??null,name:e?.name};}
return out;