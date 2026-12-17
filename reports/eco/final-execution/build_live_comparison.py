"""Materialize raw real-EDA exports and compare final isolated MCU ECO to its baseline."""
import csv,hashlib,json
from pathlib import Path
from support import HERE,ROOT,load,sha,digest,pin_netmap

OUT=HERE/'exports'
def envelope(name):return json.loads((HERE/name).read_text(encoding='utf8'))['value']
def jsonwrite(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def write_phase(phase,net_sch,net_pcb,bom_sch,bom_pcb,erc,drc,source_log):
 d=OUT/phase;d.mkdir(parents=True,exist_ok=True)
 files={
  'schematic-netlist.json':json.loads(net_sch),
  'pcb-netlist.json':json.loads(net_pcb),
  'schematic-bom.tsv':bom_sch,
  'pcb-bom.tsv':bom_pcb,
  'schematic-erc.json':erc,
  'pcb-drc.json':drc,
 }
 rows=[]
 for filename,value in files.items():
  p=d/filename
  if filename.endswith('.tsv'):p.write_text(value,encoding='utf8')
  else:jsonwrite(p,value)
  rows.append({'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)})
 components=json.loads(net_sch)['components'];errors=sum(x.get('type') in {'error','fatalError'} for x in erc);warnings=sum(x.get('type')=='warn' for x in erc)
 manifest={'schemaVersion':'eco-final-live-export.v1','phase':phase,'sessionLog':source_log,'sessionLogSha256':sha(HERE/source_log),'summary':{'schematicComponentCount':len(components),'schematicErcErrors':errors,'schematicErcWarnings':warnings,'schematicWarningRules':sorted({x.get('rule') for x in erc if x.get('type')=='warn'}),'pcbDrcState':drc.get('state'),'pcbDrcTotalCount':drc.get('totalCount'),'pcbDrcFailedItems':drc.get('failedItems')},'artifacts':rows}
 jsonwrite(d/'export-manifest.json',manifest);return manifest

before=envelope('final-before-atomic.log')
after=envelope('real-exports-after.log')
bman=write_phase('before',before['schematicNetlist'],before['pcbNetlist'],before['schematicBom'],before['pcbBom'],before['schematicDrc'],before['pcbDrc'],'final-before-atomic.log')
aman=write_phase('after',after['schematicNetlistAfter'],after['pcbNetlistAfter'],after['schematicBomAfter'],after['pcbBomAfter'],after['schematicDrcAfter'],after['pcbDrcAfter'],'real-exports-after.log')

def bommap(text):
 rows=list(csv.DictReader(text.splitlines(),delimiter='\t'));out={}
 for row in rows:
  for d in filter(None,(x.strip() for x in row.get('Designator','').split(','))):out[d]={k:v for k,v in row.items() if k not in {'No.','Quantity','Designator'}}
 return out
old,new=bommap(before['schematicBom']),bommap(after['schematicBomAfter'])
bomdiff=[]
for d in sorted(set(old)|set(new)):
 if old.get(d)!=new.get(d):bomdiff.append({'designator':d,'before':old.get(d),'after':new.get(d)})
oldsch=json.loads(before['schematicNetlist']);newsch=json.loads(after['schematicNetlistAfter'])
oldtop={c['props'].get('Designator'):{str(p.get('pinNumber',k)):p.get('net') for k,p in c.get('pinInfoMap',{}).items()} for c in oldsch['components'].values() if c['props'].get('Designator')}
newtop={c['props'].get('Designator'):{str(p.get('pinNumber',k)):p.get('net') for k,p in c.get('pinInfoMap',{}).items()} for c in newsch['components'].values() if c['props'].get('Designator')}
topdiff=[]
for d in sorted(set(oldtop)|set(newtop)):
 if oldtop.get(d)!=newtop.get(d):topdiff.append({'designator':d,'before':oldtop.get(d),'after':newtop.get(d)})
olderc=before['schematicDrc'];newerc=after['schematicDrcAfter']
def erc_sem(v):
 def participant(p):
  value=str(p.get('designator') or p.get('name') or p.get('primitiveId'))
  return value.split('($',1)[0]
 return sorted((x.get('type'),x.get('rule'),tuple(sorted(participant(p) for p in x.get('primitives',[])))) for x in v)
oldpcb=before['pcbDrc'];newpcb=after['pcbDrcAfter']
def pcb_sem(v):
 rows=[]
 for x in v.get('violations',[]):
  pos=x.get('position') or {}
  rows.append((x.get('ruleName'),x.get('errorType'),tuple(x.get('layerIds',[])),round(pos.get('x',0),6),round(pos.get('y',0),6),x.get('obj1Type'),x.get('obj2Type'),round(x.get('minDistance',0),9),round(x.get('clearance',0),9)))
 return sorted(rows,key=str)
report={
 'schemaVersion':'eco-final-baseline-drc-diff.v1','status':'REAL_EDA_REPLACEMENT_APPLIED_VALIDATION_HAS_DRC_ERRORS',
 'baselineSource':'Genuine live EDA capture immediately before atomic fallback; C5/C6 30pF and C7/C8 10pF already present.',
 'afterSource':'Genuine live 嘉立创 EDA CLI capture after schematic replacement, PCB identity import, save and readback.',
 'approvalAndGates':{'swdio34':'automatic pending_review preserved; human approval file unchanged','swclk37':'automatic pending_review preserved; human approval file unchanged','firmware':'not modified or verified; USART1-to-USART0 migration remains a risk','crystals':'hardware_in_loop_pending'},
 'erc':{'beforeErrors':sum(x.get('type') in {'error','fatalError'} for x in olderc),'afterErrors':sum(x.get('type') in {'error','fatalError'} for x in newerc),'beforeWarnings':sum(x.get('type')=='warn' for x in olderc),'afterWarnings':sum(x.get('type')=='warn' for x in newerc),'beforeSemantic':erc_sem(olderc),'afterSemantic':erc_sem(newerc),'semanticDelta':{'added':[list(x) for x in sorted(set(erc_sem(newerc))-set(erc_sem(olderc)))],'removed':[list(x) for x in sorted(set(erc_sem(olderc))-set(erc_sem(newerc)))]},'explanation':'Two warning classes remain: ATTRMATCHCODE still covers U3/U4/LED1/LED2 and now also includes the replaced U1; CHECKFLOATPIN remains on TP1-TP4. Raw warnings are preserved; none are called passing.','rawReports':['exports/before/schematic-erc.json','exports/after/schematic-erc.json']},
 'drc':{'beforeState':oldpcb.get('state'),'beforeTotalCount':oldpcb.get('totalCount'),'afterState':newpcb.get('state'),'afterTotalCount':newpcb.get('totalCount'),'afterFailedItems':newpcb.get('failedItems'),'beforeSemanticHash':digest(pcb_sem(oldpcb)),'afterSemanticHash':digest(pcb_sem(newpcb)),'newViolations':[dict(x) for x in newpcb.get('violations',[])],'baselineSemantic':pcb_sem(oldpcb),'afterSemantic':pcb_sem(newpcb),'rawReports':['exports/before/pcb-drc.json','exports/after/pcb-drc.json']},
 'bom':{'beforeRowCount':len(old),'afterRowCount':len(new),'changedReferences':bomdiff,'rawReports':['exports/before/schematic-bom.tsv','exports/after/schematic-bom.tsv']},
 'topology':{'beforeComponentCount':len(oldtop),'afterComponentCount':len(newtop),'componentPinNetMapsChanged':topdiff,'allNonU1TopologyUnchanged':all(x['designator']=='U1' for x in topdiff),'u1PinNetMapUnchanged':oldtop.get('U1')==newtop.get('U1'),'u1Before':oldtop.get('U1'),'u1After':newtop.get('U1'),'normalizedTopologyBeforeSha256':digest(oldtop),'normalizedTopologyAfterSha256':digest(newtop)},
 'sourceManifests':{'before':bman,'after':aman},
 'claims':'Real outputs only. PCB DRC has four measured Safe Spacing violations; no ERC/DRC pass is claimed.'
}
jsonwrite(HERE/'baseline_drc_diff.json',report)
with (HERE/'bom-diff.tsv').open('w',encoding='utf8',newline='') as f:
 w=csv.writer(f,delimiter='\t');w.writerow(['Designator','Change','Field','Before','After'])
 for item in bomdiff:
  for k in sorted(set(item['before'] or {})|set(item['after'] or {})):
   a=(item['before'] or {}).get(k);b=(item['after'] or {}).get(k)
   if a!=b:w.writerow([item['designator'],'updated' if item['before'] and item['after'] else 'added' if item['after'] else 'removed',k,a,b])
print(json.dumps({'beforeERC':report['erc']['beforeErrors'],'afterERC':report['erc']['afterErrors'],'warnings':[report['erc']['beforeWarnings'],report['erc']['afterWarnings']],'beforeDRC':[oldpcb.get('state'),oldpcb.get('totalCount')],'afterDRC':[newpcb.get('state'),newpcb.get('totalCount')],'bomChanges':bomdiff,'topologyChangedRefs':[x['designator'] for x in topdiff]},ensure_ascii=True))
