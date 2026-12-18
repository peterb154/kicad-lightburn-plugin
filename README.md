# KiCad → LightBurn isolation artwork

A KiCad 10 action plugin that turns the open board into laser-ready SVG
artwork for LightBurn. Instead of clearing all non-trace copper, it ablates
**isolation moats** around the traces, so only a thin border burns.

Built for a ComMarker Omni XE (355nm UV galvo) driven from LightBurn.

## What it does

1. **Union** — KiCad plots traces as *stroked* paths with no fillable interior,
   one shape per segment and pad. `object-stroke-to-path` gives them real
   outlines, then `path-union` collapses them into a single path.
2. **Dilate** — grows the copper outward by the moat offset (default 0, which skips this step). Keep
   it under half the smallest copper clearance, or the moat closes and the
   trace shorts to the pour.
3. **Frame** — injects a frame at the bottom of the z-order: the board
   outline itself (cutouts included, grown by Frame margin) or, with *Frame
   follows the copper*, a rectangle at the copper's own extent.
4. **Difference** — frame minus copper leaves exactly the isolation regions.

KiCad clips a ground pour back from Edge.Cuts (0.25mm on a default board), so
a board-outline frame turns that bare rim into burn geometry — a hairline
the laser traces for nothing when the clearance is close to twice the moat
offset (with a wider clearance it is a real moat). *Frame follows the copper* sizes the
frame from the copper instead. Because the frame is a rectangle and the
dilated copper has rounded corners, **Frame margin must be slightly negative**
(-0.10 works; the default 0.00 is for the board-outline frame) or a
zero-width ring survives at the rim. It assumes a pour
that reaches the rim; on bare laminate use the board-outline frame, or the
un-ablated band at the copper extent can bridge the outermost traces.

The copper-sized frame is still a rectangle, so it also assumes a
**rectangular board** with the pour reaching the rim all round. On a round
board, or one with a gap in the pour, raw copper is left between the frame and
Edge.Cuts, and two nets reaching the frame edge are shorted through it. The
export log warns and names the nets when that happens; use the board-outline
frame there. It follows the real outline, so a round board gets a round frame
and the corners and cutouts outside the board are not burned.

Registration holes are the holes outside the board outline (the real shape,
not its bounding box), so a dowel hole in the corner beside a round board
lands on the registration layer.

Output layers are colour-separated. SVG has no native layer concept, and
LightBurn maps geometry to layers by **colour** alone -- it ignores `id`,
`<title>` and Inkscape's layer labels. So every colour here is an exact
LightBurn palette entry, which is what makes the assignment deterministic:

| Layer | Colour | LightBurn |
|-------|---------|-----------|
| Copper isolation | `#000000` | C00 |
| Edge cuts | `#0000FF` | C01 |
| Drills | `#FF0000` | C02 |
| Registration holes | `#00E000` | C03 |
| Silkscreen | `#00E0E0` | C06 |
| Solder mask openings | `#FF00FF` | C07 |

The groups also carry `<title>` and Inkscape layer labels. LightBurn ignores
both, but they make the file legible if you open it in Inkscape or read the
XML. The export report lists which C-layer each output landed on.

F.Mask / B.Mask are KiCad's *mask openings* -- the regions where solder mask
is absent -- so they are emitted positive and with no moat offset, ready to
ablate mask off a coated board. They mirror with the rest of the back
artwork.

F.Silkscreen / B.Silkscreen are also emitted positive with no offset, for
marking legends. Reference designators are plotted, and silk is clipped out
of mask openings so it never marks a bare pad.

Uncheck **Invert** to emit positive copper artwork instead, for a
spray-black / ablate-resist / etch workflow.

## ComMarker Studio PNGs

ComMarker Studio's vector hatch fill mangles the copper SVG, but it burns
1-bit PNGs correctly. Pick **Output: ComMarker Studio PNG** and each side
gets two (black = burn), in place of the LightBurn SVG:

- `<board>_<side>_Cu_<W>x<H>mm.png`: the copper, the same geometry the SVG
  would have.
- `<board>_<side>_Pocket_<W>x<H>mm.png`: the board grown by *Pocket
  clearance*, as a 0.15 mm line. Cut it through card on the bed and the
  board drops into it; run it as red light to line up.

Drills, Edge.Cuts, registration, mask and silk are LightBurn-only and are
greyed out for this output.

All the PNGs share one canvas centred on the drill/place origin, so they
stack when imported with the same size and position. Studio ignores the
PNG's DPI, so for each file type the size in its name as W × H and put it
at **X = 0, Y = 0**, the centre of the field where the lens distorts
least. Then, at that spot:

