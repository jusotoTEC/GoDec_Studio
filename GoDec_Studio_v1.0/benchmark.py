import argparse,json,platform,sys,time,threading,hashlib,shutil,tempfile
from pathlib import Path
import numpy as np,pandas as pd,cv2,psutil,scipy,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from threadpoolctl import threadpool_limits,threadpool_info
from scipy.io import savemat
from algorithms import *
from motion import detect, options, draw, annotated, DEFAULTS
ROOT=Path(__file__).resolve().parent
NAMES=['lowrank','performance','convergence','rank','sparsity','scalability','quality']
def load_video(path,frames,size):
    cap=cv2.VideoCapture(str(path)); data=[]; fps=cap.get(cv2.CAP_PROP_FPS)
    try:
        while len(data)<frames:
            ok,f=cap.read()
            if not ok: break
            data.append(cv2.resize(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),(size,size),interpolation=cv2.INTER_AREA).ravel())
    finally: cap.release()
    if len(data)!=frames: raise ValueError(f'Requested {frames}, decoded {len(data)} frames')
    return np.ascontiguousarray(np.array(data,dtype=np.float64).T/255),fps
class RSS:
    def __enter__(self):
        self.p=psutil.Process(); self.peak=self.p.memory_info().rss; self.stop=threading.Event()
        def watch():
            while not self.stop.wait(.005): self.peak=max(self.peak,self.p.memory_info().rss)
        self.t=threading.Thread(target=watch,daemon=True); self.t.start(); return self
    def __exit__(self,*a):
        self.stop.set(); self.t.join(); self.peak=max(self.peak,self.p.memory_info().rss)
    @property
    def mib(self): return self.peak/2**20
def params(c): return {k:c[k] for k in ['oversampling','q_rsvd','q_brp','eps']}
def event(**data):
    print('@PROGRESS '+json.dumps(data,allow_nan=False),flush=True)
def total_units(exp,c):
    n=len(c['variants'])*c['repetitions']
    return {1:len(METHODS)*c['repetitions']*c['lowrank_updates'],2:n,3:n,4:n*len(c['rank_values']),5:n*len(c['gamma_values'])*(1+len(c['rank_values']) if c['joint_grid'] else 1),6:n*(len(c['frame_values'])+len(c['size_values'])),7:n}[exp]
def checkpoint(p,rows,hist):
    for name,data in [('partial_results.csv',rows),('partial_history.csv',hist)]:
        if data:
            tmp=p/(name+'.tmp'); pd.DataFrame(data).to_csv(tmp,index=False); tmp.replace(p/name)
def runs(A,c,r,g,rows,hist,extra=None,keep=None,p=None):
    if not 1<=r<=min(A.shape) or not 0<=g<=1: raise ValueError('Invalid rank/sparsity')
    for rep in range(c['repetitions']):
        for v in np.random.default_rng(c['seed']+rep+10000).permutation(c['variants']):
            m,s=v.split('-'); seed=c['seed']+rep
            event(stage='running',method=v,rep=rep+1,repetitions=c['repetitions'],iteration=0,maximum=c['iterations'],completed=len(rows),rank=r,gamma=g,frames=A.shape[1],size=int(np.sqrt(A.shape[0])))
            def report(h):
                event(stage='iteration',method=v,iteration=h['iteration'],maximum=c['iterations'],eta=h['eta'],rss=psutil.Process().memory_info().rss/2**20)
            with RSS() as rss: L,S,N,h=godec(A,r,int(g*A.size),m,s,seed=seed,tol=c['tol'],iterations=c['iterations'],fixed=c['fixed'],callback=report,**params(c))
            last=h[-1]; row=dict(method=v,rep=rep+1,seed=seed,rank=r,gamma=g,frames=A.shape[1],size=int(np.sqrt(A.shape[0])),seconds=last['elapsed'],rss_mib=rss.mib,arrays_mib=(A.nbytes+L.nbytes+S.nbytes+N.nbytes)/2**20,iterations=len(h),eta=last['eta'],F=last['F'],rho=last['rho'],delta=last['delta'],converged=int(not c['fixed'] and last['delta']<c['tol'])); row.update(extra or {}); rows.append(row)
            hist.extend(dict(method=v,rep=rep+1,rank=r,gamma=g,frames=A.shape[1],size=row['size'],**x,**(extra or {})) for x in h)
            if keep and rep==0: keep(v,L,S,N)
            del L,S,N
            if p is not None: checkpoint(p,rows,hist)
            event(stage='unit',completed=len(rows),method=v)
            print(f'  {v} | repetition {rep+1}/{c["repetitions"]} | updates {len(h)} | eta={last["eta"]:.5e} | {last["elapsed"]:.3f} s | RSS {rss.mib:.1f} MiB',flush=True)
    print(f'  done: {A.shape}, r={r}, gamma={g}',flush=True)
