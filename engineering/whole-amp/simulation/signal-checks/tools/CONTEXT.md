# Signal analysis tools

Owner: whole-amp simulation. This folder owns calculations and file adapters. It does not operate the scope.

## Inputs
Use the parent [run contract](../CONTEXT.md). The replay reads only the specified saved files. For bench data, use a separate CSV exported from a verified acquisition.

## Process
signals.py handles spectra, time weights and controlled sampling. response.py handles the ideal filter and wet-path convolution. plot_alias.py draws two spectra. run_checks.py reads the project files and replaces only the named run outputs. test_signals.py checks known answers and rejected inputs.

Use check_capture.py only on calibrated, undistorted-by-acquisition samples with uniform time in seconds and voltage in volts. First confirm the actual steady tone, probe ratio, time calibration, unclipped range, filter rejection, channel loading and record length. Retain the raw data. Do not convert a Screen image or Fast CH1 code file with guessed scales.

1. Supply a CSV with the exact header `time_s,signal_V` and one row per sample. Include at least two whole cycles. Exclude the duplicate endpoint. Use enough timestamp digits to preserve sample spacing.
2. For an already approved simultaneous measurement, use `time_s,input_V,output_V` and add `--simultaneous` only after checking shared timing, deskew and polarity. Keep the sequential Mable readings separate.
3. Run the tool on the measured file. Replace the example values and evidence paths. Specify the usable analysis band below half the measured acquisition rate. The example assumes a coherent 1 kHz record at 96,000 samples/s.

```sh
python3 -B engineering/whole-amp/simulation/signal-checks/tools/check_capture.py record.csv \
  --fs 96000 --tone 1000 --last 10 --band 20000 \
  --calibration calibration-record.txt --filtering filter-record.txt
```

These evidence arguments identify records supplied by the operator. The tool cannot confirm their content. It checks numerical coverage and time spacing. It assumes the stated tone, source quality and setup have been verified. For incoherent data, acquire another record or use a separate documented estimator.

## Outputs
The capture tool prints JSON to standard output. It records the input hash, channel RMS levels, signed DC, line magnitudes and limited harmonic ratio. Only the paired format reports gain and output phase relative to input. Store each real result with its acquisition settings and the original CSV outside this generated simulation folder.

## Human check
Run test_signals.py. Check that the known two-channel case returns −45° and gain 2. Confirm that a single channel has no phase field and that uneven time steps, unknown sample codes and a harmonic at Nyquist are rejected.
