const out = {};
try {
 const nf = await eda.pcb_ManufactureData.getNetlistFile('baseline-pcb-netlist', 'JLCEDA');
 out.netlist = {name:nf?.name,size:nf?.size,type:nf?.type,text:nf ? await nf.text() : null};
} catch(e) { out.netlistError=String(e?.stack||e); }
try {
 const bf = await eda.pcb_ManufactureData.getBomFile('baseline-pcb-bom', 'csv');
 out.bom = {name:bf?.name,size:bf?.size,type:bf?.type,text:bf ? await bf.text() : null};
} catch(e) { out.bomError=String(e?.stack||e); }
return out;
