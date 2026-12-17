const p = await eda.dmt_Project.getCurrentProjectInfo();
const libUuid = await eda.lib_LibrariesList.getProjectLibraryUuid();
const matches = await eda.lib_Device.search("ECO_GD32F103C8T6_LQFP48_LOCKED", libUuid, undefined, undefined, 20, 1);
const exact = matches.find(x=>x.name==="ECO_GD32F103C8T6_LQFP48_LOCKED");
const detail = exact ? await eda.lib_Device.get(exact.uuid, libUuid) : null;
return {projectId:p.uuid, projectLibraryUuid:libUuid, matches, detail};
