"""Thème de Lilian, repris de la version Android de l'application.

Les couleurs ne sont pas inventées : elles sont celles de `fr.lilian.quantum`, relevées dans l'application mobile
pour que les deux versions se ressemblent. Le fond très sombre (#111418, #1B2229) met en valeur les molécules et
les surfaces ; le bleu #3A6FD8 marque ce qui agit, le cyan #00B0FF ce qui est sélectionné, le vert #2ECC71 ce qui a
réussi, l'orange #FF9800 ce qui avertit et le rouge #FF8A80 ce qui échoue.

Les couleurs d'éléments (CPK) et celles des lobes sont aussi celles de la version mobile, pour qu'une même molécule
donne la même image sur les deux plateformes.
"""
from PySide6.QtGui import QColor

# ---------------------------------------------------------------------------- palette
BG_DEEP = "#111418"          # fond de l'application
BG_PANEL = "#1B2229"         # fond des panneaux et des zones de saisie
BG_RAISED = "#232A33"        # éléments en relief (onglets actifs, en-têtes)
LINE = "#333B45"             # filets et bordures
TEXT = "#E6E9F0"
TEXT_DIM = "#9AA3B2"

BLUE = "#3A6FD8"             # action principale
CYAN = "#00B0FF"             # sélection, mise en avant
CYAN_SOFT = "#80D8FF"
GREEN = "#2ECC71"            # réussite
GREEN_SOFT = "#81C784"
AMBER = "#FFD54F"            # attention douce
ORANGE = "#FF9800"           # avertissement
RED = "#FF8A80"              # erreur
RED_STRONG = "#E53935"
GREY = "#777777"
SLATE = "#607D8B"

# lobes : positif / négatif, et Fukui f− / f+
LOBE_POS = (74, 134, 245)    # #4A86F5
LOBE_NEG = (240, 80, 80)     # #F05050
FUKUI_MINUS = (57, 181, 74)  # #39B54A
FUKUI_PLUS = (255, 152, 0)   # #FF9800

# repères d'axes
AXIS = {"x": "#E53935", "y": "#43A047", "z": "#1E88E5"}

# cinq niveaux de difficulté du criblage, du plus léger au plus lourd
DIFFICULTY = {1: (129, 199, 132), 2: (79, 195, 247), 3: (255, 213, 79), 4: (255, 152, 0), 5: (255, 138, 128)}

VIEW_BG = QColor(17, 20, 24)         # fond des vues 2D/3D (identique au fond mobile)


def c(hexa: str, alpha: int = 255) -> QColor:
    q = QColor(hexa)
    q.setAlpha(alpha)
    return q


