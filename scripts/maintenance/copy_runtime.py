"""Copy unchanged runtime/tools from an extracted old project; never overwrite differing files."""
from pathlib import Path
import argparse, hashlib, shutil
ROOT=Path(__file__).resolve().parents[2]
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def copy_runtime(old, target):
    old=Path(old).resolve();target=Path(target).resolve()
    if old==target: raise ValueError('Folder lama dan baru harus berbeda.')
    groups=[(old/'runtime',target/'runtime'),(old/'tesseract',target/'runtime/tesseract'),(old/'tools',target/'tools')]
    if not (old/'tesseract/tesseract.exe').is_file():
        raise FileNotFoundError('Pilih folder lama yang berisi tesseract/tesseract.exe.')
    files=[]
    for source,dest in groups:
        if not source.is_dir():continue
        for p in sorted(source.rglob('*')):
            if not p.is_file():continue
            q=dest/p.relative_to(source)
            if q.exists() and (not q.is_file() or digest(p)!=digest(q)):
                raise FileExistsError(f'File tujuan berbeda; tidak ditimpa: {q}')
            files.append((p,q))
    copied=0
    for p,q in files:
        if q.exists():continue
        q.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,q)
        if digest(p)!=digest(q):raise IOError(f'Checksum gagal: {q}')
        copied+=1
    return copied,len(files)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('old_project',type=Path)
    args=ap.parse_args()
    copied,total=copy_runtime(args.old_project,ROOT)
    print(f'Runtime: {copied} file disalin; {total} file diverifikasi. Data pengguna tidak diubah.')
if __name__=='__main__':main()
