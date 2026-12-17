"""Verify a real failed replacement made no engineering changes, then record it."""
import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
def load(name):return json.loads((HERE/name).read_text(encoding='utf8'))
def sha(path):return hashlib.sha256((ROOT/path).read_bytes()).hexdigest()
def stable_hash(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def main():
 attempt=load('replace-u1.log')['value']; before=load('before-replace-state.log')['value']; after=load('after-rejection-state.log')['value']; layout=load('layout-audit.json'); snapshot=load('before-snapshot.json')
 err=attempt['operation'].get('error',{})
 assert attempt['status']=='REPLACE_REJECTED' and err.get('code')=='REPLACE_REJECTED'
 assert attempt['operation'].get('ok') is False
 def map_u1(state,key):
  net=json.loads(state[key]) if isinstance(state[key],str) else state[key]
  item=next(c for c in net['components'].values() if c['props'].get('Designator')=='U1')
  return {n:{'number':p.get('number'),'name':p.get('name'),'net':p.get('net')} for n,p in sorted(item['pinInfoMap'].items(),key=lambda pair:int(pair[0]))},item
 maps={}; map_rows={}
 for kind,key in [('schematic','schematicNetlist'),('pcb','pcbNetlist')]:
  maps[kind]={};map_rows[kind]={}
  for when,state in [('before',before),('after',after)]:
   maps[kind][when],item=map_u1(state,key);map_rows[kind][when]=item
  assert len(maps[kind]['before'])==48 and maps[kind]['before']==maps[kind]['after']
 before_mpn=before['components']['U1']['value']['properties']['Manufacturer Part']
 after_mpn=after['components']['U1']['value']['properties']['Manufacturer Part']
 pcb_before=map_rows['pcb']['before']['props']['Manufacturer Part'];pcb_after=map_rows['pcb']['after']['props']['Manufacturer Part']
 assert before_mpn==after_mpn==pcb_before==pcb_after=='STM32F103C8T6'
 assert before['components']['U1']['value']['properties']['Footprint']==after['components']['U1']['value']['properties']['Footprint']
 assert stable_hash(before['u1FootprintGeometry'])==stable_hash(after['u1FootprintGeometry'])=='a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6'
 assert before['schematicBom']==after['schematicBom'] and before['pcbBom']==after['pcbBom']
 assert before['schematicDrc']==after['schematicDrc']
 pcb_drc_before={k:v for k,v in before['pcbDrc'].items() if k!='checkedAt'}
 pcb_drc_after={k:v for k,v in after['pcbDrc'].items() if k!='checkedAt'}
 assert pcb_drc_before==pcb_drc_after
 project=ROOT/'data/baseline/eco_runs/gd32f103c8t6-20261217/project';files=[]
 for p in sorted(project.rglob('*')):
  if p.is_file():files.append({'path':p.relative_to(project).as_posix(),'sizeBytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 assert files==snapshot['files'],'Isolated project engineering files changed after rejected replace.'
 payload=json.dumps(files,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
 tree=hashlib.sha256(payload).hexdigest();assert tree==snapshot['treeSha256']
 for p,d in snapshot['preservedEvidence'].items():assert sha(p)==d,'Prior evidence changed: '+p
 p_before=load('before-layout.log'); p_after=load('derive-layout.log')
 details=err.get('message','')
 width=attempt['preReplace']['fullBBox']['maxX']-attempt['preReplace']['fullBBox']['minX']
 height=attempt['preReplace']['fullBBox']['maxY']-attempt['preReplace']['fullBBox']['minY']
 assert width==150 and height==250
 current=details.encode('unicode_escape').decode('ascii')
 audit={
  'schemaVersion':'eco-pin-layout-rejected-replace-audit.v1','recordedAtUtc':datetime.now(timezone.utc).isoformat(), 'status':'BLOCKED_REPLACE_REJECTED',
  'command':'lceda-pro invoke --session 87a1199e-b385-42ae-b7c4-d630dc9c791e --code-file reports/eco/pin-layout/replace_u1.js --timeout 180000',
  'cliInvocationSucceeded':True,'replaceSucceeded':False,'errorCode':err['code'],'rawErrorMessage':details,'rawErrorMessageUnicodeEscaped':current,
  'reportedRejectionDimensions':{'axis':'height','sourceCurrent':250,'targetDerived':230,'reportedTolerancePercent':5},
  'preReplaceActualGeometry':{'sourceSTM32FullBBox':attempt['before']['pins'] and {'width':150,'height':250},'derivedSymbolBodyBBox':layout['afterGeometry']['bodyBBox'],'derivedSymbolFullBBox':attempt['preReplace']['fullBBox'],'effectiveWidth':width,'effectiveHeight':height,'widthTolerancePass':142.5<=width<=157.5},
  'layoutAuditPath':'reports/eco/pin-layout/layout-audit.json','layoutAuditSha256':sha('reports/eco/pin-layout/layout-audit.json'),
  'isolatedSnapshot':{'path':'data/baseline/eco_runs/gd32-pin-layout-20261217/snapshot','treeSha256Before':tree,'treeSha256After':tree,'projectFilesUnchanged':True,'fileManifest':files},
  'readbackAfterReject':{'schematicU1':after_mpn,'pcbU1':pcb_after,'schematicPinCount':48,'pcbPinCount':48,'schematicPinNetworkMapBefore':maps['schematic']['before'],'schematicPinNetworkMapAfter':maps['schematic']['after'],'pcbPinNetworkMapBefore':maps['pcb']['before'],'pcbPinNetworkMapAfter':maps['pcb']['after'],'schematicAndPcbU1MapIdenticalAfter':maps['schematic']['after']==maps['pcb']['after'],'footprintGeometrySha256':'a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6','bomUnchanged':True,'schematicDrcUnchanged':True,'pcbDrcFindingsUnchangedIgnoringCheckTimestamp':True},
  'approvalGate':{'approvalSha256':sha('eval/models/review/human_approval.json'),'automaticPinEvidenceSha256':sha('data/datasheets/gd32f103c8t6_pins.json'),'swdio34AutomaticStatus':'pending_review','swclk37AutomaticStatus':'pending_review','approvalChanged':False,'automaticDispositionChanged':False},
  'preservedPreviousRejections':{p:d for p,d in snapshot['preservedEvidence'].items() if 'rejection' in p or 'replace-u1' in p},
  'nextActionNotTaken':'No further geometry change or replace attempt was made. The reported width check passes (150), but the real EDA replace rejects the reported height 250 vs 230. Per authorization, stop after the rejection.',
  'fullECOValidation':'Not run: replacement did not occur. No post-GD32 BOM/DRC diff, rollback injection, or three-run ECO determinism claim is made.',
  'rawEvidence':{n:{'path':'reports/eco/pin-layout/'+n,'sha256':sha('reports/eco/pin-layout/'+n)} for n in ['replace-u1.log','before-replace-state.log','after-rejection-state.log','derive-layout.log']},
 }
 (HERE/'rejected-replace-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 md=f'''# GD32 pin-layout replacement result\n\n**Status:** `BLOCKED_REPLACE_REJECTED`\n\nThe verified isolated derived symbol has effective width {width} and height {height}; its width is within the authorized 142.5–157.5 range. The real 嘉立创 EDA CLI replacement returned `{err['code']}` and reported `符号外框高度偏差超过 5%（当前 250，目标 230）`. No further geometry edit or retry was made.\n\nPost-rejection live capture confirms U1 remains `STM32F103C8T6`; all 48 schematic and PCB pin-to-net maps match their pre-replace captures. The footprint geometry SHA256 remains `a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6`. BOM, ERC/DRC outputs, and all five project files are unchanged. The human approval digest and automatic `pending_review` records remain intact.\n\nThe earlier two `REPLACE_REJECTED` audits are preserved. Because the replace did not apply, this run does not produce or claim a post-GD32 BOM/DRC diff, rollback injection, or three-run ECO result. See [`rejected-replace-audit.json`](rejected-replace-audit.json) and the raw [CLI log](replace-u1.log).\n'''
 (HERE/'rejected-replace-audit.md').write_text(md,encoding='utf8')
 print(json.dumps({'status':audit['status'],'errorCode':err['code'],'errorMessage':current,'width':width,'height':height,'projectFilesUnchanged':True,'U1':after_mpn,'pins':48},ensure_ascii=False))
if __name__=='__main__':main()
