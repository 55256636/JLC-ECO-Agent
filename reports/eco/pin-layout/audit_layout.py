"""Validate the real saved layout evidence, without changing any EDA document."""
import copy,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
def canon(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def parse(s):return [{'header':json.loads(x.split('||',1)[0]),'data':json.loads(x.split('||',1)[1].rstrip('|'))} for x in s.splitlines() if x.strip()]
def normalized(rows):
 rows=copy.deepcopy(rows)
 for r in rows:
  r['header'].pop('client',None)
  if r['header']['type']=='DOCHEAD':
   for k in ['client','updateTime','version']:r['data'].pop(k,None)
 return rows
v=read('reports/eco/pin-layout/derive-layout.log')['value']; before=read('reports/eco/pin-layout/before-snapshot.json')
sys_a,sys_b=parse(v['systemBefore']),parse(v['systemAfter'])
system_normalized_equal=normalized(sys_a)==normalized(sys_b)
changed=set()
for a,b in zip(sys_a,sys_b):
 for field in ['header','data']:
  for k in set(a[field])|set(b[field]):
   if a[field].get(k)!=b[field].get(k):changed.add((a['header']['type'],field,k))
rows=[]
for p in sorted((ROOT/'data/baseline/eco_runs/gd32f103c8t6-20261217/project').rglob('*')):
 if p.is_file():rows.append({'path':p.relative_to(ROOT/'data/baseline/eco_runs/gd32f103c8t6-20261217/project').as_posix(),'sizeBytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
assert rows==before['files'],'Engineering project changed during library-only edit'
for path,digest in before['preservedEvidence'].items():assert sha(path)==digest, 'Preserved evidence changed: '+path
checks={**v['checks']}; checks.pop('systemSourceIdentical');checks['systemSourceNormalizedIdentical']=system_normalized_equal
assert all(checks.values()),checks
assert v['semanticBefore']==v['semanticAfter'] and len(v['semanticAfter'])==48
assert {int(p['number']) for p in v['pinLayout']}==set(range(1,49))
assert canon(v['footprintAfter'])=='a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6'
for p in v['pinLayout']:
 assert p['after']['y']==p['reference']['y']
 assert p['after']['rotation']==p['reference']['rotation']
 assert p['after']['x']==p['reference']['x']+(10 if p['reference']['x']<0 else -10)
 assert p['after']['length']==p['before']['length']==10
for name,key in [('before-derived.esym-source','priorDerivedSource'),('after-derived.esym-source','afterSource'),('original-stm32.esym-source','originalSource')]:
 (OUT/name).write_bytes(v[key].encode('utf8'))
audit={'schemaVersion':'eco-pin-layout-audit.v1','status':'LAYOUT_VERIFIED_NOT_REPLACED','symbolUuid':v['symbolUuid'],'symbolName':v['symbolName'],
 'sourceSnapshot':before,'beforeGeometry':v['beforeGeometry'],'afterGeometry':v['afterGeometry'],'referenceGeometry':v['originalGeometry'],
 'drawingBefore':v['drawingBefore'],'drawingAfter':v['drawingAfter'],'all48PinLayoutChanges':v['pinLayout'],
 'all48PinSemanticsBefore':v['semanticBefore'],'all48PinSemanticsAfter':v['semanticAfter'],'checks':checks,
 'widthCalculation':{'reportedSourceReplaceWidth':150,'referenceBodyWidth':150,'referenceFullWidth':170,'derivedBodyWidth':v['bodyWidth'],'derivedFullWidth':v['effectiveWidth'],'allowedRange':[142.5,157.5],'deviationPercent':v['widthDeviationPercent'],'syntheticBboxInserted':False},
 'systemRawSourceEquality':v['checks']['systemSourceIdentical'],'systemRawDifferences':[list(t) for t in sorted(changed)],
 'systemNormalizationExplanation':'EDA regenerates header.client and DOCHEAD client/updateTime/version on read. Those exact fields alone differ; all remaining source records and the full system symbol geometry are equal. The initial raw-string equality check failed and is retained in derive-layout.log.',
 'derivedSymbolSha256':sha('reports/eco/pin-layout/after-derived.esym-source'),
 'priorDerivedSymbolSha256':sha('reports/eco/pin-layout/before-derived.esym-source'),
 'footprintGeometrySha256':canon(v['footprintAfter']),
 'preservedEvidence':before['preservedEvidence'],
 'declaration':'Only isolated project-library drawing and pin coordinate layout changed to meet EDA replace tolerance. Exact GD32 pin numbers, names, electrical types and function attributes are preserved. No system library, PCB footprint, network or human approval was changed.',
 'rawEvidence':{'path':'reports/eco/pin-layout/derive-layout.log','sha256':sha('reports/eco/pin-layout/derive-layout.log')}}
(OUT/'layout-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({'status':audit['status'],'checks':checks,'effectiveWidth':v['effectiveWidth'],'symbolUuid':v['symbolUuid'],'sourceSnapshotSha256':before['treeSha256']},ensure_ascii=False))
