"""Fixes to Probe Basic itself. Called from custom_probebasic.py."""

import os
import time
import xml.etree.ElementTree as ET

import probe_basic
import vtk
from PyQt5 import QtCore, QtGui

AXIS_LIMITS_TIMEOUT = 10.0  # seconds

# One flat gray for a probing button under the mouse, in place of Probe Basic's light to
# dark gradient, which the probing pictures sit badly on
PROBE_HOVER = "#7A7875"

# The screen Probe Basic builds its window from, and where its own pictures are
PROBE_BASIC_UI = os.path.join(os.path.dirname(probe_basic.__file__), "probe_basic.ui")
OWN_IMAGES = ":/images/"

# Plus-end and minus-end colors of the plot's orientation widget. The plus ends
# match the X, Y and Z arrows in the plot.
NAV_COLORS = {
    "X": ((1.0, 0.0, 0.0), (0.6, 0.0, 0.0)),  # red
    "Y": ((0.0, 0.85, 0.0), (0.0, 0.5, 0.0)),  # green
    "Z": ((0.0, 0.0, 1.0), (0.0, 0.0, 0.6)),  # blue
}


def keep_own_favorites():
    """Stop Probe Basic from wiping the file dialog favorites of every other program.

    All Qt programs keep them in ~/.config/QtProject.conf, and Probe Basic's Open
    dialog overwrites them on exit. This gives Probe Basic its own copy.
    """
    QtCore.QSettings.setPath(
        QtCore.QSettings.NativeFormat,
        QtCore.QSettings.UserScope,
        os.path.expanduser("~/.config/probe_basic"),
    )


def wait_for_axis_limits(stat):
    """Stop the plot from coming up blank. Call before the window is built.

    The plot sizes itself once, from the X, Y and Z limits. If it is built before
    LinuxCNC has filled them in, it zooms to a machine of size zero.
    """
    deadline = time.monotonic() + AXIS_LIMITS_TIMEOUT
    while time.monotonic() < deadline:
        stat.poll()
        if all(a["max_position_limit"] != a["min_position_limit"] for a in stat.axis[:3]):
            return
        time.sleep(0.05)


def color_nav_widget(plot):
    """Color the plot's orientation widget X red, Y green and Z blue."""
    widget = getattr(plot, "cam_orient_manipulator", None)
    if widget is None:  # [DISPLAY] NAV is off
        return

    rep = widget.GetRepresentation()
    for axis, (plus, minus) in NAV_COLORS.items():
        getattr(rep, f"Get{axis}PlusLabelProperty")().SetBackgroundColor(plus)
        getattr(rep, f"Get{axis}MinusLabelProperty")().SetBackgroundColor(minus)

    # VTK has no setting for the three lines. They are the second actor, made by
    # a tube filter that takes one color per axis, in X, Y, Z order.
    actors = vtk.vtkPropCollection()
    rep.GetActors(actors)
    tube = actors.GetItemAsObject(1).GetMapper().GetInputConnection(0, 0).GetProducer()
    lines = tube.GetInput()
    colors = lines.GetCellData().GetScalars()
    for i, (plus, _) in enumerate(NAV_COLORS.values()):
        colors.SetTuple(i, plus)
    colors.Modified()
    lines.Modified()


def use_own_icons(window, folder):
    """Show the pictures in folder on Probe Basic's buttons instead of its own.

    A picture replaces Probe Basic's picture of the same file name, on every button
    that shows it. Probe Basic grays them out itself when a button is disabled.
    """
    if not os.path.isdir(folder):
        return
    pictures = set(os.listdir(folder))
    for widget in ET.parse(PROBE_BASIC_UI).iter("widget"):
        image = widget.find("property[@name='icon']/iconset/normaloff")
        if image is None or not (image.text or "").startswith(OWN_IMAGES):
            continue
        name = image.text[len(OWN_IMAGES):]
        button = getattr(window, widget.get("name"), None)
        if name in pictures and button is not None:
            button.setIcon(QtGui.QIcon(os.path.join(folder, name)))


def flat_probe_hover(window):
    """Give the probing buttons a flat gray under the mouse. A pressed or checked button
    keeps Probe Basic's own blue."""
    page = window.probe_tab_widget
    page.setStyleSheet(page.styleSheet() + "\nSubCallButton:hover:!pressed:!checked { background: %s; }\n" % PROBE_HOVER)
