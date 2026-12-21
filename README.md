<p align="center"><img  src="https://github.com/jusotoTEC/GoDec_Studio/blob/main/images/logo.png" e="width: 75%; height: 75%;"></p>


**Version 1.0** · Python · Instituto Tecnológico de Costa Rica

[Getting started](#getting-started) · [Numerical experiments](#numerical-experiments) · [Authors](#authors) · [Citation](#citation)

## Description

**GoDec Benchmark Studio** is a Python desktop application for comparing twelve variants of Go Decomposition (GoDec) for video background subtraction. It combines six low-rank approximation methods with two sparse updates. Users can compare execution time, memory use, and reconstruction error, then inspect how each method separates the same video frames.

Each column of the data matrix $A$ contains one vectorized grayscale frame. GoDec models the video as

$$
A = L + S + N,
$$

where $L$ represents the low-rank background, $S$ captures sparse changes associated with the foreground, and $N$ is the residual.

![GoDec Benchmark Studio desktop interface showing the experiment controls and results](images/app_interface.png)

### Key features

- Run individual experiments or compare multiple variants in a batch.
- Monitor the normalized squared residual against iteration count and elapsed time.
- Vary rank, sparsity, frame count, and spatial resolution.
- Inspect the input, background, sparse component, and residual side by side.
- Adjust motion detection settings and display candidate regions on the original frame.
- Regenerate LaTeX tables and PDF figures from saved results without repeating the numerical computations.

### Computational strategies

Each row defines two variants. The suffix **H** denotes hard thresholding, and **S** denotes soft thresholding.

| Low-rank update | Hard | Soft |
|---|---|---|
| Truncated singular value decomposition | SVD-H | SVD-S |
| Randomized singular value decomposition | rSVD-H | rSVD-S |
| Bilateral random projection | BRP-H | BRP-S |
| Minimum-norm least squares | LS-H | LS-S |
| Fast pseudoinverse approximation | FP-H | FP-S |
| QR-based factor updates | QR-H | QR-S |

Hard thresholding keeps the entries with the largest absolute values. Soft thresholding also shrinks the retained magnitudes. The experiments select the soft threshold adaptively from the prescribed sparsity budget.

### Related scientific paper

Pablo Soto-Quiros, Samuel Valverde-Sanchez, and Luis Alberto Chavarria-Zamora. *Computational Strategies for GoDec: A Benchmark on Video Background Subtraction.*

The study compares the twelve variants under a common experimental protocol. The software includes the input video, configuration files, and saved results used to generate the tables and figures.

## Getting started

### Windows and Spyder

Use 64-bit Python 3.11, 3.12, or 3.13 with Tcl/Tk. If you only have the standalone Spyder installer, install [Python for Windows](https://www.python.org/downloads/windows/) with the Python launcher and restart Spyder.

1. Download and extract the project. Open the folder containing `main.py` and `video.mp4`.
2. Open `RUN_IN_SPYDER.py` in Spyder and press **F5**.
3. If prompted in the Spyder console, type **Y** and press **Enter**. The first installation requires internet access.
4. Wait for the application window to open. The Spyder console remains busy until you close the application.

To launch without Spyder, double-click `run_app.bat`. Use `install.bat` to check or repair the dependencies. Both launchers use a dedicated Python environment under `%LOCALAPPDATA%\GoDec_Benchmark_Studio\v1.0\venv`.

### Manual installation

From the application folder, run the following commands in Windows PowerShell.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On Linux or macOS, use a Python installation with Tk support.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

## Numerical experiments

For a first comparison, open **General Settings**, select `video.mp4`, choose **Pilot (paper)**, and click **Apply to all experiments**. Open **02 Overall Performance** and click **Run Experiment**. Compare SVD-H and rSVD-H in the resulting table to see how runtime changes at similar residual values.

| Experiment | Question | Main output |
|---|---|---|
| 01 · Low-rank approximation | How closely does each update approximate truncated SVD? | `table_lowrank.tex` |
| 02 · Overall performance | How do the twelve variants compare in time, memory, and error? | `table_performance.tex`, `table_full_performance.tex` |
| 03 · Convergence analysis | How does the residual evolve over iterations and time? | `convergence_iterations.pdf`, `convergence_time.pdf` |
| 04 · Rank sensitivity | How does the prescribed rank affect the residual? | `rank_eta.pdf` |
| 05 · Sparsity sensitivity | How does the sparsity budget affect the residual? | `sparsity_eta.pdf` |
| 06 · Computational scalability | How does runtime change with video length and resolution? | `scalability_frames_seconds.pdf`, `scalability_resolution_seconds.pdf` |
| 07 · Separation quality | Which image regions appear in the sparse component? | `quality_hard.pdf`, `quality_soft.pdf`, `motion_main.pdf` |

### Reproducing the experiments

| Configuration | Frames | Resolution | Sparsity ratio | GoDec updates | Repetitions |
|---|---:|---:|---:|---:|---:|
| Main comparison · `pilot.json` | 60 | 64 × 64 | 0.05 | Up to 15 | 3 |
| Full video · `full_quick.json` | 500 | 256 × 256 | 0.05 | 2 fixed | 1 |
| Visual comparison · `paper_quality.json` | 60 | 256 × 256 | 0.20 | Up to 15 | 3 |

The main comparison uses rank 5 and seeds 42, 43, and 44. Experiment 01 uses three successive low-rank updates. Experiments 04–06 vary the parameters under study. The **Pilot (paper)** profile automatically selects the visual configuration for experiment 07.

To generate the full-video table, select **Full video — 2 updates**, apply the profile, and run experiment 02. The extended profile can require several GiB of memory.

### Command-line examples

Run these commands with the project environment activated. Each example writes to a separate directory.

```bash
python benchmark.py --config pilot.json --experiment 2 --out runs/pilot
python benchmark.py --config full_quick.json --experiment 2 --out runs/full
python benchmark.py --config paper_quality.json --experiment 7 --out runs/quality
```

### Interpreting results

The desktop application saves new runs under `runs/` by default. Open **Paper Results** to inspect the supplied outputs. Use **Regenerate Tables and Figures** to change the presentation of a saved run.

Reported memory is sampled process RSS, which includes the Python runtime. The supplied video has no reference foreground masks or annotated bounding boxes. A low reconstruction residual alone cannot establish foreground accuracy, and a detected region may contain several people or only part of one person.

## Authors

The authors are affiliated with the Instituto Tecnológico de Costa Rica, Cartago, Costa Rica.

- **Pablo Soto-Quiros** · School of Mathematics and School of Computer Engineering · [jusoto@tec.ac.cr](mailto:jusoto@tec.ac.cr)
- **Samuel Valverde-Sanchez** · School of Mathematics · [savalverde@tec.ac.cr](mailto:savalverde@tec.ac.cr)
- **Luis Alberto Chavarria-Zamora** · School of Computer Engineering · [lachavarria@tec.ac.cr](mailto:lachavarria@tec.ac.cr)

## Version History

### Version 1.0 · December 2026

The initial release includes twelve GoDec variants, seven numerical experiments, a desktop interface, a command-line runner, and tools for generating tables, figures, and motion overlays.

## Citation

If you use GoDec Benchmark Studio in your research, please cite the software.

```bibtex
@manual{soto2026godecstudio,
  author       = {Soto-Quiros, Pablo and Valverde-Sanchez, Samuel
                  and Chavarria-Zamora, Luis Alberto},
  title        = {{GoDec Benchmark Studio}, Version 1.0},
  organization = {Instituto Tecnológico de Costa Rica},
  address      = {Cartago, Costa Rica},
  year         = {2026}
}
```

To cite the accompanying manuscript, use the following entry.

```bibtex
@unpublished{soto2026godecbenchmark,
  author = {Soto-Quiros, Pablo and Valverde-Sanchez, Samuel
            and Chavarria-Zamora, Luis Alberto},
  title  = {Computational Strategies for {GoDec}: A Benchmark
            on Video Background Subtraction},
  note   = {Research manuscript, Instituto Tecnológico de Costa Rica},
  year   = {2026}
}
```

## Acknowledgments

The Office of the Vice Rector for Research and Extension at the Instituto Tecnológico de Costa Rica supported this work through research project 5402-1440-5601.

The sample sequence was prepared from [video footage by G. Ege](https://www.youtube.com/watch?v=hOoLpJXrD0Q) showing pedestrians in a public space.
