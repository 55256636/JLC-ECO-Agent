"""Capture real CLI stdout/stderr bytes without PowerShell transcoding."""
import argparse,json,subprocess,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('session');p.add_argument('code');p.add_argument('log');a=p.parse_args()
command=[r'C:\Program Files\lceda-pro\lceda-pro.exe','invoke','--session',a.session,'--code-file',a.code,'--timeout','180000']
t=time.monotonic();r=subprocess.run(command,capture_output=True,timeout=210)
path=Path(a.log);path.write_bytes(r.stdout)
path.with_suffix('.stderr').write_bytes(r.stderr)
meta={'command':command,'exitCode':r.returncode,'durationSeconds':round(time.monotonic()-t,3),'stdoutBytes':len(r.stdout),'stderrBytes':len(r.stderr)}
path.with_suffix('.command.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
text=r.stdout.decode('utf8',errors='replace');start=text.find('{')
try:
 j=json.loads(text[start:]);print(json.dumps({**meta,'ok':j.get('ok'),'error':j.get('error'),'status':j.get('value',{}).get('status')},ensure_ascii=False))
except Exception as e: print(json.dumps({**meta,'parseError':str(e)},ensure_ascii=False))
raise SystemExit(r.returncode)
