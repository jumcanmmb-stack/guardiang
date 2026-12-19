"""Guardian's dark violet and cyan desktop theme."""

GUARDIAN_THEME = """
QWidget {
    color: #edf3ff;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 10pt;
}
QMainWindow, QWidget#appShell, QWidget#pageCanvas {
    background: #0b0818;
}
QWidget#topBar {
    background: #151029;
    border-bottom: 1px solid #302345;
}
QLabel#topBarTitle { color: #f2f6ff; font-size: 14pt; font-weight: 700; }
QPushButton#menuButton {
    min-height: 0;
    padding: 0;
    background: #251c40;
    border: 1px solid #493767;
    border-radius: 9px;
}
QPushButton#menuButton:hover, QPushButton#menuButton:checked {
    background: #403073;
    border-color: #a181ff;
}
QWidget#navigation {
    background: #151029;
    border-right: 1px solid #302345;
}
QLabel#brandMark {
    color: #39d5ef;
    background: #281d49;
    border: 1px solid #39d5ef;
    border-radius: 20px;
    font-size: 24pt;
    font-weight: 700;
}
QLabel#brandTitle { color: #f4f7ff; font-size: 13pt; font-weight: 700; }
QLabel#brandTagline, QLabel#muted { color: #b8add3; }
QPushButton#navButton {
    text-align: left;
    padding: 12px 13px;
    border: 1px solid transparent;
    border-radius: 10px;
    color: #c6bddc;
    background: transparent;
    font-weight: 600;
}
QPushButton#navButton:hover { background: #251c40; color: #f2f6ff; }
QPushButton#navButton:checked {
    color: #ffffff;
    border-color: #9566ef;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #6941c6, stop:1 #423083);
}
QFrame#card {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #221934, stop:1 #171128);
    border: 1px solid #403058;
    border-radius: 16px;
}
QFrame#heroCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #291b48, stop:0.58 #181329, stop:1 #102b38);
    border: 1px solid #60408b;
    border-radius: 18px;
}
QLabel#pageTitle { color: #f2f6ff; font-size: 22pt; font-weight: 700; }
QLabel#heroTitle { color: #e9f1ff; font-size: 23pt; font-weight: 700; }
QLabel#heroSubtitle { color: #c6b9e5; font-size: 11pt; }
QLabel#clockText { color: #d7c9f5; font-size: 18pt; font-weight: 650; }
QLabel#cardTitle { color: #f1f5ff; font-size: 13pt; font-weight: 700; }
QLabel#metricValue { color: #f5f8ff; font-size: 22pt; font-weight: 700; }
QLabel#metricCaption { color: #b8add3; font-size: 9pt; }
QFrame#statePill {
    color: #c7bce3;
    background: #251c40;
    border: 1px solid #4b396b;
    border-radius: 10px;
    font-weight: 650;
}
QLabel#monitoringStatus { color: #c7bce3; font-weight: 650; }
QLabel#monitoringDot { color: #a69abb; }
QFrame#statePill[state="active"] {
    color: #6ff2c5;
    background: #0d392f;
    border-color: #087d61;
}
QFrame#statePill[state="active"] QLabel#monitoringStatus,
QFrame#statePill[state="active"] QLabel#monitoringDot { color: #6ff2c5; }
QFrame#statePill[state="paused"] {
    color: #ffd874;
    background: #3a2f18;
    border-color: #7b642b;
}
QFrame#statePill[state="paused"] QLabel#monitoringStatus,
QFrame#statePill[state="paused"] QLabel#monitoringDot { color: #ffd874; }
QPushButton {
    min-height: 34px;
    padding: 4px 13px;
    border: 1px solid #493767;
    border-radius: 9px;
    background: #251c40;
    color: #f1eaff;
    font-weight: 600;
}
QPushButton:hover { background: #382955; border-color: #8059bd; }
QPushButton:pressed { background: #211535; }
QPushButton:disabled { color: #837393; background: #171223; border-color: #30243e; }
QPushButton#primaryButton {
    color: #ffffff;
    border-color: #9868ff;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #713bce, stop:1 #087f9c);
}
QPushButton#primaryButton:hover { background: #8050df; }
QToolButton {
    padding: 5px 8px;
    border: 1px solid #493767;
    border-radius: 7px;
    background: #241a38;
    color: #e9dfff;
}
QLineEdit, QDateEdit, QSpinBox, QComboBox, QTimeEdit {
    min-height: 30px;
    padding: 3px 8px;
    border: 1px solid #4b3866;
    border-radius: 8px;
    background: #171027;
    color: #eef3ff;
    selection-background-color: #6842bc;
}
QTableWidget {
    gridline-color: #38264f;
    background: #171128;
    alternate-background-color: #211734;
    border: 1px solid #45315f;
    border-radius: 9px;
    selection-background-color: #49317f;
    selection-color: #ffffff;
}
QTabWidget::pane {
    border: 1px solid #45315f;
    border-radius: 9px;
    background: #171128;
}
QTabBar::tab {
    min-width: 108px;
    padding: 8px 12px;
    border: 1px solid transparent;
    border-bottom: 0;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    background: #211833;
    color: #b8add3;
}
QTabBar::tab:selected {
    border-color: #45315f;
    background: #251c40;
    color: #f1f5ff;
}
QCheckBox { spacing: 9px; color: #eee3ff; }
QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border: 1px solid #654b83;
    border-radius: 5px;
    background: #171027;
}
QCheckBox::indicator:checked {
    border-color: #43d6ed;
    background: #7546ca;
}
QHeaderView::section {
    padding: 8px;
    border: 0;
    border-bottom: 1px solid #4d3769;
    background: #281c40;
    color: #d2c0ed;
    font-weight: 650;
}
QProgressBar {
    height: 9px;
    border: 0;
    border-radius: 4px;
    background: #302047;
    text-align: center;
}
QProgressBar::chunk {
    border-radius: 4px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #39d5ef, stop:1 #9a68f5);
}
QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { width: 10px; background: #140e22; }
QScrollBar::handle:vertical { background: #4d366e; border-radius: 5px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""