def saveplot(fig,p,name,c):
    fig.tight_layout(); fig.savefig(p/(name+'.pdf'),dpi=c['dpi']); fig.savefig(p/(name+'.png'),dpi=c['dpi']); plt.close(fig)
def table(df,p,name,caption,cols):
    labels={'method':'Method','updates':'Updates','seconds':'Time (s)','error':'Rel. error','gap':'Excess error','rss_mib':'RSS (MiB)','iterations':'Iter.','eta':'Normalized residual','rho':'Sparsity','reduction_pct':'Reduction (%)','F':'Squared error','rank':'Rank','gamma':'Budget','frames':'Frames','size':'Width'}
    t=df[cols].rename(columns=labels).to_latex(index=False,float_format=lambda x:f'{x:.4g}',escape=True)
    (p/(name+'.tex')).write_text('\\begin{table*}[!t]\n\\centering\\scriptsize\n\\caption{'+caption+'}\\label{tab:'+name+'}\n'+t+'\\end{table*}\n')
def summary(d,group):
    numeric=[x for x in ['seconds','rss_mib','arrays_mib','iterations','eta','F','rho','delta','error','gap','converged'] if x in d]; return d.groupby(group,sort=False)[numeric].median().reset_index()
def lineplot(d,x,y,p,name,c,log=False):
    fig,ax=plt.subplots(figsize=(min(c['figure_width'],3.5),2.8))
    for m,g in d.groupby('method',sort=False):
        i=VARIANTS.index(m) if m in VARIANTS else 2*METHODS.index(m); g=g.sort_values(x); ax.plot(g[x],g[y],color=f'C{i//2}',marker=['o','s','^','D','v','x'][i//2],linestyle='-' if i%2==0 else '--',label=m,markersize=3)
    ax.set(xlabel={'elapsed':'Cumulative time (s)','iteration':'Iteration','updates':'Updates','size':'Frame width (pixels)','gamma':'Sparsity ratio','rank':'Rank','frames':'Frames'}.get(x,x),ylabel={'eta':'Normalized squared residual','seconds':'Time (s)','rss_mib':'Sampled process RSS (MiB)','error':'Relative approximation error','delta':'Residual change','step_time':'Iteration time (s)'}.get(y,y))
    if log and (d[y]>0).all(): ax.set_yscale('log')
    ax.legend(ncol=3,fontsize=6,loc='best'); ax.grid(alpha=.2); saveplot(fig,p,name,c)
def barplot(d,y,p,name,c):
    fig,ax=plt.subplots(figsize=(c['figure_width'],2.6)); ax.bar(d.method,d[y],color=[f'C{VARIANTS.index(m)//2}' for m in d.method]); ax.tick_params(axis='x',rotation=40); ax.set_ylabel({'seconds':'Time (s)','rss_mib':'Sampled process RSS (MiB)','eta':'Normalized squared residual'}.get(y,y)); ax.grid(axis='y',alpha=.2); saveplot(fig,p,name,c)
def motion_figure(z,j,methods,p,c):
    # Controlled hard/soft comparison of the same low-rank method where available.
    selected=[m for m in ['SVD-H','SVD-S'] if m in methods] or methods[:2]
    fig,axes=plt.subplots(len(selected),4,figsize=(7.16,2.0*len(selected)),squeeze=False)
    for i,m in enumerate(selected):
        a=z['A'][j]; sp=z[m+'_S'][j]; mask,boxes=detect(sp,*options(c))
        for ax,im,title,lim in zip(axes[i,:3],[a,abs(sp),mask],['Input A',r'$|S|$','Motion mask'],[1,.3,1]):
            ax.imshow(im,cmap='gray',vmin=0,vmax=lim,interpolation='none');ax.set_title(title,fontsize=9);ax.axis('off')
        draw(axes[i,3],a,boxes);axes[i,3].set_title(f'{m}: {len(boxes)} regions',fontsize=9)
    saveplot(fig,p,f"motion_frame_{int(z['frames'][j]):04d}",c)
def export(exp,p,c):
    plt.rcParams.update({'font.family':'serif','font.size':c['font_size'],'lines.linewidth':c['line_width']})
    d=pd.read_csv(p/'results.csv'); d.groupby([k for k in ['method','updates','rank','gamma','frames','size','study'] if k in d],sort=False)['seconds'].agg(['count','median','min','max','std']).reset_index().to_csv(p/'timing_statistics.csv',index=False); h=pd.read_csv(p/'history.csv') if (p/'history.csv').exists() else None
    if exp==1:
        s=summary(d,['method','updates']); s.to_csv(p/'summary.csv',index=False); table(s[s.updates==s.updates.max()],p,'table_lowrank','Low-rank approximation after the prescribed number of updates (medians).',['method','updates','seconds','error','gap','rss_mib'])
        for y in ['seconds','error','rss_mib']: lineplot(s,'updates',y,p,'lowrank_'+y,c)
    elif exp==2:
        s=summary(d,['method']); s=s.set_index('method').reindex([x for x in VARIANTS if x in set(s.method)]).reset_index(); ref=s.loc[s.method=='SVD-H','seconds']; s['reduction_pct']=100*(1-s.seconds/ref.iloc[0]) if len(ref) else np.nan; s.to_csv(p/'summary.csv',index=False)
        table(s,p,'table_performance','Overall GoDec performance (medians; RSS in MiB).',['method','seconds','reduction_pct','rss_mib','iterations','eta','F','rho'])
        if c['frames']==500 and c['size']==256 and c['iterations']==2 and c['repetitions']==1 and c['fixed']: table(s,p,'table_full_performance','Full-resolution GoDec comparison (one run, two updates).',['method','seconds','reduction_pct','rss_mib','iterations','eta','rho'])
        for y in ['seconds','rss_mib','iterations','eta']: barplot(s,y,p,'performance_'+y,c)
        fig,ax=plt.subplots(figsize=(c['figure_width'],3)); ax.scatter(s.seconds,s.eta); [ax.annotate(m,(x,y),fontsize=7) for m,x,y in zip(s.method,s.seconds,s.eta)]; ax.set(xlabel='Time (s)',ylabel='Normalized squared residual'); saveplot(fig,p,'pareto',c)
    elif exp==3:
        a=h[h.rep==1]
        for x,y,n in [('iteration','eta','convergence_iterations'),('elapsed','eta','convergence_time'),('iteration','delta','residual_change'),('iteration','step_time','iteration_time')]: lineplot(a.dropna(subset=[y]),x,y,p,n,c,log=y in ('eta','delta'))
    elif exp in (4,5):
        x='rank' if exp==4 else 'gamma'; s=summary(d[d.study=='one'],['method',x]); s.to_csv(p/'summary.csv',index=False); table(s,p,'table_'+NAMES[exp-1],NAMES[exp-1].capitalize()+' sensitivity (medians).',['method',x,'seconds','eta','rho'])
        for y in ['eta','seconds','rss_mib']: lineplot(s,x,y,p,NAMES[exp-1]+'_'+y,c)
        if exp==5 and (d.study=='joint').any():
            g=summary(d[d.study=='joint'],['method','rank','gamma']); g.to_csv(p/'joint_summary.csv',index=False)
            for m,z in g.groupby('method'):
                v=z.pivot(index='gamma',columns='rank',values='eta'); fig,ax=plt.subplots(figsize=(3.5,2.8)); im=ax.imshow(v,aspect='auto',origin='lower',vmin=g.eta.min(),vmax=g.eta.max()); ax.set_xticks(range(len(v.columns)),v.columns); ax.set_yticks(range(len(v.index)),v.index); ax.set(xlabel='Rank',ylabel='Sparsity ratio',title=m); fig.colorbar(im,ax=ax,label='eta'); saveplot(fig,p,'heatmap_'+m,c)
    elif exp==6:
        s=summary(d,['method','study','frames','size']); s.to_csv(p/'summary.csv',index=False); table(s,p,'table_scalability','Scalability results (medians).',['method','frames','size','seconds','rss_mib','eta'])
        for study,x in [('frames','frames'),('resolution','size')]:
            for y in ['seconds','rss_mib']: lineplot(s[s.study==study],x,y,p,'scalability_'+study+'_'+y,c)
    elif exp==7:
        z=np.load(p/'samples.npz'); methods=[x for x in VARIANTS if x+'_L' in z]
        def make_block(method_subset, frame_index, frame_number, block_name, block_title):
            fig,axes=plt.subplots(3,len(method_subset)+1,figsize=(max(7.16,(len(method_subset)+1)*1.08),3.9),squeeze=False)
            [a.axis('off') for a in axes.ravel()]
            axes[0,0].imshow(z['A'][frame_index],cmap='gray',vmin=0,vmax=1)
            axes[0,0].set_title('Input',fontsize=8)
            axes[1,0].text(.5,.5,'|S|',ha='center',va='center',fontsize=12)
            axes[2,0].text(.5,.5,'|N|',ha='center',va='center',fontsize=12)
            for i,m in enumerate(method_subset,1):
                for row,k in enumerate(['L','S','N']):
                    axes[row,i].imshow(z[m+'_'+k][frame_index] if k=='L' else np.abs(z[m+'_'+k][frame_index]),cmap='gray',vmin=0,vmax=1 if k=='L' else .3,interpolation='none')
                axes[0,i].set_title(m,fontsize=8)
            fig.suptitle(f'{block_title} (frame {int(frame_number)})',fontsize=10)
            fig.tight_layout(rect=(0,0,1,0.94))
            fig.savefig(p/f'{block_name}_frame_{int(frame_number):04d}.pdf',dpi=c['dpi'])
            fig.savefig(p/f'{block_name}_frame_{int(frame_number):04d}.png',dpi=c['dpi'])
            plt.close(fig)
        hard=[m for m in methods if m.endswith('-H')]
        soft=[m for m in methods if m.endswith('-S')]
        for j,frame in enumerate(z['frames']):
            make_block(hard,j,frame,'quality_hard','Hard thresholding variants')
            make_block(soft,j,frame,'quality_soft','Soft thresholding variants')
            motion_figure(z,j,methods,p,c)
        mid=int(z['frames'][len(z['frames'])//2])
        shutil.copy2(p/f'quality_hard_frame_{mid:04d}.pdf',p/'quality_hard.pdf')
        shutil.copy2(p/f'quality_hard_frame_{mid:04d}.png',p/'quality_hard.png')
        shutil.copy2(p/f'quality_soft_frame_{mid:04d}.pdf',p/'quality_soft.pdf')
        shutil.copy2(p/f'quality_soft_frame_{mid:04d}.png',p/'quality_soft.png')
        for suffix in ['pdf','png']: shutil.copy2(p/f'motion_frame_{mid:04d}.{suffix}',p/f'motion_main.{suffix}')
        records=[]; masks={}
        for j,frame in enumerate(z['frames']):
            for m in methods:
                mask,boxes=detect(z[m+'_S'][j],*options(c))
                records.append(dict(method=m,frame=int(frame),regions=len(boxes),mask_pixels=int(mask.sum()),boxes=json.dumps(boxes)))
                masks[f'{m}_{int(frame):04d}']=mask
        pd.DataFrame(records).to_csv(p/'motion_regions.csv',index=False)
        np.savez_compressed(p/'motion_masks.npz',**masks)
        (p/'motion_settings.json').write_text(json.dumps(dict(zip(DEFAULTS,options(c))),indent=2))
        z.close()
        s=summary(d,['method']); s.to_csv(p/'summary.csv',index=False); table(s,p,'table_quality','Residual and sparsity on the real video; no ground-truth quality scores.',['method','eta','rho'])
    with pd.ExcelWriter(p/'results.xlsx',engine='openpyxl') as workbook:
        for file in ['results.csv','summary.csv','history.csv','timing_statistics.csv','joint_summary.csv']:
            if (p/file).exists(): pd.read_csv(p/file).to_excel(workbook,sheet_name=Path(file).stem,index=False)
    (p/'outputs.txt').write_text('\n'.join(x.name for x in sorted(p.glob('*.pdf')))+ '\n'+'\n'.join(x.name for x in sorted(p.glob('*.tex'))))
def run(exp,c,video,out):
    p=Path(out)/f'experiment{exp:02d}_{NAMES[exp-1]}'; p.mkdir(parents=True,exist_ok=True)
    cpu=platform.processor() or 'unknown'
    if Path('/proc/cpuinfo').exists(): cpu=next((x.split(':',1)[1].strip() for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('model name')),cpu)
    (p/'metadata.json').write_text(json.dumps(dict(config=c,video=Path(video).name,sha256=hashlib.sha256(Path(video).read_bytes()).hexdigest(),python=sys.version,numpy=np.__version__,scipy=scipy.__version__,opencv=cv2.__version__,system=platform.platform(),cpu=cpu,blas=threadpool_info()),indent=2,default=str)); rows=[]; hist=[]
    event(stage='start',total=total_units(exp,c),completed=0)
    A,fps=load_video(video,c['frames'],c['size']); r=c['rank']; g=c['gamma']
    if exp==1:
        opt,_=lowrank(A,r,'SVD',np.random.default_rng(c['seed'])); den=np.vdot(A,A); optimum=np.vdot(A-opt,A-opt); del opt
        for rep in range(c['repetitions']):
            for m in METHODS:
                rng=np.random.default_rng(c['seed']+rep); Y=None; elapsed=0
                event(stage='running',method=m,rep=rep+1,repetitions=c['repetitions'],iteration=0,maximum=c['lowrank_updates'],completed=len(rows))
                for k in range(1,c['lowrank_updates']+1):
                    with RSS() as rss:
                        t=time.perf_counter(); L,Y=lowrank(A,r,m,rng,Y,**params(c)); elapsed+=time.perf_counter()-t
                    e=np.vdot(A-L,A-L); rows.append(dict(method=m,rep=rep+1,updates=k,seconds=elapsed,error=np.sqrt(e/den),gap=(e-optimum)/den,rss_mib=rss.mib)); del L
                    checkpoint(p,rows,hist); event(stage='iteration',method=m,iteration=k,maximum=c['lowrank_updates'],rss=rss.mib); event(stage='unit',completed=len(rows),method=m)
    elif exp in (2,3): runs(A,c,r,g,rows,hist,p=p)
    elif exp==4:
        for rr in c['rank_values']: runs(A,c,rr,g,rows,hist,{'study':'one'},p=p)
    elif exp==5:
        for gg in c['gamma_values']: runs(A,c,r,gg,rows,hist,{'study':'one'},p=p)
        if c['joint_grid']:
            for rr in c['rank_values']:
                for gg in c['gamma_values']: runs(A,c,rr,gg,rows,hist,{'study':'joint'},p=p)
    elif exp==6:
        del A
        for study,values in [('frames',c['frame_values']),('resolution',c['size_values'])]:
            for value in values:
                a,_=load_video(video,value if study=='frames' else c['frames'],value if study=='resolution' else c['size']); runs(a,c,r,g,rows,hist,{'study':study},p=p); del a
    elif exp==7:
        frames=np.array([f for f in c['quality_frames'] if 1<=f<=A.shape[1]],int); frames=frames if len(frames) else np.array([1]); sz=c['size']; samples={'frames':frames,'A':A[:,frames-1].T.reshape(-1,sz,sz)}
        def keep(m,L,S,N):
            for k,v in [('L',L),('S',S),('N',N)]:
                samples[m+'_'+k]=v[:,frames-1].T.reshape(-1,sz,sz)
                if c['save_videos']:
                    w=cv2.VideoWriter(str(p/f'{m}_{k}.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(sz,sz),False)
                    if not w.isOpened(): raise RuntimeError('VideoWriter failed')
                    for j in range(v.shape[1]): w.write(np.uint8(np.clip(v[:,j] if k=='L' else abs(v[:,j])/.3,0,1).reshape(sz,sz)*255))
                    w.release()
            if c['save_videos']:
                w=cv2.VideoWriter(str(p/f'{m}_motion.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(sz,sz),True)
                if not w.isOpened(): raise RuntimeError('Motion VideoWriter failed')
                try:
                    for j in range(A.shape[1]):
                        _,boxes=detect(S[:,j].reshape(sz,sz),*options(c)); w.write(annotated(A[:,j].reshape(sz,sz),boxes))
                finally: w.release()
        runs(A,c,r,g,rows,hist,keep=keep,p=p); np.savez_compressed(p/'samples.npz',**samples)
    d=pd.DataFrame(rows); d.to_csv(p/'results.csv',index=False)
    if hist: pd.DataFrame(hist).to_csv(p/'history.csv',index=False)
    savemat(p/'results.mat',{'results':{k:np.asarray(v.tolist(),dtype=object) if v.dtype=='object' else v.to_numpy() for k,v in d.items()}})
    event(stage='exporting',completed=total_units(exp,c)); export(exp,p,c)
    for f in p.glob('partial_*.csv'): f.unlink()
    print(f'Completed experiment {exp}: {p}',flush=True)
def main():
    a=argparse.ArgumentParser(); a.add_argument('--config',default=None); a.add_argument('--video',default=str(ROOT/'video.mp4')); a.add_argument('--out',default=str(ROOT/'results')); a.add_argument('--experiment',default='all'); a.add_argument('--export-only',action='store_true'); args=a.parse_args(); base=json.loads(Path(args.config or ROOT/'pilot.json').read_text())
    with threadpool_limits(limits=base['threads']):
        for e in range(1,8) if args.experiment=='all' else [int(x) for x in args.experiment.split(',')]:
            c=json.loads((ROOT/'paper_quality.json').read_text()) if e==7 and args.config is None else base
            if args.export_only:
                p=Path(args.out)/f'experiment{e:02d}_{NAMES[e-1]}'
                if e==7:
                    settings=p/'motion_settings.json'; previous=json.loads(settings.read_text()) if settings.exists() else DEFAULTS
                    if previous!=dict(zip(DEFAULTS,options(c))):
                        for f in p.glob('*_motion.mp4'): f.unlink() # cannot regenerate exact full video from sampled arrays
                event(stage='exporting'); export(e,p,c)
                meta=json.loads((p/'metadata.json').read_text());meta['config']=c;(p/'metadata.json').write_text(json.dumps(meta,indent=2))
            else:
                dest=Path(args.out); dest.mkdir(parents=True,exist_ok=True)
                tmp=Path(tempfile.mkdtemp(prefix='partial_',dir=dest))
                run(e,c,args.video,tmp)
                name=f'experiment{e:02d}_{NAMES[e-1]}'; target=dest/name
                if target.exists(): shutil.rmtree(target)
                shutil.move(str(tmp/name),str(target)); tmp.rmdir()
if __name__=='__main__': main()
