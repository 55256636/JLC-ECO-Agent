const project = await eda.dmt_Project.getCurrentProjectInfo();
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
return {project, pages, pcbs};
