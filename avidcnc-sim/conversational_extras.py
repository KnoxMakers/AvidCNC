"""X or Y facing passes and the dust collector, on the conversational pages.

Called from custom_probebasic.py.
"""

import math
import os

from PyQt5 import QtCore, QtGui, QtWidgets

from qtpyvcp.ops.face_ops import FaceOps
from widgets.conversational import facing
from widgets.conversational.float_line_edit import FloatLineEdit

Y_PICTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "facing_y.png")

# Where things go on the page for Y passes: the picture is taller, to fit the turns
# above the part, and its step over dimension is along the top.
PICTURE_RAISE = 22
Y_STEP_OVER_POS = QtCore.QPoint(217, 0)

# The same codes our posts use
DUST_ON = "M208"
DUST_OFF = "M209"

# The settings panel, the same on every page. Its place is in the FACING / HOLE OPS tabs.
PANEL_SIZE = QtCore.QSize(500, 545)
PANEL_LEFT = 1030
PANEL_MIN_TOP = 60  # below the XY COORD / PATTERN tabs
PANEL_MARGIN = 14
ROW_SPACING = 7
COLUMN_SPACING = 8
POST_STYLE = 'font: 15pt "Bebas Kai";'
NUMBER_FORMAT = "{0:.4f}"
RPM_FORMAT = "{0:.1f}"

# The options down the right side of the panel
LABEL_WIDTH = 70
BOX_WIDTH = 145
OPTION_SPACING = 6


class FaceOpsY(FaceOps):
    """Facing with passes along Y: starts at the back left and works to the right."""

    def face(self):
        width = abs(self.x_end - self.x_start)
        depth = abs(self.z_end - self.z_start)

        num_step_down = math.ceil(depth / self.step_down)
        num_step_over = math.ceil(width / self.step_over)
        step_down = depth / num_step_down
        step_over = width / num_step_over

        tool_radius = self.tool_diameter / 2
        ramp_radius = self.retract + step_down
        x_first = self.x_start - tool_radius + step_over
        y_first = self.y_start + tool_radius + ramp_radius

        z = self.z_start
        gcode = self._start_op()
        for level in range(num_step_down):
            x = x_first
            y = self.y_end
            gcode.append(f"G0 X{x:.4f} Y{y_first:.4f}")
            gcode.append(f"G0 Z{z + self.retract:.4f}")
            z -= step_down
            # Arc down to the new depth behind the part
            gcode.append(f"G19 G2 Y{y_first - ramp_radius:.4f} Z{z:.4f} J{-ramp_radius:.4f}")

            gcode.append(f"G1 Y{y:.4f}")
            for _ in range(num_step_over - 1):
                x += step_over
                # Half circle over to the next pass
                if y == self.y_end:
                    gcode.append(f"G17 G3 X{x:.4f} I{step_over / 2:.4f}")
                    y = self.y_start
                else:
                    gcode.append(f"G17 G2 X{x:.4f} I{step_over / 2:.4f}")
                    y = self.y_end
                gcode.append(f"G1 Y{y:.4f}")

            # Arc up, still going the way the last pass went
            z_up = z + ramp_radius
            if y == self.y_end:
                gcode.append(f"G19 G2 Y{y - ramp_radius:.4f} Z{z_up:.4f} K{ramp_radius:.4f}")
            else:
                gcode.append(f"G19 G3 Y{y + ramp_radius:.4f} Z{z_up:.4f} K{ramp_radius:.4f}")

            if level < num_step_down - 1:
                gcode.append(f"G0 Z{self.z_clear:.4f}")

        gcode.extend(self._end_op())
        return gcode


class PanelPin(QtCore.QObject):
    """Keeps a page's settings panel in the same spot as on the other pages."""

    def __init__(self, panel, tabs):
        super().__init__(panel)
        self.panel = panel
        self.tabs = tabs
        panel.parentWidget().installEventFilter(self)

    def eventFilter(self, page, event):
        if event.type() in (QtCore.QEvent.Show, QtCore.QEvent.Resize, QtCore.QEvent.Move):
            middle = (self.tabs.height() - self.panel.height()) // 2
            place = QtCore.QPoint(PANEL_LEFT, max(PANEL_MIN_TOP, middle))
            self.panel.move(page.mapFrom(self.tabs, place))
        return False


def pin_panel(page, tabs):
    """Give a page's settings panel the same size, spacing and spot as the others."""
    grid = page.gridLayout_2
    settings = grid.parentWidget()
    panel = settings.parentWidget()

    # Leave its space in the page empty, and let it float over the page instead
    space = QtWidgets.QWidget()
    space.setFixedSize(PANEL_SIZE)
    panel.parentWidget().layout().replaceWidget(panel, space)
    panel.setParent(page)
    panel.raise_()  # above the empty space, which would take its clicks
    page.setMaximumHeight(QtWidgets.QWIDGETSIZE_MAX)  # or a tall window would cut it off
    panel.setFixedSize(PANEL_SIZE)
    PanelPin(panel, tabs)

    # Rows from the top down, then POST TO FILE at the bottom
    layout = panel.layout()
    layout.setContentsMargins(PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN)
    layout.setAlignment(settings, QtCore.Qt.AlignTop)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setVerticalSpacing(ROW_SPACING)
    grid.setHorizontalSpacing(COLUMN_SPACING)
    page.name_input.setFixedHeight(page.unit_input.minimumHeight())
    page.post_to_file.setFixedHeight(page.unit_input.minimumHeight() + ROW_SPACING)


