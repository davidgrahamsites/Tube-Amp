# T05-K feedback resistor selection

The return board designer owns the two value changes and native board verification. Keep circuit response and assembly evidence with their owners.

## Inputs

Use the [sealed H layout](../feedback-layout/evidence/seal.json), [Samsung land check](../c148-review/index.html), [paired simulations](../feedback-response/index.html) and two mainland item receipts.

## Process

Use plan_k.py for the two permitted replacements and revision stamps. Use inspect_k.py in KiCad Python to open the actual saved board. Use verify_k.py to run the KiCad CLI and compare the native pins, shapes and copper. Reuse the H checker with the K part list. Keep H intact.

Run with assertions in the thermal Python environment. Use `python -B verify_k.py --check` to check the files. Use `python -B verify_k.py --replay /path/to/kicad-cli /path/to/kicad-python` for a fresh temporary verification. The one-time --install option accepts the same two paths. It refuses to replace an existing result. Run check_k.cjs with the local reader dependencies and the headless browser.

## Outputs

Review the [board finder](index.html), [KiCad project](board/T05_Return.kicad_pro) and [verification receipts](evidence/CONTEXT.md). Keep fabrication, connection and power on hold.

## Human check

Check that R219 reads 10 Ω on the front and R220 reads 267 Ω on the back. Check U1 pin 7, the FB via and the C148 return. Compare the step peak with the stability and output current changes.
