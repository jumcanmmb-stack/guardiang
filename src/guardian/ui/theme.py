"""Visual theme inspired by Guardian's dark navy reference dashboard."""

GUARDIAN_THEME = """
QWidget {
    color: #edf3ff;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 10pt;
}
QMainWindow, QWidget#appShell, QWidget#pageCanvas {
    background: #070d1d;
}
QWidget#topBar {
    background: #0b1328;
    border-bottom: 1px solid #1e2c4a;
}
QLabel#topBarTitle { color: #f2f6ff; font-size: 14pt; font-weight: 700; }
QPushButton#menuButton {
    min-height: 0;
    padding: 0;
    background: #152342;
    border: 1px solid #334970;
    border-radius: 9px;
}
QPushButton#menuButton:hover, QPushButton#menuButton:checked {
    background: #17447e;
    border-color: #2586e8;
}
QWidget#navigation {
    background: #0b1328;
    border-right: 1px solid #1e2c4a;
}
QLabel#brandMark {
    color: #16d4fb;
    background: #102346;
    border: 1px solid #05b8e8;
    border-radius: 20px;
    font-size: 24pt;
    font-weight: 700;
}
QLabel#brandTitle { color: #f4f7ff; font-size: 13pt; font-weight: 700; }
QLabel#brandTagline, QLabel#muted { color: #9eafd2; }
QPushButton#navButton {
    text-align: left;
    padding: 12px 13px;
    border: 1px solid transparent;
    border-radius: 10px;
    color: #b7c5e3;
    background: transparent;
    font-weight: 600;
}
QPushButton#navButton:hover { background: #152342; color: #f2f6ff; }
QPushButton#navButton:checked {
    color: #ffffff;
    border-color: #1767d7;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #1260d9, stop:1 #0c3a91);
}
QFrame#card {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #111c37, stop:1 #0c162d);
    border: 1px solid #263b65;
    border-radius: 16px;
}
QFrame#heroCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #101b39, stop:0.58 #0c1730, stop:1 #0c252e);
    border: 1px solid #27508c;
    border-radius: 18px;
}
QLabel#pageTitle { color: #f2f6ff; font-size: 22pt; font-weight: 700; }
QLabel#heroTitle { color: #e9f1ff; font-size: 23pt; font-weight: 700; }
QLabel#heroSubtitle { color: #b5c5e6; font-size: 11pt; }
QLabel#clockText { color: #cad7f2; font-size: 18pt; font-weight: 650; }
QLabel#cardTitle { color: #f1f5ff; font-size: 13pt; font-weight: 700; }
QLabel#metricValue { color: #f5f8ff; font-size: 22pt; font-weight: 700; }
QLabel#metricCaption { color: #9eafd2; font-size: 9pt; }
QFrame#statePill {
    color: #b7c9e8;
    background: #152342;
    border: 1px solid #304a77;
    border-radius: 10px;
    font-weight: 650;
}
QLabel#monitoringStatus { color: #b7c9e8; font-weight: 650; }
QLabel#monitoringDot { color: #93a3c0; }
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
    border: 1px solid #334970;
    border-radius: 9px;
    background: #152342;
    color: #eaf0ff;
    font-weight: 600;
}
QPushButton:hover { background: #1d3156; border-color: #4670a9; }
QPushButton:pressed { background: #11203e; }
QPushButton:disabled { color: #677795; background: #10182a; border-color: #202c43; }
QPushButton#primaryButton {
    color: #ffffff;
    border-color: #1378f2;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #1168ee, stop:1 #058dd8);
}
QPushButton#primaryButton:hover { background: #1682f5; }
QToolButton {
    padding: 5px 8px;
    border: 1px solid #334970;
    border-radius: 7px;
    background: #14213c;
    color: #dce8ff;
}
QLineEdit, QDateEdit, QSpinBox, QComboBox, QTimeEdit {
    min-height: 30px;
    padding: 3px 8px;
    border: 1px solid #31466f;
    border-radius: 8px;
    background: #0b1730;
    color: #eef3ff;
    selection-background-color: #1765c9;
}
QTableWidget {
    gridline-color: #213354;
    background: #0c162d;
    alternate-background-color: #101d37;
    border: 1px solid #273d66;
    border-radius: 9px;
    selection-background-color: #173d76;
    selection-color: #ffffff;
}
QTabWidget::pane {
    border: 1px solid #273d66;
    border-radius: 9px;
    background: #0c162d;
}
QTabBar::tab {
    min-width: 108px;
    padding: 8px 12px;
    border: 1px solid transparent;
    border-bottom: 0;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    background: #101b33;
    color: #9eafd2;
}
QTabBar::tab:selected {
    border-color: #273d66;
    background: #152342;
    color: #f1f5ff;
}
QCheckBox { spacing: 9px; color: #dce7fb; }
QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border: 1px solid #425a82;
    border-radius: 5px;
    background: #0b1730;
}
QCheckBox::indicator:checked {
    border-color: #17b9e8;
    background: #0874ca;
}
QHeaderView::section {
    padding: 8px;
    border: 0;
    border-bottom: 1px solid #2b426d;
    background: #111e3a;
    color: #b9cae9;
    font-weight: 650;
}
QProgressBar {
    height: 9px;
    border: 0;
    border-radius: 4px;
    background: #1b2a47;
    text-align: center;
}
QProgressBar::chunk {
    border-radius: 4px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #08cfae, stop:1 #0aa8e2);
}
QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { width: 10px; background: #0a1327; }
QScrollBar::handle:vertical { background: #293c61; border-radius: 5px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""
