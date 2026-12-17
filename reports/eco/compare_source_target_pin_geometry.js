const p=await eda.dmt_Project.getCurrentProjectInfo();const pages=await eda.dmt_Schematic.getAllSchematicPagesInfo();const u=await eda.sch_SourcePrimitiveComponent.get({projectId:p.uuid,schematicName:'Schematic1',pageName:pages[0].name,designator:'U1'});
const src=await eda.lib_Symbol.getGeometry(u.value.properties.Symbol,'project',u.value.subPartName);
const dst=await eda.lib_Symbol.getGeometry('ecf3429f9b7fec7c','project','GD32F103C8T6.1');
const A=new Map(src.pins.map(x=>[x.pinNumber,x]));const B=new Map(dst.pins.map(x=>[x.pinNumber,x]));
const diffs=[];for(const n of [...A.keys()].sort((a,b)=>Number(a)-Number(b))){const a=A.get(n),b=B.get(n);if(!b||a.x!==b.x||a.y!==b.y||a.rotation!==b.rotation||a.length!==b.length)diffs.push({pin:n,source:{x:a.x,y:a.y,rotation:a.rotation,length:a.length},target:b&&{x:b.x,y:b.y,rotation:b.rotation,length:b.length},nameSource:a.pinName,nameTarget:b?.pinName});}
return {sourceSymbol:u.value.properties.Symbol,sourceBody:src.bodyBBox,targetBody:dst.bodyBBox,sourcePinCount:src.pins.length,targetPinCount:dst.pins.length,pinGeometryDifferenceCount:diffs.length,pinGeometryDifferences:diffs};
