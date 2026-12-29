"""Read the current trace from the manufacturer's report, page 5. No report is saved."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

SOURCE = "https://www.meanwell.com/Upload/PDF/LRS-75/LRS-75-24-rpt.pdf"
HASH = "dfa51e07b8be6871d2f8074ff310ea907269649407a632e6972e8e0359a91242"
DEST = Path(__file__).resolve().parent / "evidence/trace.json"


def extract():
    import requests
    import pymupdf
    import numpy as np
    from PIL import Image
    response = requests.get(SOURCE, timeout=25)
    response.raise_for_status()
    assert sha256(response.content).hexdigest() == HASH
    with pymupdf.open(stream=response.content, filetype="pdf") as document:
        assert "62.2" in document[4].get_text() and document[4].get_images()[-1][0] == 29
        image = np.asarray(Image.open(BytesIO(document.extract_image(29)["image"])).convert("RGB"))
    assert image.shape == (480,640,3)
    red, green, blue = image.transpose(2,0,1)
    mask = (red < 55) & (green > 180) & (blue < 55)
    # Omit two vertical scope cursors, their horizontal tick marks and the trigger.
    columns = {}
    for x in range(100,481):
        if x in (272,275,358):
            continue
        ys = np.flatnonzero(mask[40:370,x])+40
        if 269<=x<=282:
            ys = ys[abs(ys-210)>1]
        if 351<=x<=365:
            ys = ys[abs(ys-204)>1]
        if len(ys):
            columns[x] = [int(ys[0]),int(ys[-1])]
    return dict(source=SOURCE, sha256=HASH, page=5, report_A=62.2, line_V=230, Hz=50,
                ambient_C=25, full_load=True, A_per_div=10, us_per_div=400, px_per_div=50,
                column_top_bottom=columns)


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    raw = extract()
    data = json.dumps(raw, separators=(",", ":")) + "\n"
    if cli.parse_args().save:
        DEST.write_text(data)
    if DEST.read_text()!=data:
        raise SystemExit("Trace mismatch.")
    print(len(raw["column_top_bottom"]), "columns confirmed")

