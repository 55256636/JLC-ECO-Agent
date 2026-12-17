// Snapshot-managed sequence, NOT an EDA database transaction. Any failure requires full snapshot restore.
const out={steps:[],status:'STARTING_ATOMIC_FALLBACK'};
function stable(v){if(Array.isArray(v))return '['+v.map(stable).join(',')+']';if(v&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';return JSON.stringify(v);}
function parseNet(s){return typeof s==='string'?JSON.parse(s):s;}
function u1FromNet(s){return Object.values(parseNet(s).components).find(c=>c.props?.Designator==='U1');}
function netMap(c){return Object.fromEntries(Object.entries(c.pinInfoMap).map(([k,v])=>[k,v.net]));}
async function pcbPads(id){return (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)).map(x=>({number:String(x.getState_PadNumber()),x:x.getState_X(),y:x.getState_Y(),rotation:x.getState_Rotation(),layer:x.getState_Layer(),shape:x.getState_Pad(),hole:x.getState_Hole(),net:x.getState_Net(),metallization:x.getState_Metallization()})).sort((a,b)=>+a.number-+b.number);}
function normalizedNumbers(x){if(typeof x==='number')return Math.round(x*1e9)/1e9;if(Array.isArray(x))return x.map(normalizedNumbers);if(x&&typeof x==='object')return Object.fromEntries(Object.entries(x).map(([k,v])=>[k,normalizedNumbers(v)]));return x;}
async function step(operation,target,rollback,fn){const t=Date.now();const rec={index:out.steps.length+1,operation,target,rollback};out.steps.push(rec);try{const result=await fn();rec.durationMs=Date.now()-t;rec.result=result;if(result?.ok===false||result===false)throw new Error(operation+' returned failure');return result;}catch(e){rec.durationMs=Date.now()-t;rec.error={message:e?.message??String(e),code:e?.code};throw e;}}
try{
 const p=await eda.dmt_Project.getCurrentProjectInfo();const page=(await eda.dmt_Schematic.getAllSchematicPagesInfo())[0];
 out.projectId=p.uuid;const identity={projectId:p.uuid,schematicName:'Schematic1',pageName:page.name};
 const getU1=()=>eda.sch_SourcePrimitiveComponent.get({...identity,designator:'U1'});
 const prior=await getU1();if(prior?.value?.properties?.['Manufacturer Part']!=='STM32F103C8T6')throw new Error('Refusing to delete anything other than original STM32 U1.');
 out.beforeU1=prior.value;out.originalUniqueId=prior.value.properties['Unique ID'];
 const st=await eda.dmt_EditorControl.openDocument(page.uuid);
 if(!st||!await eda.dmt_EditorControl.waitForDocumentReady(st,60000)||!await eda.dmt_EditorControl.activateDocument(st))throw new Error('Schematic not ready.');
 out.schematicNetlistBefore=await eda.sch_Netlist.getNetlist('JLCEDA');
 const originalEntry=u1FromNet(out.schematicNetlistBefore);const expected=netMap(originalEntry);
 if(Object.keys(expected).length!==48||prior.value.pins.length!==48)throw new Error('Missing 48-pin original network record.');
 out.expectedPinNetMap=expected;
 const name='ECO_GD32F103C8T6_FINAL_W150_H230_KEEP_LQFP48';
 const candidate=(await eda.lib_Device.search(name,p.uuid,undefined,undefined,20,1)).find(x=>x.name===name);
 if(!candidate||candidate.otherProperty?.['Manufacturer Part']!=='GD32F103C8T6'||candidate.footprintUuid!==prior.value.properties.Footprint)throw new Error('Missing exact GD32 candidate retaining original footprint.');
 out.candidate=candidate;out.footprintGeometryBefore=await eda.lib_Footprint.getGeometry(candidate.footprintUuid,'project');
 const geo=await eda.lib_Symbol.getGeometry(candidate.symbolUuid,'project','ECO_GD32F103C8T6_FINAL_W150_H230.1');out.frozenSymbolGeometry=geo;
 if(geo?.pins?.length!==48||geo.fullBBox.maxX-geo.fullBBox.minX!==150||geo.fullBBox.maxY-geo.fullBBox.minY!==230)throw new Error('Frozen symbol is not exact W150 H230; no further geometry adjustment is allowed.');
 out.remove=await step('sch_SourcePrimitiveComponent.remove',prior.value.primitiveId,'Restore full five-file pre-ECO snapshot after closing session.',()=>eda.sch_SourcePrimitiveComponent.remove({...identity,primitiveId:prior.value.primitiveId,withWires:false}));
 out.add=await step('sch_SourcePrimitiveComponent.add','U1 GD32F103C8T6','Remove new U1 and all generated wires by restoring five-file snapshot.',()=>eda.sch_SourcePrimitiveComponent.add({...identity,libraryUuid:p.uuid,name,x:prior.value.x,y:prior.value.y,rotation:prior.value.rotation,mirror:prior.value.mirror,designator:'U1',subPartName:'GD32F103C8T6.1'}));
 let current=await getU1();if(!current?.ok||current.value.properties['Manufacturer Part']!=='GD32F103C8T6')throw new Error('New U1 readback is not GD32F103C8T6.');
 const oldPins=new Map(prior.value.pins.map(x=>[x.pinNumber,x]));
 out.pinReconnects=[];
 for(const pin of current.value.pins){
  const old=oldPins.get(pin.pinNumber);if(!old||!(pin.pinNumber in expected))throw new Error('Pin mapping missing '+pin.pinNumber);
  if(old.x===pin.x&&old.y===pin.y){out.pinReconnects.push({pin:pin.pinNumber,net:expected[pin.pinNumber],action:'already-at-exact-original-wire-endpoint'});continue;}
  const line=old.x===pin.x||old.y===pin.y?[pin.x,pin.y,old.x,old.y]:[pin.x,pin.y,old.x,pin.y,old.x,old.y];
  const wire=await step('sch_SourcePrimitiveWire.add','U1 pin '+pin.pinNumber+' -> '+expected[pin.pinNumber],'Restore five-file snapshot; includes deleting this wire group.',()=>eda.sch_SourcePrimitiveWire.add({...identity,line,net:expected[pin.pinNumber]}));
  out.pinReconnects.push({pin:pin.pinNumber,net:expected[pin.pinNumber],line,result:wire});
 }
 await step('sch_SourceDocument.waitForPersistReady','schematic source','Close session then restore snapshot.',()=>eda.sch_SourceDocument.waitForPersistReady({projectId:p.uuid,timeoutMs:120000}));
 await step('sch_Document.waitForAllDocsConsistent','schematic canvas','Close session then restore snapshot.',()=>eda.sch_Document.waitForAllDocsConsistent({timeoutMs:120000}));
 if(!await eda.dmt_EditorControl.activateDocument(st))throw new Error('Could not reactivate schematic.');
 out.schematicSave=await step('sch_Document.save','P1.esch2','Restore snapshot.',()=>eda.sch_Document.save());
 await new Promise(resolve=>setTimeout(resolve,1500));
 out.schematicNetlistAfter=await eda.sch_Netlist.getNetlist('JLCEDA');
 const now=u1FromNet(out.schematicNetlistAfter);out.actualSchematicPinNetMap=netMap(now);
 if(stable(expected)!==stable(out.actualSchematicPinNetMap))throw new Error('Schematic 48-pin net associations changed; must roll back.');
 const items=p.data.flatMap(x=>[x.schematic,x.pcb].filter(Boolean));const pcb=items.find(x=>x.itemType==='PCB');
 const pt=await eda.dmt_EditorControl.openDocument(pcb.uuid);
 if(!pt||!await eda.dmt_EditorControl.waitForDocumentReady(pt,60000)||!await eda.dmt_EditorControl.activateDocument(pt))throw new Error('PCB not ready.');
 const all=await eda.pcb_PrimitiveComponent.get(await eda.pcb_PrimitiveComponent.getAllPrimitiveId());const oldPcbU1=all.find(x=>x.getState_Designator()==='U1');
 if(!oldPcbU1)throw new Error('Original PCB U1 is missing; refusing new physical footprint.');
 const pcbId=oldPcbU1.getState_PrimitiveId();
 out.pcbBefore={primitiveId:pcbId,uniqueId:oldPcbU1.getState_UniqueId(),x:oldPcbU1.getState_X(),y:oldPcbU1.getState_Y(),rotation:oldPcbU1.getState_Rotation(),footprint:oldPcbU1.getState_Footprint()};
 out.pcbPadsBefore=await pcbPads(pcbId);
 current=await getU1();out.newUniqueId=current.value.properties['Unique ID'];
 await step('pcb_PrimitiveComponent.modify (identity binding)',pcbId+' Unique ID '+out.pcbBefore.uniqueId+' -> '+out.newUniqueId,'Restore original PCB snapshot, including original component association.',async()=>{await eda.pcb_PrimitiveComponent.modify(pcbId,{uniqueId:out.newUniqueId});const x=await eda.pcb_PrimitiveComponent.get(pcbId);return {ok:x.getState_UniqueId()===out.newUniqueId,uniqueId:x.getState_UniqueId()};});
 out.importChanges=await step('pcb_Document.importChanges(force=true)','existing PCB U1; retained footprint','Restore original five-file snapshot.',()=>eda.pcb_Document.importChanges(undefined,true));
 await new Promise(resolve=>setTimeout(resolve,1200));
 out.pcbNetlistAfter=await eda.pcb_Net.getNetlist();const pcbU1=u1FromNet(out.pcbNetlistAfter);out.actualPcbPinNetMap=netMap(pcbU1);
 const refreshed=(await eda.pcb_PrimitiveComponent.get(await eda.pcb_PrimitiveComponent.getAllPrimitiveId())).filter(x=>x.getState_Designator()==='U1');
 if(refreshed.length!==1)throw new Error('PCB U1 duplicate or absent.');const cu=refreshed[0];
 out.pcbAfter={primitiveId:cu.getState_PrimitiveId(),uniqueId:cu.getState_UniqueId(),x:cu.getState_X(),y:cu.getState_Y(),rotation:cu.getState_Rotation(),footprint:cu.getState_Footprint()};
 out.pcbPadsAfter=await pcbPads(cu.getState_PrimitiveId());
 out.pcbInternalPrimitiveIdChanged=out.pcbBefore.primitiveId!==out.pcbAfter.primitiveId;
 out.pcbPadGeometryNormalization='Compare all 48 numbered absolute pad positions, rotation, layer, shape, hole, net and metallization after rounding numbers to 9 decimal places. Original raw values retained. Library geometry additionally requires exact unrounded equality.';
 out.footprintGeometryAfter=await eda.lib_Footprint.getGeometry(candidate.footprintUuid,'project');
 out.checks={schematic48PinNetworks:stable(expected)===stable(out.actualSchematicPinNetMap),pcb48PinNetworks:stable(expected)===stable(out.actualPcbPinNetMap),footprintGeometryUnchanged:stable(out.footprintGeometryBefore)===stable(out.footprintGeometryAfter),pcbAll48AbsolutePadsUnchanged:out.pcbPadsBefore.length===48&&out.pcbPadsAfter.length===48&&stable(normalizedNumbers(out.pcbPadsBefore))===stable(normalizedNumbers(out.pcbPadsAfter)),pcbFootprintBindingUnchanged:out.pcbBefore.footprint.uuid===out.pcbAfter.footprint.uuid,pcbUniqueIdentityBound:out.pcbAfter.uniqueId===out.newUniqueId,pcbPositionAndRotationPreserved:out.pcbAfter.x===out.pcbBefore.x&&out.pcbAfter.y===out.pcbBefore.y&&out.pcbAfter.rotation===out.pcbBefore.rotation,schematicMpn:current.value.properties['Manufacturer Part']==='GD32F103C8T6',pcbMpn:pcbU1.props['Manufacturer Part']==='GD32F103C8T6'};
 if(!Object.values(out.checks).every(Boolean))throw new Error('Post-atomic readback check failed.');
 out.pcbSave=await step('pcb_Document.save','PCB1.epcb2','Restore snapshot.',()=>eda.pcb_Document.save());
 out.persist=await eda.sch_SourceDocument.waitForPersistReady({projectId:p.uuid,timeoutMs:120000});
 out.finalU1=await getU1();
 out.status='ATOMIC_SEQUENCE_APPLIED_AND_READBACK_VERIFIED';
}catch(error){out.status='ATOMIC_SEQUENCE_FAILED_ROLLBACK_REQUIRED';out.error={message:error?.message??String(error),code:error?.code,name:error?.name};}
return out;
