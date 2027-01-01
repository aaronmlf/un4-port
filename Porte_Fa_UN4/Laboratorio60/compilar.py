"""Religa cópias das unidades de combate sem escrever no build principal."""
from pathlib import Path
import subprocess, shlex
here=Path(__file__).resolve().parent
root=here.parent/'amaterasu-un4'
build=root/'build/native-un4'
out=here/'build'
def run(cmd):
    subprocess.run(cmd,cwd=build,check=True)
def change(source,before,after):
    if source.count(before)!=1:
        raise ValueError(f'Âncora PAL ausente ou ambígua: {before}')
    return source.replace(before,after)
def adapt(unit,s):
    if unit=='m_006D7180_BATTLE_unit_000D':
        s=change(s,'L_00709120:', 'L_00709120:\n    if (!combate::decide(c.r[4].w[0])) { c.pc=c.r[31].w[0]; return; }')
        return '#include "combate.hpp"\n'+s
    if unit=="unit_004F":
        # X duplo. Histórico inclui a amostra atual, mais sete registros a 25 Hz.
        s=change(s,"set32(c.r[7], 0u + 6u);","set32(c.r[7], ritmo::ativo() ? 16u : 6u);")
        # A tabela de sequências mede em amostras PAL a busca de cada botão.
        # O primeiro registro é o atual. Uma janela unitária não admite atraso.
        leitura="c.r[21].sd[0] = static_cast<std::int16_t>(ld16((c.r[22].w[0] + 10u)));"
        s=change(s,leitura,leitura+"\n    if (ritmo::ativo() && c.r[21].sd[0] > 1) "
                 "c.r[21].sd[0] = 1 + ((c.r[21].sd[0] - 1) * 12 + 2) / 5;")
    if unit in ('unit_0045','unit_0046'):
        # O primeiro quadro do botão já conta como 1. Preservar o intervalo restante.
        import re
        old,new,expected=(4,8,3) if unit=='unit_0045' else (3,6,3)
        token=r'(c.r\[3\].sd\[0\] = static_cast<std::int16_t>\(ld16\(\(c.r\[\d+\].w\[0\] \+ 2426u\)\)\);\n    c.r\[1\].d\[0\] = c.r\[3\].sd\[0\] < )'+str(old)+'ll'
        s,n=re.subn(token,lambda m:m.group(1)+f'(ritmo::ativo() ? {new}ll : {old}ll)',s)
        if n!=expected: raise ValueError(f'{unit}: {n} janelas de corrida')
    if unit in ('unit_0045','unit_0046','unit_0047'):
        # O impulso original desconta meia etapa da gravidade. Em 60 a etapa é menor.
        anchor='fpu_div(c, 0u, c.f[3], c.f[2]);\n    c.f[0] = fp::sub(c.f[1], c.f[0]);\n    st32((c.r['
        if s.count(anchor)!={'unit_0045':5,'unit_0046':3,'unit_0047':2}[unit]:
            raise ValueError('Impulsos diferentes do UN4 PAL')
        s=s.replace(anchor,anchor.replace('c.f[1], c.f[0]', 'c.f[1], ritmo::tempo(c.f[0])'))
    if unit=='m_006D7180_BATTLE_unit_0029':
        s=change(s,'L_00778F50:', 'L_00778F50:\n    if (!impacto::passo()) goto L_007795F8;')
        return '#include "impacto.hpp"\n'+s
    if unit=='m_006D7180_BATTLE_unit_002B':
        s=change(s,'L_00781818:', 'L_00781818:\n    if (!impacto::passo()) goto L_007820E8;')
        return '#include "impacto.hpp"\n'+s
    if unit=='unit_009C':
        lab='L_00370D20:'
        s=change(s,lab,lab+'\n    qte_teste::painel(c.r[4].w[0]);')
        return '#include "qte_teste.hpp"\n'+s
    if unit=='m_006D7180_BATTLE_unit_0004':
        s=change(s,'L_006E704C:', 'L_006E704C:\n    if (!sorteios::amostrar()) goto L_006E7750;')
        return '#include "sorteios.hpp"\n'+s
    if unit=='unit_0081':
        # Emissão contínua na corrida. Preservar o final da rotina e o cursor.
        lab='L_00304A70:'
        s=change(s,lab,lab+'\n    if (!sorteios::amostrar()) c.r[16].sd[0]=c.r[22].sd[0];')
        return '#include "sorteios.hpp"\n'+s
    if unit=='unit_008A':
        # O gerenciador já oferece uma rota de espera, sem remover o objeto.
        # Usá-la também entre ticks mantém as transições da vida útil em sincronia.
        s=change(s,'L_0032B858:', 'L_0032B858:\n    if (!sorteios::amostrar()) goto L_0032B848;')
        return '#include "sorteios.hpp"\n'+s
    if unit=='unit_0095':
        s=change(s,'L_00355360:',"""L_00355360:
    if (ritmo::ativo() && ld32(c.r[29].w[0]+32)==0x3b112c &&
        sorteios::efeito.reutilizar(c.r[2].d[0])) goto L_00355368;""")
        s=change(s,'L_00355368:',"""    if (ritmo::ativo() && ld32(c.r[29].w[0]+32)==0x3b112c)
        sorteios::efeito.guardar(c.r[2].d[0]);
L_00355368:""")
        return '#include "sorteios.hpp"\n'+s
    if unit=='unit_004E':
        for alvo in ('0023BA84','0023BAF4','0023BB18','0023BB34','0023BB54','0023BD4C'):
            line=next(l for l in s.splitlines() if 'static_cast<std::int32_t>(0x'+alvo+'u);  if (depth' in l)
            s=change(s,line,'    if (!impacto::passo()) goto L_'+alvo+';\n'+line)
        return '#include "impacto.hpp"\n'+s
    if unit=='unit_004D':
        s=change(s,'L_00237428:', 'L_00237428:\n    ritmo::lutador(c.r[17].w[0]);')
        for delta in (504,540):
            line=f'set32(c.r[4], c.r[17].w[0] + {delta}u);\n    c.budget -= 5;'
            s=change(s,line,'if (!impacto::passo()) c.f[12] = 0;\n    '+line)
        s=change(s,'L_00237428:', 'L_00237428:\n    impacto::atualizar();')
        for inicio,fim in (("00237A78","00237AC8"),("00237900","00237950"),("002379A0","00237A00")):
            label="L_"+inicio+":"
            s=change(s,label,label+"\n    if (!impacto::passo()) goto L_"+fim+";")
        s=change(s,'L_00237A00:', 'L_00237A00:\n    if (!sorteios::amostrar()) { set32(c.r[2],ld32(c.r[17].w[0]+128u)); goto L_00237A08; }')
        s='#include "impacto.hpp"\n#include "sorteios.hpp"\n'+s
    return '#include "ritmo.hpp"\n'+s
