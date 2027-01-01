"""Build a portable tester ZIP from a strict allowlist. No disc, game builds, saves or mods."""
import argparse,hashlib,json,zipfile
from pathlib import Path
base=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--package',type=Path,default=base/'build/package/UN4')
src=parser.parse_args().package.resolve()
out=base/'dist/UN4-Windows-Beta5.1.zip'
out.parent.mkdir(exist_ok=True)
manifest=json.loads((src/'runtime/VERSION.json').read_bytes())
files=[src/'Colecao.exe',src/'runtime/VERSION.json']
for rel,sha in manifest.items():
    f=src/'runtime'/rel
    assert f.is_relative_to(src) and hashlib.sha256(f.read_bytes()).hexdigest()==sha,rel
    files.append(f)
files+=sorted(p for p in (src/'_internal').rglob('*') if p.is_file())
assert {p.name for p in files if p.suffix.lower()=='.exe'}=={'Colecao.exe','eerecomp.exe','vurecomp.exe','zig.exe'}
assert not [p for p in files if p.suffix.lower() in {'.iso','.state','.afs','.pss','.ps2','.cvm','.wav','.elf','.bin','.log'} or p.name in {'mod.json','SLES_554.81','project.json'}]
tmp=out.with_suffix('.tmp')
with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    z.writestr('UN4/LEIA-ME.txt',(base/'LEIA-ME.txt').read_text().replace('\n','\r\n').encode('utf-8-sig'))
    z.writestr('UN4/NOTAS-BETA5.1.txt',(base/'NOTAS-BETA5.1.txt').read_text().replace('\n','\r\n').encode('utf-8-sig'))
    z.writestr('UN4/INSTALAR-DEMO-V8.txt',(base/'INSTALAR-DEMO-V8.txt').read_text().replace('\n','\r\n').encode('utf-8-sig'))
    z.writestr('UN4/Mods/un4/LEIA-ME.txt','Coloque cada mod na sua pasta, por exemplo Demo_V8\\mod.json.\r\n')
    for f in files:z.write(f,'UN4/'+f.relative_to(src).as_posix())
with zipfile.ZipFile(tmp) as z:
    assert z.testzip() is None
    print(len(z.namelist()),'arquivos,',sum(i.file_size for i in z.infolist()),'bytes extraídos')
tmp.replace(out)
sha=hashlib.sha256(out.read_bytes()).hexdigest()
out.with_suffix('.sha256').write_text(sha+'  '+out.name+'\n')
print(out,out.stat().st_size,sha)
