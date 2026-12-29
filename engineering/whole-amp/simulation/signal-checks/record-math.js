// Pure capture arithmetic. A plan has no information about actual filtering or calibration.
function planRecord(rate, samples, tone, harmonic) {
  if (![rate,samples,tone,harmonic].every(v => Number.isFinite(v) && v > 0) ||
      !Number.isSafeInteger(samples) || samples < 2 || !Number.isSafeInteger(harmonic) ||
      !Number.isSafeInteger(Math.ceil(tone * harmonic)) || rate > Number.MAX_SAFE_INTEGER) return null;
  const edge = rate/2;
  const duration = samples/rate;
  const cycles = duration*tone;
  const top = harmonic*tone;
  const alias = Math.abs(top - rate*Math.round(top/rate));
  if (![edge,duration,cycles,top,alias].every(Number.isFinite) || cycles >= 2**40 || cycles === 0) return null;
  const coherent = cycles >= 2 && Math.abs(cycles - Math.round(cycles)) < 1e-8;
  let status = "Grid fits";
  let action = "Confirm the actual clock, bandwidth and input filter. Repeat at a higher acquisition rate.";
  if (top >= edge) {
    status = "Stop";
    if (tone >= edge) action = "The fundamental reaches or exceeds half the sample rate. Increase the acquisition rate.";
    else if (top === edge) action = "This harmonic falls exactly at half the sample rate. Its amplitude depends on phase and may read zero.";
    else action = "This harmonic folds into the sampled band. Increase the acquisition rate before measuring it.";
  } else if (!coherent) {
    status = "Adjust record";
    action = "Use at least two complete cycles and an integer cycle count for the rectangular FFT check.";
  }
  return {edge,duration,cycles,top,alias,spacing:rate/samples,margin:edge-top,status,action};
}