1. **Cut the pocket** through card.
2. **Test-fit the board.** The pocket is cut at the same size and Studio
   scale as the copper, so it checks the scale before any copper burns:
   - Drops in snugly with an even gap: the scale is good.
   - Won't go in, or binds: the image is burning small (wrong factor or
     typed size).
   - Rattles, with a gap over about 0.2 mm: the image is burning big.
   - Tight on one side, loose on the other: rotation or skew.

   With 0.1 mm clearance per side, a 0.5% scale error (about 0.25 mm
   across a 50 mm board) is enough to feel.
3. **Burn the copper** for each side with the board in the pocket.

A board that isn't symmetric left to right has different F and B pockets:
cut the B pocket before burning the back.

The size is in the file name, so a new scale or clearance writes new names
beside the old files. The export log warns and names any older ones; delete
them so they can't be imported by mistake.

The size in the name is the canvas times *Studio image scale* (default
1.075): Studio burns images about 7% small (measured 0.930 on the 150 mm
lens). Only the name is scaled, never the pixels. Not yet checked: a 100 mm
square, a different Picture Attributes DPI, and the 70 mm lens.

Studio settings that matter:

- Picture Attributes: DPI = the file's DPI (25.4 / line interval, 1016 at
  the default 0.025 mm); Negative Image off.
- The material preset holds the power. The default "PCB Traces" preset is
  60%; copper needs 100%.
- Dwell time is time per pixel: 0.025 mm at 100 mm/s is 250 µs.
- Field lens toggle **B = 150 mm**.

## Requirements

- KiCad 10.x with its bundled Python
- Inkscape 1.x — found at `/Applications/Inkscape.app/Contents/MacOS/inkscape`,
  on `PATH`, or via `$KLB_INKSCAPE`

## Install (development)

```sh
ln -s "$PWD" ~/Documents/KiCad/10.0/3rdparty/plugins/kicad-lightburn-plugin
```

Then **Tools → External Plugins → Refresh Plugins**.

Output defaults to a `Production/` folder beside the board file, created on
export. Change `DEFAULT_SUBDIR` in `plugins/export.py` to use a different
convention.

## Importing into LightBurn

**Import `LB_<side>.svg` — the combined file.** It holds every
colour-separated layer already registered against the drill/place origin,
and it is the only thing the export writes. Intermediates are built in a temp
directory and discarded; tick *Keep intermediate files* to keep them for
debugging.

LightBurn centres imported files on the workspace by default, so importing the
individual per-layer SVGs separately places each one independently and throws
the shared origin away. Two ways round it:

- Import the single `LB_*.svg`. Centring then moves every layer together and
  registration survives.
- Or hold **Shift** while importing, which preserves the file's coordinates
  instead of centring.

Every file this plugin writes is given the same page, sized to the artwork and
symmetric about X=0, so a Shift-import lands on-page and the front and mirrored
back land in the same place. Only the viewBox is retargeted; no path data
moves, so the shared origin is intact either way.

## Notes from building this

Three things that are easy to get wrong, all verified against a real board:

- **`path-outset` does not exist.** Inkscape 1.2+ removed the verb system, and
  outset/inset were never ported to actions. The moat offset is instead done by
  stroking the unioned copper by `2 × offset` and re-running stroke-to-path,
  which dilates by exactly `offset` on every side (measured accurate to <1µm).
- **`SetMirror` mirrors about the page, not X=0.** Verified: `x → page_w - x`,
  a 297mm shift on A4. A physical left-right flip about the drill/place origin
  needs a real X=0 mirror, so B.Cu is mirrored with `scale(-1,1)` instead.
- **`selection-ungroup` unwinds only one nesting level.** KiCad nests its plot
  several groups deep; with a single ungroup, `path-union` silently merges less
  than it should (10 subpaths flat vs 20 nested). The pipeline repeats it.

Everything is plotted with `SetUseAuxOrigin(True)`, so copper, drills and edge
cuts all share the drill/place origin.

## Failing loudly

Wrong-polarity artwork that looks plausible will destroy a board, so the
difference stage is checked: a real boolean collapses everything into exactly
one `<path>` carrying the copper islands as subpaths. Counting only paths is
not enough — a skipped difference leaves the frame as its own path with the
right bounding box, and passes a naive check. If validation fails,
nothing is written.

## Credit

Inspired by [Bromus365/Kicad_Lightburn_Plugin](https://github.com/Bromus365/Kicad_Lightburn_Plugin)
(MIT), which covers the plot-and-union path on Windows. The isolation
inversion, moat offset, X=0 mirroring and layer separation here are new.

The toolbar icon is LightBurn's own application icon, used to mark this as a
LightBurn integration. LightBurn and its logo are trademarks of LightBurn
Software LLC; that mark is not covered by this project's MIT licence.

## Licence

MIT
