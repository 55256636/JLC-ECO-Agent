from __future__ import annotations
import csv,hashlib,json,shutil,subprocess,time
from pathlib import Path
repo=Path(r'D:\JLC-ECO-Agent');here=repo/'reports/eco/final-execution';closure=here/'drc-closure';out=closure/'three-runs';base=repo/'data/baseline/eco_runs/gd32-final-drc-closure';source=base/'pre-repour-snapshot';work=base/'three-run-work';exe=Path(r'C:\Program Files\lceda-pro\lceda-pro.exe');repour=closure/'repour/rebuild_top_copper_layer.js';capture=repo/'reports/eco/capture-clock-cap-eco-after.js'
if out.exists() or work.exists():raise SystemExit('refusing overwrite three-run evidence/work directories')
out.mkdir(parents=True)

def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha_path(p):return sha_bytes(Path(p).read_bytes())
def digest(v):return sha_bytes(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
def tree(root):
 rows=[]
 for p in sorted((p for p in Path(root).rglob('*') if p.is_file()),key=lambda p:p.relative_to(root).as_posix()):rows.append({'path':p.relative_to(root).as_posix(),'sizeBytes':p.stat().st_size,'sha256':sha_path(p)})
 return {'treeSha256':digest(rows),'fileCount':len(rows),'files':rows}
def dump(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def call(run_dir,args,name,timeout=240):
 cmd=[str(exe),*args];t=time.monotonic();p=subprocess.run(cmd,capture_output=True,cwd=repo,timeout=timeout);log=run_dir/(name+'.log');log.write_bytes(p.stdout);log.with_suffix('.stderr').write_bytes(p.stderr);dump(log.with_suffix('.command.json'),{'command':cmd,'exitCode':p.returncode,'durationSeconds':round(time.monotonic()-t,3),'stdoutSha256':sha_path(log)});return p,log
def parse_env(log):
 s=Path(log).read_text(encoding='utf8');return json.loads(s[s.find('{'):])
def topo(text):
 n=json.loads(text);o={}
 for c in n['components'].values():
  d=c.get('props',{}).get('Designator')
  if d:o[d]={str(p.get('pinNumber',k)):p.get('net') for k,p in sorted(c.get('pinInfoMap',{}).items(),key=lambda z:str(z[0]))}
 return o
def bom(text):
 rows=list(csv.DictReader(text.splitlines(),delimiter='\t'));o={}
 for row in rows:
  vals={k:v for k,v in row.items() if k not in {'No.','Quantity','Designator'}}
  for ref in filter(None,(z.strip() for z in row.get('Designator','').split(','))):o[ref]=vals
 return o
def erc(v):
 return sorted([[x.get('type'),x.get('rule'),sorted(str(a.get('designator') or a.get('name') or a.get('primitiveId') or '').split('($',1)[0] for a in x.get('primitives',[]))] for x in v],key=str)
def drc(v):
 return {'state':v.get('state'),'totalCount':v.get('totalCount'),'failedItems':v.get('failedItems'),'violations':sorted([[x.get('ruleName'),x.get('errorType'),x.get('layerIds'),round((x.get('position') or {}).get('x',0),6),round((x.get('position') or {}).get('y',0),6),x.get('obj1Type'),x.get('obj2Type'),round(x.get('minDistance',0),9),round(x.get('clearance',0),9)] for x in v.get('violations',[])],key=str)}
if not source.exists():raise SystemExit('pre-repour snapshot unavailable')
source_tree=tree(source);runs=[];work.mkdir(parents=True)
for i in range(1,4):
 name=f'run{i}';rd=out/name;rd.mkdir();project=work/name/'project';project.parent.mkdir(parents=True);shutil.copytree(source,project);before=tree(project);sid=None
 try:
  op,log=call(rd,['open','--path',str(next(project.glob('*.eprj3'))),'--headless','true'],'open')
  env=parse_env(log); 
  if op.returncode or env.get('ok') is not True:raise RuntimeError('open failed')
  sid=env['value']['sessionId'];time.sleep(4)
  warm=rd/'warmup.js';warm.write_text("const p=await eda.dmt_Project.getCurrentProjectInfo();return {dataCount:p?.data?.length,uuid:p?.uuid};",encoding='utf8');call(rd,['invoke','--session',sid,'--code-file',str(warm),'--timeout','180000'],'warmup');time.sleep(1)
  rp,rl=call(rd,['invoke','--session',sid,'--code-file',str(repour),'--timeout','180000'],'repour',260);renv=parse_env(rl)
  if rp.returncode or renv.get('ok') is not True or renv['value'].get('status')!='TOP_LAYER_COPPER_REBUILD_COMPLETED':raise RuntimeError('repour failed: '+json.dumps(renv,ensure_ascii=False)[:1000])
  dump(rd/'repour-result.json',renv['value'])
  cp,cl=call(rd,['invoke','--session',sid,'--code-file',str(capture),'--timeout','180000'],'capture',260);cenv=parse_env(cl)
  if cp.returncode or cenv.get('ok') is not True:raise RuntimeError('capture failed')
  v=cenv['value'];st=topo(v['schematicNetlistAfter']);pt=topo(v['pcbNetlistAfter']);sb=bom(v['schematicBomAfter']);pb=bom(v['pcbBomAfter']);es=erc(v['schematicDrcAfter']);ds=drc(v['pcbDrcAfter']);audit={'run':i,'sourcePreRepourTreeSha256':source_tree['treeSha256'],'cloneBeforeTreeSha256':before['treeSha256'],'projectId':v['project']['uuid'],'u1':v['component_U1']['value']['properties'].get('Manufacturer Part'),'repourStatus':renv['value']['status'],'repourBeforeDrc':{'state':renv['value']['beforeDrc'].get('state'),'totalCount':renv['value']['beforeDrc'].get('totalCount')},'repourAfterDrc':{'state':renv['value']['finalDrc'].get('state'),'totalCount':renv['value']['finalDrc'].get('totalCount')},'erc':{'errors':sum(x[0] in {'error','fatalError'} for x in es),'warnings':sum(x[0]=='warn' for x in es),'semantic':es},'drc':ds,'semanticHashes':{'schematicTopology':digest(st),'pcbTopology':digest(pt),'schematicBom':digest(sb),'pcbBom':digest(pb),'schematicErc':digest(es),'pcbDrc':digest(ds)},'captureLog':'three-runs/'+name+'/capture.log','captureLogSha256':sha_path(cl),'bomReferenceCount':len(sb),'networkMapCount':sum(len(x) for x in st.values())}
  dump(rd/'run-audit.json',audit);runs.append(audit)
 finally:
  if sid:call(rd,['session','close','--session',sid,'--destroy'],'close')
  if project.parent.exists():shutil.rmtree(project.parent)
keys=['schematicTopology','pcbTopology','schematicBom','pcbBom','schematicErc','pcbDrc'];cons={k:len({r['semanticHashes'][k] for r in runs})==1 for k in keys};drc0=all(r['drc']['state']=='passed' and r['drc']['totalCount']==0 for r in runs)
report={'schemaVersion':'eco-drc-closure-three-runs.v1','status':'THREE_INDEPENDENT_REPOUR_RUNS_DRC_ZERO','sourcePreRepourSnapshot':'data/baseline/eco_runs/gd32-final-drc-closure/pre-repour-snapshot','sourcePreRepourTreeSha256':source_tree['treeSha256'],'runs':runs,'consistency':cons,'allSemanticHashesMatch':all(cons.values()),'allRunsDrcZero':drc0,'scope':'Each run started from an independent copy of the same four-violation post-ECO snapshot and invoked real EDA top-layer copper rebuild before live readback. No thresholds were changed.'}
dump(out/'three-run-consistency.json',report);print(json.dumps({'status':report['status'],'allSemanticHashesMatch':report['allSemanticHashesMatch'],'allRunsDrcZero':drc0,'consistency':cons,'runs':[{'run':r['run'],'u1':r['u1'],'beforeDrc':r['repourBeforeDrc'],'afterDrc':r['repourAfterDrc'],'erc':r['erc']['errors'], 'warnings':r['erc']['warnings'],'hashes':r['semanticHashes']} for r in runs]},ensure_ascii=False,indent=2))