# ---------------------------------------------------------------------------- feuille de style
def stylesheet() -> str:
    """Feuille de style de toute l'application. Les vues 2D et 3D peignent leur propre fond et ne sont pas
    concernées : seuls les panneaux, les menus, les fenêtres et les contrôles passent par ici."""
    return f"""
QWidget {{ background:{BG_DEEP}; color:{TEXT}; }}
QMainWindow, QDialog {{ background:{BG_DEEP}; }}
QToolTip {{ background:{BG_RAISED}; color:{TEXT}; border:1px solid {LINE}; padding:4px; }}

QLabel {{ background:transparent; }}
QLabel[dim="true"] {{ color:{TEXT_DIM}; }}

QGroupBox {{ background:{BG_PANEL}; border:1px solid {LINE}; border-radius:6px; margin-top:9px; padding-top:4px; }}
QGroupBox::title {{ subcontrol-origin:margin; left:9px; padding:0 5px; color:{CYAN}; font-weight:bold; }}

QPushButton, QToolButton {{
    background:{BG_RAISED}; color:{TEXT}; border:1px solid {LINE}; border-radius:5px; padding:5px 9px; }}
QPushButton:hover, QToolButton:hover {{ background:#2C3542; border-color:{BLUE}; }}
QPushButton:pressed, QToolButton:pressed {{ background:#1A212A; }}
QPushButton:disabled, QToolButton:disabled {{ color:#5C6472; background:#1A1F26; border-color:#262C34; }}
QPushButton:checked, QToolButton:checked {{ background:{BLUE}; border-color:{CYAN}; color:white; }}
QPushButton#go {{ background:{BLUE}; color:white; font-weight:bold; border:1px solid {CYAN}; }}
QPushButton#go:hover {{ background:#4A7FE8; }}
QPushButton#go:disabled {{ background:#2A3C5C; color:#8795AB; border-color:#2A3C5C; }}
/* « Animer » est VERT dans les deux thèmes. En mode sombre, #go est bleu — la couleur d'un lancement —
   alors que l'animation est l'action qu'on cherche du regard une fois le scan fini. */
QPushButton#play {{ background:#1f7a3a; color:white; font-weight:bold; border:1px solid #16602c; }}
QPushButton#play:hover {{ background:#249147; }}
QPushButton#play:disabled {{ background:#2B4435; color:#8FA596; border-color:#2B4435; }}
QPushButton#stop {{ background:{RED_STRONG}; color:white; font-weight:bold; border:1px solid #B71C1C; }}
QPushButton#stop:disabled {{ background:#4A2A2A; color:#9A8181; border-color:#4A2A2A; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background:{BG_PANEL}; color:{TEXT}; border:1px solid {LINE}; border-radius:4px; padding:3px 5px;
    selection-background-color:{BLUE}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border-color:{CYAN}; }}
QComboBox QAbstractItemView {{
    background:{BG_PANEL}; color:{TEXT}; border:1px solid {LINE}; selection-background-color:{BLUE}; }}

QCheckBox, QRadioButton {{ background:transparent; spacing:6px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width:14px; height:14px; }}
QCheckBox::indicator:unchecked {{ background:#3B434F; border:2px solid #7D879A; border-radius:3px; }}
QCheckBox::indicator:unchecked:hover {{ border-color:{CYAN}; }}
QCheckBox::indicator:checked {{ background:{CYAN}; border:2px solid #BDE9FF; border-radius:3px; }}
QRadioButton::indicator:unchecked {{ background:#3B434F; border:2px solid #7D879A; border-radius:7px; }}
QRadioButton::indicator:checked {{ background:{CYAN}; border:2px solid #BDE9FF; border-radius:7px; }}

QTabWidget::pane {{ background:{BG_PANEL}; border:1px solid {LINE}; border-radius:5px; }}
QTabBar::tab {{ background:{BG_DEEP}; color:{TEXT_DIM}; border:1px solid {LINE}; border-bottom:none;
    padding:5px 11px; margin-right:2px; border-top-left-radius:5px; border-top-right-radius:5px; }}
QTabBar::tab:selected {{ background:{BG_RAISED}; color:{CYAN}; font-weight:bold; }}
QTabBar::tab:hover {{ color:{TEXT}; }}

QHeaderView::section {{ background:{BG_RAISED}; color:{CYAN_SOFT}; border:none; border-right:1px solid {LINE};
    border-bottom:1px solid {LINE}; padding:4px 6px; font-weight:bold; }}
QTableWidget, QTableView, QListWidget, QTreeWidget {{
    background:{BG_PANEL}; alternate-background-color:#1F262E; color:{TEXT}; border:1px solid {LINE};
    gridline-color:{LINE}; selection-background-color:{BLUE}; selection-color:white; }}

QMenuBar {{ background:{BG_DEEP}; color:{TEXT}; }}
QMenuBar::item:selected {{ background:{BG_RAISED}; color:{CYAN}; }}
QMenu {{ background:{BG_PANEL}; color:{TEXT}; border:1px solid {LINE}; }}
QMenu::item:selected {{ background:{BLUE}; color:white; }}
QMenu::separator {{ height:1px; background:{LINE}; margin:4px 8px; }}

QProgressBar {{ background:{BG_PANEL}; border:1px solid {LINE}; border-radius:4px; text-align:center;
    color:{TEXT}; }}
QProgressBar::chunk {{ background:{BLUE}; border-radius:3px; }}

QScrollBar:vertical {{ background:{BG_DEEP}; width:11px; margin:0; }}
QScrollBar::handle:vertical {{ background:#39434F; border-radius:5px; min-height:24px; }}
QScrollBar::handle:vertical:hover {{ background:{BLUE}; }}
QScrollBar:horizontal {{ background:{BG_DEEP}; height:11px; margin:0; }}
QScrollBar::handle:horizontal {{ background:#39434F; border-radius:5px; min-width:24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}

QSplitter::handle {{ background:{LINE}; }}
QDockWidget {{ color:{TEXT}; titlebar-close-icon:none; }}
QDockWidget::title {{ background:{BG_RAISED}; padding:5px 5px 5px 7px; color:{CYAN}; font-weight:bold; }}
/* Les croix de fermeture des panneaux sont dessinées en gris sombre par le style : sur un fond sombre elles
   disparaissaient. Un fond clair sous l'icône les rend visibles. */
QDockWidget::close-button, QDockWidget::float-button {{
    background:#C8CEDA; border:1px solid #8A93A4; border-radius:3px; padding:0; margin:2px; }}
QDockWidget::close-button:hover {{ background:#E57373; }}
QDockWidget::float-button:hover {{ background:#9FC1F0; }}
QTabBar::close-button {{ background:#C8CEDA; border-radius:2px; }}
QTabBar::close-button:hover {{ background:#E57373; }}

QPlainTextEdit#journal, QPlainTextEdit#console {{
    background:#0E1115; color:#C8D0DC; border:1px solid {LINE}; border-radius:4px; font-size:11px; }}
QLabel#status {{ background:{BG_PANEL}; border:1px solid {LINE}; border-radius:4px; padding:4px 6px; }}
QGroupBox#res::title {{ color:{GREEN_SOFT}; }}
"""


