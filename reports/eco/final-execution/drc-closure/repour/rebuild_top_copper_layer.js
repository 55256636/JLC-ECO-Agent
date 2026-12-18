const out={status:'START'};
try {
 const project=await eda.dmt_Project.getCurrentProjectInfo();out.projectId=project?.uuid;
 const items=(project?.data??[]).flatMap(x=>[x.schematic,x.pcb].filter(Boolean));
 const pcb=items.find(x=>x.itemType==='PCB');if(!pcb)throw new Error('isolated PCB document not found');out.pcbDocument={uuid:pcb.uuid,name:pcb.name};
 const tab=await eda.dmt_EditorControl.openDocument(pcb.uuid);
 if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(tab,60000)||!await eda.dmt_EditorControl.activateDocument(tab))throw new Error('PCB editor not ready');
 out.beforeDrc=await eda.pcb_Drc.checkDetailed({includeGroups:true});
 const ids=await eda.pcb_PrimitivePour.getAllPrimitiveId('GND',1);out.targetPourIds=ids;
 const pours=await eda.pcb_PrimitivePour.get(ids);const arr=Array.isArray(pours)?pours:(pours?[pours]:[]);
 out.targetPours=arr.map(p=>({id:p.getState_PrimitiveId(),net:p.getState_Net(),layer:p.getState_Layer(),name:p.getState_PourName(),fillMethod:p.getState_PourFillMethod(),priority:p.getState_PourPriority(),locked:p.getState_PrimitiveLock()}));
 if(arr.length!==1||out.targetPours[0].name!=='POUR1'||out.targetPours[0].net!=='GND'||out.targetPours[0].layer!==1)throw new Error('Expected exactly GND POUR1 on top layer; refusing broader repair.');
 const rebuilt=await eda.pcb_PrimitivePour.rebuildCopperRegionsByLayer(1);out.rebuildResultCount=rebuilt?.length??null;
 out.rebuiltCopperRegions=(rebuilt??[]).map(x=>({pourId:x.getState_PourPrimitiveId(),layer:x.getState_Layer(),fillCount:x.getState_PourFills().length}));
 await new Promise(resolve=>setTimeout(resolve,800));
 out.afterRebuildDrc=await eda.pcb_Drc.checkDetailed({includeGroups:true});
 out.save=await eda.pcb_Document.save();if(out.save!==true)throw new Error('PCB save failed');
 out.finalDrc=await eda.pcb_Drc.checkDetailed({includeGroups:true});
 out.status='TOP_LAYER_COPPER_REBUILD_COMPLETED';
}catch(e){out.status='TOP_LAYER_COPPER_REBUILD_FAILED';out.error={message:e?.message??String(e),code:e?.code,name:e?.name};}
return out;