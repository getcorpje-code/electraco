"""Consistent database backup plus uploaded files; run while writes are paused for a full-system snapshot."""
import argparse,os,sqlite3,tempfile,zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('output');p.add_argument('--data',default=os.environ.get('ELECTRA_DATA_DIR','data'));a=p.parse_args()
data=Path(a.data);out=Path(a.output)
if out.exists():raise SystemExit('Choose a new output path; backups are never overwritten.')
with tempfile.TemporaryDirectory() as tmp:
 target=Path(tmp)/'electraco.sqlite3'
 with sqlite3.connect(data/'electraco.sqlite3') as src,sqlite3.connect(target) as dst:src.backup(dst)
 fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'wb') as f,zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:
  z.write(target,'electraco.sqlite3')
  for doc in (data/'documents').glob('*'):z.write(doc,'documents/'+doc.name)
print('Backup created:',out)
