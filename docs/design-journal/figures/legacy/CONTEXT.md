# Legacy journal vendor figures

Owner: design-journal figure adapter.

## Inputs

- Yageo FMP V9, page 3, retained at `engineering/component-selection/evidence/Yageo-FMP.pdf`.
- TE 2199298, page 1, retained at `engineering/component-selection/socketing/evidence/te-2199298-rev-a.pdf`.

## Process

The PNGs in this folder are one-page renderings of the cited manufacturer PDFs, made with Poppler `pdftoppm` at a maximum 1400-pixel page dimension. They contain no annotations or altered dimensions. Native schematic and PCB figures use the shared black-background renderer and live in the parent `docs/design-journal/figures/` folder; they are not duplicated here.

These visuals explain source geometry. They do not prove assembly fit, part selection, rating, thermal performance, or physical construction.

## Outputs

- `yageo-fmp-page-03.png`: Yageo FMP V9 page 3, nominal body/lead table.
- `te-2199298-page-01.png`: TE 2199298 candidate drawing; not selected.

## Human check

Open each linked source in its engineering review and confirm the displayed figure still matches the cited source revision before reusing it in a build guide.
