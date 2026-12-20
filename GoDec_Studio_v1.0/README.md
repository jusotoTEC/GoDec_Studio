# GoDec Benchmark Studio 1.0 — Python

Standalone scientific desktop application for *Computational Strategies for GoDec: A Benchmark on Video Background Subtraction*. No MATLAB, browser or Qt installation is required. The GUI uses Tkinter/ttk and Matplotlib; the engine uses NumPy/SciPy, OpenCV, pandas, psutil and threadpoolctl. Excel export uses openpyxl.

## Launch from Spyder on Windows

Extract the entire ZIP archive into a new folder. Open `RUN_IN_SPYDER.py` in Spyder and press F5. If prompted in the Spyder console, type Y and press Enter. The launcher uses the dedicated environment described below.

## Windows installation

1. Extract the entire ZIP to a normal writable folder (do not run from inside the ZIP).
2. Install 64-bit Python 3.11–3.13 from python.org, including Tcl/Tk and the Python launcher. Internet access is needed to install packages.
3. Double-click run_app.bat. Type Y and press Enter when prompted to install dependencies. The dedicated environment is stored at %LOCALAPPDATA%\GoDec_Benchmark_Studio\v1.0\venv.
4. Use run_app.bat for subsequent launches. To verify or repair packages, use install.bat. When main.py runs in Spyder without a required module, it opens the same launcher in a separate console. This does not change Spyder's Python environment.

On Linux/macOS, create a virtual environment, install requirements, and execute `python main.py`. Linux may require the distribution's `python3-tk` package. Spyder/VS Code can also run `main.py` using the environment containing the dependencies.

## Reproduce the paper

The application opens the supplied measured results. In **General Settings**, select the included `video.mp4` and apply **Pilot (paper)**. Use the individual experiment pages or **Batch Experiments** to run experiments 01–07. Each run creates a dated directory under `runs`, leaving the supplied paper data intact. The app runs computations in an independent Python subprocess; the GUI stays available. Stop cancels the current process; finished experiment folders remain, but an interrupted individual experiment must be rerun. The log and monitor report current iterations and completed variants/repetitions; automatic within-experiment resume is not implemented.

The pilot uses 64 × 64, 60 frames, 15 maximum updates, 3 repetitions, seeds 42–44, rank 5, sparsity ratio 0.05, tolerance 1e-8 and two BLAS threads. Separate rank/sparsity/scalability sweeps use the settings in `pilot.json`. The original-size check uses 256 × 256, 500 frames, two fixed updates and one repetition (`full_quick.json`). Select **Full video — 2 updates**, apply it, and run only experiment 02 to reproduce the full-size paper table. **Full video — extended** (`config.json`) permits 100 updates, 5 repetitions and larger sweeps. This extended protocol was not run; dense full-size calculations can consume several GiB and take substantial time. Use a 64-bit environment and sufficient RAM.

## Experiment outputs and the paper

| Page | Files included in Results and Discussion |
|---|---|
| 01 Low-Rank Approximation | `table_lowrank.tex` |
| 02 Overall Performance | `table_performance.tex`, `table_full_performance.tex` (full-video profile) |
| 03 Convergence Analysis | `convergence_iterations.pdf`, `convergence_time.pdf` |
| 04 Rank Sensitivity | `rank_eta.pdf` |
| 05 Sparsity Sensitivity | `sparsity_eta.pdf` |
| 06 Computational Scalability | `scalability_frames_seconds.pdf`, `scalability_resolution_seconds.pdf` |
| 07 Separation Quality | `quality_hard.pdf`, `quality_soft.pdf`, `motion_main.pdf` |

**Paper Results** links every item to its generating experiment and profile. **Run Experiment** executes the numerical routines; **Load Results** selects an experiment folder; **Regenerate Tables and Figures** copies the selected data into a new run folder and regenerates publication files using the current publication style, without rerunning methods. Publication figures display the exact PNG companion of the PDF; the Interactive data tab draws numerical curves/bars from CSV with Matplotlib zoom and export. Advanced settings allow selecting variants and changing method parameters. Experiment 01 always tests all six low-rank strategies. Experiment 07 saves exact sampled arrays and, with Save component videos enabled, MP4 visualizations; the viewer compares the four components and plays the encoded videos. No ground-truth data were supplied.

**Export to Paper** checks the video checksum and study parameters, backs up the previous corresponding result folder, and copies the generated artifacts to `paper/paper_results` or `paper/full_video_results`. Custom protocols cannot silently replace the article inputs. After exporting all desired results, run `python update_paper.py` in the project root; it regenerates numerical statements and protocol from the CSVs and metadata. Check the scientific discussion manually (especially mixed hardware environments) before compiling. In the `paper` directory run `pdflatex main.tex` twice, or upload the paper-only ZIP to Overleaf. The abstract and conclusions are included; review them after changing the experimental results. All paper text and tables are inline in `paper/main.tex` (no input/include).

