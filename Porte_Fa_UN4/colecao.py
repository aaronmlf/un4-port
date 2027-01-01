"""Biblioteca local. Não compartilha cartão, configurações ou estados entre jogos."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime

from jogar import BASE, ROOT, EXE, MODS, locked, save_json

PREFS = BASE / "colecao.json"
PYTHON = [sys.executable, "-B"]
LABELS = ["Ultimate Ninja 4", "Ultimate Ninja 5"]
PROFILES = ["Usar ajustes do F1", "Original", "Equilibrado", "Ultra"]


def show_folder(folder):
    folder.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(folder)
    else:
        subprocess.Popen(["xdg-open", str(folder)])


class Library(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Ultimate Ninja  •  Coleção para PC")
        self.geometry("835x620")
        self.minsize(790, 600)
        self.busy = None
        self.settings = json.loads(PREFS.read_text(encoding="utf8")) if PREFS.exists() else {}
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook.Tab", padding=(15, 9))
        style.configure("TButton", padding=(11, 7))
        style.configure("Play.TButton", font=("Arial", 12, "bold"), foreground="#132038", background="#ffb34a")
        style.map("Play.TButton", background=[("active","#ffc56c")])
        head = tk.Frame(self, bg="#142440", padx=24, pady=18)
        head.pack(fill="x")
        tk.Label(head, text="ULTIMATE NINJA", bg="#142440", fg="white", font=("Arial", 19, "bold")).pack(side="left")
        self.game = ttk.Combobox(head, state="readonly", values=LABELS, width=23)
        self.game.pack(side="right")
        self.game.current(self.settings.get("last", 0))
        self.game.bind("<<ComboboxSelected>>", self.switch)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=20, pady=(18, 6))
        self.home, self.graphics, self.mods, self.saves = [self.page(x) for x in ("Biblioteca","Imagem","Dublagem e mods","Saves e testes")]
        self.title_line = ttk.Label(self.home, font=("Arial", 16, "bold"))
        self.title_line.pack(anchor="w", pady=(2, 12))
        self.desc = ttk.Label(self.home, wraplength=690, justify="left")
        self.desc.pack(anchor="w", pady=10)
        self.button(self.home, "Escolher ISO europeia e preparar jogo…", self.prepare)
        self.note(self.home, "O preparo verifica o disco e compila o jogo neste PC. Se o perfil já está pronto, clique em Jogar. Use F1 para configurar áudio, controles e gráficos durante a partida.")
        self.quality = self.combo("Qualidade", PROFILES)
        self.scale = self.combo("Resolução interna", ["Automática"] + [f"{n}x" for n in range(1, 6)])
        self.rate = self.combo("Fluidez da imagem", ["Usar ajuste do F1", "Original (50 Hz)", "60 • interpolação", "120 • interpolação", "144 • interpolação"])
        self.low = self.check(self.graphics, "Preferir a GPU integrada")
        self.wide = self.check(self.graphics, "Câmera 16:9 do UN4 com correção da interface (experimental)")
        self.pack_path = tk.StringVar()
        row = ttk.Frame(self.graphics)
        row.pack(fill="x", pady=9)
        ttk.Entry(row, textvariable=self.pack_path).pack(fill="x", expand=True, side="left")
        ttk.Button(row, text="Pasta de texturas HD…", command=self.choose_pack).pack(side="left")
        self.note(self.graphics, "A interpolação cria imagens intermediárias e mantém a lógica PAL. A resolução interna passa a valer ao abrir o jogo. No UN5, configure o formato de tela pelo F1.")
        self.modlist = tk.Listbox(self.mods, height=4, selectmode="multiple", exportselection=False, activestyle="none")
        self.modlist.pack(fill="x")
        self.note(self.mods, "Clique para ativar ou desativar. Em conflito, a última pasta na lista tem prioridade por arquivo.")
        row = ttk.Frame(self.mods)
        row.pack(anchor="w")
        for title, fn in [("Adicionar pasta…", self.add_mod),("Subir", lambda:self.move(-1)), ("Descer", lambda:self.move(1)), ("Atualizar lista", self.refresh)]:
            ttk.Button(row, text=title, command=fn).pack(side="left", padx=(0,4))
        self.groups = [self.check(self.mods, text) for text in ("Vozes e bancos de som", "Textos e texturas dos menus", "Vídeos e trilhas das cenas")]
        self.note(self.mods, "Na demo, selecione English e vozes em inglês no jogo. As falas ainda sem dublagem mantêm a voz original. As cenas podem reunir som e vídeo no mesmo arquivo.")
        self.trace = self.check(self.saves, "Registrar possíveis identificadores AFS do UN4 para revisão após sair")
        self.button(self.saves, "Abrir pasta de saves e cópias", lambda:show_folder(self.profile))
        self.button(self.saves, "Restaurar cartão de uma cópia…", self.restore)
        self.button(self.saves, "Abrir registros da sessão", lambda:show_folder(self.profile / "logs"))
        self.note(self.saves, "F5 salva um estado e F8 carrega. Prefira o cartão do jogo ao mudar de mod. O histórico de leitura AFS pode incluir arquivos antecipados que nunca tocaram.")
        foot = ttk.Frame(self)
        foot.pack(fill="x", padx=20, pady=16)
        self.status = ttk.Label(foot, text="Pronto", wraplength=535)
        self.status.pack(side="left")
        self.play = ttk.Button(foot, text="Jogar   ▶", command=self.launch, style="Play.TButton", width=16)
        self.play.pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.switch()

    def page(self, title):
        frame = ttk.Frame(self.tabs, padding=16)
        self.tabs.add(frame, text=title)
        return frame

    def note(self, parent, text):
        ttk.Label(parent, text=text, wraplength=690, foreground="#475365").pack(anchor="w", pady=8)

    def button(self, parent, label, fn):
        ttk.Button(parent, text=label, command=fn).pack(anchor="w", pady=5)

    def combo(self, name, values):
        row = ttk.Frame(self.graphics)
        row.pack(fill="x", pady=6)
        ttk.Label(row, text=name, width=24).pack(side="left")
        box = ttk.Combobox(row, values=values, state="readonly", width=27)
        box.pack(side="left")
        return box

    def check(self, parent, label):
        value = tk.BooleanVar()
        ttk.Checkbutton(parent, text=label, variable=value).pack(anchor="w", pady=4)
        return value

    def active(self):
        return [self.paths[i] for i in self.modlist.curselection()]

    def refresh(self, selected=None):
        if selected is None:
            selected = self.active()
        for file in sorted(MODS.glob("*/mod.json")):
            if file.parent not in self.paths:
                self.paths.append(file.parent)
        self.modlist.delete(0, "end")
        for i, path in enumerate(self.paths):
            self.modlist.insert("end", path.name + "    •    " + str(path.parent))
            if path in selected:
                self.modlist.selection_set(i)

    def add_mod(self):
        path = filedialog.askdirectory(title="Selecione a pasta com mod.json")
        if path and (Path(path) / "mod.json").is_file():
            selected = self.active()
            if Path(path) not in self.paths:
                self.paths.append(Path(path))
            self.refresh(selected + [Path(path)])
        elif path:
            messagebox.showerror("Mod incompleto", "Falta o arquivo mod.json.")

    def move(self, step):
        pos = self.modlist.index("active")
        if 0 <= pos+step < len(self.paths):
            selected = self.active()
            self.paths.insert(pos+step, self.paths.pop(pos))
            self.refresh(selected)
            self.modlist.activate(pos+step)
            self.modlist.see(pos+step)

    def switch(self, event=None):
        if event:
            self.remember()
        self.key = ("un4", "un5")[self.game.current()]
        self.profile = BASE / ("Jogador_" + self.key.upper())
        four = self.key == "un4"
        prefs = self.settings.get(self.key, {})
        self.tabs.select(0)
        self.tabs.tab(self.mods, state="normal" if four else "disabled")
        self.paths = list(map(Path, prefs.get("paths", [])))
        demo = MODS / "Demo_V8"
        self.refresh(list(map(Path, prefs.get("selected", [str(demo)] if (demo/"mod.json").exists() else []))))
        for opt, key in zip([self.low,self.wide,self.trace], ["low","wide","trace"]):
            opt.set(prefs.get(key, False))
        for opt, key in zip([self.quality,self.scale,self.rate], ["quality","scale","rate"]):
            opt.current(prefs.get(key, 0))
        self.rate.configure(state="readonly" if four else "disabled")
        if not four:
            self.rate.current(0)
        for var, enabled in zip(self.groups, prefs.get("groups", [True]*3)):
            var.set(enabled)
        self.pack_path.set(prefs.get("hd",""))
        self.title_line.configure(text=self.game.get()+"   /   Europa")
        self.desc.configure(text=("Escolha Master Mode, Hero Mode ou Free Battle no menu do jogo.\nPara ouvir a demo PT-BR, deixe as vozes em inglês e ative Demo_V8 em Dublagem e mods."
                                  if four else "Jogo independente, com configurações e cartão próprios. A campanha do UN4 continua no perfil anterior."))
        self.status.configure(text="Pronto para jogar" if (ROOT / "build" / ("native-"+self.key) / ("ps2run"+EXE)).exists() else "Prepare sua ISO para começar.")

    def remember(self):
        self.settings[self.key] = dict(paths=list(map(str,self.paths)), selected=list(map(str,self.active())),
            low=self.low.get(), wide=self.wide.get(), trace=self.trace.get(), quality=self.quality.current(),
            scale=self.scale.current(), rate=self.rate.current(), groups=[v.get() for v in self.groups], hd=self.pack_path.get())
        self.settings["last"] = self.game.current()
        save_json(PREFS, self.settings)

    def choose_pack(self):
        folder = filedialog.askdirectory()
        if folder:
            self.pack_path.set(folder)

    def restore(self):
        if self.busy:
            return
        file = filedialog.askopenfilename(initialdir=self.profile/"backup", filetypes=[("Cartão", "*.ps2")])
        if not file:
            return
        target = self.profile / "save" / (self.key+".ps2")
        if Path(file).stat().st_size not in (8388608,8650752):
            return messagebox.showerror("Cartão inválido","Selecione uma cópia de um cartão de 8 MB.")
        if not messagebox.askyesno("Restaurar cartão", "Guardar uma cópia do cartão atual e restaurar o selecionado?"):
            return
        with locked(self.profile):
            target.parent.mkdir(exist_ok=True)
            if target.exists():
                (self.profile / "backup").mkdir(exist_ok=True)
                shutil.copyfile(target, self.profile / "backup" / datetime.now().strftime("antes-%Y%m%d-%H%M%S-%f.ps2"))
            temp = target.with_suffix(".tmp")
            shutil.copyfile(file, temp)
            temp.replace(target)
        self.status.configure(text="Cartão restaurado.")

    def prepare(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(filetypes=[("ISO europeia", "*.iso *.ISO")])
        if path:
            self.start(["preparar.py",self.key,path], "Conferindo o disco e compilando o jogo…")

    def command(self):
        cmd = ["jogar.py", self.key]
        if self.low.get():
            cmd.append("--integrada")
        if self.quality.current():
            cmd += ["--qualidade", self.quality.get().lower()]
        if self.scale.current():
            cmd += ["--escala", str(self.scale.current())]
        if self.key == "un4" and self.rate.current():
            cmd += ["--fluidez", str([0,0,60,120,144][self.rate.current()])]
        if self.pack_path.get():
            cmd += ["--texturas", self.pack_path.get()]
        if self.key == "un4":
            if self.wide.get():
                cmd.append("--amplo")
            if self.trace.get():
                cmd.append("--rastrear")
            for folder in self.active():
                cmd += ["--mod", str(folder)]
            for enabled, key in zip(self.groups, ["voices","texts","scenes"]):
                if not enabled.get():
                    cmd += ["--desativar", key]
        return cmd

    def launch(self):
        self.remember()
        self.start(self.command(), "Verificando os arquivos e iniciando o jogo…")

    def start(self, command, message):
        if self.busy:
            return
        self.log = BASE / ("colecao-"+self.key+".log")
        with self.log.open("w") as log:
            self.busy = subprocess.Popen(PYTHON+command, cwd=BASE, stdout=log, stderr=log)
        self.status.configure(text=message)
        self.play.configure(state="disabled")
        self.game.configure(state="disabled")
        self.after(500, self.poll)

    def poll(self):
        if self.busy.poll() is None:
            self.after(500,self.poll)
            return
        ok = self.busy.returncode == 0
        self.busy = None
        self.game.configure(state="readonly")
        self.play.configure(state="normal")
        self.status.configure(text="Concluído." if ok else "Confira " + self.log.name)
        if not ok:
            messagebox.showerror("Falha", self.log.read_text(errors="replace")[-550:])

    def close(self):
        self.remember()
        self.destroy()


if __name__ == "__main__":
    app = Library()
    if "--teste-ui" in sys.argv:
        app.after(850, app.destroy)
    app.mainloop()
