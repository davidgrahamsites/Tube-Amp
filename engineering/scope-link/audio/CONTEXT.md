# Headphone audio generator

## Inputs

An explicit built-in headphone device, the chosen waveform, frequency,
digital level and applicable pulse or sweep parameters.

## Process

HeadphoneDevice verifies the output route. ToneOutput binds that route with
Core Audio and passes a prepared ToneSignal to the audio callback. ToneSignal
owns sample generation. The callback allocates no memory and makes no
device enumeration calls.

## Outputs

A left-channel signal at the built-in headphone jack while output is enabled.
The right channel is silent. The app records no audio files automatically.

## Human check

With a suitable load and the amplifier disconnected, verify a 1 kHz sine
on the intended cable, measure its RMS voltage under load, and confirm
removing the plug stops output.
