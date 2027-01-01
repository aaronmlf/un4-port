"""Coleção UN4 • portable Windows frontend."""
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import os, sys, tkinter as tk
from tkinter import ttk, messagebox, filedialog
import engine as e

class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f'Ultimate Ninja 4  •  Coleção  •  {e.RELEASE}')
        self.configure(bg='#f3f5f8')
        self.geometry('780x640')
        self.minsize(710,580)
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.busy=False
        self.events=Queue()
        e.DATA.mkdir(parents=True,exist_ok=True)
        self.prefs=e.DATA/'opcoes-b2.json'
        prefs=e.options()
        old=e.shared(e.DATA/'Original')
        self.flags={k:tk.BooleanVar(value=prefs.get(k,default)) for k,default in
            [('full',old.get('modo_tela','1')=='1'),('counter',True),('vsync',old.get('vsync')=='1'),
             ('wide',False),('hud',True),('compat',False)]}
        self.quality=tk.StringVar(value=prefs.get('quality','Usar ajustes do F1'))
        self.hd=tk.StringVar(value=prefs.get('hd',''))
        self.paths=e.folders(prefs.get('paths',[]))
        self.enabled=set(prefs.get('enabled',[]))
        self.mode=tk.IntVar(value=prefs.get('mode',0))
        self.scale=tk.StringVar(value=prefs.get('scale','1×'))
        self.group=[tk.BooleanVar(value=g in prefs.get('groups',e.GROUPS)) for g in e.GROUPS]
        self.actions=[]
        style=ttk.Style(self)
        style.theme_use('clam')
        style.configure('.',font=('Segoe UI',10),background='#f3f5f8',foreground='#172744')
        style.configure('TButton',padding=(10,6),background='#e4eaf2',borderwidth=0)
        style.map('TButton',background=[('active','#cbd9ee')])
        style.configure('Title.TLabel',font=('Segoe UI',12,'bold'))
        style.configure('Hint.TLabel',foreground='#45607a')
        style.configure('Play.TButton',font=('Segoe UI',12,'bold'),background='#f99735',padding=(24,8))
        style.map('Play.TButton',background=[('active','#ffb258')])
        style.configure('TNotebook.Tab',padding=(10,7))
        style.map('TNotebook.Tab',background=[('selected','#ffffff')])
        style.configure('TNotebook',borderwidth=0)
        style.configure('Horizontal.TProgressbar',background='#168172',troughcolor='#dce3ed')
        top=tk.Frame(self,bg='#152643')
        top.pack(fill='x')
        tk.Label(top,text='ULTIMATE NINJA 4',font=('Segoe UI',17,'bold'),bg='#152643',fg='white').pack(side='left',padx=22,pady=14)
        tk.Label(top,text=f'{e.RELEASE.upper()}    /    EUROPA    /    SLES_554.81',font=('Segoe UI',10,'bold'),bg='#152643',fg='#ffc079').pack(side='right',padx=22)
        foot=ttk.Frame(self,padding=(22,8,22,14))
        foot.pack(side='bottom',fill='x')
        self.play=self.button(foot,'Jogar',self.launch,'right','Play.TButton')
        self.status=ttk.Label(foot,text='Pronto',wraplength=475)
        self.status.pack(anchor='w',pady=4)
        self.bar=ttk.Progressbar(foot,length=440)
        self.bar.pack(anchor='w')
        tabs=ttk.Notebook(self)
        tabs.pack(fill='both',expand=True,padx=18,pady=12)
        main,video,mods,saves,help_page=[ttk.Frame(tabs,padding=14) for _ in range(5)]
        for page,title in zip((main,video,mods,saves,help_page),('Jogo','Imagem','Dublagem e mods','Salvamentos','Testes e diagnóstico')): tabs.add(page,text=title)
        self.title_line(main,'1   Disco original')
        row=self.row(main)
        self.button(row,'Selecionar ISO…',self.choose)
        self.disc=ttk.Label(row,wraplength=460)
        self.disc.pack(side='left',padx=12)
        self.title_line(main,'2   Modo de desempenho')
        for i,label in enumerate(e.MODES):
            ttk.Radiobutton(main,text=label,variable=self.mode,value=i,command=self.hint).pack(anchor='w',pady=3)
        self.description=ttk.Label(main,wraplength=600,style='Hint.TLabel',justify='left')
        self.description.pack(anchor='w',pady=6)
        self.hint()
        row=self.row(main)
        ttk.Label(row,text='Resolução interna').pack(side='left')
        ttk.Combobox(row,width=5,textvariable=self.scale,state='readonly',values=['1×','2×','3×','4×','5×']).pack(side='left',padx=10)
        ttk.Checkbutton(row,text='Tela cheia',variable=self.flags['full']).pack(side='left',padx=6)
        ttk.Checkbutton(row,text='Mostrar FPS',variable=self.flags['counter']).pack(side='left',padx=6)
        self.title_line(video,'Tela e qualidade')
        row=self.row(video)
        for k,label in [('wide','16:9 experimental'),('hud','Ajustar interface em 16:9'),('vsync','VSync')]:
            ttk.Checkbutton(row,text=label,variable=self.flags[k]).pack(side='left',padx=4)
        self.note(video,'Marque 16:9 e Ajustar interface para ampliar os menus e alinhar o mapa. Vídeos mantêm 4:3. F11 alterna a tela cheia.')
        row=self.row(video)
        ttk.Combobox(row,width=21,textvariable=self.quality,state='readonly',values=['Usar ajustes do F1','Leve','Leve + suavização','Nítido']).pack(side='left',padx=4)
        self.button(row,'Otimizar para teste a 60 FPS',self.optimize)
        self.note(video,'Leve + suavização reduz o serrilhado sem ativar os filtros pesados. Para cortes horizontais em movimento, teste VSync.')
        self.title_line(video,'Texturas HD opcionais')
        row=self.row(video)
        self.button(row,'Escolher pasta…',self.select_hd)
        self.button(row,'Remover',lambda:self.hd.set(''))
        ttk.Label(row,textvariable=self.hd,wraplength=335).pack(side='left',padx=7)
        self.note(video,'Use PNG ou DDS com os códigos das texturas do UN4. O pacote não inclui arte HD. Se aparecerem defeitos, teste sem a pasta HD.')
        ttk.Checkbutton(video,text='Compatibilidade gráfica da Beta 1 (mais processamento)',variable=self.flags['compat']).pack(anchor='w')
        self.title_line(saves,'Cartão de memória')
        self.note(saves,'Original PAL e interpolado usam o mesmo cartão. A beta de 60 FPS usa outro. Para continuar de onde parou, salve pelo menu do jogo no Original e copie esse cartão para a beta.')
        self.cards=ttk.Label(saves)
        self.cards.pack(anchor='w',pady=12)
        row=self.row(saves)
        self.button(row,'Copiar cartão original para a beta',self.import_card)
        self.button(row,'Abrir dados e backups',lambda:os.startfile(e.DATA))
        self.title_line(saves,'Estados rápidos e preferências')
        self.note(saves,'Os espaços F5/F8 continuam separados. Carregue o cartão dentro do jogo depois da cópia. A cópia anterior do cartão da beta fica em Beta / backup.')
        self.note(saves,'As opções de imagem, o tema e os controles são compartilhados. O áudio e os estados rápidos ficam no perfil em que você os alterou.')
        self.mods_status=ttk.Label(main,style='Hint.TLabel')
        self.mods_status.pack(anchor='w',pady=3)
        self.title_line(mods,'Mods locais')
        self.note(mods,'Selecione uma pasta com mod.json. Em conflito, a última pasta ativa tem prioridade por arquivo. Use vozes em inglês com a Demo V8.')
        self.listbox=tk.Listbox(mods,font=('Segoe UI',10),height=5,exportselection=False,relief='flat',selectbackground='#265480')
        self.listbox.pack(fill='x')
        self.listbox.bind('<Double-1>',lambda _:self.toggle())
        row=self.row(mods)
        for name,fn in [('Adicionar…',self.add),('Ativar / desativar',self.toggle),('Subir',lambda:self.move(-1)),('Descer',lambda:self.move(1)),('Atualizar',self.refresh),('Verificar mod',self.verify_mod)]:
            self.button(row,name,fn)
        for name,v in zip(('Vozes e bancos de som','Textos e texturas de menus','Vídeos e trilhas de cenas'),self.group):
            ttk.Checkbutton(mods,text=name,variable=v).pack(anchor='w',pady=2)
        self.title_line(help_page,'Comparar o Free Battle')
        self.note(help_page,'Jogue uma luta no modo original. Repita com os mesmos personagens, cenário e dificuldade na beta. Compare o relógio, saltos, combos, defesa, ações da CPU e o áudio durante os especiais.')
        self.note(help_page,'Use F1 para consultar os controles. A beta usa um cartão separado. Evite carregar estados rápidos de outra versão. Para um primeiro teste, deixe os mods desligados.')
        self.note(help_page,'60 REAL indica combate corrigido. BETA / PAL indica ritmo original. Render conta quadros com desenho, Hz mostra ritmo medido e alvo, e tela inclui interpolação.')
        self.title_line(help_page,'Relatar uma diferença')
        self.note(help_page,'Anote os personagens, o golpe e o momento da diferença. Exporte os dados das duas últimas sessões logo depois. O ZIP de diagnóstico contém apenas informações técnicas.')
        row=self.row(help_page)
        self.button(row,'Exportar diagnóstico…',self.export)
        self.button(row,'Abrir pasta de dados',lambda:os.startfile(e.DATA))
        self.refresh()
        self.after(100,self.poll)

    def row(self,parent):
        row=ttk.Frame(parent)
        row.pack(anchor='w',fill='x',pady=7)
        return row
    def title_line(self,parent,text):
        ttk.Label(parent,text=text,style='Title.TLabel').pack(anchor='w',pady=4)
    def note(self,parent,text):
        ttk.Label(parent,text=text,wraplength=590,style='Hint.TLabel').pack(anchor='w',pady=6)
    def button(self,parent,text,fn,side='left',style='TButton'):
        b=ttk.Button(parent,text=text,command=fn,style=style)
        b.pack(side=side,padx=2)
        self.actions.append(b)
        return b
    def hint(self):
        self.description.configure(text=[
            'Ritmo original do disco PAL. Comece aqui para comparar o combate.',
            'O jogo mantém o ritmo PAL e cria imagens intermediárias para suavizar o movimento.',
            'Teste de Free Battle sem interpolação. Menus e especiais voltam ao ritmo PAL. Cartão separado. A IA pode agir de forma diferente.'][self.mode.get()])
    def optimize(self):
        self.scale.set('1×')
        self.mode.set(2)
        self.hint()
        self.quality.set('Leve')
        for k in self.flags:self.flags[k].set(k in ('full','counter','hud'))
        self.hd.set('')
        self.status.configure(text='60 reais • 1× • 4:3 • tela cheia • sem HD. Confira os mods antes de jogar.')
    def select_hd(self):
        path=filedialog.askdirectory(title='Pacote de texturas do Ultimate Ninja 4')
        if path:self.hd.set(path)
    def import_card(self):
        if (e.DATA/'Beta/cartao.ps2').exists() and not messagebox.askyesno('Substituir cartão da beta?','O cartão atual da beta será copiado para backup e substituído pelo original. Continuar?'):return
        try:e.copy_card()
        except Exception as error:return messagebox.showerror('Cartão não copiado',str(error))
        self.refresh()
        self.status.configure(text='Cartão copiado. Carregue o jogo pelo menu da beta.')
    def save(self):
        e.save_json(self.prefs,dict(**{k:v.get() for k,v in self.flags.items()},quality=self.quality.get(),hd=self.hd.get(),paths=list(map(str,self.paths)),enabled=sorted(self.enabled),mode=self.mode.get(),scale=self.scale.get(),groups=[k for k,v in zip(e.GROUPS,self.group) if v.get()]))
    def refresh(self,index=0):
        self.cards.configure(text='     •     '.join(label+(' disponível' if (e.DATA/name/'cartao.ps2').is_file() else ' sem cartão') for name,label in [('Original','Original'),('Beta','Beta')]))
        origin=e.read(e.DATA/'origin-b2.json',{})
        self.installed=origin.get('version')==e.signature() and Path(origin['iso']).is_file()
        self.disc.configure(text=Path(origin['iso']).name if self.installed else 'Selecione a ISO europeia limpa. O primeiro preparo pode levar vários minutos.')
        self.play.configure(text='Jogar' if self.installed else 'Preparar jogo')
        self.paths=e.folders(self.paths)
        self.listbox.delete(0,'end')
        for p in self.paths:
            self.listbox.insert('end',('  [Ativo]    ' if str(p) in self.enabled else '  [Desligado]    ')+p.name+'   •   '+str(p.parent))
        if self.paths:self.listbox.selection_set(min(index,len(self.paths)-1))
        count=len(self.selected())
        self.mods_status.configure(text=f'{count} mod(s) ativo(s)' if count else 'Sem mods ativos')
    def selected(self):
        return [p for p in self.paths if str(p) in self.enabled]
    def add(self):
        p=filedialog.askdirectory(title='Pasta que contém mod.json')
        if not p:return
        if not (Path(p)/'mod.json').is_file():return messagebox.showerror('Mod incompleto','Selecione a pasta que contém mod.json.')
        self.paths=e.folders([*self.paths,p])
        self.enabled.add(str(Path(p).resolve()))
        self.refresh(self.paths.index(Path(p).resolve()))
    def verify_mod(self):
        selected=self.listbox.curselection()
        if not selected:
            return messagebox.showinfo('Verificar mod','Adicione uma pasta e selecione o mod na lista.')
        self.start(e.check_mod,self.paths[selected[0]])

    def toggle(self):
        if self.busy:return
        for i in self.listbox.curselection():
            self.enabled.symmetric_difference_update([str(self.paths[i])])
            self.refresh(i)
    def move(self,delta):
        for i in self.listbox.curselection():
            j=i+delta
            if 0<=j<len(self.paths):
                self.paths.insert(j,self.paths.pop(i))
                self.refresh(j)
    def choose(self):
        old=e.read(e.DATA/'origin.json',{}).get('iso','')
        iso=filedialog.askopenfilename(initialdir=str(Path(old).parent) if old else None,title='Ultimate Ninja 4 europeu',filetypes=[('Disco PS2','*.iso')])
        if iso:self.start(e.prepare,Path(iso))
    def launch(self):
        if not self.installed:return self.choose()
        self.save()
        self.playing=True
        self.start(e.play,self.mode.get(),int(self.scale.get()[0]),self.selected(),e.read(self.prefs)['groups'])
    def export(self):
        p=filedialog.asksaveasfilename(defaultextension='.zip',initialfile='Diagnostico-UN4.zip',filetypes=[('ZIP','*.zip')])
        if p:
            e.diagnostic(Path(p))
            self.status.configure(text='Diagnóstico salvo.')
    def start(self,fn,*args):
        if self.busy:return
        self.busy=True
        for b in self.actions:b.state(['disabled'])
        self.bar.configure(mode='indeterminate')
        self.bar.start(25)
        def task():
            try:fn(*args,lambda p,t:self.events.put((p,t)))
            except Exception as exc:
                detail=str(exc) or type(exc).__name__
                if isinstance(exc,e.BuildError):
                    detail+='\n\nSe persistir, use Testes e diagnóstico → Exportar diagnóstico.'
                self.events.put((-1,detail))
                error=f'{fn.__name__} / {type(exc).__name__} / {getattr(exc,"winerror","")}'
                (e.DATA/'erro.txt').write_text(error,encoding='utf8')
            else:(e.DATA/'erro.txt').unlink(missing_ok=True)
            finally:self.events.put((None,None))
        Thread(target=task).start()
    def poll(self):
        try:
            while True:
                p,t=self.events.get_nowait()
                if p is None:
                    self.bar.stop()
                    self.busy=False
                    for b in self.actions:b.state(['!disabled'])
                    if getattr(self,'playing',False):
                        self.playing=False
                        opts=e.options()
                        for k,v in self.flags.items():v.set(opts.get(k,v.get()))
                        self.scale.set(opts.get('scale',self.scale.get()))
                        self.quality.set(opts.get('quality',self.quality.get()))
                    self.refresh()
                elif p<0:
                    self.status.configure(text='Falha. Confira o aviso e tente novamente.')
                    messagebox.showerror('Não foi possível concluir',t[:1300])
                else:
                    self.status.configure(text=t)
                    if p>=9:
                        self.bar.stop()
                        self.bar.configure(mode='determinate',value=p)
        except Empty:pass
        self.after(120,self.poll)
    def close(self):
        if self.busy:return messagebox.showinfo('Aguarde','Aguarde o preparo ou feche a janela do jogo antes de sair.')
        self.save()
        self.destroy()

if __name__=='__main__':
    # Optional self-check of the actual frozen program, using a disposable profile.
    if len(sys.argv)==3 and sys.argv[1]=='--testar-pacote':
        e.DATA=e.DATA/f'Verificacao-{e.RELEASE.removeprefix("Beta ")}'
        e.DATA.mkdir(parents=True,exist_ok=True)
        with (e.DATA/'resultado.txt').open('w',encoding='utf8') as log:
            def event(p,text):print(round(p),text,file=log,flush=True)
            try:
                e.prepare(Path(sys.argv[2]),event)
                e.play(2,1,[],e.GROUPS,event,test=['--window','--frames','120'])
                assert 'frame limit reached' in (e.DATA/'logs/ultima.log').read_text(encoding='utf8',errors='replace')
            except Exception as exc:
                import traceback
                traceback.print_exc(file=log)
                sys.exit(1)
        sys.exit(0)
    ui=Launcher()
    if '--verificar' in sys.argv:
        ui.after(1200,ui.destroy)
    ui.mainloop()
