const out={status:'START',steps:[]};
try {
 const p=await eda.dmt_Project.getCurrentProjectInfo();
 const page=(await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
 const u=await eda.sch_SourcePrimitiveComponent.get({projectId:p.uuid,schematicName:'Schematic1',pageName:page.name,designator:'U1'});
 out.steps.push({operation:'readback after actual remove',u1Present:!!u?.ok,manufacturerPart:u?.value?.properties?.['Manufacturer Part']??null});
 if(u?.ok)throw new Error('Expected partial removal was not present; refusing to label rollback test injected.');
 throw Object.assign(new Error('INJECTED_FAILURE_AFTER_SUCCESSFUL_U1_DELETE'),{code:'INJECTED_FAILURE'});
} catch(e) { out.status=e?.code==='INJECTED_FAILURE'?'INJECTED_FAILURE_AFTER_PARTIAL_MUTATION':'PRECONDITION_FAILED';out.failure={message:e?.message??String(e),code:e?.code??null}; }
return out;