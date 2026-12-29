# Native USB transport

## Inputs

Use `ScopeUSB.h`, the arm64 libusb headers, and the active USB descriptors from the scope. The [SDS1000CM specifications](https://nubilight.nubicom.co.kr/upload/datasheet/SDS1000CM.pdf) describe rear USB Device PC remote control. The [matching user manual](https://siglent.fi/data/SDS/SDS1000_UserManual_EN.pdf) names the Back USB `Computer` setting. The [USBTMC specification](https://www.usb.org/document-library/test-measurement-class-specification) defines the transport for units that present the class interface.

## Process

`ScopeUSB.c` selects a single supported instrument by its active descriptors.
Standard USBTMC needs two bulk endpoints. Its replies must match the request
tag, length and end flag. The legacy SDS1062CM also uses F4EC:EE38. Route it
to `EasyScope.c` only with configuration 1, interface 0, DC/A1/B5 and
endpoints 84/03/86/05. The query strings map to a DSOPPV20 identity
exchange and a bitmap transfer. Verify block sequence, size and checksum.
Release the screen buffer on completion and end the session on disconnect.

Only the tested DSOPPV20 device code 00 84 and firmware 3.01.01.22 use
the [faster timing](../setup.html#refresh). Read the block header and payload
together after 8.2 ms. Retry a stale reply once with the standard exchange.
Use the standard exchange for other legacy firmware.

Only the tested identity enables [panel and waveform transfers](../setup.html#remote).
Opcode 04 sends one key and accepts a matching 72-byte payload with zero
status. Opcode 05 selects status (0) or single-channel samples (1 or 2).
Check magic, reply flag, opcode, repeated header, size and selector.
Report empty trace records separately from USB failures. A failed write
must never be repeated as part of recovery.

Use the [wire exchange](https://svn.code.sf.net/p/sdaaubckp/code/attenload/attenload.c)
and [bitmap framing](https://svn.code.sf.net/p/sdaaubckp/code/attenload/adsparse-bitmap.pl)
as references for related hardware. The [physical scope check](../setup.html#usb-observation)
defines the actual firmware and screen dimensions. The returned BMP header
sets the file size. The scope rounds its transfer size up to a four-byte boundary.

InstrumentPorts supplies one query and one send operation. Use active USBTMC
on vendor 1AB1 for the Rigol. Wait 120 ms before requesting a 64-byte reply
block. SerialPort opens only the selected USB serial device with exclusive
access and 9600 baud, 8N1. Report timeouts without replaying any setting.
Check that a Rigol identified as DG3000 SERIES by USB returns DG1022 via *IDN?.
Check the Instek status against its panel before driving a load.

## Outputs

The session calls `ScopeUSB.h` for diagnostics, identity, screen bytes,
trace data, settings readback, one-shot key actions and transport errors.
The adapter creates no files. The build factory compiles it into the app.

## Human check

Select Computer and connect the rear Device port. Scan the descriptors, connect
and check the firmware. Start Live, toggle MENU ON/OFF, check that the next
frame follows, then disconnect and reconnect.
