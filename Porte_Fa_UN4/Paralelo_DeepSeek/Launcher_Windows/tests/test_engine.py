import os,sys,threading,unittest,zipfile
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import engine as e

class Package(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)/'Pasta com acentuação'
        self.folder.mkdir()
        for key,name in (('DATA','Dados'),('HOME','Instalação')):
            p=patch.object(e,key,self.folder/name)
            p.start()
            self.addCleanup(p.stop)
        e.DATA.mkdir()
        kit = self.folder / 'Runtime'
        kit.mkdir()
        (kit / 'VERSION.json').write_text('{}', encoding='utf8')
        change_kit = patch.object(e, 'KIT', kit)
        change_kit.start()
        self.addCleanup(change_kit.stop)
        self.iso=self.folder/'Teste de disco.iso'
        self.iso.write_bytes(bytes(2048*32))

    def test_modes(self):
        with patch.dict(os.environ,{'PN_UN4_DISC_MAP':'antigo','PS2_DUMP':'1','UN4_CORRIGIR':'1','PN_QUADROS':'120'}):
            for i in range(3):
                env=e.environment(i,1)
                self.assertEqual(env['PN_QUADROS'],'60' if i==1 else '0')
                self.assertEqual('UN4_CORRIGIR' in env,i==2)
                self.assertNotIn('PN_UN4_DISC_MAP',env)
                self.assertNotIn('PS2_DUMP',env)

    def test_discovery(self):
        a=e.HOME/'Mods/un4/Externos'
        b=e.DATA/'Mods/un4/Dublagem'
        for path in (a,b):
            path.mkdir(parents=True)
            (path/'mod.json').write_text('{}')
        self.assertEqual(e.folders(),[a,b])
        self.assertEqual(e.folders([b]),[b,a])

    def test_bad_disc(self):
        for name in ('origin.json','origin-b2.json'):e.save_json(e.DATA/name,{'iso':'anterior'})
        with self.assertRaises(ValueError):e.prepare(self.iso,lambda *_:None)
        for name in ('origin.json','origin-b2.json'):self.assertEqual(e.read(e.DATA/name),{'iso':'anterior'})

    def test_interrupted_update(self):
        card=e.DATA/'Original/cartao.ps2'
        card.parent.mkdir()
        card.write_bytes(b'save')
        previous=e.DATA/'versao-anterior'
        previous.mkdir()
        (previous/'UN4.exe').write_bytes(b'teste')
        e.save_json(e.DATA/'origin-b2.json',{'version':previous.name})
        kit=self.folder/'kit'
        kit.mkdir()
        e.save_json(kit/'VERSION.json',{})
        with patch.object(e,'KIT',kit),patch.object(e,'verify'),patch.object(e,'generate',side_effect=OSError('disco')):
            with self.assertRaises(OSError):e.prepare(self.iso,lambda *_:None)
            self.assertFalse((e.DATA/e.signature()).exists())
        self.assertEqual(e.read(e.DATA/'origin-b2.json')['version'],previous.name)
        self.assertEqual((previous/'UN4.exe').read_bytes(),b'teste')
        self.assertEqual(card.read_bytes(),b'save')

    def test_table_with_long_line(self):
        source=self.folder/'table.cpp'
        first=b'const std::uint32_t overlay_checks[] = {'+b'0x00000080u, '*1024
        source.write_bytes(first)
        with self.assertRaisesRegex(e.BuildError,'tabela incompleta'):
            e.normalize_table(source)
        original=first+b'};\nvoid register_generated_code() { register_modules(); }\n'
        source.write_bytes(original)
        e.normalize_table(source)
        normalized=source.read_bytes()
        self.assertEqual(normalized.split(),original.split())
        self.assertLess(max(map(len,normalized.splitlines())),300)

    def test_compile_recovers_only_failed_part(self):
        work=self.folder
        src=work/'generated'
        src.mkdir()
        (work/'obj').mkdir()
        names=['table.cpp','battle.cpp']
        for name in names:(src/name).touch()
        attempts=[]
        def fake_tool(work_dir,step,*args,env):
            name=args[args.index('-c')+1]
            target=work_dir/args[args.index('-o')+1]
            attempts.append((name,'-O0' in args,threading.current_thread() is threading.main_thread()))
            target.write_bytes(b'objeto parcial')
            if name.endswith('battle.cpp') and '-O0' not in args:
                raise e.BuildError('falha interna do Clang',crash=True)
            target.write_bytes(b'objeto pronto')
        progress=[]
        with patch.object(e,'run_tool',side_effect=fake_tool):
            e.compile_sources(work,[src/name for name in names],lambda p,t:progress.append(p))
        self.assertEqual([attempt for attempt in attempts if attempt[0].endswith('battle.cpp')],
                         [('generated/battle.cpp',False,False),('generated/battle.cpp',False,True),
                          ('generated/battle.cpp',True,True)])
        self.assertEqual(sum(attempt[0].endswith('table.cpp') for attempt in attempts),1)
        self.assertEqual({p.name:p.read_bytes() for p in (work/'obj').iterdir()},
                         {'table.o':b'objeto pronto','battle.o':b'objeto pronto'})
        self.assertEqual(progress[-1],96)
        self.assertIn('Parte recuperada', (e.DATA/'preparo.log').read_text(encoding='utf8'))

    def test_light_smoothing(self):
        profile=e.DATA/'Original'
        profile.mkdir()
        env=e.environment(0,1)
        e.video(profile,0,1,{'quality':'Leve + suavização'},env)
        ini=e.current_ini(profile)
        self.assertEqual(ini['suavizacao'],'1')
        self.assertEqual(ini['chao_nitido'],'0')
        self.assertEqual(ini['brilho_golpes'],'0')

    def test_verify_before_install(self):
        with self.assertRaisesRegex(ValueError, "Prepare a ISO"):
            e.check_mod(self.folder,lambda *_:None)

    def test_card(self):
        src=e.DATA/'Original/cartao.ps2'
        dst=e.DATA/'Beta/cartao.ps2'
        src.parent.mkdir()
        dst.parent.mkdir()
        dst.write_bytes(b'antes')
        src.write_bytes(b'parcial')
        with self.assertRaises(ValueError):e.copy_card()
        self.assertEqual(dst.read_bytes(),b'antes')
        src.write_bytes(bytes(8388608))
        e.copy_card()
        self.assertEqual(e.digest(dst),e.digest(src))
        self.assertEqual([x.read_bytes() for x in (dst.parent/'backup').glob('*.ps2')],[b'antes'])

    def test_video(self):
        pal=e.DATA/'Original'
        pal.mkdir()
        beta=e.DATA/'Beta'
        beta.mkdir()
        (pal/'config.ini').write_text('volume=99\ntecla_a=102\nslot=3\n')
        (beta/'config.ini').write_text('volume=51\nslot=5\n')
        opts={'quality':'Leve','full':True,'wide':False}
        env=e.environment(2,1)
        self.assertFalse(e.video(beta,2,1,opts,env))
        self.assertNotIn('PN_HUD',env)
        self.assertNotIn('PN_TEX_HD',env)
        ini=e.current_ini(beta)
        self.assertEqual([ini[k] for k in ['volume','slot','tecla_a','modo_tela','brilho_golpes']],['51','5','102','1','0'])
        self.assertEqual((beta/'config-pre-b2.ini').read_text(),'volume=51\nslot=5\n')
        with (beta/'config.ini').open('a') as out:out.write('tecla_a=50\nresolucao_interna=3\n')
        e.sync_options(beta,opts)
        self.assertEqual(e.options()['scale'],'3×')
        e.video(pal,0,3,e.options(),e.environment(0,3))
        ini=e.current_ini(pal)
        self.assertEqual([ini[k] for k in ['volume','slot','tecla_a']],['99','3','50'])

    def test_wide_hd(self):
        profile=e.DATA/'Beta'
        profile.mkdir()
        opts=dict(wide=True,quality='Nítido',hd=str(self.folder))
        env=e.environment(2,2)
        with self.assertRaises(ValueError):e.video(profile,2,2,opts,env)
        (self.folder/'abcdef-00000013.dds').touch()
        (self.folder/'wide.pnach').write_text('patch')
        with patch.object(e,'KIT',self.folder):
            self.assertEqual(e.video(profile,2,2,opts,env),['--widescreen','--patches','wide.pnach'])
        self.assertEqual((profile/'wide.pnach').read_text(),'patch')
        self.assertEqual(env['PN_TEX_HD'],str(self.folder))
        self.assertEqual(env['PN_HUD'],'1')
        self.assertEqual(e.current_ini(profile)['chao_nitido'],'1')

    def test_diagnostics(self):
        (e.DATA/'logs').mkdir()
        (e.DATA/'logs/ultima.log').write_text('[beta] modo=PAL\n[disc] privado.iso\n[ee] stopped C:\\Users\\name\n[ritmo] 60 fps')
        z=self.folder/'relatorio.zip'
        e.diagnostic(z)
        with zipfile.ZipFile(z) as archive:
            self.assertEqual(archive.read('ultima.log'),b'[beta] modo=PAL\n[ritmo] 60 fps')

if __name__=='__main__':unittest.main()
