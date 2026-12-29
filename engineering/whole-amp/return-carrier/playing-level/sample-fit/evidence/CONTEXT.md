# Sample fit results
The T05 reviewer owns these numerical records. Inputs are measured Mable amplitudes and the retained K design. Generate the calculations in the [parent module](../CONTEXT.md). Keep simulated cases separate from bench measurements. Check the worst response and filter range against the readable report.

## Read the files
fit.json holds the voltage fits and level residuals. travel.json holds the 24 fit checks. Each ac file has a 24-sweep family. Names follow the [trial list](../recipes.py). Each initial strong-signal case has a record per load. The edge files hold the 20 kHz adjustments. The playing files hold the final 1 kHz comparison. The 743 pF trial has one complete pulse record and one stopped run. The 744 pF trials use the low secondary reference and 10 ns maximum steps. The summary binds their inputs. Read the [engineering report](../index.html) before using any value.
