"""Settings dialog. Uses the wx that KiCad already ships."""

import wx

INTRO = ("Plots the board's copper and turns it into laser artwork.\n"
         "LightBurn SVG: one LB_<side>.svg per side, each output kind in its "
         "own colour so LightBurn puts it on its own layer. Import only "
         "that file: LightBurn centres each import, so importing parts "
         "separately loses the shared origin.\n"
         "ComMarker Studio PNG: a copper and a pocket PNG per side; type the "
         "size in the file name and X=0 Y=0 for each. Hover any field for "
         "details.")

TIPS = {
    "outdir": "Folder the SVGs are written to.\n\n"
              "Defaults to a Production folder beside the board file, so it "
              "follows whichever board is open.\n\n"
              "Created if it does not exist. ~ and $VARS are expanded, and a "
              "relative path is taken as relative to the board file -- not to "
              "wherever KiCad was launched from. Existing files with the same "
              "names are overwritten.",
    "offset": "How far the moat is held back from the copper edge, in "
              "millimetres.\n\n"
              "The moat is every part of the copper plane that is not a "
              "trace, not a thin ring: the board outline with the trace "
              "shapes punched out. This offset grows those shapes before "
              "they are punched out, so the burn stops short of the trace "
              "instead of eating into it.\n\n"
              "This is the knob for your laser kerf -- the beam ablates "
              "wider than the line it follows. It does not touch the board "
              "file, so you can retune it between burns without a round "
              "trip through KiCad. Start at 0: the gap is already KiCad's "
              "clearance, and a UV spot is only ~0.02-0.03mm wide. Keep it "
              "under HALF the board's smallest copper clearance: the copper "
              "grows on both sides of a gap, so a bigger offset closes the "
              "moat and shorts the trace to the pour. Increase "
              "it if traces come out thin or vanish; decrease it if "
              "adjacent traces are still bridging, because a bigger offset "
              "narrows the gap that gets cleared.",
    "margin": "How far the burn region extends past the frame edge, in "
              "millimetres.\n\n"
              "It grows the frame the copper is subtracted from: the board "
              "outline, or the copper-extent rectangle. At 0.0 "
              "the moat stops exactly at the frame edge; raise it to carry "
              "the moat past that edge.\n\n"
              "Negative values pull the frame inward, which is the way to "
              "clear the last sliver at the rim when the frame follows the "
              "copper. -0.10 is usually enough.",
    "frame_cu": "Size the frame from the copper itself instead of the board "
                "outline.\n\n"
                "KiCad clips a ground pour back from Edge.Cuts -- typically "
                "0.25mm -- so a board-sized frame leaves that bare rim in the "
                "burn region and the laser traces a hairline rectangle round "
                "the board for nothing. Sizing the frame from the copper "
                "makes the moat stop where the copper stops.\n\n"
                "Keep Frame margin slightly negative. The frame is a "
                "rectangle and the dilated copper has rounded corners, so at "
                "0.00 the two coincide along the straight edges and leave a "
                "zero-width ring at the rim -- which still burns. -0.10 "
                "clears it.\n\n"
                "The board outline is unaffected: Edge.Cuts is still plotted "
                "from the real outline, and hole classification still uses "
                "it. This only moves the rectangle the copper is subtracted "
                "from.\n\n"
                "For POURED boards. On bare laminate the copper extent is "
                "just the trace bbox, and a negative margin then leaves an "
                "un-ablated band at the rim that can bridge the outermost "
                "traces. Use the board-outline frame there.\n\n"
                "Also for RECTANGULAR boards. The frame is always a "
                "rectangle, so on a round board, or one whose pour does not "
                "reach the rim all round, raw copper is left between the "
                "frame and Edge.Cuts. If two nets reach the frame edge, that "
                "strip shorts them. The export log warns when it finds this.",
    "front":  "Export the front copper layer (F.Cu).",
    "back":   "Export the back copper layer (B.Cu), mirrored about X=0.\n\n"
              "X=0 is the drill/place origin, so the artwork matches a "
              "left-right flip of the blank on the registration pins. "
              "KiCad's own mirror flips about the page centre instead, which "
              "would not register.",
    "drills": "Emit vias and through-hole pads as circles on their own "
              "LightBurn layer (red).\n\n"
              "They share the drill/place origin with the copper, so they "
              "line up without any manual alignment.",
    "cuts":   "Emit the board outline on its own LightBurn layer (blue), for "
              "cutting the finished board free.\n\n"
              "Mirrored automatically for the back side.",
    "reg":    "Holes lying outside the board outline are treated as dowel / "
              "registration features and put on their own layer (green).\n\n"
              "Cut these first and pin the blank before the isolation pass, "
              "so it cannot shift mid-burn or between sides.",
    "maskf":  "Emit the F.Cu solder mask OPENINGS on their own layer "
              "(magenta), for ablating mask off a coated board.\n\n"
              "KiCad's F.Mask layer already describes where mask is absent, "
              "so it is used as-is -- positive, and with no moat offset, "
              "because the opening should match the pad.",
    "maskb":  "Same as F.Mask removal, for the back side. Mirrored about X=0 "
              "along with the rest of the back artwork.",
    "silkf":  "Emit the F.Silkscreen artwork on its own layer (cyan), for "
              "marking legends onto the board.\n\n"
              "Burned positive with no moat offset. Reference designators are "
              "included, and silk is clipped out of mask openings so it never "
              "marks a bare pad.",
    "silkb":  "Same as F.Silkscreen, for the back side. Mirrored about X=0 "
              "along with the rest of the back artwork.",
    "keep":   "Also write the intermediate SVGs (raw plots, per-layer parts) "
              "next to the combined file.\n\n"
              "Off by default: those parts must NOT be imported separately, "
              "because LightBurn centres each import and the shared origin is "
              "lost. Turn this on only to debug a bad export.",
    "mode_iso": "Ablate the copper BETWEEN the traces, leaving the traces "
                "standing. This is the direct-ablation route and produces a "
                "finished board straight off the laser.\n\n"
                "The moat offset above holds those cuts back from the copper "
                "edge, so a bigger offset means narrower gaps.",
    "mode_pos": "Ablate the trace shapes themselves, producing positive "
                "artwork rather than the gaps.\n\n"
                "This is for the fallback route: spray the board black, "
                "ablate this pattern as an etch resist, then etch. The output "
                "is a mask, NOT a finished board -- burning it expecting "
                "isolation would remove exactly the copper you meant to keep.",
    "out_svg": "One LB_<side>.svg per side, with copper and the layers "
               "ticked below, each in its own LightBurn colour.",
    "out_png": "1-bit PNGs for ComMarker Studio, two per side: the copper, "
               "and the pocket -- the board grown by the clearance, as a cut "
               "line. Cut the pocket in card, run it as red light to line "
               "up, and test-fit the board in it before burning copper.\n\n"
               "Both share one canvas centred on the drill/place origin. "
               "Studio ignores the PNG's DPI, so type the size in the file "
               "name, and X=0 Y=0, for each file.\n\n"
               "Drills, Edge.Cuts, registration, mask and silk are "
               "LightBurn-only and are not written.",
    "interval": "Studio's line interval, in millimetres. One pixel per "
                "line, so it sets the PNG's DPI (25.4 / interval). 0.025mm "
                "is 1016 DPI; set Studio's Picture Attributes DPI to match.",
    "scale":  "Studio burns images about 7% small (measured 0.930 on the "
              "150mm lens). The size in the file name is multiplied by this; "
              "the pixels are not. It probably depends on the lens.",
    "pocket": "How much bigger than the board the pocket is cut, in "
              "millimetres, so the board drops in without forcing.\n\n"
              "Cut the pocket and test-fit the board before burning copper: "
              "it is cut at the same size and scale as the copper, so a "
              "board that binds means the image burns small, one that "
              "rattles that it burns big.",
    "_invert_old": "ON  -- burn the isolation moats around the copper, leaving the "
              "traces standing. This is direct copper ablation.\n\n"
              "OFF -- burn the copper shapes themselves, giving positive "
              "artwork for the spray-black / ablate-resist / etch fallback.\n\n"
              "These are opposites: running the wrong one will destroy a "
              "board.",
}