MODES = ("clair", "sombre")


def apply(app, mode: str = "sombre") -> None:
    """Applique le mode choisi. « clair » rend l'apparence d'avant l'étape 17 (style par défaut du système)."""
    app.setStyleSheet(stylesheet() if mode == "sombre" else LIGHT_EXTRA)


# En mode clair on laisse faire le style du système — c'est exactement l'aspect d'avant — et on n'ajoute que le
# strict nécessaire : les repères de couleur des panneaux, pour que vert et rouge veuillent dire la même chose
# dans les deux modes.
LIGHT_EXTRA = """
QPushButton#go{background:#1f7a3a;color:white;font-weight:bold;border:1px solid #16602c;padding:5px 9px;
    border-radius:4px;}
QPushButton#go:hover{background:#249147;}
QPushButton#go:disabled{background:#9ab8a4;color:#eef5f0;}
QPushButton#play{background:#1f7a3a;color:white;font-weight:bold;border:1px solid #16602c;padding:5px 9px;
    border-radius:4px;}
QPushButton#play:hover{background:#249147;}
QPushButton#play:disabled{background:#9ab8a4;color:#eef5f0;}
QPushButton#stop{background:#a3271f;color:white;font-weight:bold;border:1px solid #7d1d17;padding:5px 9px;
    border-radius:4px;}
QPushButton#stop:disabled{background:#c9a9a6;color:#f6eceb;}
QLabel#status{background:#eef2fb;border:1px solid #c3cbe0;border-radius:4px;padding:3px 5px;}
QPlainTextEdit#journal, QPlainTextEdit#console{background:#1e2028;color:#d8dce6;border:1px solid #42465a;
    border-radius:4px;font-size:11px;}
QGroupBox{border:1px solid #c3cbe0;border-radius:5px;margin-top:8px;}
QGroupBox::title{subcontrol-origin:margin;left:7px;padding:0 4px;font-weight:bold;color:#1f3d7a;}
"""

# ---------------------------------------------------------------------------- barres d'outils des vues 2D et 3D
# Elles restent CLAIRES dans les deux modes, à la demande de l'utilisateur : ce sont des palettes posées sur le
# dessin, et un fond sombre y rendait les crayons et les cycles illisibles. Chaque déclaration est complète
# (fond ET couleur du texte) : sans cela, le fond de la feuille de style de l'application passait au travers et on
# obtenait du texte sombre sur un bouton sombre.
BAR_CSS = """
QFrame#bar{background:rgba(247,247,250,240);border:1px solid #b9b9c2;border-radius:6px;}
QFrame#bar QLabel{background:transparent;color:#1a1c20;}
QFrame#bar QToolButton, QFrame#bar QPushButton{
    background:rgba(255,255,255,0);color:#1a1c20;border:none;padding:3px;border-radius:4px;font-weight:bold;}
QFrame#bar QToolButton:hover, QFrame#bar QPushButton:hover{background:#dfe6f5;color:#101216;}
QFrame#bar QToolButton:checked, QFrame#bar QPushButton:checked{background:#9db8ee;color:#101216;}
QFrame#bar QToolButton:disabled, QFrame#bar QPushButton:disabled{color:#9a9aa2;background:transparent;}
QFrame#bar QComboBox, QFrame#bar QSpinBox, QFrame#bar QDoubleSpinBox, QFrame#bar QLineEdit{
    background:white;color:#1a1c20;border:1px solid #b9b9c2;border-radius:4px;padding:2px 6px;}
QFrame#bar QComboBox QAbstractItemView{
    background:white;color:#1a1c20;selection-background-color:#9db8ee;selection-color:#101216;}
QFrame#bar QCheckBox{background:transparent;color:#1a1c20;}
QFrame#bar QCheckBox::indicator{width:14px;height:14px;}
QFrame#bar QCheckBox::indicator:unchecked{background:white;border:1px solid #8d939e;border-radius:3px;}
QFrame#bar QCheckBox::indicator:checked{background:#2f6fd0;border:1px solid #2f6fd0;border-radius:3px;}
QFrame#bar QToolButton#shape{background:#a9a9b0;color:white;padding:3px 9px;}
QFrame#bar QToolButton#shape:checked{background:#2fb344;color:white;}
QFrame#bar QToolButton#txt{padding:3px 8px;}
QFrame#bar QToolButton#lock{padding:3px 8px;color:#444;}
QFrame#bar QToolButton#lock:checked{background:#d32f2f;color:white;}
"""
