"""Update measured discussion for the two supplied study profiles; review before submission."""
from pathlib import Path
import json, re
import pandas as pd
ROOT=Path(__file__).resolve().parent; PAPER=ROOT/'paper'; P=PAPER/'paper_results'; F=PAPER/'full_video_results'/'experiment02_performance'
def data(i,n,filename='summary.csv'):return pd.read_csv(P/f'experiment{i:02d}_{n}'/filename)
def sci(x):
    a,b=f'{float(x):.4e}'.split('e');return f'${a}\\times10^{{{int(b)}}}$'
def num(x):return f'{float(x):.4g}'
def row(d,m):return d[d.method==m].iloc[0]
def main():
    names=['lowrank','performance','convergence','rank','sparsity','scalability','quality']; metas=[json.loads((P/f'experiment{i:02d}_{n}'/'metadata.json').read_text()) for i,n in enumerate(names,1)]; fm=json.loads((F/'metadata.json').read_text()); c=metas[0]['config']; full=fm['config']
    # Do not silently mix datasets or protocols. Timing comparisons across separately run studies are descriptive.
    check=['rank','gamma','tol','iterations','repetitions','frames','size','seed','oversampling','q_rsvd','q_brp','eps','fixed','rank_values','gamma_values','frame_values','size_values','lowrank_updates','variants','joint_grid','quality_frames']
    if any(any(m['config'][k]!=c[k] for k in check) or m['sha256']!=metas[0]['sha256'] for m in metas[:6]) or fm['sha256']!=metas[0]['sha256'] or metas[6]['sha256']!=metas[0]['sha256']:raise ValueError('Inconsistent pilot profiles or video checksum; revise the paper manually.')
    qc=metas[6]['config']; quality_ref=json.loads((ROOT/'paper_quality.json').read_text());
    if any(qc.get(k)!=v for k,v in quality_ref.items() if k not in ['font_size','line_width','figure_width','dpi','save_videos','threads']):raise ValueError('Experiment 07 does not match the manuscript quality profile.')
    a=data(1,'lowrank');a=a[a.updates==a.updates.max()];b=data(2,'performance');raw=data(2,'performance','results.csv');f=pd.read_csv(F/'summary.csv');r=data(4,'rank');g=data(5,'sparsity');s=data(6,'scalability');h=data(3,'convergence','history.csv'); h=h[h.rep==1];q=data(7,'quality','results.csv');
    v=row(b,'SVD-H');w=row(b,'rSVD-H');br=row(b,'BRP-H');qr=row(b,'QR-H');vf=row(f,'SVD-H');wf=row(f,'rSVD-H');qf=row(f,'QR-H');fast=f.loc[f.seconds.idxmin()];
    rankmin,rankmax=min(c['rank_values']),max(c['rank_values']);gmin,gmax=min(c['gamma_values']),max(c['gamma_values']);sfr=s[(s.study=='frames') & (s.method=='SVD-H')].sort_values('frames');sq=s[(s.study=='frames') & (s.method=='QR-H')].sort_values('frames');sr=s[(s.study=='resolution') & (s.method=='SVD-H')].sort_values('size');
    monotone=sum((z.sort_values('iteration').eta.diff().dropna()<=0).all() for _,z in h.groupby('method')); count=int(raw.converged.sum()); hcount=int(data(3,'convergence','results.csv').converged.sum());
    d=f'''% Generated from CSV and metadata by update_paper.py. Review scientific interpretation before submission.
\\section{{Results and Discussion}}
\\label{{sec_results}}
\\subsection{{Low-Rank Approximation Performance}}
% App: Experiment 01, Pilot (paper).
\\input{{paper_results/experiment01_lowrank/table_lowrank.tex}}
Table~\\ref{{tab:table_lowrank}} compares the six low-rank strategies on the same input matrix after {c['lowrank_updates']} successive updates. The relative approximation error is $E_L=\\|A-L\\|_{{fr}}/\\|A\\|_{{fr}}$, and the normalized excess squared error is $D_L=(\\|A-L\\|_{{fr}}^2-\\|A-L_{{\\rm SVD}}\\|_{{fr}}^2)/\\|A\\|_{{fr}}^2$. The optimal SVD reference yielded an error of {sci(row(a,'SVD').error)}, compared with {sci(row(a,'rSVD').error)} for rSVD, {sci(row(a,'BRP').error)} for BRP and {sci(row(a,'QR').error)} for QR. The respective cumulative median times for SVD and QR were {num(row(a,'SVD').seconds)} s and {num(row(a,'QR').seconds)} s. The factor-based methods reuse their factors, whereas the randomized methods generate a new sketch at each update and SVD recomputes the exact solution. These times characterize prescribed update sequences rather than equivalent convergence guarantees.

\\subsection{{Overall Performance of the GoDec Variants}}
% App: Experiment 02, Pilot (paper).
\\input{{paper_results/experiment02_performance/table_performance.tex}}
Table~\\ref{{tab:table_performance}} reports medians over {c['repetitions']} repetitions. The stopping criterion was satisfied in {count} of {len(raw)} runs; the remaining runs reached the update cap of {c['iterations']}. SVD-H required {num(v.seconds)} s and yielded a normalized squared residual of {sci(v.eta)}. The corresponding rSVD-H values were {num(w.seconds)} s and {sci(w.eta)}, representing a {w.reduction_pct:.2f}\\% runtime reduction relative to SVD-H. BRP-H yielded {sci(br.eta)} in {num(br.seconds)} s, whereas QR-H yielded {sci(qr.eta)} in {num(qr.seconds)} s. An approximate low-rank update can lead to a different alternating trajectory; a lower final residual does not contradict the optimality of each exact SVD update. The agreement between LS, FP and QR is consistent with their full-rank factor-update equivalence in exact arithmetic when the pseudoinverse is unregularized. Hard and soft thresholding solve different subproblems, so the unpenalized residual alone cannot establish foreground accuracy. Sampled process RSS includes the runtime and allocator and should not be interpreted as precise algorithmic workspace.

% App: Experiment 02, Full video -- 2 updates.
\\input{{full_video_results/experiment02_performance/table_full_performance.tex}}
The original 500-frame sequence at $256\\times256$ resolution was also processed using {full['iterations']} fixed updates and {full['repetitions']} repetition (Table~\\ref{{tab:table_full_performance}}). SVD-H required {num(vf.seconds)} s, whereas rSVD-H required {num(wf.seconds)} s (a {wf.reduction_pct:.2f}\\% reduction) and yielded a comparable residual ({sci(vf.eta)} versus {sci(wf.eta)}). QR-H required {num(qf.seconds)} s with a residual of {sci(qf.eta)}. The shortest observed runtime was {num(fast.seconds)} s ({fast.method}), but this does not establish its superiority at equal residual or at convergence. Each of the four dense matrices $A,L,S,N$ occupies 250 MiB; temporary allocations and the process itself account for additional RSS. These single-run timings are indicative rather than statistically stable estimates.

\\subsection{{Convergence Behavior}}
% App: Experiment 03, Pilot (paper).
\\begin{{figure*}}[!t]
\\centering
\\includegraphics[width=.48\\textwidth]{{paper_results/experiment03_convergence/convergence_iterations.pdf}}\\hfill
\\includegraphics[width=.48\\textwidth]{{paper_results/experiment03_convergence/convergence_time.pdf}}
\\caption{{Normalized squared residual versus iteration and elapsed time for the first repetition of the reduced-sequence experiment.}}\\label{{fig:benchmark_convergence}}
\\end{{figure*}}
Fig.~\\ref{{fig:benchmark_convergence}} shows the first-repetition histories; {monotone} of {h.method.nunique()} displayed trajectories were nonincreasing over the recorded updates. Across all repetitions of this experiment, {hcount} runs satisfied the stopping criterion. The time-based representation exposes the computational cost of obtaining a given recorded residual. These finite histories do not establish asymptotic convergence rates or the time required to reach a common target outside the observed interval.

\\subsection{{Sensitivity to Rank and Sparsity}}
% App: Experiments 04 and 05, Pilot (paper).
\\begin{{figure*}}[!t]
\\centering
\\includegraphics[width=.48\\textwidth]{{paper_results/experiment04_rank/rank_eta.pdf}}\\hfill
\\includegraphics[width=.48\\textwidth]{{paper_results/experiment05_sparsity/sparsity_eta.pdf}}
\\caption{{Median normalized squared residual under separate rank and sparsity sweeps.}}\\label{{fig:benchmark_sensitivity}}
\\end{{figure*}}
The rank sweep used $r\\in\\{{{','.join(map(str,c['rank_values']))}\\}}$ at fixed $\\gamma={c['gamma']}$, and the sparsity sweep used $\\gamma\\in\\{{{','.join(map(str,c['gamma_values']))}\\}}$ at fixed $r={c['rank']}$. In Fig.~\\ref{{fig:benchmark_sensitivity}}, the SVD-H residual changes from {sci(row(r[r['rank']==rankmin],'SVD-H').eta)} at rank {rankmin} to {sci(row(r[r['rank']==rankmax],'SVD-H').eta)} at rank {rankmax}. At the fixed rank, it changes from {sci(row(g[g.gamma==gmin],'SVD-H').eta)} at $\\gamma={gmin}$ to {sci(row(g[g.gamma==gmax],'SVD-H').eta)} at $\\gamma={gmax}$. A greater rank or sparsity budget increases representational flexibility, but this does not necessarily improve foreground separation: moving objects can enter $L$ and background structure can enter $S$. The joint grid exported by the application enables further parameter analysis.

\\subsection{{Computational Scalability}}
% App: Experiment 06, Pilot (paper).
\\begin{{figure*}}[!t]
\\centering
\\includegraphics[width=.48\\textwidth]{{paper_results/experiment06_scalability/scalability_frames_seconds.pdf}}\\hfill
\\includegraphics[width=.48\\textwidth]{{paper_results/experiment06_scalability/scalability_resolution_seconds.pdf}}
\\caption{{Median execution time as the number of frames and spatial resolution increase separately.}}\\label{{fig:benchmark_scale}}
\\end{{figure*}}
Fig.~\\ref{{fig:benchmark_scale}} considers {', '.join(map(str,c['frame_values']))} consecutive frames at $64\\times64$ and resolutions of $64\\times64$ and $128\\times128$ at 60 frames. Increasing the frame count from {int(sfr.iloc[0].frames)} to {int(sfr.iloc[-1].frames)} changed the median SVD-H runtime from {num(sfr.iloc[0].seconds)} s to {num(sfr.iloc[-1].seconds)} s, compared with {num(sq.iloc[0].seconds)} s and {num(sq.iloc[-1].seconds)} s for QR-H. For the spatial sweep, the SVD-H medians were {num(sr.iloc[0].seconds)} s and {num(sr.iloc[-1].seconds)} s. The small sweep and limited update budget do not justify fitting an asymptotic complexity model; moreover, increasing the temporal window also changes the data content.

'''
    mainfile=PAPER/'main.tex'; original=mainfile.read_text(encoding='utf-8')
    quality_start=original.index(r'\subsection{Background and Foreground Separation}'); quality_end=original.index(r'\section{Conclusions}',quality_start)
    quality=original[quality_start:quality_end]
    # Motion counts are updated from the exported exact sampled arrays.
    motion=pd.read_csv(P/'experiment07_quality'/'motion_regions.csv'); frame=qc['quality_frames'][len(qc['quality_frames'])//2]
    counts={m:int(motion.loc[(motion.method==m)&(motion.frame==frame),'regions'].iloc[0]) for m in ['SVD-H','SVD-S']}
    quality=re.sub(r'SVD-H produces \d+ retained regions and SVD-S produces \d+',f"SVD-H produces {counts['SVD-H']} retained regions and SVD-S produces {counts['SVD-S']}",quality)
    d+=quality
    d=re.sub(r'\\input\{([^}]+)\}',lambda match:(PAPER/match.group(1)).read_text(encoding='utf-8'),d)
    # Generate protocol from actual metadata; explicitly flag mixed hardware rather than claiming uniform conditions.
    env={(m['python'].split()[0],m['numpy'],m['scipy'],m['opencv'],m['cpu'],m['system'],m['config']['threads']) for m in metas+[fm]}
    if len(env)==1:
        py,npv,sp,cv,cpu,system,threads=next(iter(env));cpu=cpu.replace('_',r'\_'); envtxt=f'Experiments were executed using Python {py}, NumPy {npv}, SciPy {sp}, and OpenCV {cv} on {system.split("-")[0]} with a {cpu} processor and BLAS limited to {threads} threads.'
    else:envtxt='The experiment metadata records more than one computational environment. Timings across distinct environments should not be directly compared; consult each metadata file for hardware and software versions.'
    protocol=rf'''\section{{Experimental Protocol}}
\label{{sec_protocol}}
The supplied grayscale sequence contains 500 frames of size $256\times256$ at 25 frames per second. Frames are decoded, converted to grayscale, vectorized in row-major order and normalized to $[0,1]$. The full matrix has dimensions $65536\times500$. The preliminary study uses the first {c['frames']} consecutive frames resized to ${c['size']}\times{c['size']}$ by area interpolation, except in the scalability sweeps, the separate full-resolution check, and Experiment~07, which uses the first 60 frames at native resolution ($256\times256$). All computations use double precision.

{envtxt} The Python desktop application invokes the same numerical engine. Settings, seed values, video checksum, raw timings, histories and software versions are recorded with the outputs.

The pilot parameters are $r={c['rank']}$, $c=\lfloor{c['gamma']}mnp\rfloor$, tolerance $10^{{-8}}$ and at most {c['iterations']} updates. Experiment~07 uses the separate native-resolution quality profile with sparsity ratio $\gamma={qc['gamma']}$, keeping the same rank, update cap, and repetition count. The {c['repetitions']} repetitions use seeds {', '.join(str(c['seed']+j) for j in range(c['repetitions']))}, common starting factors for LS, FP and QR, and randomized execution order for GoDec variants. The rSVD oversampling and power-iteration parameters are {c['oversampling']} and {c['q_rsvd']}; BRP uses {c['q_brp']} power iterations, and FP uses $\varepsilon=10^{{-8}}$. BRP rescales intermediate products by a scalar without changing their spans. The rank-deficient QR case uses a numerical column-space basis; FP evaluates the regularized operator spectrally if the Gram solve is ill-conditioned. The residual change is first tested after two completed updates. The full-resolution check uses two fixed updates and a single repetition. The application also provides an extended protocol with up to 100 updates and five repetitions.

The metrics follow Table~\ref{{tab_metrics}}, except that memory is reported as sampled process resident set size (RSS, MiB), measured approximately every 5 ms; storage of $A,L,S,N$ is recorded separately. RSS includes the runtime and memory allocator and is not a direct measure of algorithmic workspace. Execution time covers the alternating updates and residual calculations, excluding video loading, plotting and export. Runtime reduction uses SVD-H as reference. Without reference backgrounds or masks, separation quality is assessed qualitatively.

'''
    start=original.index(r'\section{Experimental Protocol}');end=original.index(r'\section{Conclusions}',start);mainfile.write_text(original[:start]+protocol+d+'\n'+original[end:],encoding='utf-8')
    print('Updated unified paper/main.tex. Review abstract, conclusions and interpretation before submission.')
if __name__=='__main__':main()
