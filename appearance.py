"""Studio-only appearance preferences. No LCD rendering or engine changes."""
import re
import sys

THEMES = ('Dark', 'Light', 'Follow Windows')
LIGHT = {'#171717':'#f5f6f8','#f5f5f5':'#20242b','#303030':'#ffffff','#666':'#a1a9b5','#454545':'#e5eaf2','#555':'#b5bfcd','#202020':'#edf0f5','#80aaff':'#326bc5','#c8c8c8':'#525d6b','#484848':'#c8ced8','#333333':'#cbd2dc'}

DARK={'#171717':'#181b20','#f5f5f5':'#edf0f5','#303030':'#292e36','#666':'#657080','#454545':'#384451','#555':'#475364','#202020':'#20252c','#80aaff':'#93b7ff','#c8c8c8':'#c6ceda','#484848':'#414a57','#333333':'#343d49'}

def windows_theme():
    if sys.platform == 'win32':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                return 'Light' if winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] else 'Dark'
        except OSError:
            pass
    return 'Dark'

def resolve_theme(value):
    return windows_theme() if value == 'Follow Windows' else value if value in THEMES else 'Dark'

def stylesheet(base, theme, scale=100):
    colors=LIGHT if theme=='Light' else DARK
    base = re.sub(r'#[0-9a-fA-F]+', lambda m: colors.get(m.group(),m.group()),base)
    base += '''
    QPushButton#primary{color:white} QPushButton:checked{color:white;background:#235bc0}
    QFrame#presetCard{background:palette(base);border:1px solid palette(mid);border-radius:10px}
    QFrame#presetCard QLabel,QFrame#metricCard QLabel{border:0;background:transparent}
    QFrame#metricCard{background:palette(base);border:1px solid palette(mid);border-radius:6px}
    QLabel#diagnosticGood{color:''' + ('#17633b' if theme=='Light' else '#88e4b4') + '''}
    QLabel#diagnosticWarning{color:''' + ('#855000' if theme=='Light' else '#f4ce88') + '''}
    QLabel#cardTitle{font-size:15px;font-weight:600}
    QLabel#sectionTitle{font-size:14px;font-weight:600;padding-top:8px;padding-bottom:3px;border-bottom:1px solid palette(mid)}
    QPushButton:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus{border:1px solid #6595ff}
    QListWidget#navigation::item:hover:!selected{background:palette(alternateBase)}
    QMenu::item:selected{background:#235bc0;color:#ffffff}
    QToolTip{background:palette(base);color:palette(text);border:1px solid palette(mid);padding:4px}
    QWidget:disabled{color:palette(mid)}
    '''
    return re.sub(r'font-size:(\d+)px',lambda m:f'font-size:{round(int(m.group(1))*scale/100)}px',base)

def apply(app, base, theme, scale):
    from PySide6.QtGui import QPalette,QColor
    p=QPalette(); R=QPalette.ColorRole
    light=theme=='Light'
    colors={R.Window:('#f5f6f8','#181b20'),R.WindowText:('#20242b','#edf0f5'),R.Base:('#ffffff','#222730'),R.AlternateBase:('#edf0f5','#292e36'),R.Text:('#20242b','#edf0f5'),R.Button:('#ffffff','#292e36'),R.ButtonText:('#20242b','#edf0f5'),R.Mid:('#a1a9b5','#657080'),R.Highlight:('#235bc0','#235bc0'),R.HighlightedText:('#ffffff','#ffffff'),R.ToolTipBase:('#ffffff','#292e36'),R.ToolTipText:('#20242b','#edf0f5'),R.PlaceholderText:('#687382','#a8a8a8')}
    for role, pair in colors.items():p.setColor(role,QColor(pair[0 if light else 1]))
    for role in (R.WindowText,R.Text,R.ButtonText):p.setColor(QPalette.ColorGroup.Disabled,role,QColor('#89919c' if light else '#858585'))
    app.setPalette(p);app.setStyleSheet(stylesheet(base,theme,scale))
