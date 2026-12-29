# FB-344 numerical record

Owner: whole-amp simulation. This folder contains reproducible run products.

## Inputs
Use the hashes in [summary.json](summary.json). Input paths are relative to engineering/whole-amp. The [run contract](../CONTEXT.md) owns the limits.

## Process
Rebuild with tools/run_checks.py from the parent module. Retain one current result. Read the input hashes before comparing revisions. This run replays the old SPICE CSV files and computes an independent ideal linear filter. It does not rerun the TI model.

## Outputs
Open [the guide](../index.html) first. The [alias comparison](alias.svg) uses the recorded lines. [traces.npz](traces.npz) contains NumPy arrays. Read without pickle.

- alias_input_with_margins uses 192,000 samples/s with 512 extra samples per end. fir_coeff is the 257-tap low-pass. alias_filtered_48k starts after filter delay and left margin.
- filter_input_V, filter_h and filter_output_V use 192,000 samples/s. The impulse starts at index zero and includes 2 s of decay. The response contains the full linear convolution. Voltage arrays are AC deviations.
- wet_input, wet_taps, wet_only and dry_plus_wet use 24,000 samples/s. They use arbitrary test amplitudes and synthetic taps. No physical spring response is present.

## Human check
Match the archived power on the same interval before using the harmonic comparison. Check the 10 kHz coarse and fine filter errors. Confirm that the clipped wet example has a nonzero residual and that the input hashes still match.