def _tip(ctrl, text):
    """Set a tooltip on a control AND its children.

    wx.SpinCtrlDouble is composite: on macOS the pointer sits over its inner
    text field, which does not inherit the parent's tooltip, so a tip set only
    on the control never appears.
    """
    ctrl.SetToolTip(text)
    for kid in ctrl.GetChildren():
        kid.SetToolTip(text)


class SettingsDialog(wx.Dialog):
    def __init__(self, parent, default_dir):
        wx.Dialog.__init__(self, parent, title="PCB -> LightBurn isolation artwork")
        pane = wx.BoxSizer(wx.VERTICAL)

        intro = wx.StaticText(self, label=INTRO)
        intro.Wrap(620)
        pane.Add(intro, 0, wx.ALL, 10)

        out = wx.StaticBoxSizer(wx.HORIZONTAL, self, "Output")
        self.out_svg = wx.RadioButton(self, label="LightBurn SVG",
                                      style=wx.RB_GROUP)
        self.out_png = wx.RadioButton(self, label="ComMarker Studio PNG")
        self.out_svg.SetValue(True)
        for ctrl, key in ((self.out_svg, "out_svg"), (self.out_png, "out_png")):
            ctrl.SetToolTip(TIPS[key])
            ctrl.Bind(wx.EVT_RADIOBUTTON, self.on_output)
            out.Add(ctrl, 0, wx.ALL, 6)
        pane.Add(out, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 10)

        grid = wx.FlexGridSizer(0, 2, 6, 8)
        grid.AddGrowableCol(1, 1)

        lbl_dir = wx.StaticText(self, label="Output folder")
        lbl_dir.SetToolTip(TIPS["outdir"])
        grid.Add(lbl_dir, 0, wx.ALIGN_CENTER_VERTICAL)
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.dir_ctrl = wx.TextCtrl(self, value=default_dir, size=(560, -1))
        self.dir_ctrl.SetToolTip(TIPS["outdir"] + "\n\n" + default_dir)
        self.dir_ctrl.SetInsertionPointEnd()
        browse = wx.Button(self, label="...", size=(36, -1))
        browse.Bind(wx.EVT_BUTTON, self.on_browse)
        browse.SetToolTip("Choose the output folder")
        row.Add(self.dir_ctrl, 1, wx.EXPAND)
        row.Add(browse, 0, wx.LEFT, 4)
        grid.Add(row, 1, wx.EXPAND)

        lbl_off = wx.StaticText(self, label="Moat offset (mm)")
        lbl_off.SetToolTip(TIPS["offset"])
        grid.Add(lbl_off, 0, wx.ALIGN_CENTER_VERTICAL)
        self.offset = wx.SpinCtrlDouble(self, min=0.0, max=2.0, inc=0.01, initial=0.0)
        self.offset.SetDigits(2)
        _tip(self.offset, TIPS["offset"])
        grid.Add(self.offset)

        lbl_mar = wx.StaticText(self, label="Frame margin (mm)")
        lbl_mar.SetToolTip(TIPS["margin"])
        grid.Add(lbl_mar, 0, wx.ALIGN_CENTER_VERTICAL)
        self.margin = wx.SpinCtrlDouble(self, min=-5.0, max=10.0, inc=0.1,
                                        initial=0.0)
        self.margin.SetDigits(2)
        _tip(self.margin, TIPS["margin"])
        grid.Add(self.margin)

        lbl_fcu = wx.StaticText(self, label="Frame")
        lbl_fcu.SetToolTip(TIPS["frame_cu"])
        grid.Add(lbl_fcu, 0, wx.ALIGN_CENTER_VERTICAL)
        self.frame_cu = wx.CheckBox(
            self, label="Follow the copper, not the board outline")
        self.frame_cu.SetValue(False)
        self.frame_cu.SetToolTip(TIPS["frame_cu"])
        grid.Add(self.frame_cu)
        pane.Add(grid, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 10)

        box = wx.StaticBoxSizer(wx.VERTICAL, self, "Layers")
        self.front = wx.CheckBox(self, label="F.Cu")
        self.back = wx.CheckBox(self, label="B.Cu (mirrored about X=0)")
        self.drills = wx.CheckBox(self, label="Drills (own LightBurn layer)")
        self.cuts = wx.CheckBox(self, label="Edge.Cuts (own LightBurn layer)")
        self.reg = wx.CheckBox(self, label="Registration holes (own layer)")
        self.maskf = wx.CheckBox(self, label="F.Mask removal (own layer)")
        self.maskb = wx.CheckBox(self, label="B.Mask removal (own layer)")
        self.silkf = wx.CheckBox(self, label="F.Silkscreen (own layer)")
        self.silkb = wx.CheckBox(self, label="B.Silkscreen (own layer)")
        for ctrl, key in ((self.front, "front"), (self.back, "back"),
                          (self.drills, "drills"), (self.cuts, "cuts"),
                          (self.reg, "reg"), (self.maskf, "maskf"),
                          (self.maskb, "maskb"), (self.silkf, "silkf"),
                          (self.silkb, "silkb")):
            ctrl.SetToolTip(TIPS[key])
            box.Add(ctrl, 0, wx.ALL, 3)
        self.front.SetValue(True)
        self.back.SetValue(True)
        self.drills.SetValue(True)
        self.cuts.SetValue(True)
        self.maskf.SetValue(True)
        self.maskb.SetValue(True)
        self.silkf.SetValue(True)
        self.silkb.SetValue(True)
        pane.Add(box, 0, wx.LEFT | wx.RIGHT | wx.EXPAND, 10)

        mode = wx.StaticBoxSizer(wx.VERTICAL, self, "What the laser burns on the copper layer")
        self.mode_iso = wx.RadioButton(
            self, label="Around the traces \u2014 isolation moats",
            style=wx.RB_GROUP)
        iso_hint = wx.StaticText(
            self, label="        Copper between traces is ablated away; the traces "
                        "themselves survive.\n        This is direct copper ablation "
                        "\u2014 the finished board.")
        self.mode_pos = wx.RadioButton(
            self, label="The traces themselves \u2014 positive copper")
        pos_hint = wx.StaticText(
            self, label="        Burns the trace shapes, not the gaps. For the "
                        "spray-black / ablate-resist /\n        etch fallback \u2014 "
                        "an etch mask, not a finished board.")
        for h in (iso_hint, pos_hint):
            h.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
        self.mode_iso.SetValue(True)
        self.mode_iso.SetToolTip(TIPS["mode_iso"])
        self.mode_pos.SetToolTip(TIPS["mode_pos"])
        mode.Add(self.mode_iso, 0, wx.ALL, 3)
        mode.Add(iso_hint, 0, wx.BOTTOM, 6)
        mode.Add(self.mode_pos, 0, wx.ALL, 3)
        mode.Add(pos_hint, 0, wx.BOTTOM, 3)
        pane.Add(mode, 0, wx.ALL | wx.EXPAND, 10)

        studio = wx.StaticBoxSizer(wx.VERTICAL, self, "ComMarker Studio PNG")
        sgrid = wx.FlexGridSizer(0, 2, 6, 8)
        self.interval = self._spin(sgrid, "Line interval (mm)", "interval",
                                   0.01, 0.2, 0.005, 0.025, 3)
        self.scale = self._spin(sgrid, "Studio image scale", "scale",
                                0.5, 2.0, 0.001, 1.075, 3)
        self.pocket = self._spin(sgrid, "Pocket clearance (mm)", "pocket",
                                 0.0, 2.0, 0.05, 0.10, 2)
        studio.Add(sgrid, 0, wx.ALL, 3)
        pane.Add(studio, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 10)

        self.keep = wx.CheckBox(self, label="Keep intermediate files (debugging)")
        self.keep.SetValue(False)
        self.keep.SetToolTip(TIPS["keep"])
        pane.Add(self.keep, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        btns = self.CreateButtonSizer(wx.OK | wx.CANCEL)
        if btns:
            pane.Add(btns, 0, wx.ALL | wx.ALIGN_RIGHT, 10)
        self.on_output(None)
        self.SetSizerAndFit(pane)
        self.SetMinSize(self.GetSize())

    def _spin(self, grid, label, tip, lo, hi, inc, initial, digits):
        lbl = wx.StaticText(self, label=label)
        lbl.SetToolTip(TIPS[tip])
        grid.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL)
        # One fixed width, or the field with fewer digits comes out narrower.
        ctrl = wx.SpinCtrlDouble(self, min=lo, max=hi, inc=inc,
                                 initial=initial, size=(110, -1))
        ctrl.SetDigits(digits)
        _tip(ctrl, TIPS[tip])
        grid.Add(ctrl)
        return ctrl

    def on_output(self, _evt):
        """Enable only what the chosen output writes."""
        png = self.out_png.GetValue()
        for ctrl in (self.drills, self.cuts, self.reg, self.maskf, self.maskb,
                     self.silkf, self.silkb):
            ctrl.Enable(not png)
        for ctrl in (self.interval, self.scale, self.pocket):
            ctrl.Enable(png)

    def on_browse(self, _evt):
        dlg = wx.DirDialog(self, "Output folder", self.dir_ctrl.GetValue())
        if dlg.ShowModal() == wx.ID_OK:
            path = dlg.GetPath()
            self.dir_ctrl.SetValue(path)
            self.dir_ctrl.SetToolTip(TIPS["outdir"] + "\n\n" + path)
            self.dir_ctrl.SetInsertionPointEnd()
        dlg.Destroy()

    def values(self):
        return dict(
            outdir=self.dir_ctrl.GetValue(), offset_mm=self.offset.GetValue(),
            margin_mm=self.margin.GetValue(),
            frame_to_copper=self.frame_cu.GetValue(),
            do_front=self.front.GetValue(),
            do_back=self.back.GetValue(), invert=self.mode_iso.GetValue(),
            do_drills=self.drills.GetValue(), do_cuts=self.cuts.GetValue(),
            do_registration=self.reg.GetValue(),
            do_mask_f=self.maskf.GetValue(), do_mask_b=self.maskb.GetValue(),
            do_silk_f=self.silkf.GetValue(), do_silk_b=self.silkb.GetValue(),
            keep_intermediates=self.keep.GetValue(),
            output="png" if self.out_png.GetValue() else "svg",
            line_interval_mm=self.interval.GetValue(),
            studio_scale=self.scale.GetValue(),
            pocket_clearance_mm=self.pocket.GetValue())
