"""Windows local build. One validated PAL image per user, activated on success."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from types import SimpleNamespace
from datetime import datetime
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from clang_flags import options as compiler_options
if not getattr(sys,'frozen',False):
    root=Path(__file__).resolve().parents[3]
    sys.path.extend([str(root),str(root/'Laboratorio60'),str(root.parent)])
from preparar import verify, IsoImage, DISC
from jogar import locked, config
from mods import ELF, select, mount, save_json, digest
from compilar import adapt

HOME=Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]/'build/package/UN4'
KIT=HOME/'runtime'
DATA=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'ColecaoUN4'
PATCH=('unit_004E','m_006D7180_BATTLE_unit_0029','unit_0081','m_006D7180_BATTLE_unit_0004','unit_008A','unit_0095','m_006D7180_BATTLE_unit_002B','unit_004D','unit_004F','unit_0045','unit_0046','unit_0047','m_006D7180_BATTLE_unit_000D')
HIDE=getattr(subprocess,'CREATE_NO_WINDOW',0)
RELEASE='Beta 5.1'
BUILD_WORKERS=2

class BuildError(RuntimeError):
    def __init__(self, message, *, crash=False):
        super().__init__(message)
        self.crash=crash

def build_note(message):
    with (DATA/'preparo.log').open('a',encoding='utf8') as log:
        print(message,file=log)

def run_tool(work, step, *command, env=None):
    result=subprocess.run(command,cwd=work,env=env,stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=HIDE)
    if not result.returncode:
        return
    output=result.stdout.decode(errors='replace').lower()
    frontend=re.search(r'clang frontend command failed (?:with exit code (\d+)|due to signal)',output)
    crash=bool(frontend) or result.returncode in (0xC0000005,0xC0000017,0xC00000FD,-11,-9)
    detail='falha interna do Clang' if crash else 'erro da ferramenta'
    if frontend and frontend[1]:
        detail+=f' (código interno {frontend[1]})'
    if 'no space left' in output or 'disk full' in output:
        detail='espaço insuficiente no disco'
    elif 'expected' in output and 'table.cpp' in output:
        detail='erro de sintaxe na tabela gerada'
    raise BuildError(f'{step} — {detail}. {Path(command[0]).name} retornou {result.returncode}.',
                     crash=crash)

def normalize_table(source):
    raw=source.read_bytes() if source.is_file() else b''
    if not re.search(rb'^void register_generated_code\(\).*; \}\s*\Z',raw,re.M):
        raise BuildError('O gerador escreveu uma tabela incompleta. Confira o espaço livre na unidade de dados.')
    # eerecomp emits entire validation arrays on one line (up to 10 MB).
    # Break numeric arrays only. The sequence of C++ tokens stays identical.
    arrays=re.compile(rb'^(const std::uint32_t \w+_checks\[\] = \{)([^\n]*)',re.M)
    chunks=re.compile(rb'((?:0x[0-9A-Fa-f]{8}u, ){16})')
    raw=arrays.sub(lambda m:m[1]+chunks.sub(lambda group:group[1]+b'\n',m[2]),raw)
    with source.with_suffix('.tmp').open('wb') as file:
        file.write(raw)
    source.with_suffix('.tmp').replace(source)

def compile_sources(work, sources, tick):
    zig=KIT/'compiler/zig.exe'
    flags=compiler_options(str(KIT),'.')
    env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(work/'zig-cache'),
             ZIG_LOCAL_CACHE_DIR=str(work/'zig-local'))
    def compile_one(src, *, optimize=True):
        args=flags if optimize else ['-O0' if arg=='-O1' else arg for arg in flags]
        obj=work/'obj'/(src.stem+'.o')
        temporary=obj.with_suffix('.tmp')
        try:
            run_tool(work,f'Compilando {src.name}',zig,*args,'-c','generated/'+src.name,
                     '-o','obj/'+temporary.name,env=env)
            if not temporary.is_file() or not temporary.stat().st_size:
                raise BuildError(f'A compilação de {src.name} não produziu um objeto válido.')
            temporary.replace(obj)
        finally:
            temporary.unlink(missing_ok=True)

    done=0
    failed=[]
    def advance():
        nonlocal done
        done+=1
        tick(10+86*done/len(sources),f'Preparando o jogo • {done} de {len(sources)} partes')

    with ThreadPoolExecutor(max_workers=BUILD_WORKERS) as pool:
        jobs={pool.submit(compile_one,src):src for src in sources}
        for job in as_completed(jobs):
            try:
                job.result()
            except BuildError as error:
                build_note(str(error))
                failed.append(jobs[job])
            else:
                advance()

    for src in failed:
        tick(10+86*done/len(sources),f'Tentando novamente uma parte • {done} de {len(sources)} prontas')
        try:
            compile_one(src)
        except BuildError as error:
            build_note('Tentativa individual — '+str(error))
            if not error.crash:
                raise
            build_note(f'Tentando {src.name} sem otimização.')
            try:
                compile_one(src,optimize=False)
            except BuildError as fallback_error:
                build_note('Tentativa sem otimização — '+str(fallback_error))
                raise
        build_note(f'Parte recuperada — {src.name}')
        advance()


def read(p,default=None):
    return json.loads(p.read_text(encoding='utf8')) if p.is_file() else default

def signature():
    return digest(KIT/'VERSION.json')[:16]+'-b2'

def generate(image, work, tick):
    for folder in ('vu1','overlays','generated','obj'):
        (work/folder).mkdir()
    elf=image.read(ELF)
    (work/ELF).write_bytes(elf)
    for stem in ('RPG','BATTLE','HOME','TEXTENG','TEXTFRN'):
        addr='00889A80' if stem.startswith('TEXT') else '006D7180'
        (work/'overlays'/f'{addr}_{stem}.bin').write_bytes(image.read('PRG/'+stem+'.BIN'))
    for name,(sha,chunks) in read(KIT/'vu.json').items():
        data=bytearray(16384)
        for pos,start,size in chunks:
            data[pos:pos+size]=elf[start:start+size]
        if hashlib.sha256(data).hexdigest()!=sha:
            raise ValueError('Falha ao reconstruir programa VU1 '+name)
        (work/'vu1'/name).write_bytes(data)
    tick(9,'Gerando código da sua ISO…')
    shutil.copyfile(KIT/'entries.txt',work/'entries.txt')
    for attempt in range(2):
        run_tool(work,'Gerando código EE',KIT/'bin/eerecomp.exe',ELF,
                 '--entries','entries.txt','--overlays','overlays','--out','generated')
        try:
            normalize_table(work/'generated/table.cpp')
            break
        except BuildError as error:
            build_note(str(error))
            if attempt:
                raise
            tick(9,'Tabela incompleta. Gerando novamente…')
    run_tool(work,'Gerando código VU1',KIT/'bin/vurecomp.exe','vu1','generated')
    for unit in PATCH:
        src=work/'generated'/(unit+'.cpp')
        src.write_text(adapt(unit,src.read_text(encoding='utf8')),encoding='utf8')
    sources=sorted((work/'generated').glob('*.cpp'),key=lambda p:-p.stat().st_size)
    if len(sources)<500:
        raise BuildError('Geração incompleta. Verifique o espaço livre e extraia o pacote novamente.')
    build_note(f'Compilando {len(sources)} partes com até {BUILD_WORKERS} processos.')
    compile_sources(work,sources,tick)
    link(work,tick)

def link(work,tick):
    zig=KIT/"compiler/zig.exe"
    tick(97,'Montando o executável local…')
    args=['-lldmingw','-NOLOGO','-MACHINE:X64','-SUBSYSTEM:WINDOWS','-STACK:16777216','-BASE:5368709120','-ALTERNATENAME:__image_base__=__ImageBase','-OUT:UN4.exe']
    for folder in (KIT/'motor/obj',work/'obj',KIT/'motor/lib',KIT/'motor/sistema'):
        args.extend('"'+p.as_posix()+'"' for p in sorted(folder.iterdir()) if p.suffix in ('.o','.lib','.obj','.a'))
    (work/'link.rsp').write_text('\n'.join(args)+'\n',encoding='utf8')
    run_tool(work,'Montando o executável',zig,'lld-link','@link.rsp')
    for dll in ('SDL2.dll','wgpu_native.dll'):
        shutil.copy2(KIT/'dll'/dll,work/dll)

def prepare(path,tick):
    with locked(DATA):
        path=path.resolve(strict=True)
        tick(1,'Conferindo o disco europeu SLES_554.81…')
        (DATA/'preparo.log').write_text(f'{RELEASE}\n',encoding='utf8')
        stamp=path.stat().st_mtime_ns
        try:
            image=verify('un4',path)
        except (ValueError,OSError) as error:
            build_note('A verificação do disco falhou.')
            raise ValueError('Selecione uma ISO europeia limpa (SLES_554.81). Se foi extraída de um ZIP, confirme que a extração terminou sem erros.') from error
        build_note('ISO europeia verificada.')
        target=DATA/signature()
        if not ready(target):
            tick(6,'Verificando os componentes do pacote…')
            if shutil.disk_usage(DATA).free<2*1024**3:
                raise RuntimeError('Libere pelo menos 2 GB na unidade do perfil.')
            for name,sha in read(KIT/'VERSION.json').items():
                if digest(KIT/name)!=sha: raise ValueError('Extraia o ZIP novamente. Componente inválido: '+name)
            with tempfile.TemporaryDirectory(dir=DATA) as tmp:
                work=Path(tmp)
                generate(image,work,tick)
                finished=work/'ready'
                finished.mkdir()
                names=['UN4.exe',ELF,'SDL2.dll','wgpu_native.dll']
                for name in names:(work/name).replace(finished/name)
                save_json(finished/'checks.json',{x:digest(finished/x) for x in names})
                if target.exists():target.rename(DATA/('incompleto-'+datetime.now().strftime('%Y%m%d%H%M%S%f')))
                finished.rename(target)
        if path.stat().st_mtime_ns!=stamp:raise ValueError('A ISO mudou durante a instalação.')
        save_json(DATA/'origin-b2.json',dict(iso=str(path),mtime=stamp,size=image.size,version=signature()))
        build_note('Preparo concluído.')
        tick(100,'Tudo pronto para jogar.')

def ready(folder):
    try:checks=read(folder/'checks.json',{})
    except (ValueError,OSError):return False
    return all((folder/name).is_file() and checks.get(name)==digest(folder/name) for name in ('UN4.exe',ELF,'SDL2.dll','wgpu_native.dll'))


MODES=('Original PAL','60 FPS interpolados','60 FPS reais • Beta')
GROUPS=('voices','texts','scenes')

def folders(extra=()):
    paths=[*map(Path,extra)]
    for base in [HOME/'Mods/un4',DATA/'Mods/un4']:
        paths.extend(sorted(p.parent for p in base.glob('*/mod.json')))
    return list(dict.fromkeys(p.resolve() for p in paths if (p/'mod.json').is_file()))

def environment(mode,scale):
    if mode not in range(3) or scale not in (1,2,3,4,5):
        raise ValueError('Selecione um modo e resolução válidos.')
    env={k:v for k,v in os.environ.items() if not k.startswith(('PN_','UN4_','PS2_','AMATERASU_'))}
    env.update(PS2_GS='gpu',PN_COLECAO='1',PS2_INTERP='1',PS2_SCALE=str(scale),
               PN_QUADROS='60' if mode==1 else '0')
    if mode==2:env['UN4_CORRIGIR']='1'
    return env

# Share display, theme and bindings across sessions. Never share a save slot,
# state path, game path or card. Keep per-profile backups before migration.
SHARED=set("""resolucao_interna suavizacao filtro_tv sombras_definidas interface_proporcional
botoes_na_tela idioma reducao_fina mostrar_fps chao_nitido brilho_golpes sombra_cantos
luz_contorno cor_brilho cor_contraste cor_saturacao cor_temperatura videos_nitidos
tema modo_tela monitor janela_largura janela_altura vsync vibracao zona_morta""".split())

def current_ini(profile):
    path=profile/'config.ini'
    if not path.exists():return {}
    return dict(s.split('=',1) for s in path.read_text(encoding='utf8',errors='replace').splitlines()
                if '=' in s and not s.lstrip().startswith(('#',';')))

def shared(profile):
    return {k:v for k,v in current_ini(profile).items()
            if k in SHARED or k.startswith(('tecla_','controle_'))}

def options():
    return read(DATA/'opcoes-b2.json',read(DATA/'opcoes.json',{}))

def video(profile,mode,scale,opts,env):
    ini=profile/'config.ini'
    if ini.exists() and not (profile/'config-pre-b2.ini').exists():
        shutil.copy2(ini,profile/'config-pre-b2.ini')
    values=config(profile,SimpleNamespace(escala=scale,fluidez=60 if mode==1 else 0,qualidade=None,texturas=None,teste=False))
    values.update(read(DATA/'preferencias-b2.json',shared(DATA/'Original')))
    wide=bool(opts.get('wide'))
    hud=wide and opts.get('hud',True)
    hd=opts.get('hd')
    if hd:
        import re
        folder=Path(hd)
        if not folder.is_dir() or not any(f.suffix.lower() in ('.png','.dds')
                    and re.match(r'^[0-9a-fA-F]{1,16}-',f.stem) for f in folder.rglob('*') if f.is_file()):
            raise ValueError('Escolha uma pasta de texturas PNG ou DDS nomeadas pelo identificador do jogo ou remova a pasta HD.')
        env['PN_TEX_HD']=str(folder.resolve())
    if opts.get('compat'):env['UN4_COMPAT']='1'
    if hud:env['PN_HUD']='1'
    elif wide:env['PN_SEM_HUD']='1'
    values.update(resolucao_interna=scale,modo_tela=int(bool(opts.get('full',False))),
        mostrar_fps=int(bool(opts.get('counter',True))),vsync=int(bool(opts.get('vsync',False))),
        tela_16x9=int(wide),interface_proporcional=int(hud),texturas_hd=int(bool(hd)),
        ajuste_automatico=0,ritmo_60hz=0,ajuste_versao=13)
    if opts.get('quality') in ('Leve', 'Leve + suavização'):
        values.update(suavizacao=int(opts["quality"]=="Leve + suavização"),chao_nitido=0,sombras_definidas=0,reducao_fina=0,
                      brilho_golpes=0,luz_contorno=0,sombra_cantos=0,filtro_tv=0)
    elif opts.get('quality')=='Nítido':
        values.update(suavizacao=1,chao_nitido=1,sombras_definidas=1,reducao_fina=1,
                      filtro_tv=0,brilho_golpes=0,luz_contorno=0)
    temp=ini.with_suffix('.b2')
    temp.write_text(''.join(f'{k}={v}\n' for k,v in values.items()),encoding='utf8')
    temp.replace(ini)
    if wide:
        if os.environ.get('PN_MENU_LEGACY')=='1':
            env['PN_MENU_LEGACY']='1'
            art = next((d for d in (HOME/'Menu16x9', DATA/'Menu16x9') if d.is_dir()), None)
            if art is not None:
                env['PN_MENU_ART']=str(art.resolve())
        shutil.copyfile(KIT/'wide.pnach',profile/'wide.pnach')
        return ['--widescreen','--patches','wide.pnach']
    return []

def sync_options(profile,opts):
    state=shared(profile)
    if not state:return
    save_json(DATA/'preferencias-b2.json',state)
    updated=dict(opts)
    for key,ini in [('counter','mostrar_fps'),('vsync','vsync'),('full','modo_tela')]:
        if ini in state:updated[key]=state[ini]=='1'
    if state.get('resolucao_interna') in ('1','2','3','4','5'):
        updated['scale']=state['resolucao_interna']+'×'
    updated['quality']='Usar ajustes do F1'
    save_json(DATA/'opcoes-b2.json',updated)

def copy_card():
    with locked(DATA):
        source=DATA/'Original/cartao.ps2'
        target=DATA/'Beta/cartao.ps2'
        if not source.is_file() or source.stat().st_size not in (8388608,8650752):
            raise ValueError('Salve pelo menu do jogo no perfil Original PAL antes de copiar o cartão.')
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            backup=target.parent/'backup'
            backup.mkdir(exist_ok=True)
            shutil.copy2(target,backup/datetime.now().strftime('antes-da-copia-%Y%m%d-%H%M%S-%f.ps2'))
        temp=target.with_suffix('.tmp')
        shutil.copyfile(source,temp)
        if digest(temp)!=digest(source):raise OSError('Falha na conferência da cópia.')
        temp.replace(target)

def check_mod(folder,tick):
    info=read(DATA/'origin-b2.json',{})
    if not info.get('iso') or not Path(info['iso']).is_file():
        raise ValueError('Prepare a ISO europeia antes de conferir o mod.')
    tick(10,'Verificando arquivos e conteúdo do mod…')
    image=IsoImage(Path(info['iso']))
    files,_=select(image,[folder],set(GROUPS))
    if not files:
        raise ValueError('O mod não tem arquivos.')
    tick(100,f'{folder.name} • {len(files)} arquivos conferidos. Para jogar, confira se o mod está ativo.')

def play(mode,scale,mods,groups,tick,*,test=()):
    with locked(DATA):
        info=read(DATA/'origin-b2.json',{})
        target=DATA/signature()
        tick(5,'Verificando o perfil…')
        if info.get('version')!=signature() or not ready(target):
            raise RuntimeError('Selecione a ISO para preparar esta versão.')
        path=Path(info['iso'])
        if not path.is_file():
            raise RuntimeError('A ISO foi movida. Selecione o disco novamente.')
        if (path.stat().st_mtime_ns,path.stat().st_size)!=(info['mtime'],info['size']):
            image=verify('un4',path)
        else:image=IsoImage(path)
        if image.read(ELF)!=(target/ELF).read_bytes():
            raise ValueError('O disco não corresponde ao perfil.')
        profile=DATA/('Beta' if mode==2 else 'Original')
        profile.mkdir(exist_ok=True)
        logs=DATA/'logs'
        logs.mkdir(exist_ok=True)
        env=environment(mode,scale)
        tick(18,'Conferindo a integridade dos mods…')
        if any(not (p/'mod.json').is_file() for p in mods):
            raise ValueError('Mod ausente. Atualize a lista antes de jogar.')
        files,conflicts=select(image,mods,set(groups))
        if files:
            mount(image,files,profile/'mapa')
            env['PN_UN4_DISC_MAP']='mapa/disco.map'
        # Keep the core command line ASCII for the ELF, including a modded Sony table.
        (profile/'base.elf').write_bytes(files.get(ELF,target/ELF).read_bytes())
        card=profile/'cartao.ps2'
        if card.exists():
            backup=profile/'backup'
            backup.mkdir(exist_ok=True)
            shutil.copy2(card,backup/datetime.now().strftime('%Y%m%d-%H%M%S-%f.ps2'))
        opts=options()
        flags=video(profile,mode,scale,opts,env)
        cmd=[target/'UN4.exe','base.elf','--disc',path,'--memcard',card.name,'--pal',*flags,*(test or ['--window'])]
        log=logs/'ultima.log'
        if log.exists():log.replace(logs/'anterior.log')
        tick(60,'Jogo em execução. Feche a janela do jogo para voltar.')
        with log.open('w',encoding='utf8') as fp:
            print('[colecao]',signature(),MODES[mode],str(scale)+'x',len(files),'recursos',len(conflicts),'conflitos',file=fp,flush=True)
            for conflict in conflicts: print('[conflito]',conflict,file=fp,flush=True)
            proc=subprocess.run(cmd,cwd=profile,env=env,stdin=subprocess.DEVNULL,stdout=fp,stderr=fp,creationflags=HIDE)
        if not proc.returncode and not test:sync_options(profile,opts)
        with log.open('r',encoding='utf8',errors='replace') as f:
            data=f.read(256*1024)
        if proc.returncode or 'cannot open disc' in data or '[disc]' not in data or (files and '[mods]' not in data):
            raise RuntimeError(f'Falha ao iniciar o jogo ({proc.returncode}). Exporte o diagnóstico para revisão.')
        tick(100,'Sessão encerrada.')

def diagnostic(dest):
    # Only technical lines, no image, card, paths or user names.
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        if (DATA/'erro.txt').exists():
            z.writestr('falha.txt',(DATA/'erro.txt').read_text(encoding='utf8'))
        z.writestr('versao.txt',f'Coleção UN4 • {RELEASE} • {signature()}\n{sys.platform}\n')
        if (DATA/'preparo.log').is_file():z.write(DATA/'preparo.log','preparo.log')
        for log in (DATA/'logs').glob('*.log'):
            lines=[s for s in log.read_text(encoding='utf8',errors='replace').splitlines()
                   if s.startswith(('[cadencia]','[atrasos]','[travada]','[texturas]','[quadros]','[colecao]','[audio]','[ritmo]','[beta]','[gpu]','[video]','[window]','[perfil]','[mods]','[ee] stopped','[ee] halted','[erro]'))
                   and ':\\' not in s and ':/' not in s]
            z.writestr(log.name,'\n'.join(lines[-1500:]))

if __name__=='__main__':
    prepare(Path(sys.argv[1]),lambda p,t:print(p,t,flush=True) if int(p)%5==0 else None)