def main(so_logica=False):
    out.mkdir(exist_ok=True)
    commands=subprocess.check_output(['ninja','-t','commands','ps2run'],cwd=build,text=True).splitlines()
    objects=[]
    for unit in ['unit_004E','m_006D7180_BATTLE_unit_0029','unit_0081','m_006D7180_BATTLE_unit_0004','unit_008A','unit_0095','unit_009C','m_006D7180_BATTLE_unit_002B','unit_004D','unit_004F','unit_0045','unit_0046','unit_0047','m_006D7180_BATTLE_unit_000D']:
        src=root/'games/un4/generated'/f'{unit}.cpp'
        args=shlex.split(next(x for x in commands if x.endswith(' -c '+str(src))))
        dest=out/src.name
        texto=adapt(unit,src.read_text())
        obj=dest.with_suffix('.o')
        headers={'004D':'impacto.hpp','004E':'impacto.hpp','002B':'impacto.hpp','0029':'impacto.hpp','009C':'qte_teste.hpp','000D':'combate.hpp'}
        deps=[here/'ritmo.hpp',build/'build.ninja',src]
        if unit[-4:] in headers:
            deps.append(here/headers[unit[-4:]])
        if unit.endswith(('004D','0095','000D','008A','0004','0081')):
            deps.append(here/'sorteios.hpp')
        if (dest.exists() and dest.read_text()==texto and obj.exists() and
                obj.stat().st_mtime_ns>max(p.stat().st_mtime_ns for p in deps)):
            objects.append(obj)
            continue
        dest.write_text(texto)
        run(args[:args.index('-MD')]+['-I',here,'-c',dest,'-o',obj])
        objects.append(obj)
    for nome in (['system.cpp','gs/gs.cpp'] if so_logica else ['system.cpp']):
        src=root/'runtime/src'/nome
        args=shlex.split(next(x for x in commands if x.endswith(' -c '+str(src))))
        dest=out/src.name
        if nome=='system.cpp':
            s=change(src.read_text(),'    apply_patches(false);','    apply_patches(false);\n    especial::tick();')
            s='#include "especial.hpp"\n'+s
        else:
            # Executável separado para sondas da lógica de combate sem rasterização.
            s=change(src.read_text(),'void kick(bool draw) {','void kick(bool draw) {\n    draw=false;')
        obj=dest.with_suffix('.o')
        if (not dest.exists() or dest.read_text()!=s or not obj.exists() or
                obj.stat().st_mtime_ns<=max(p.stat().st_mtime_ns for p in [here/'especial.hpp',build/'build.ninja',src])):
            dest.write_text(s)
            run(args[:args.index('-MD')]+['-I',here,'-I',src.parent,'-c',dest,'-o',obj])
        objects.append(obj)
    link=shlex.split(commands[-1].split('&&')[1])
    nome='ps2logica' if so_logica else 'ps2run'
    link=[a for a in link if a!='-Xlinker' and not str(a).startswith('--dependency-file=')]
    i=link.index('libps2game.a')
    link[link.index('-o')+1]=out/(nome+'.new')
    run(link[:i]+objects+link[i:])
    (out/(nome+'.new')).replace(out/nome)
if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('--so-logica',action='store_true')
    main(cli.parse_args().so_logica)
