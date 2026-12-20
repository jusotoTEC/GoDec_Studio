"""GoDec Benchmark Studio — standalone scientific desktop interface."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import csv, json, os, sys, subprocess, threading, queue, shutil, datetime, time
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.image import imread
from motion import DEFAULTS, detect, options, draw
ROOT=Path(__file__).resolve().parent
NAMES=['lowrank','performance','convergence','rank','sparsity','scalability','quality']
TITLES=['Low-Rank Approximation','Overall Performance','Convergence Analysis','Rank Sensitivity','Sparsity Sensitivity','Computational Scalability','Background and Foreground Quality']
PROFILES={'Pilot (paper)':'pilot.json','Full video — 2 updates':'full_quick.json','Full video — extended':'config.json'}
PAPER_FILES=[['table_lowrank.tex'],['table_performance.tex','table_full_performance.tex'],['convergence_iterations.pdf','convergence_time.pdf'],['rank_eta.pdf'],['sparsity_eta.pdf'],['scalability_frames_seconds.pdf','scalability_resolution_seconds.pdf'],['quality_hard.pdf','quality_soft.pdf','motion_main.pdf']]
VARIANTS=[m+'-'+s for m in ['SVD','rSVD','BRP','LS','FP','QR'] for s in 'HS']
FIELDS={'rank':'Rank','gamma':'Sparsity ratio','tol':'Tolerance','iterations':'Max. updates','repetitions':'Repetitions','frames':'Frames','size':'Frame width','seed':'Random seed','threads':'BLAS threads','oversampling':'rSVD oversampling','q_rsvd':'rSVD power steps','q_brp':'BRP power steps','eps':'FP epsilon','lowrank_updates':'Low-rank updates','rank_values':'Rank sweep','gamma_values':'Sparsity sweep','frame_values':'Frame sweep','size_values':'Resolution sweep','quality_frames':'Sample frames'}
INTS={'rank','iterations','repetitions','frames','size','seed','threads','oversampling','q_rsvd','q_brp','lowrank_updates'}
LISTS={'rank_values','gamma_values','frame_values','size_values','quality_frames'}

def name(i): return f'experiment{i+1:02d}_{NAMES[i]}'
def read_json(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def profile_config(profile,i):
    return read_json(ROOT/('paper_quality.json' if i==6 and profile=='Pilot (paper)' else PROFILES[profile]))

def write_json(p,c): Path(p).write_text(json.dumps(c,indent=2),encoding='utf-8')
def open_path(p):
    if sys.platform=='win32': os.startfile(str(p))
    else: subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(p)])

def validate(c,i):
    for k in INTS:
        if c[k] < (0 if k in ('seed','oversampling','q_rsvd') else 1): raise ValueError(f'Invalid {k}')
    if c['rank']>min(c['size']**2,c['frames']): raise ValueError('Rank exceeds matrix dimensions')
    if not 0<=c['gamma']<=1 or c['tol']<=0 or c['eps']<=0: raise ValueError('Invalid sparsity or tolerance')
    if not c['variants'] and i!=0: raise ValueError('Select at least one variant')
    if i in (3,4) and (i==3 or c['joint_grid']) and (not c['rank_values'] or any(not 1<=x<=min(c['frames'],c['size']**2) for x in c['rank_values'])): raise ValueError('Invalid rank sweep')
    if i==4 and (not c['gamma_values'] or any(not 0<=x<=1 for x in c['gamma_values'])): raise ValueError('Invalid sparsity sweep')
    if i==5 and (not c['frame_values'] or not c['size_values'] or min(c['frame_values'])<c['rank'] or min(c['size_values'])**2<c['rank']): raise ValueError('Invalid scalability sweep')
    if c['figure_width']<=0 or c['font_size']<=0 or c['line_width']<=0 or c['dpi']<=0: raise ValueError('Invalid publication settings')
    if i==6: detect(np.zeros((3,3)),*options(c))
    return c

class Studio:
    def __init__(self,root):
        self.root=root; root.title('GoDec Benchmark Studio | v1.0'); root.geometry('1320x870'); root.minsize(1000,650)
        self.events=queue.Queue(); self.proc=None; self.busy=False; self.cancelled=False; self.started=0; self.current=0; self.total=0; self.completed=0; self.job_start=0; self.run_indices=[]; self.completed_indices=[]; self.active_job=None; self.trace=[]; self.notify=tk.BooleanVar(value=True)
        self.video=tk.StringVar(value=str(ROOT/'video.mp4')); self.output=tk.StringVar(value=str(ROOT/'runs')); self.status=tk.StringVar(value='Ready'); self.clock=tk.StringVar(value=''); self.profile=tk.StringVar(value='Pilot (paper)')
        self.configs=[profile_config('Pilot (paper)',i) for i in range(7)]; self.folders=[ROOT/'paper'/'paper_results'/name(i) for i in range(7)]; self.pages=[]
        style=ttk.Style(); style.theme_use('clam'); style.configure('TButton',padding=(8,5)); style.configure('Heading.TLabel',font=('Arial',15,'bold')); style.configure('Treeview',rowheight=25); style.configure('Nav.TButton',anchor='w',padding=(12,9)); style.configure('Accent.TButton',background='#214e78',foreground='white'); style.map('Accent.TButton',background=[('active','#326796')])
        banner=tk.Frame(root,bg='#162b43',height=62); banner.pack(fill='x'); tk.Label(banner,text='GoDec Benchmark Studio',bg='#162b43',fg='white',font=('Arial',21,'bold')).pack(side='left',padx=20,pady=13); tk.Label(banner,text='PYTHON RESEARCH EDITION  /  1.0',bg='#162b43',fg='#b9cfe2',font=('Arial',10)).pack(side='right',padx=20)
        shell=ttk.Frame(root); shell.pack(fill='both',expand=True); nav=ttk.Frame(shell,padding=8); nav.pack(side='left',fill='y'); self.area=ttk.Frame(shell,padding=10); self.area.pack(side='left',fill='both',expand=True)
        self.nav=[]
        for i,t in enumerate(['General Settings']+[f'{j+1:02d}  {x}' for j,x in enumerate(TITLES)]+['Batch Experiments','Publication Settings','Paper Results']):
            b=ttk.Button(nav,text=t,style='Nav.TButton',command=lambda i=i:self.show(i)); b.pack(fill='x',pady=2); self.nav.append(b)
        ttk.Separator(nav).pack(fill='x',pady=8); ttk.Button(nav,text='Stop running process',command=self.stop).pack(fill='x'); ttk.Button(nav,text='Open runs folder',command=self.open_runs).pack(fill='x',pady=4); ttk.Checkbutton(nav,text='Notify on completion',variable=self.notify).pack(anchor='w'); ttk.Button(nav,text='Live convergence',command=self.live_window).pack(fill='x',pady=4)
        self.settings=self.make_settings(); self.pages.append(self.settings)
        self.panels=[]
        for i in range(7): self.panels.append(Experiment(self,i)); self.pages.append(self.panels[-1].page)
        self.pages.extend([self.make_batch(),self.make_publication(),self.make_paper()])
        footer=ttk.Frame(root,padding=(12,5)); footer.pack(side='bottom',fill='x',before=shell); ttk.Label(footer,textvariable=self.status).pack(side='left'); ttk.Label(footer,textvariable=self.clock).pack(side='right'); self.progress=ttk.Progressbar(footer,mode='indeterminate',length=110); self.progress.pack(side='right',padx=12)
        monitor=ttk.LabelFrame(root,text='Experiment monitor',padding=(10,4));monitor.pack(side='bottom',fill='x',padx=12,pady=3,before=shell)
        self.detail=tk.StringVar(value='Ready — no calculation running');self.count_label=tk.StringVar(value='');self.eta_label=tk.StringVar(value='')
        ttk.Label(monitor,textvariable=self.detail).pack(anchor='w');self.bar=ttk.Progressbar(monitor,mode='determinate',maximum=100);self.bar.pack(fill='x',pady=3)
        line=ttk.Frame(monitor);line.pack(fill='x');ttk.Label(line,textvariable=self.count_label).pack(side='left');ttk.Label(line,textvariable=self.eta_label).pack(side='right')
        self.log=tk.Text(root,height=4,wrap='word',bg='#182638',fg='#e7eef6',insertbackground='white',font=('Consolas',9),state='disabled'); self.log.pack(side='bottom',fill='x',padx=12,pady=(0,8),before=shell); self.show(2); root.after(100,self.poll); root.protocol('WM_DELETE_WINDOW',self.close)
    def show(self,i):
        for p in self.pages:p.pack_forget()
        self.pages[i].pack(fill='both',expand=True); self.current=i
        if 1<=i<=7: self.panels[i-1].refresh()
    def make_settings(self):
        f=ttk.Frame(self.area); ttk.Label(f,text='General Settings',style='Heading.TLabel').pack(anchor='w',pady=8); g=ttk.LabelFrame(f,text='Input and storage',padding=12); g.pack(fill='x',pady=8); g.columnconfigure(1,weight=1)
        for j,(label,var,cmd) in enumerate([('Video file',self.video,self.choose_video),('Run directory',self.output,self.choose_output)]):
            ttk.Label(g,text=label).grid(row=j,column=0,sticky='w',padx=4,pady=5); ttk.Entry(g,textvariable=var).grid(row=j,column=1,sticky='ew',padx=4); ttk.Button(g,text='Browse…',command=cmd).grid(row=j,column=2)
        ttk.Label(g,text='Experimental profile').grid(row=2,column=0,sticky='w'); ttk.Combobox(g,textvariable=self.profile,values=list(PROFILES),state='readonly').grid(row=2,column=1,sticky='ew',padx=4); ttk.Button(g,text='Apply to all experiments',command=self.apply_profile).grid(row=2,column=2)
        ttk.Label(f,text='Each experiment has its own settings. Every new execution creates a dated folder; supplied paper results are read-only until explicitly exported.',wraplength=800).pack(anchor='w',pady=10)
        ttk.Button(f,text='Inspect video properties',command=self.inspect_video).pack(anchor='w'); self.video_info=ttk.Label(f,text=''); self.video_info.pack(anchor='w',pady=10); return f
    def choose_video(self):
        p=filedialog.askopenfilename(filetypes=[('Video','*.mp4 *.avi *.mov *.mkv'),('All files','*.*')]);
        if p:self.video.set(p)
    def choose_output(self):
        p=filedialog.askdirectory();
        if p:self.output.set(p)
    def inspect_video(self):
        import cv2
        cap=cv2.VideoCapture(self.video.get())
        try:
            if not cap.isOpened():raise ValueError('Cannot open video')
            self.video_info.config(text=f"{int(cap.get(3))} × {int(cap.get(4))} pixels  |  {int(cap.get(7))} frames (container metadata)  |  {cap.get(5):g} fps")
        except Exception as e:messagebox.showerror('Video',str(e))
        finally:cap.release()
    def apply_profile(self):
        if self.busy:return
        for i,p in enumerate(self.panels):
            cfg=profile_config(self.profile.get(),i)
            p.set_config(cfg)
        self.status.set('Profile applied: '+self.profile.get())
    def make_batch(self):
        f=ttk.Frame(self.area); ttk.Label(f,text='Batch Experiments',style='Heading.TLabel').pack(anchor='w',pady=8); self.batch=[]
        for i,t in enumerate(TITLES):
            v=tk.BooleanVar(value=True); self.batch.append(v); ttk.Checkbutton(f,text=f'{i+1:02d} — {t}',variable=v).pack(anchor='w',pady=5)
        ttk.Button(f,text='Run selected experiments',style='Accent.TButton',command=lambda:self.run([i for i,v in enumerate(self.batch) if v.get()])).pack(anchor='w',pady=12); ttk.Label(f,text='Completed experiment folders are preserved when a batch is interrupted.').pack(anchor='w'); return f
    def make_publication(self):
        f=ttk.Frame(self.area); ttk.Label(f,text='Publication Settings',style='Heading.TLabel').pack(anchor='w',pady=8); self.pub={}
        for k,label in [('font_size','Font size (pt)'),('line_width','Line width (pt)'),('figure_width','Maximum figure width (in)'),('dpi','PNG resolution (dpi)')]:
            row=ttk.Frame(f); row.pack(fill='x',pady=5); ttk.Label(row,text=label,width=30).pack(side='left'); v=tk.StringVar(value=str(self.configs[0][k])); self.pub[k]=v; ttk.Entry(row,textvariable=v,width=15).pack(side='left')
        def apply():
            try:
                values={k:float(v.get()) for k,v in self.pub.items()}; values['dpi']=int(values['dpi']); assert min(values.values())>0
                for p in self.panels:p.cfg.update(values)
                self.status.set('Publication settings applied. Regenerate figures to use them.')
            except Exception:messagebox.showerror('Settings','Enter positive numeric values.')
        ttk.Button(f,text='Apply publication settings',command=apply).pack(anchor='w',pady=10); ttk.Label(f,text='Exports: vector PDF, PNG, LaTeX, CSV, Excel and MAT.').pack(anchor='w'); return f
    def make_paper(self):
        f=ttk.Frame(self.area); ttk.Label(f,text='Paper Results | traceability',style='Heading.TLabel').pack(anchor='w',pady=8); ttk.Label(f,text='Select an output to open its generating experiment.').pack(anchor='w'); tree=ttk.Treeview(f,columns=('exp','file','profile'),show='headings'); tree.pack(fill='both',expand=True,pady=8)
        for k,t,w in [('exp','Experiment',100),('file','LaTeX input / figure',350),('profile','Paper profile',190)]:tree.heading(k,text=t);tree.column(k,width=w)
        for i,files in enumerate(PAPER_FILES):
            for x in files:tree.insert('','end',values=(i+1,x,'Full video — 2 updates' if x.startswith('table_full') else ('Paper quality — 256 × 256' if i==6 else 'Pilot (paper)')))
        def jump(_=None):
            if not tree.selection():return
            i,x,profile=tree.item(tree.selection()[0],'values'); i=int(i)-1; cfg=profile_config('Pilot (paper)' if i==6 else profile,i)
            self.panels[i].set_config(cfg); self.folders[i]=ROOT/'paper'/('full_video_results' if x.startswith('table_full') else 'paper_results')/name(i); self.show(i+1)
        tree.bind('<Double-1>',jump); ttk.Button(f,text='Open selected experiment',command=jump).pack(anchor='w'); ttk.Button(f,text='Open paper folder',command=lambda:open_path(ROOT/'paper')).pack(anchor='w',pady=4); return f
    def open_runs(self):
        p=Path(self.output.get());p.mkdir(parents=True,exist_ok=True);open_path(p)
    def append(self,line):
        self.log.config(state='normal');self.log.insert('end',line+'\n');self.log.see('end');self.log.config(state='disabled')
    def run(self,indices,export=False):
        if self.busy:messagebox.showwarning('Busy','A process is already running.');return
        if not indices:return
        try:
            jobs=[]; video=Path(self.video.get()).resolve()
            if not export and not video.is_file():raise ValueError('Video file not found')
            base=Path(self.output.get()).resolve();base.mkdir(parents=True,exist_ok=True)
            runroot=base/datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f');runroot.mkdir()
            for i in indices:
                p=self.panels[i]; c=p.get_config()
                if export:
                    source=self.folders[i]; meta=read_json(source/'metadata.json'); old=meta['config']; old.update({k:c[k] for k in ['font_size','line_width','figure_width','dpi']}); old.update({k:c.get(k,v) for k,v in DEFAULTS.items()} if i==6 else {}); c=old
                    dest=runroot/name(i);shutil.copytree(source,dest)
                else:validate(c,i)
                cfg=runroot/f'config_{i+1:02d}.json';write_json(cfg,c);jobs.append((i,cfg))
        except Exception as e:messagebox.showerror('Configuration',str(e));return
        self.busy=True;self.cancelled=False;self.started=time.monotonic();self.progress.start(12);self.status.set('Running…');self.run_indices=indices[:];self.completed_indices=[];self.active_job=None;self.bar['value']=0;self.detail.set('Starting…');self.count_label.set('');self.eta_label.set('');self.runroot=runroot
        for i in indices:self.nav[i+1].config(text=f'○ {i+1:02d}  {TITLES[i]}')
        def worker():
            failed=False
            try:
                for i,cfg in jobs:
                    if self.cancelled:break
                    cmd=[sys.executable,'-u',str(ROOT/'benchmark.py'),'--config',str(cfg),'--video',str(video),'--out',str(runroot),'--experiment',str(i+1)]+(['--export-only'] if export else [])
                    self.events.put(('job',i));self.events.put(('log',f'Experiment {i+1:02d}: {TITLES[i]}'));self.events.put(('status',f'Running experiment {i+1:02d} — {TITLES[i]}'))
                    self.proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0)
                    if self.cancelled:self.proc.terminate()
                    for line in self.proc.stdout:
                        if line.startswith('@PROGRESS '):
                            self.events.put(('progress',json.loads(line[10:])))
                        else:self.events.put(('log',line.rstrip()))
                    rc=self.proc.wait();self.proc=None
                    if rc or self.cancelled:failed=bool(rc);break
                    self.events.put(('done',(i,runroot/name(i))))
            except Exception as e:failed=True;self.events.put(('log',repr(e)))
            finally:self.events.put(('end','Cancelled' if self.cancelled else 'Failed — see log' if failed else 'Completed'))
        threading.Thread(target=worker,daemon=True).start()
    def stop(self):
        if self.busy:
            self.cancelled=True
            if self.proc and self.proc.poll() is None:self.proc.terminate()
            self.status.set('Stopping…')
    def poll(self):
        try:
            while True:
                kind,v=self.events.get_nowait()
                if kind=='log':self.append(v)
                elif kind=='status':self.status.set(v)
                elif kind=='job':
                    self.active_job=v;self.total=0;self.completed=0;self.job_start=time.monotonic();self.trace=[];self.bar['value']=0;self.detail.set('Preparing data…');self.count_label.set(f'Experiment {len(self.completed_indices)+1}/{len(self.run_indices)}');self.eta_label.set('');self.nav[v+1].config(text=f'▶ {v+1:02d}  {TITLES[v]}')
                elif kind=='progress': self.progress_event(v)
                elif kind=='done':
                    i,p=v;self.folders[i]=p;self.panels[i].refresh();self.completed_indices.append(i);self.nav[i+1].config(text=f'✓ {i+1:02d}  {TITLES[i]}')
                elif kind=='end':
                    self.busy=False;self.progress.stop();self.status.set(v);self.proc=None
                    if v=='Completed':self.bar['value']=100;self.detail.set('Completed — results and figures saved');self.count_label.set(f'{len(self.completed_indices)}/{len(self.run_indices)} experiments completed')
                    else:
                        self.detail.set(v+' — completed units retained in run folder');
                        if self.active_job is not None:self.nav[self.active_job+1].config(text=f'! {self.active_job+1:02d}  {TITLES[self.active_job]}')
                    if self.notify.get():
                        self.root.bell(); self.completion_window(v)
        except queue.Empty:pass
        if self.busy:
            self.clock.set(f'Elapsed {time.monotonic()-self.started:.1f} s')
            if self.total and self.completed and self.completed<self.total:
                rem=(time.monotonic()-self.job_start)*(self.total-self.completed)/self.completed;self.count_label.set(f'{self.completed}/{self.total} units | {100*self.completed/self.total:.1f}% | Estimated remaining: {rem:.0f} s')
        self.root.after(100,self.poll)
    def progress_event(self,v):
        stage=v['stage']
        if stage=='start':self.total=v['total'];self.completed=0;self.count_label.set(f'0/{self.total} units');self.detail.set('Loading video / preparing reference…')
        elif stage=='running':
            self.trace=[];self.method=v['method'];self.rep=f"{v['rep']}/{v['repetitions']}";self.maximum=v['maximum'];self.context=' | '.join(f'{k}={v[k]}' for k in ['rank','gamma','frames','size'] if k in v);self.detail.set(f'{self.method} | repetition {self.rep} | update 0/{self.maximum} | {self.context}');self.eta_label.set('')
        elif stage=='iteration':
            self.detail.set(f"{v['method']} | repetition {self.rep} | update {v['iteration']}/{v['maximum']} | {self.context}")
            if 'eta' in v:self.trace.append((v['iteration'],v['eta']))
            self.eta_label.set((f"Residual {v['eta']:.4e} | " if 'eta' in v else '')+f"RSS {v['rss']:.0f} MiB")
        elif stage=='unit':
            self.completed=v['completed'];self.bar['value']=100*self.completed/max(1,self.total);self.count_label.set(f'{self.completed}/{self.total} units | {100*self.completed/max(1,self.total):.1f}%')
        elif stage=='exporting':self.detail.set('Generating tables, figures and files…');self.bar['value']=100 if self.total else 0;self.count_label.set('Numerical updates finished; export in progress' if self.total else 'Regenerating saved results')
    def live_window(self):
        w=tk.Toplevel(self.root);w.title('Live convergence');f=Figure(figsize=(6,4));canvas=FigureCanvasTkAgg(f,master=w);canvas.get_tk_widget().pack(fill='both',expand=True);ax=f.add_subplot()
        def tick():
            if not w.winfo_exists():return
            ax.clear(); ax.set(xlabel='Iteration',ylabel='Normalized squared residual',title=getattr(self,'method','Waiting for a GoDec run'))
            if self.trace:
                x,y=zip(*self.trace);ax.plot(x,y,marker='o',markersize=3);ax.set_yscale('log' if min(y)>0 else 'linear')
            ax.grid(alpha=.2);f.tight_layout();canvas.draw_idle();w.after(600,tick)
        tick()
    def completion_window(self,status):
        w=tk.Toplevel(self.root);w.title(status);f=ttk.Frame(w,padding=18);f.pack(fill='both',expand=True);ttk.Label(f,text=status,style='Heading.TLabel').pack(anchor='w');ttk.Label(f,text=f'{len(self.completed_indices)}/{len(self.run_indices)} experiments completed | {time.monotonic()-self.started:.1f} s').pack(anchor='w',pady=8)
        ttk.Button(f,text='Open run folder',command=lambda:open_path(self.runroot)).pack(fill='x')
        if self.completed_indices:ttk.Button(f,text='View latest completed results',command=lambda:(self.show(self.completed_indices[-1]+1),w.destroy())).pack(fill='x',pady=4)
        ttk.Button(f,text='Close',command=w.destroy).pack(fill='x',pady=4)
    def close(self):
        if self.busy and not messagebox.askyesno('Exit','Stop current experiment and close?'):return
        self.stop();self.root.destroy()

class Experiment:
    def __init__(self,app,i):
        self.app=app;self.i=i;self.cfg=dict(app.configs[i]);self.page=ttk.Frame(app.area);self.vars={};self.flags={};self.mv={}
        ttk.Label(self.page,text=f'{i+1:02d} | {TITLES[i]}',style='Heading.TLabel').pack(anchor='w',pady=(0,8));pane=ttk.Panedwindow(self.page,orient='horizontal');pane.pack(fill='both',expand=True);left=ttk.Frame(pane,padding=5);right=ttk.Frame(pane,padding=5);pane.add(left,weight=1);pane.add(right,weight=4)
        box=ttk.LabelFrame(left,text='Experiment settings',padding=8);box.pack(fill='x'); base=['rank','gamma','iterations','repetitions','frames','size','tol','seed','threads']; keys=base+({0:['lowrank_updates'],3:['rank_values'],4:['gamma_values','rank_values'],5:['frame_values','size_values'],6:['quality_frames']}.get(i,[]))
        for j,k in enumerate(keys):
            ttk.Label(box,text=FIELDS[k]).grid(row=j,column=0,sticky='w',pady=2);v=tk.StringVar();self.vars[k]=v;ttk.Entry(box,textvariable=v,width=19).grid(row=j,column=1,sticky='ew',padx=(6,0))
        for k,label in [('fixed','Fixed update budget'),('joint_grid','Joint rank/sparsity grid'),('save_videos','Save component videos')]:
            if k=='fixed' or (k=='joint_grid' and i==4) or (k=='save_videos' and i==6):
                v=tk.BooleanVar();self.flags[k]=v;ttk.Checkbutton(box,text=label,variable=v).grid(columnspan=2,sticky='w')
        box.columnconfigure(1,weight=1)
        ttk.Button(left,text='Advanced settings / methods…',command=self.advanced).pack(fill='x',pady=4)
        for label,cmd in [('Run Experiment',lambda:app.run([i])),('Load Results…',self.load),('Regenerate Tables and Figures',lambda:app.run([i],True)),('Open Results Folder',lambda:open_path(app.folders[i])),('Export to Paper…',self.publish)]:ttk.Button(left,text=label,command=cmd,style='Accent.TButton' if label=='Run Experiment' else 'TButton').pack(fill='x',pady=3)
        if i==6:
            ttk.Button(left,text='Video decomposition viewer',command=self.video_viewer).pack(fill='x',pady=4)
            ttk.Button(left,text='Motion detection…',command=self.motion_viewer).pack(fill='x',pady=4)
            ttk.Button(left,text='Paper quality (256 × 256)',command=lambda:self.set_config(profile_config('Pilot (paper)',6))).pack(fill='x',pady=3)
            ttk.Label(left,text='Paper: 256 × 256, gamma = 0.2',wraplength=180).pack(fill='x',pady=(2,6))
        self.location=ttk.Label(right,text='',wraplength=650);self.location.pack(anchor='w');self.nb=ttk.Notebook(right);self.nb.pack(fill='both',expand=True)
        tab=ttk.Frame(self.nb);self.nb.add(tab,text='Results table'); self.tree=ttk.Treeview(tab,show='headings'); ys=ttk.Scrollbar(tab,orient='vertical',command=self.tree.yview);xs=ttk.Scrollbar(tab,orient='horizontal',command=self.tree.xview);self.tree.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);ys.pack(side='right',fill='y');xs.pack(side='bottom',fill='x');self.tree.pack(fill='both',expand=True)
        tab=ttk.Frame(self.nb);self.nb.add(tab,text='Publication figures');self.fig_choice=tk.StringVar();self.fig_combo=ttk.Combobox(tab,textvariable=self.fig_choice,state='readonly');self.fig_combo.pack(fill='x',pady=4);self.fig_combo.bind('<<ComboboxSelected>>',lambda e:self.plot());self.fig=Figure(figsize=(7,4),dpi=100);self.canvas=FigureCanvasTkAgg(self.fig,master=tab);self.canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(self.canvas,tab).update()
        tab=ttk.Frame(self.nb);self.nb.add(tab,text='Interactive data');self.metric=tk.StringVar();self.metric_combo=ttk.Combobox(tab,textvariable=self.metric,state='readonly');self.metric_combo.pack(fill='x',pady=4);self.metric_combo.bind('<<ComboboxSelected>>',lambda e:self.plot_data());self.datafig=Figure(figsize=(7,4),dpi=100);self.datacanvas=FigureCanvasTkAgg(self.datafig,master=tab);self.datacanvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(self.datacanvas,tab).update()
        tab=ttk.Frame(self.nb);self.nb.add(tab,text='Generated files');self.files=tk.Listbox(tab);self.files.pack(fill='both',expand=True);self.files.bind('<Double-1>',lambda e:self.open_file());self.set_config(self.cfg)
    def set_config(self,c):
        self.cfg={**DEFAULTS,**c}
        for k,v in self.vars.items():v.set(', '.join(map(str,c[k])) if k in LISTS else str(c[k]))
        for k,v in self.flags.items():v.set(c[k])
    def get_config(self):
        c=dict(self.cfg)
        for k,v in self.vars.items():
            text=v.get().strip();c[k]=[float(x) if k=='gamma_values' else int(x) for x in text.split(',') if x.strip()] if k in LISTS else int(text) if k in INTS else float(text)
        for k,v in self.flags.items():c[k]=v.get()
        return c
    def advanced(self):
        try:c=self.get_config()
        except Exception as e:messagebox.showerror('Settings',str(e));return
        w=tk.Toplevel(self.page);w.title('Advanced settings');w.geometry('490x580');f=ttk.Frame(w,padding=12);f.pack(fill='both',expand=True);v={}
        for k in ['oversampling','q_rsvd','q_brp','eps','lowrank_updates']:
            row=ttk.Frame(f);row.pack(fill='x',pady=3);ttk.Label(row,text=FIELDS[k],width=22).pack(side='left');v[k]=tk.StringVar(value=str(c[k]));ttk.Entry(row,textvariable=v[k],width=15).pack(side='left')
        ttk.Label(f,text='GoDec variants (experiment 01 always uses all six)').pack(anchor='w',pady=8);vs={}
        for j,m in enumerate(VARIANTS):
            vs[m]=tk.BooleanVar(value=m in c['variants']);ttk.Checkbutton(f,text=m,variable=vs[m]).pack(anchor='w')
        def apply():
            try:
                for k,x in v.items():c[k]=int(x.get()) if k in INTS else float(x.get())
                c['variants']=[m for m,x in vs.items() if x.get()];validate(c,self.i);self.set_config(c);w.destroy()
            except Exception as e:messagebox.showerror('Settings',str(e),parent=w)
        ttk.Button(f,text='Apply',command=apply).pack(anchor='w',pady=6)
    def refresh(self):
        p=self.app.folders[self.i];self.location.config(text=str(p));self.files.delete(0,'end');self.tree.delete(*self.tree.get_children());self.df=None
        if not p.exists():return
        for f in sorted(p.iterdir()):
            if f.is_file():self.files.insert('end',f.name)
        f=p/'summary.csv';f=f if f.exists() else p/'results.csv'
        if f.exists():
            d=pd.read_csv(f);self.df=d;cols=list(d.columns);self.tree['columns']=cols
            for k in cols:self.tree.heading(k,text=k);self.tree.column(k,width=105,stretch=False)
            for row in d.itertuples(index=False,name=None):self.tree.insert('','end',values=[f'{x:.6g}' if isinstance(x,float) else x for x in row])
            metrics=[k for k in ['seconds','eta','error','gap','rss_mib','iterations','rho','F'] if k in d];self.metric_combo.config(values=metrics)
            if metrics:self.metric.set(metrics[0]);self.plot_data()
        figs=sorted(f.name for f in p.glob('*.png'));self.fig_combo.config(values=figs)
        if figs:
            preferred=next((Path(x).with_suffix('.png').name for x in PAPER_FILES[self.i] if Path(x).with_suffix('.png').name in figs),figs[0]);self.fig_choice.set(preferred);self.plot()
    def plot(self):
        p=self.app.folders[self.i]/self.fig_choice.get();self.fig.clear();ax=self.fig.add_subplot();ax.axis('off')
        if p.is_file():ax.imshow(imread(p))
        self.fig.subplots_adjust(left=.01,right=.99,bottom=.01,top=.99);self.canvas.draw_idle()
    def plot_data(self):
        if self.df is None:return
        d=self.df; y=self.metric.get();self.datafig.clear();ax=self.datafig.add_subplot()
        if y not in d:return
        x={0:'updates',3:'rank',4:'gamma',5:'frames'}.get(self.i)
        if self.i==5 and 'study' in d:d=d[d.study=='frames']
        if x and x in d:
            for m,g in d.groupby('method',sort=False):g=g.sort_values(x);ax.plot(g[x],g[y],marker='o',label=m)
            ax.legend(fontsize=7,ncol=2);ax.set_xlabel(x)
        elif self.i==2:
            h=pd.read_csv(self.app.folders[self.i]/'history.csv');h=h[h.rep==1]
            yy={'seconds':'elapsed','iterations':'eta'}.get(y,y);yy=yy if yy in h else 'eta'
            for m,g in h.groupby('method'):ax.plot(g.iteration,g[yy],label=m)
            ax.set_xlabel('Iteration');y=yy;ax.legend(fontsize=7,ncol=2)
        else:
            d=d.groupby('method',sort=False)[y].median();ax.bar(d.index,d.values);ax.tick_params(axis='x',rotation=45)
        ax.set_ylabel(y);ax.grid(alpha=.2);self.datafig.tight_layout();self.datacanvas.draw_idle()
    def load(self):
        p=filedialog.askdirectory(title='Select experiment folder (contains metadata.json and results.csv)')
        if not p:return
        p=Path(p)
        if not (p/'metadata.json').exists() and (p/name(self.i)).exists():p=p/name(self.i)
        try:
            if p.name!=name(self.i) or not (p/'results.csv').exists():raise ValueError('Select a completed folder for this experiment.')
            self.set_config(read_json(p/'metadata.json')['config']);self.app.folders[self.i]=p;self.refresh()
        except Exception as e:messagebox.showerror('Load',str(e))
    def open_file(self):
        if self.files.curselection():open_path(self.app.folders[self.i]/self.files.get(self.files.curselection()[0]))
    def publish(self):
        src=self.app.folders[self.i]
        if not (src/'outputs.txt').exists():messagebox.showerror('Export','No completed results.');return
        meta=read_json(src/'metadata.json');c=meta['config'];full=self.i==1 and (src/'table_full_performance.tex').exists();profile='full_quick.json' if full else ('paper_quality.json' if self.i==6 else 'pilot.json');ref=read_json(ROOT/profile)
        # Prevent accidentally replacing paper inputs with a different study design.
        keys=[k for k in ref if k not in ['font_size','line_width','figure_width','dpi','save_videos','threads'] and (self.i==6 or k not in DEFAULTS)]
        if any(c.get(k,DEFAULTS.get(k))!=ref[k] for k in keys):messagebox.showwarning('Export','This run does not match the manuscript profile. Use its separate run folder and update the experimental protocol before replacing paper inputs.');return
        import hashlib
        if meta.get('sha256')!=hashlib.sha256((ROOT/'video.mp4').read_bytes()).hexdigest():messagebox.showerror('Export','Video checksum differs from the manuscript dataset.');return
        dest=ROOT/'paper'/('full_video_results' if full else 'paper_results')/name(self.i)
        if src.resolve()==dest.resolve():messagebox.showinfo('Export','These are already the paper results.');return
        if not messagebox.askyesno('Export',f'Replace paper files in {dest.name}? Review the numerical discussion and hardware description after export.'):return
        backup=dest.with_name(dest.name+'_backup_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
        if dest.exists():shutil.copytree(dest,backup)
        shutil.copytree(src,dest,dirs_exist_ok=True);messagebox.showinfo('Export','Paper files replaced. Previous files backed up. Run update_paper.py to update the discussion and review the protocol.')
    def motion_viewer(self):
        p=self.app.folders[self.i];path=p/'samples.npz'
        if not path.exists():messagebox.showinfo('Motion detection','Run experiment 07 first.');return
        with np.load(path) as zz:z={k:zz[k] for k in zz.files}
        methods=[m for m in VARIANTS if m+'_S' in z];w=tk.Toplevel(self.page);w.title('Motion detection | sparse component');w.geometry('940x710');top=ttk.Frame(w,padding=8);top.pack(fill='x');m=tk.StringVar(value=methods[0]);j=tk.StringVar(value=str(z['frames'][0]));ttk.Label(top,text='Method').grid(row=0,column=0);ttk.Combobox(top,textvariable=m,values=methods,state='readonly',width=12).grid(row=0,column=1);ttk.Label(top,text='Frame').grid(row=0,column=2);ttk.Combobox(top,textvariable=j,values=list(map(str,z['frames'])),state='readonly',width=9).grid(row=0,column=3)
        vs={}
        for i,(k,label) in enumerate(zip(DEFAULTS,['Threshold','Minimum area (px)','Closing kernel (odd)','Box padding (px)'])):
            vs[k]=tk.StringVar(value=str(self.cfg.get(k,DEFAULTS[k])));ttk.Label(top,text=label).grid(row=1+i//2,column=2*(i%2),sticky='w');ttk.Entry(top,textvariable=vs[k],width=12).grid(row=1+i//2,column=2*(i%2)+1)
        info=ttk.Label(w,text='');info.pack();fig=Figure(figsize=(8,5));canvas=FigureCanvasTkAgg(fig,master=w);canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(canvas,w).update()
        def settings():return {k:(float(v.get()) if k=='motion_threshold' else int(v.get())) for k,v in vs.items()}
        def render():
            try:
                c=settings();idx=list(z['frames']).index(int(j.get()));a=z['A'][idx];sp=z[m.get()+'_S'][idx];mask,boxes=detect(sp,*options(c));fig.clear();axes=fig.subplots(2,2)
                for ax,im,t,lim in zip(axes.ravel()[:3],[a,abs(sp),mask],['Input A','Magnitude |S|','Motion mask'],[1,.3,1]):ax.imshow(im,cmap='gray',vmin=0,vmax=lim,interpolation='nearest');ax.set_title(t);ax.axis('off')
                draw(axes[1,1],a,boxes);axes[1,1].set_title('Candidate motion regions');fig.tight_layout();canvas.draw_idle();info.config(text=f'{len(boxes)} candidate regions — not an object count');return c
            except Exception as e:messagebox.showerror('Motion settings',str(e),parent=w);return None
        def apply():
            c=render()
            if c is not None:self.cfg.update(c);messagebox.showinfo('Motion','Settings applied to experiment 07. Regenerate Tables and Figures for sampled frames; rerun for annotated videos.',parent=w)
        def save():
            if render() is None:return
            filename=filedialog.asksaveasfilename(parent=w,defaultextension='.pdf',filetypes=[('PDF','*.pdf'),('PNG','*.png')]);
            if filename:fig.savefig(filename,dpi=300)
        ttk.Button(top,text='Detect motion',command=render).grid(row=3,column=0,pady=5);ttk.Button(top,text='Apply settings to experiment',command=apply).grid(row=3,column=1,columnspan=2);ttk.Button(top,text='Export current figure',command=save).grid(row=3,column=3)
        def video():
            f=p/f'{m.get()}_motion.mp4'
            if f.exists():open_path(f)
            else:messagebox.showinfo('Motion video','Run experiment 07 with Save component videos enabled.',parent=w)
        ttk.Button(top,text='Open annotated video',command=video).grid(row=4,column=0,columnspan=4,pady=4);render()
    def video_viewer(self):
        p=self.app.folders[self.i];f=p/'samples.npz'
        if not f.exists():messagebox.showinfo('Viewer','Run experiment 07 first.');return
        w=tk.Toplevel(self.page);w.title('Decomposition viewer');w.geometry('820x730');z=np.load(f);methods=[m for m in VARIANTS if m+'_L' in z];mv=tk.StringVar(value=methods[0]);fv=tk.IntVar(value=0);ttk.Combobox(w,textvariable=mv,values=methods,state='readonly').pack(fill='x');info=ttk.Label(w);info.pack();fig=Figure(figsize=(7,6),dpi=100);canvas=FigureCanvasTkAgg(fig,master=w);canvas.get_tk_widget().pack(fill='both',expand=True);axes=fig.subplots(2,2);fig.tight_layout();meta=read_json(p/'metadata.json')['config'];caps=[];playing=False
        def draw(*_):
            j=int(fv.get());m=mv.get(); imgs=[z['A'][j],z[m+'_L'][j],abs(z[m+'_S'][j]),abs(z[m+'_N'][j])];info.config(text=f'Sampled frame {z["frames"][j]} / {meta["frames"]} — {m}')
            for a,im,t,maxv in zip(axes.ravel(),imgs,['Input A','Background L','Magnitude |S|','Magnitude |N|'],[1,1,.3,.3]):a.clear();a.imshow(im,cmap='gray',vmin=0,vmax=maxv);a.set_title(t);a.axis('off')
            canvas.draw_idle()
        ttk.Scale(w,from_=0,to=len(z['frames'])-1,variable=fv,command=lambda x:(fv.set(round(float(x))),draw())).pack(fill='x',padx=12);mv.trace_add('write',draw);draw()
        def play():
            # Video files are lossily encoded visualizations; sampled arrays are exact.
            import cv2,hashlib
            source=Path(self.app.video.get()); expected=read_json(p/'metadata.json')['sha256']
            if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest()!=expected:
                messagebox.showerror('Video','Select the original video used for these results in General Settings.');return
            m=mv.get();paths=[p/f'{m}_{k}.mp4' for k in 'LSN'];
            if not all(x.exists() for x in paths):messagebox.showinfo('Video','Enable Save component videos and rerun experiment 07.');return
            v=tk.Toplevel(w);v.title('Synchronized playback — '+m);v.geometry('780x650');ff=Figure(figsize=(7,6));cc=FigureCanvasTkAgg(ff,master=v);cc.get_tk_widget().pack(fill='both',expand=True);aa=ff.subplots(2,2);orig=Path(self.app.video.get());readers=[cv2.VideoCapture(str(x)) for x in [orig]+paths]; fps=readers[1].get(5) or 25; paused=tk.BooleanVar(value=False);images=[]
            for a,t in zip(aa.ravel(),['Input','L','|S|','|N|']):a.axis('off');a.set_title(t);images.append(a.imshow(np.zeros((meta['size'],meta['size'])),cmap='gray',vmin=0,vmax=255))
            def tick():
                if not v.winfo_exists():return
                if not paused.get():
                    rr=[r.read() for r in readers]
                    if not all(ok for ok,_ in rr):paused.set(True)
                    else:
                        for im,(_,frame) in zip(images,rr):im.set_data(cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(meta['size'],meta['size']),interpolation=cv2.INTER_AREA))
                        cc.draw_idle()
                v.after(max(20,int(1000/fps)),tick)
            def close():
                for r in readers:r.release()
                v.destroy()
            ttk.Checkbutton(v,text='Pause',variable=paused).pack();v.protocol('WM_DELETE_WINDOW',close);tick()
        ttk.Button(w,text='Play synchronized component videos',command=play).pack(pady=4);w.protocol('WM_DELETE_WINDOW',lambda:(z.close(),w.destroy()))

def main():
    root=tk.Tk();Studio(root);root.mainloop()
if __name__=='__main__':main()
