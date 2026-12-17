"""Byte-preserving real CLI capture and portable engineering fingerprints."""
from __future__ import annotations
import hashlib,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
CLI=Path(r'C:\Program Files\lceda-pro\lceda-pro.exe')
MIRROR=Path(r'C:\Users\14614\Documents\Codex\2026-12-05\10-eda-python-json-codex-deepseek\outputs\eco-agent')
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def dump(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 path.write_bytes((json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())
def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def fingerprint(root):
 root=Path(root);rows=[]
 for p in sorted((p for p in root.rglob('*') if p.is_file()),key=lambda p:p.relative_to(root).as_posix()):
  rows.append({'path':p.relative_to(root).as_posix(),'sizeBytes':p.stat().st_size,'sha256':sha(p)})
 return {'definition':'SHA256 of UTF-8 compact sorted-key JSON slash-relative file manifest','treeSha256':digest(rows),'fileCount':len(rows),'files':rows}
def cli(args,name,timeout=210):
 path=HERE/(name+'.log');path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():raise RuntimeError('Refusing to overwrite original CLI evidence '+str(path))
 command=[str(CLI),*args];t=time.monotonic()
 try:r=subprocess.run(command,capture_output=True,timeout=timeout,cwd=ROOT)
 except subprocess.TimeoutExpired as e:
  path.write_bytes(e.stdout or b'');path.with_suffix('.stderr').write_bytes(e.stderr or b'');dump(path.with_suffix('.command.json'),{'command':command,'timeout':True,'durationSeconds':round(time.monotonic()-t,3)});raise
 path.write_bytes(r.stdout);path.with_suffix('.stderr').write_bytes(r.stderr)
 dump(path.with_suffix('.command.json'),{'command':command,'exitCode':r.returncode,'durationSeconds':round(time.monotonic()-t,3),'stdoutSha256':sha(path)})
 text=r.stdout.decode('utf8',errors='strict');start=text.find('{')
 result=json.loads(text[start:]) if start>=0 else None
 return {'exitCode':r.returncode,'envelope':result,'log':str(path.relative_to(ROOT))}
def invoke(session,script,name):
 result=cli(['invoke','--session',session,'--code-file',str(script),'--timeout','180000'],name)
 if not result['envelope']:raise RuntimeError('Missing CLI envelope: '+name)
 return result
def value(result):
 if result['exitCode'] or result['envelope'].get('ok') is not True:raise RuntimeError(str(result))
 return result['envelope']['value']
def pin_netmap(netlist,designator='U1'):
 if isinstance(netlist,str):netlist=json.loads(netlist)
 c=next(x for x in netlist['components'].values() if x['props'].get('Designator')==designator)
 return {str(k):p.get('net') for k,p in sorted(c['pinInfoMap'].items(),key=lambda x:int(x[0]))},c
