"""Prepare only toolchain, address recipes and launcher sources. No game bytes."""
from pathlib import Path
import hashlib, json, os, shlex, subprocess, shutil
base=Path(__file__).resolve().parents[1]
root=base.parents[1]
src=root/'amaterasu-un4'
lab=root/'Laboratorio60'
build=base/'build'
kit=build/'kit'
out=build/'package'/'UN4'
stage=out/'runtime'
app=base/'app'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def recipes():
    game=src/'games/un4'
    # VU1 blocks are all derivable from the original ELF. Only offsets, sizes and hashes.
    elf=(game/'disc/SLES_554.81').read_bytes()
    index={elf[i:i+8]:i for i in range(0,len(elf)-7,8)}
    vu={}
    for f in sorted((game/'vu1').glob('*.bin')):
        data=f.read_bytes()
        chunks=[]
        i=0
        while i<len(data):
            if data[i:i+8]==bytes(8):
                i+=8
                continue
            j=index[data[i:i+8]]
            n=8
            while i+n<len(data) and j+n<len(elf) and data[i+n:i+n+8]==elf[j+n:j+n+8]:
                n+=8
            chunks.append([i,j,n])
            i+=n
        vu[f.name]=[digest(f),chunks]
    assert len(vu)==63
    (stage/'vu.json').write_text(json.dumps(vu,separators=(',',':')))
    entries=(game/'entries.txt').read_text().splitlines()
    lines=[e for e in entries if ':' not in e or e.split(':')[0].split('_')[-1] in ('BATTLE','HOME','RPG')]
    (stage/'entries.txt').write_text('\n'.join(lines)+'\n')

def stage_kit():
    if stage.exists():shutil.rmtree(stage)
    shutil.copytree(kit, stage,ignore=shutil.ignore_patterns('beta','VERSION.json','pilot.exe'))
    recipes()
    shutil.copy2(root/'perfis/UN4-PAL-16x9.pnach',stage/'wide.pnach')
    for name in ('un4_stats.hpp','un4_audio.hpp'):
        shutil.copy2(src/'runtime/include/ps2'/name,stage/'motor/include/ps2')
    for h in ('ritmo','impacto','sorteios','combate'):
        shutil.copy2(lab/(h+'.hpp'),stage/'motor/include')
    # Recompile just the timer hook. This object supersedes system.cpp in the static library.
    system=src/'runtime/src/system.cpp'
    text=system.read_text()
    assert text.count('    apply_patches(false);')==1
    temp=build/'beta_system.cpp'
    temp.write_text('#include "beta.hpp"\n'+text.replace('    apply_patches(false);','    apply_patches(false);\n    beta::tick();'))
    commands=subprocess.check_output(['ninja','-C',build/'win-runtime','-t','commands','ps2runtime','ps2host'],text=True)
    flags=shlex.split(next(x for x in commands.splitlines() if x.endswith(' -c '+str(system))))
    env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(build/'zig-cache'),ZIG_LOCAL_CACHE_DIR=str(build/'zig-local-cache'))
    subprocess.run(flags[:flags.index('-MD')]+['-I',app,'-I',system.parent,'-c',temp,'-o',stage/'motor/obj/beta.o'],env=env,check=True)
    # Explicit replacements ahead of the archive allow building from the Beta 1 kit.
    for unit in ['runtime/src/gs/gs.cpp','runtime/src/gs/pn_texhash.cpp','runtime/src/gs/pn_hud.cpp','runtime/src/gs/gpu/gpu.cpp','runtime/src/iop/spu2.cpp','runtime/src/iop/cpu.cpp','host/window.cpp','host/pn_menu.cpp']:
        f=src/unit
        argv=shlex.split(next(x for x in commands.splitlines() if x.endswith(' -c '+str(f))))
        obj=stage/'motor/obj'/(f.name+'.o')
        subprocess.run(argv[:argv.index('-MD')]+['-DPN_UN4','-c',f,'-o',obj],env=env,cwd=build/'win-runtime',check=True)
    shutil.copy2(build/'wineprefix/drive_c/Python312/LICENSE.txt',stage/'licences/LICENSE_Python.txt')
    files={p.relative_to(stage).as_posix():digest(p) for p in sorted(stage.rglob('*')) if p.is_file()}
    (stage/'VERSION.json').write_text(json.dumps(files,sort_keys=True))

if __name__=='__main__':
    stage_kit()