Command-line equivalents:

```shell
python benchmark.py --config pilot.json --video video.mp4 --out my_pilot --experiment 1,2,3,4,5,6
python benchmark.py --config paper_quality.json --video video.mp4 --out my_pilot --experiment 7
python benchmark.py --config full_quick.json --video video.mp4 --out my_full --experiment 2
python benchmark.py --config pilot.json --out my_pilot --experiment 3 --export-only
python -m unittest -v test_algorithms
```

## Files and measurement caveats

- `algorithms.py`: six low-rank methods, two thresholding strategies, FP pseudoinverse, general GoDec function. For direct calls: `godec(A, r, c, 'rSVD', 'H', iterations=100, seed=42)` returns `L,S,N,history`, where `c` is the integer cardinality budget.
- `benchmark.py`: seven experiments, data loading, memory sampling, figures and tables; `app.py` / `main.py`: desktop application.
- `metadata.json`: actual environment and configuration; `results.csv`, `history.csv`, `summary.csv` (where applicable), `timing_statistics.csv`: raw data and summaries. `results.mat` and `results.xlsx` support additional analysis. `samples.npz` holds exact sampled frames in experiment 07. `outputs.txt` lists publication outputs. Figures are exported as vector PDF and PNG; EPS/SVG can be saved from interactive Matplotlib plots.
- Runtime and RSS depend on hardware, software and process state. RSS is sampled at approximately 5 ms and includes process/runtime allocations; it is not a precise algorithm-only memory measurement. The 15-update pilot and two-update full check are finite-budget preliminary results, not convergence rankings. The paper does not report ground-truth segmentation scores.
- Tests: numerical unit tests and actual seven-experiment pilot and full-resolution check were executed in Linux. Tkinter startup and subprocess operation were tested on Linux with a virtual display. Windows-specific installation and execution must still be verified on the target PC. PySide6 was unavailable in the execution environment, so the tested Tkinter implementation was used instead.

## Execution monitor and motion localization

- The monitor displays actual completed work units, current variant/repetition/update, normalized squared residual, sampled RSS and elapsed time. The remaining-time estimate is based on average completed-unit time and is unreliable for heterogeneous jobs; it excludes unpredictable export costs. Progress is per experiment; in batch mode the completed experiment count is tracked separately. A 100% numerical progress bar does not mean the export is complete. Completion, failure and cancellation have distinct status messages; the optional notification opens a summary and rings the system bell. Live convergence opens a separate plot of the current GoDec run.
- Completed work units are checkpointed as `partial_results.csv` and `partial_history.csv` in `partial_*` subfolders. Cancelling retains completed experiments and partial CSVs. Automatic resume within an interrupted experiment is not implemented; rerun it to obtain a complete result folder. The previous measured timings are preserved; live instrumentation is new and may affect wall-clock/RSS comparisons slightly.
- Experiment 07: use **Motion detection…** to select a method and sampled frame, tune the threshold, minimum connected area, odd closing kernel size and box padding, and export the annotated figure. **Apply settings to experiment** and **Regenerate Tables and Figures** regenerate the paper-style panels from exact saved samples without a decomposition rerun. For the paper quality profile, detection parameters are threshold 0.035, area 48 pixels, closing kernel 13, and padding 4 pixels. Other profiles retain their own settings. These parameters are illustrative, not calibrated. The motion outputs are `motion_main.pdf`, `motion_frame_*.pdf/png`, `motion_masks.npz`, `motion_regions.csv` (x,y,width,height), and `motion_settings.json`.
- Rerun experiment 07 with Save component videos enabled to generate exact-array-based `*_motion.mp4` overlays. The supplied Experiment 07 includes annotated videos and exact sampled arrays; changing the motion parameters for the full video requires a rerun. Changing motion settings and regenerating figures removes stale annotated videos from the new run folder; original folders remain intact. Motion masks and boxes are candidate regions, not ground-truth detections or object identities.
- `update_paper.py` now writes only `paper/main.tex`, inlining table snippets and preserving the motion subsection while updating its counts. Use the manuscript profiles for publication exports; custom motion parameters require corresponding changes to the protocol and discussion. Figures remain separate PDFs.


## Native-resolution figures

The Pilot (paper) profile now applies `pilot.json` to experiments 01–06 and `paper_quality.json` to experiment 07. The quality profile uses 256 × 256 pixels, the first 60 frames, rank 5, gamma 0.2, up to 15 updates, three repetitions, and 600 dpi PNG output. The PDF embeds the native image samples; axes, labels and boxes are vector graphics. Detection area, kernel and padding were scaled to approximately preserve their previous relative spatial sizes. All 12 variants were recomputed; numerical benchmark outputs for experiments 01–06 and the 500-frame two-update check were retained. The Paper Results links and Export to Paper validation recognize this separate profile. The button Paper quality (256 × 256) restores the quality settings. The unified article includes the appendix and a provisional GitHub URL.