def match_inputs(page):
    """Give a page the same decimals, starting name and button font as the others.

    Some stock boxes also have a bad number format, which fills in "%.4f" when they
    are left empty.
    """
    page.name_input.setText("Untitled")
    page.post_to_file.setStyleSheet(POST_STYLE)
    for box in page.findChildren(FloatLineEdit):
        if box is page.spindle_rpm_input:
            box.format_string = RPM_FORMAT
        else:
            box.format_string = NUMBER_FORMAT
            box.setText(NUMBER_FORMAT.format(box.value()))


def grid_row(page, widget):
    """The row of the settings a widget is in."""
    grid = page.gridLayout_2
    return grid.getItemPosition(grid.indexOf(widget))[0]


def add_option(page, beside, label, box):
    """Put a label and a drop-down on the right of the settings, beside an input."""
    label.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
    label.setFixedWidth(LABEL_WIDTH)
    box.setFixedSize(BOX_WIDTH, page.coolant_input.minimumHeight())
    line = QtWidgets.QHBoxLayout()
    line.setSpacing(OPTION_SPACING)
    line.addStretch()
    line.addWidget(label)
    line.addWidget(box)

    grid = page.gridLayout_2
    column = grid.getItemPosition(grid.indexOf(page.tool_description))[1]
    grid.addLayout(line, grid_row(page, beside), column, 1, 2)


def line_up_stock(page):
    """Line the tool name and spindle DIRECTION up with the DUST option."""
    grid = page.gridLayout_2
    grid.removeWidget(page.label_171)
    grid.removeWidget(page.spindle_direction_input)
    add_option(page, page.spindle_rpm_input, page.label_171, page.spindle_direction_input)

    name = page.tool_description
    row, column = grid.getItemPosition(grid.indexOf(name))[:2]
    name.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
    name.setFixedWidth(LABEL_WIDTH + OPTION_SPACING + BOX_WIDTH)
    grid.removeWidget(name)
    grid.addWidget(name, row, column, 1, 2, QtCore.Qt.AlignRight)


def make_option(label_like, box_like, text, items):
    """A label and a drop-down that look like ones already on the page."""
    label = QtWidgets.QLabel(text)
    label.setStyleSheet(label_like.styleSheet())
    label.setMinimumSize(label_like.minimumSize())
    box = QtWidgets.QComboBox()
    box.setStyleSheet(box_like.styleSheet())
    box.setMinimumSize(box_like.minimumSize())
    box.setMaximumSize(box_like.maximumSize())
    box.setFocusPolicy(box_like.focusPolicy())
    box.addItems(items)
    return label, box


def add_traverse(page):
    """Add a TRAVERSE X/Y row to the facing page, above TOOL NUMBER."""
    label, box = make_option(page.label_169, page.unit_input, "TRAVERSE", ["X", "Y"])
    grid = page.gridLayout_2
    row = grid_row(page, page.tool_number_input)
    places = [grid.getItemPosition(i) for i in range(grid.count())]
    items = [grid.takeAt(0) for _ in places]
    for item, (item_row, *place) in zip(items, places):
        grid.addItem(item, item_row + (item_row >= row), *place, item.alignment())
    unit_column = grid.getItemPosition(grid.indexOf(page.unit_input))[1]
    grid.addWidget(label, row, 0)
    grid.addWidget(box, row, unit_column)
    make_program = page.create_op

    step_over_box = page.step_over_input.parentWidget()
    x_step_over_pos = step_over_box.pos()
    picture = page.label_2
    x_picture = QtGui.QPixmap(picture.pixmap())
    y_picture = QtGui.QPixmap(Y_PICTURE)
    x_geometry = picture.geometry()
    y_geometry = x_geometry.adjusted(0, -PICTURE_RAISE, 0, 0)
    picture.setMaximumHeight(y_geometry.height())

    def show_traverse(axis):
        y = axis == "Y"
        picture.setPixmap(y_picture if y else x_picture)
        picture.setGeometry(y_geometry if y else x_geometry)
        step_over_box.move(Y_STEP_OVER_POS if y else x_step_over_pos)

    def create_op():
        # The page builds its operation from this name
        facing.FaceOps = FaceOpsY if box.currentText() == "Y" else FaceOps
        return make_program()

    box.currentTextChanged.connect(show_traverse)
    page.create_op = create_op


def add_dust_collector(page):
    """Add a DUST option to a conversational page."""
    choices = ["OFF", "ON", "ON, OFF AFTER JOB"]
    label, box = make_option(page.label_171, page.spindle_direction_input, "DUST", choices)
    add_option(page, page.coolant_input, label, box)
    make_program = page.create_op

    def create_op():
        gcode = make_program()
        dust = box.currentText()
        if dust != "OFF":
            gcode.insert(0, DUST_ON)
        if dust == "ON, OFF AFTER JOB":
            gcode.append(DUST_OFF)
        return gcode

    page.create_op = create_op


def add_options(window):
    """Add all of the above to the Probe Basic window."""
    for page in (window.facingwidget, window.xycoordwidget, window.holecirclewidget):
        line_up_stock(page)
        add_dust_collector(page)
        pin_panel(page, window.operation)
        match_inputs(page)
    add_traverse(window.facingwidget)
