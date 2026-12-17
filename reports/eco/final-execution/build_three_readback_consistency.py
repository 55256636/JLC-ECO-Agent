import json,hashlib,csv
from pathlib import Path
root=Path('D:/JLC-ECO-Agent');here=root/'reports/eco/final-execution';out=here/'readback-runs'
def dig(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def topo(s):
 n=json.loads(s);r={}
 for c in n['components'].values():
  d=c.get('props',{}).get('Designator')
  if d:r[d]={str(p.get('pinNumber',k)):p.get('net') for k,p in sorted(c.get('pinInfoMap',{}).items(),key=lambda z:(int(z[1].get('pinNumber',0)) if str(z[1].get('pinNumber','')).isdigit() else 999,str(z[0])))}
 return r
def bom(s):
 rows=list(csv.DictReader(s.splitlines(),delimiter='\t'));r={}
 for row in rows:
  vals={k:v for k,v in row.items() if k not in {'No.','Quantity','Designator'}}
  for d in filter(None,(x.strip() for x in row.get('Designator','').split(','))):r[d]=vals
 return r
def erc(v):
 r=[]
 for x in v:
  p=[]
  for a in x.get('primitives',[]):p.append(str(a.get('designator') or a.get('name') or a.get('primitiveId') or '').split('($',1)[0])
  r.append([x.get('type'),x.get('rule'),sorted(p)])
 return sorted(r,key=str)
def drc(v):
 r=[]
 for x in v.get('violations',[]):
  p=x.get('position') or {};r.append([x.get('ruleName'),x.get('errorType'),x.get('layerIds'),round(p.get('x',0),6),round(p.get('y',0),6),x.get('obj1Type'),x.get('obj2Type'),round(x.get('minDistance',0),9),round(x.get('clearance',0),9)])
 return {'state':v.get('state'),'totalCount':v.get('totalCount'),'failedItems':v.get('failedItems'),'violations':sorted(r,key=str)}
runs=[]
for i in (1,2,3):
 txt=(out/f'run{i}'/'capture3.json').read_text(encoding='utf8'); env=json.loads(txt[txt.find('{'):]); val=env['value'];
 st=topo(val['schematicNetlistAfter']);pt=topo(val['pcbNetlistAfter']);sb=bom(val['schematicBomAfter']);pb=bom(val['pcbBomAfter']);es=erc(val['schematicDrcAfter']);ds=drc(val['pcbDrcAfter']);h={'schematicTopology':dig(st),'pcbTopology':dig(pt),'schematicBom':dig(sb),'pcbBom':dig(pb),'schematicErc':dig(es),'pcbDrc':dig(ds)}
 runs.append({'run':i,'projectId':val['project']['uuid'],'componentCount':len(st),'networkMapCount':sum(len(x) for x in st.values()),'bomReferenceCount':len(sb),'u1ManufacturerPart':val['component_U1']['value']['properties'].get('Manufacturer Part'),'erc':{'errors':sum(x[0] in {'error','fatalError'} for x in es),'warnings':sum(x[0]=='warn' for x in es)},'drc':ds,'semanticHashes':h,'rawCapture':f'readback-runs/run{i}/capture3.log'})
keys=list(runs[0]['semanticHashes']);cons={k:len({r['semanticHashes'][k] for r in runs})==1 for k in keys}
report={'schemaVersion':'eco-final-three-independent-runs.v2','status':'THREE_ISOLATED_POST_ECO_READBACKS_COMPLETE','executionScope':'Each run is an independent copy of the successful post-ECO five-file snapshot, opened by real 嘉立创 EDA CLI, then read back with live schematic/PCB netlist, BOM, ERC and DRC calls. The atomic mutation itself was not replayed after the one authorized fallback; this avoids claiming a second unneeded mutation.','sourcePostEcoSnapshot':'data/baseline/eco_runs/gd32-final-20261217/after-snapshot','runs':runs,'consistency':cons,'allSemanticHashesMatch':all(cons.values()),'drcObservation':'All three live readbacks report the same four Copper_copperRegion Safe Spacing violations; state=failed, so no DRC pass is claimed.'}
(here/'three-run-consistency.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps({'status':report['status'],'allSemanticHashesMatch':report['allSemanticHashesMatch'],'consistency':cons,'runs':[{'run':r['run'],'u1':r['u1ManufacturerPart'],'drc':r['drc']['state'],'drcCount':r['drc']['totalCount'],'hashes':r['semanticHashes']} for r in runs]},ensure_ascii=False,indent=2))
