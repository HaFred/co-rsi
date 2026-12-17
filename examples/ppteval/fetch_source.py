"""Fetch the pinned upstream verifier/rubrics, without GUI-agent dependencies."""
import argparse,concurrent.futures,hashlib,json,urllib.request,urllib.parse
from pathlib import Path
COMMIT='660dc96a74db087f43270a45ec488c442176a636'
p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--tasks',nargs='+',default=['3-002','3-003','3-006']);p.add_argument('--download-pptx',action='store_true');args=p.parse_args();root=Path(args.output);root.mkdir(parents=True,exist_ok=True)
def get(url):return urllib.request.urlopen(url,timeout=30).read()
base=f'https://raw.githubusercontent.com/microsoft/ppteval/{COMMIT}/'
registry=json.loads(get(base+'task_registry/tasks.json'))
tree=json.loads(get(f'https://api.github.com/repos/microsoft/ppteval/git/trees/{COMMIT}?recursive=1'))
selected={registry[t]['rubric_path'] for t in args.tasks}
paths=[r['path'] for r in tree['tree'] if r['type']=='blob' and (r['path'].startswith(('ppteval/verify/','ppteval/utils/')) and r['path'].endswith('.py') or r['path'] in {'ppteval/__init__.py','pyproject.toml','README.md','LICENSE','ATTRIBUTION.md','task_registry/tasks.json','data/files/PowerPoint/files.txt'}|selected)]
def fetch(relative):
 raw=get(base+urllib.parse.quote(relative));out=root/relative;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw);return relative,hashlib.sha256(raw).hexdigest()
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:hashes=dict(pool.map(fetch,paths))
(root/'SOURCE.json').write_text(json.dumps(dict(repository='https://github.com/microsoft/ppteval',commit=COMMIT,files=hashes),indent=2))
print('Pinned verifier and rubrics saved:',COMMIT)
if args.download_pptx:
 urls=(root/'data/files/PowerPoint/files.txt').read_text().splitlines()
 for relative in sorted({registry[t]['file_path'] for t in args.tasks}):
  name=Path(relative).name;matches=[u for u in urls if urllib.parse.unquote(u.rsplit('/',1)[-1])==name]
  if len(matches)!=1:raise ValueError('Original download URL ambiguous: '+name)
  raw=get(urllib.parse.quote(matches[0],safe=':/%+'));out=root/relative;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw)
  print(name,len(raw),hashlib.sha256(raw).hexdigest())
