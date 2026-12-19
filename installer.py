"""Native per-user Setup wizard; runs with standard Tk before Qt is installed."""
import os,sys,threading,queue,traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from install_runtime import Options,install,uninstall,launch,root_path,SOURCE,SetupError
from sentinel_runtime import read_json,single_instance,VERSION

def package_source():
    if not getattr(sys,'frozen',False):return SOURCE
    embedded=Path(sys._MEIPASS)/'payload.zip'
    if embedded.is_file():return embedded
    return Path(sys.executable).resolve().parent/'payload'

def verify_setup_package(source):
    from offline_runtime import verify_bundle
    from release_archive import verify_archive
    return verify_archive(source) if Path(source).is_file() else verify_bundle(source)

class SetupWindow:
    def __init__(self,window,root,source,removing=False):
        self.w=window;self.root=root;self.source=source;self.removing=removing
        self.running=False;self.result=None;self.events=queue.Queue();self.updating=(root/'app'/'tower.py').is_file() or (root/'app'/'TowerLCDStudio.exe').is_file();self.offline=bool(getattr(sys,'frozen',False))
        w=window;w.title('TowerLCD Studio • '+('Uninstall' if removing else 'Setup'))
        w.geometry('820x820');w.minsize(760,760);w.configure(bg='#101721')
        try:w.iconbitmap(str((Path(sys._MEIPASS) if self.offline else source)/'TowerLCD.ico'))
        except tk.TclError:pass
        w.protocol('WM_DELETE_WINDOW',self.close)
        self.style=ttk.Style(w);self.style.theme_use('clam')
        self.style.configure('TProgressbar',background='#61a6ff',troughcolor='#283649',bordercolor='#283649',lightcolor='#61a6ff',darkcolor='#61a6ff')
        self.style.configure('Accent.TButton',font=('Segoe UI',12,'bold'),padding=(18,10),background='#2869c8',foreground='white')
        self.style.map('Accent.TButton',background=[('disabled','#334155'),('active','#3479d8')])
        self.style.configure('TButton',font=('Segoe UI',11),padding=(13,9))
        self.frame=tk.Frame(w,bg='#101721',padx=32,pady=24);self.frame.pack(fill='both',expand=True)
        self.top=tk.Label(self.frame,text='TOWERLCD STUDIO',font=('Segoe UI',11,'bold'),fg='#91bffa',bg='#101721');self.top.pack(anchor='w')
        self.title=tk.Label(self.frame,text='',font=('Segoe UI',26,'bold'),fg='#f5f8fc',bg='#101721');self.title.pack(anchor='w',pady=(9,4))
        self.subtitle=tk.Label(self.frame,text='',font=('Segoe UI',11),justify='left',fg='#a9bad1',bg='#101721',wraplength=690);self.subtitle.pack(anchor='w',pady=(0,18))
        self.content=tk.Frame(self.frame,bg='#172231',padx=20,pady=17);self.content.pack(fill='both',expand=True)
        self.footer=tk.Frame(self.frame,bg='#101721');self.footer.pack(fill='x',pady=(16,0))
        self.back=ttk.Button(self.footer,text='Cancel',command=self.close);self.back.pack(side='left')
        self.action=ttk.Button(self.footer,text='',style='Accent.TButton',command=self.begin);self.action.pack(side='right')
        self.log_button=ttk.Button(self.footer,text='Open setup log',command=self.log);self.log_button.pack(side='right',padx=9)
        self.log_button.pack_forget()
        prev=read_json(root/'install-state.json',{}) or {}
        self.flags={k:tk.BooleanVar(value=bool(prev.get(k,True))) for k in ('startup','desktop','media','music','audio','integrated')}
        self.flags['close_editor']=tk.BooleanVar(value=True)
        self.open_after=tk.BooleanVar(value=True)
        self.show_options()
        w.after(100,self.poll)
    def clear(self):
        for item in self.content.winfo_children():item.destroy()
    def label(self,text,size=11,bold=False,color='#eaf1f9',pady=4):
        l=tk.Label(self.content,text=text,justify='left',anchor='w',wraplength=665,bg='#172231',fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'))
        l.pack(fill='x',anchor='w',pady=pady);return l
    def check(self,name,text):
        c=tk.Checkbutton(self.content,text=text,variable=self.flags[name],bg='#172231',fg='#eaf1f9',activebackground='#172231',activeforeground='white',selectcolor='#28364a',font=('Segoe UI',11),anchor='w',highlightthickness=0)
        c.pack(fill='x',anchor='w',pady=2)
    def show_options(self):
        self.clear();self.back.configure(text='Cancel',state='normal');self.action.configure(state='normal',command=self.begin)
        if self.removing:
            self.title.configure(text='Uninstall TowerLCD Studio')
            self.subtitle.configure(text='Remove the active application and its Windows shortcuts. Your personal library stays safe.')
            self.label('What will be removed',13,True);self.label('Background playback, protected sensor reader (Windows approval required to remove it), active program folder, shortcuts and installed-app registration.')
            self.label('What will be kept',13,True,pady=(14,3));self.label('Your presets, media, profile rules, settings, previous program backups, and reusable runtime/dependencies. The removed program is archived to protect any files added to it.')
            self.label('Close Studio normally when prompted. Save any unapplied designs first.',color='#ffd59a',pady=(12,0));self.action.configure(text='Uninstall')
        else:
            self.title.configure(text=('Repair Studio' if (read_json(self.root/'install-state.json',{}) or {}).get('version')==VERSION else 'Update Studio') if self.updating else 'Welcome to TowerLCD Studio')
            self.subtitle.configure(text=('Offline private test build' if self.offline else 'Release preparation · Internet setup')+'  •  Thermaltake Tower 300 / 480 × 128 LCD')
            self.label('Choose what to install',13,True)
            if self.offline:self.label('Python runtime, media tools, Spotify integration and audio support are included. No package downloads during installation.',color='#a9bad1')
            else:
                self.check('media','Media playback tools (FFmpeg + FFprobe, if missing)')
                self.check('music','Spotify and supported Windows media sessions')
                self.check('audio','Live system audio visualizers')
            self.check('integrated','Private hardware monitor (administrator permission during setup)')
            self.check('startup','Start background playback when I sign in')
            self.check('desktop','Create a desktop shortcut')
            if self.updating:self.check('close_editor','Allow setup to close Studio normally during the update')
            self.label('Advanced sensors reuse a compatible working reader when available. A new reader may require administrator approval. Studio never installs PawnIO automatically.',color='#a9bad1')
            self.label('Your existing designs and settings will be kept. Existing dependencies are reused when compatible.',color='#a9bad1')
            if not self.offline:self.label('Internet may be needed for downloads from WinGet, PyPI, NuGet and Go. New advanced sensor setup may download the .NET 8 SDK and Go build tool. Continuing accepts the package/source agreements. See THIRD_PARTY.md for sources and licenses.',color='#a9bad1',pady=(2,0))
            self.action.configure(text=('Repair Studio' if (read_json(self.root/'install-state.json',{}) or {}).get('version')==VERSION else 'Update Studio') if self.updating else 'Install Studio')
    def begin(self):
        if self.running:return
        if self.removing and not messagebox.askyesno('Uninstall TowerLCD Studio','Stop playback and uninstall Studio? Personal settings, media and backups will be preserved.',parent=self.w):return
        if self.updating and not self.removing and not messagebox.askyesno('Update Studio','Have you saved your work in Studio? Setup will preserve settings and close Studio normally if selected.',parent=self.w):return
        opts=Options(**{k:v.get() for k,v in self.flags.items()})
        self.running=True;self.clear();self.title.configure(text='Uninstalling Studio…' if self.removing else 'Installing Studio…')
        self.subtitle.configure(text='Leave this window open while completion checks run. Existing personal files are not removed.')
        self.phase=self.label('Preparing…',14,True,pady=(4,14));self.bar=ttk.Progressbar(self.content,mode='determinate',maximum=100);self.bar.pack(fill='x',pady=(0,14))
        self.detail=self.label('This can take several minutes on a new PC.',color='#a9bad1');self.back.configure(state='disabled');self.action.configure(state='disabled',text='Please wait…')
        def job():
            try:
                fn=lambda title,n:self.events.put(('progress',title,n))
                if self.offline:
                    import offline_runtime as backend
                    task=backend.uninstall if self.removing else backend.install
                    r=task(self.source,self.root,Path(sys.executable),fn) if self.removing else task(self.source,self.root,Path(sys.executable),opts,fn)
                elif self.removing:r=uninstall(self.source,self.root,Path(sys.executable),fn)
                else:r=install(self.source,self.root,Path(sys.executable),opts,fn)
                self.events.put(('done',r))
            except Exception as e:
                self.root.mkdir(parents=True,exist_ok=True)
                try:
                    with (self.root/'setup.log').open('a',encoding='utf-8') as f:f.write('\n'+traceback.format_exc())
                except OSError:pass
                self.events.put(('error',str(e)))
        threading.Thread(target=job,daemon=True).start()
    def poll(self):
        try:
            while True:
                msg=self.events.get_nowait()
                if msg[0]=='progress':self.phase.configure(text=msg[1]);self.bar['value']=msg[2]
                elif msg[0]=='done':self.finished(msg[1])
                elif msg[0]=='error':self.failed(msg[1])
        except queue.Empty:pass
        self.w.after(100,self.poll)
    def failed(self,error):
        self.running=False;self.clear();self.title.configure(text='Setup needs attention')
        self.subtitle.configure(text='You can correct the issue and retry. The detailed setup log is available below.')
        self.label(error[:550],11,color='#ffd2b4');self.label('No broad process termination, registry cleanup, or driver reset was attempted.',color='#a9bad1')
        self.back.configure(text='Close',state='normal');self.action.configure(text='Back to options',state='normal',command=self.show_options)
        if not self.log_button.winfo_manager():self.log_button.pack(side='right',padx=9,before=self.action)
    def finished(self,result):
        self.running=False;self.result=result;self.clear();self.title.configure(text='Studio uninstalled' if self.removing else 'You’re ready to go.')
        self.subtitle.configure(text='Your personal settings and designs are preserved.' if self.removing else 'TowerLCD Studio '+VERSION+' was installed successfully.')
        self.label('Personal data retained' if self.removing else 'Ready for your Tower 300',15,True)
        self.label('The active application was removed. Your files and program backup remain available in your TowerLCD folder.' if self.removing else ('Your existing presets, preferences and media are ready.' if self.updating else 'Open Studio to choose your LCD, orientation and first preset.'))
        if result.warnings:
            self.label('Optional components / notices',12,True,pady=(12,2))
            for warning in result.warnings:self.label(warning,color='#ffd59a',pady=2)
        if not self.removing:
            tk.Checkbutton(self.content,text='Open TowerLCD Studio now',variable=self.open_after,bg='#172231',fg='#eaf1f9',activebackground='#172231',activeforeground='white',selectcolor='#28364a',font=('Segoe UI',11),anchor='w').pack(fill='x',pady=10)
        self.action.configure(text='Finish',state='normal',command=self.finish);self.back.configure(state='disabled')
    def finish(self):
        if self.result and not self.removing:
            try:
                # Even if the editor is not requested, resume the previous background session.
                if self.open_after.get():launch(self.result.python,self.root)
                else:launch(self.result.python,self.root,engine=True)
            except OSError as e:
                messagebox.showwarning('Launch Studio','Installed successfully. Open the desktop or Start menu shortcut.\n'+str(e),parent=self.w)
        self.w.destroy()
    def log(self):
        p=self.root/'setup.log'
        if p.exists():os.startfile(str(p))
    def close(self):
        if self.running:return
        if self.result:self.finish()
        else:self.w.destroy()

def main():
    root=root_path();root.mkdir(exist_ok=True)
    with single_instance('TowerLCDSetupV1') as acquired:
        if not acquired:
            w=tk.Tk();w.withdraw();messagebox.showinfo('TowerLCD Studio Setup','Setup is already open. Finish or cancel it first.');w.destroy();return
        w=tk.Tk();source=package_source();removing='--uninstall' in sys.argv
        if os.name=='nt':
            import ctypes
            if ctypes.windll.shell32.IsUserAnAdmin():
                w.withdraw();messagebox.showinfo('TowerLCD Studio Setup','Open Setup normally, not as administrator. Setup requests administrator permission only for the protected sensor reader.');w.destroy();return
        if getattr(sys,'frozen',False) and not removing and not source.exists():
            w.withdraw();messagebox.showinfo('TowerLCD Studio Maintenance','Use Windows Installed apps to uninstall Studio, or run the original setup executable to install or update.');w.destroy();return
        SetupWindow(w,root,source,removing);w.mainloop()
if __name__=='__main__':
    if '--self-test' in sys.argv or '--maintenance-test' in sys.argv:
        import json
        flag='--self-test' if '--self-test' in sys.argv else '--maintenance-test'
        dest=Path(sys.argv[sys.argv.index(flag)+1])
        try:
            assert getattr(sys,'frozen',False),'Installer is not bundled'
            tk.Tcl()
            if flag=='--self-test':verify_setup_package(package_source())
            dest.write_text(json.dumps({'ok':True,'embedded':package_source().is_file()}),encoding='utf-8')
        except Exception as e:
            dest.write_text(json.dumps({'ok':False,'error':repr(e)}),encoding='utf-8')
            raise SystemExit(1)
    else:main()
