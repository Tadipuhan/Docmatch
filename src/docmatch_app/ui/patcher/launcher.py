"""Offline DocMatch launcher. Qt-only animation; no video, network or new dependencies."""
from __future__ import annotations
import json
import math
import logging
from pathlib import Path
from PySide6.QtCore import (Qt, QTimer, QRectF, QPointF, Property, QPropertyAnimation,
                            QEasingCurve, QSettings, QElapsedTimer, QEvent)
from PySide6.QtGui import (QPainter, QPainterPath, QColor, QPen, QBrush, QLinearGradient,
                           QRadialGradient, QFont, QPixmap, QKeySequence, QShortcut)
from PySide6.QtWidgets import (QMainWindow, QWidget, QPushButton, QLabel, QVBoxLayout,
                               QHBoxLayout, QCheckBox, QGraphicsOpacityEffect, QDialog,
                               QPlainTextEdit, QMessageBox, QDialogButtonBox, QSizePolicy)

VERSION = '1.8.38.3.9.2'
PATCHER_VERSION = '1.0.0'


def font(size, bold=False):
    f = QFont('Segoe UI'); f.setPixelSize(max(1, int(size)))
    f.setBold(bold)
    return f


def path_from(points):
    p = QPainterPath(QPointF(*points[0]))
    for point in points[1:]: p.lineTo(QPointF(*point))
    return p


class AnimatedBackdrop(QWidget):
    """A small set of vector paths at 30 fps; no frame decoding or pixmap cache."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.motion = True
        self.phase = 0.0
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    def set_motion(self, enabled):
        self.motion = bool(enabled)
        self.sync_timer()
        self.update()

    def sync_timer(self):
        active = self.motion and self.isVisible() and not self.window().isMinimized()
        if active and not self.timer.isActive():
            self.clock.start(); self.timer.start()
        elif not active:
            self.timer.stop()

    def showEvent(self, event):
        super().showEvent(event); self.sync_timer()

    def hideEvent(self, event):
        self.timer.stop(); super().hideEvent(event)

    def tick(self):
        self.phase = (self.phase + min(0.1, self.clock.restart()/1000.0)*0.48) % (2*math.pi)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(self.width()/1200, self.height()/680)
        bg = QLinearGradient(0, 0, 1200, 680)
        bg.setColorAt(0, QColor('#190c10')); bg.setColorAt(.5, QColor('#101012')); bg.setColorAt(1, QColor('#210b11'))
        p.fillRect(QRectF(0,0,1200,680), QBrush(bg))
        t = self.phase
        # Soft moving illumination underneath independent vector ribbons.
        glow = QRadialGradient(QPointF(1050+40*math.sin(t), 600+25*math.cos(t)), 430)
        glow.setColorAt(0,QColor(125,5,18,85)); glow.setColorAt(1,QColor(125,5,18,0))
        p.fillRect(QRectF(0,0,1200,680),QBrush(glow))
        for side in (0,1):
            p.save()
            if side: p.translate(1200,680); p.rotate(180)
            for i in range(3):
                d = 18*math.sin(t+i*.63+side*1.3)
                y = 140+i*46+d
                ribbon = QPainterPath(QPointF(-40,y))
                ribbon.cubicTo(170, y-155+d, 300, 75-i*16, 520+i*54,-40)
                ribbon.lineTo(QPointF(520+i*54,-75))
                ribbon.cubicTo(270,18-i*20,140,y-190,-40,y-55)
                ribbon.closeSubpath()
                grad = QLinearGradient(0,0,500,y)
                grad.setColorAt(0,QColor(80,5,15,20)); grad.setColorAt(.45,QColor(190,12,26,90-i*14)); grad.setColorAt(1,QColor(80,4,13,12))
                p.fillPath(ribbon,QBrush(grad))
                line = QPainterPath(QPointF(-40,y)); line.cubicTo(170,y-155+d,300,75-i*16,520+i*54,-40)
                p.setPen(QPen(QColor(245,30,47,115-i*25),1.1));p.drawPath(line)
            p.restore()
        p.end()


class NeonButton(QPushButton):
    """Native QPushButton input/accessibility with custom neon painting."""
    def __init__(self, label, kind, parent=None):
        super().__init__(label, parent)
        self.kind = kind
        self._glow = 0.0
        self._press = 0.0
        self._hovered = False
        self._keyboard_focus = False
        self.motion = True
        self.setMinimumSize(250, 174)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(label)
        self.setAccessibleDescription('Buka Pemeriksaan (Alt+1)' if kind=='inspection' else 'Buka Template Manager (Alt+2)')
        self.hover_anim = QPropertyAnimation(self, b'glow', self)
        self.press_anim = QPropertyAnimation(self, b'press_amount', self)
        self.pressed.connect(lambda: self.animate(self.press_anim, self._press, 1., 95))
        self.released.connect(lambda: self.animate(self.press_anim, self._press, 0., 135))

    def get_glow(self): return self._glow
    def set_glow(self, value): self._glow = float(value); self.update()
    glow = Property(float, get_glow, set_glow)
    def get_press(self): return self._press
    def set_press(self, value): self._press = float(value); self.update()
    press_amount = Property(float, get_press, set_press)

    def animate(self, animation, start, end, duration):
        animation.stop()
        if not self.motion:
            if animation is self.hover_anim: self.set_glow(end)
            else: self.set_press(end)
            return
        animation.setDuration(duration); animation.setStartValue(start); animation.setEndValue(end)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic); animation.start()

    def sync_hover(self):
        self.animate(self.hover_anim,self._glow,float(self._hovered or self._keyboard_focus),180)

    def set_motion(self, enabled):
        self.motion = bool(enabled); self.press_anim.stop(); self.set_press(0); self.sync_hover()

    def event(self,event):
        # These cards already carry visible labels. Suppress native tooltip popups
        # (which can render as a black rectangle on Windows with the launcher theme).
        if event.type()==QEvent.Type.ToolTip:
            event.accept();return True
        return super().event(event)

    def enterEvent(self,event):
        super().enterEvent(event); self._hovered=True; self.sync_hover()
    def leaveEvent(self,event):
        super().leaveEvent(event); self._hovered=False; self.sync_hover()
    def focusInEvent(self,event):
        super().focusInEvent(event)
        self._keyboard_focus=event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)
        self.sync_hover()
    def focusOutEvent(self,event):
        super().focusOutEvent(event); self._keyboard_focus=False; self.sync_hover()
    def hideEvent(self,event):
        self.hover_anim.stop();self.press_anim.stop();self._hovered=False;self._keyboard_focus=False;self.set_glow(0.);self.set_press(0.)
        super().hideEvent(event)

    def mousePressEvent(self,event):
        self._keyboard_focus=False;self.sync_hover();super().mousePressEvent(event)

    def draw_icon(self,p,cx,cy,scale):
        p.save();p.translate(cx,cy);p.scale(scale,scale)
        p.setBrush(Qt.BrushStyle.NoBrush)
        silver=QColor('#eee9eb'); red=QColor('#ff394c')
        p.setPen(QPen(silver,4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
        if self.kind=='inspection':
            p.drawPath(path_from([(-27,29),(-27,-32),(5,-32),(22,-15),(22,0)]))
            p.drawPath(path_from([(5,-32),(5,-15),(22,-15)]))
            p.drawLine(QPointF(-17,-12),QPointF(-5,-12));p.drawLine(QPointF(-17,0),QPointF(3,0))
            p.drawLine(QPointF(-27,29),QPointF(-6,29))
            p.setPen(QPen(red,5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            p.drawEllipse(QPointF(15,17),15,15);p.drawLine(QPointF(26,28),QPointF(39,40))
        else:
            for y in (5,20): p.drawPath(path_from([(-36,y),(0,y+18),(36,y)]))
            p.setPen(QPen(red,4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path_from([(0,-33),(36,-14),(0,5),(-36,-14),(0,-33)]))
        p.restore()

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height(); g=self._glow
        p.translate(w/2,h/2);p.scale(1-.025*self._press,1-.025*self._press);p.translate(-w/2,-h/2)
        r=QRectF(14,14,w-28,h-28)
        # Cheap layered strokes instead of a blurred full-window effect.
        for spread in (11,8,5,3):
            p.setPen(QPen(QColor(255,18,42,int((2+g*11)*(12-spread)/3)),2.7));p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-spread,-spread,spread,spread),17+spread,17+spread)
        fill=QLinearGradient(r.topLeft(),r.bottomRight());fill.setColorAt(0,QColor(53+int(34*g),15,22));fill.setColorAt(.5,QColor('#231217'));fill.setColorAt(1,QColor(26+int(22*g),9,14))
        p.setBrush(QBrush(fill));p.setPen(QPen(QColor(190+int(65*g),25+int(37*g),42+int(20*g)),1.4+g*.8));p.drawRoundedRect(r,17,17)
        shine=QLinearGradient(r.topLeft(),r.bottomRight());shine.setColorAt(0,QColor(245,46,61,48+int(25*g)));shine.setColorAt(.6,QColor(245,46,61,0))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(shine))
        clip=QPainterPath();clip.addRoundedRect(r,17,17);p.save();p.setClipPath(clip)
        poly=path_from([(r.left(),r.top()),(r.right(),r.top()),(r.left(),r.bottom())]);poly.closeSubpath();p.drawPath(poly);p.restore()
        line=QLinearGradient(r.left()+15,r.bottom(),r.right()-15,r.bottom());line.setColorAt(0,QColor(255,33,53,0));line.setColorAt(.5,QColor(255,130 if g else 60,140 if g else 72,255));line.setColorAt(1,QColor(255,33,53,0))
        p.setPen(QPen(QBrush(line),2.2+g));p.drawLine(QPointF(r.left()+17,r.bottom()-1),QPointF(r.right()-17,r.bottom()-1))
        self.draw_icon(p,w/2,h*.38,min(w/370,h/200,1.05))
        size=min(30,max(17,int(w/(len(self.text())*.60+3))))
        p.setFont(font(size,True));p.setPen(QColor('#f7f3f4'));p.drawText(QRectF(25,h*.64,w-50,h*.23),Qt.AlignmentFlag.AlignCenter,self.text())
        p.setPen(QPen(QColor('#ff354a'),2.5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin));x=w-37;y=h*.76
        p.drawPath(path_from([(x-6,y-7),(x+1,y),(x-6,y+7)]))
        p.end()


class LauncherWindow(QMainWindow):
    def __init__(self, inspection_factory, asset_dir):
        super().__init__()
        self.inspection_factory=inspection_factory
        self.inspection=None
        self.transitioning=False
        self.closing=False
        self.settings=QSettings('DocMatch','DocMatchLauncher')
        self.setWindowTitle('DocMatch Patcher')
        self.resize(1100,650);self.setMinimumSize(820,570)
        self.backdrop=AnimatedBackdrop();self.setCentralWidget(self.backdrop)
        self.setStyleSheet('QLabel{background:transparent;color:#f3eef0;font-family:Segoe UI,Arial;} QCheckBox{background:transparent;color:#e1d7da;font-size:13px;padding:6px;} QCheckBox::indicator{width:18px;height:18px;}')
        root=QVBoxLayout(self.backdrop);root.setContentsMargins(40,20,40,15);root.setSpacing(10)
        self.content=QWidget();self.content.setStyleSheet('background:transparent;');root.addWidget(self.content,1)
        body=QVBoxLayout(self.content);body.setContentsMargins(0,0,0,0);body.setSpacing(8)
        body.addStretch(1)
        self.logo=QLabel();self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix=QPixmap(str(Path(asset_dir)/'docmatch_launcher_logo.png'))
        if not pix.isNull(): self.logo.setPixmap(pix.scaled(124,96,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        else: self.logo.setText('DocMatch');self.logo.setFont(font(28,True))
        body.addWidget(self.logo)
        title=QLabel('DocMatch <span style="color:#ff354a">Patcher</span>');title.setFont(font(46,True));title.setAlignment(Qt.AlignmentFlag.AlignCenter);body.addWidget(title)
        subtitle=QLabel('—   Main Menu   —');subtitle.setFont(font(24,True));subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter);body.addWidget(subtitle)
        hint=QLabel('Pilih modul untuk memulai');hint.setFont(font(18));hint.setStyleSheet('color:#c5b9bd;');hint.setAlignment(Qt.AlignmentFlag.AlignCenter);body.addWidget(hint)
        body.addSpacing(14)
        buttons=QHBoxLayout();buttons.setSpacing(10);buttons.addStretch(1)
        self.check_button=NeonButton('Pemeriksaan','inspection');self.template_button=NeonButton('Template Manager','template')
        for button in (self.check_button,self.template_button):
            button.setMaximumWidth(420);button.setMinimumHeight(174);button.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding);buttons.addWidget(button,5)
        buttons.addStretch(1);body.addLayout(buttons,4);body.addStretch(1)
        status=QHBoxLayout();version=QLabel(f'Patcher v{PATCHER_VERSION}  |  DocMatch v{VERSION}  |  Offline');version.setFont(font(13));version.setStyleSheet('color:#d9cfd2;');status.addWidget(version);status.addStretch(1)
        self.motion_check=QCheckBox('Animasi aktif');status.addWidget(self.motion_check);root.addLayout(status)
        self.opacity=QGraphicsOpacityEffect(self.content);self.content.setGraphicsEffect(self.opacity);self.opacity.setOpacity(1.);self.opacity.setEnabled(False)
        self.fade=QPropertyAnimation(self.opacity,b'opacity',self);self.fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.pending_action=None;self.fade.finished.connect(self._fade_finished)
        self.check_button.clicked.connect(self.open_inspection);self.template_button.clicked.connect(self.open_templates)
        self.motion_check.setChecked(self.settings.value('motion',True,type=bool));self.motion_check.toggled.connect(self.set_motion);self.set_motion(self.motion_check.isChecked())
        self.shortcut1=QShortcut(QKeySequence('Alt+1'),self);self.shortcut1.activated.connect(self.check_button.click)
        self.shortcut2=QShortcut(QKeySequence('Alt+2'),self);self.shortcut2.activated.connect(self.template_button.click)

    def set_motion(self,enabled):
        self.settings.setValue('motion',bool(enabled));self.backdrop.set_motion(enabled)
        self.check_button.set_motion(enabled);self.template_button.set_motion(enabled)
        if not enabled:
            self.fade.stop();self.opacity.setOpacity(1.);self.opacity.setEnabled(False)
            if self.pending_action is not None: self._fade_finished()

    def changeEvent(self,event):
        super().changeEvent(event)
        if hasattr(self,'backdrop'): self.backdrop.sync_timer()

    def showEvent(self,event):
        super().showEvent(event)
        if hasattr(self,'fade') and self.motion_check.isChecked():
            self.fade.stop();self.opacity.setEnabled(True);self.fade.setDuration(220);self.fade.setStartValue(.28);self.fade.setEndValue(1.);self.fade.start()

    def _fade_finished(self):
        action=self.pending_action;self.pending_action=None
        self.opacity.setOpacity(1.);self.opacity.setEnabled(False)
        if action is not None: action()

    def open_inspection(self):
        if self.transitioning: return
        self.transitioning=True
        if self.motion_check.isChecked():
            self.fade.stop();self.opacity.setEnabled(True);self.pending_action=self._show_inspection
            self.fade.setDuration(160);self.fade.setStartValue(self.opacity.opacity());self.fade.setEndValue(.18);self.fade.start()
        else: self._show_inspection()

    def _show_inspection(self):
        # Keep the original inspection window and its close/autosave logic intact.
        try:
            if self.inspection is None:
                self.inspection=self.inspection_factory(self.restore_launcher,self.return_to_menu)
            self.inspection.show();self.inspection.raise_();self.inspection.activateWindow();self.hide()
        except Exception as exc:
            logging.exception('Launcher could not open inspection')
            self.inspection=None;self.show();QMessageBox.critical(self,'Pemeriksaan gagal dibuka',str(exc))
        finally: self.transitioning=False

    def return_to_menu(self):
        # Keep the active workspace in memory so a menu visit does not lose edits.
        if self.inspection is None or self.closing: return
        self.show();self.inspection.hide();self.raise_();self.activateWindow()

    def restore_launcher(self):
        self.inspection=None
        if not self.closing:
            self.show();self.raise_();self.activateWindow()

    def closeEvent(self,event):
        self.closing=True;self.pending_action=None;self.fade.stop();self.backdrop.timer.stop()
        if self.inspection is not None and not self.inspection.close():
            self.closing=False;event.ignore();self.backdrop.sync_timer();return
        super().closeEvent(event)

    def open_templates(self):
        if self.transitioning: return
        self.transitioning=True
        try: self._template_dialog()
        finally: self.transitioning=False

    def _template_dialog(self):
        self.backdrop.timer.stop()
        try:
            from docmatch_app.ui.template_manager.template_workspace import TemplateWorkspace
            dialog=TemplateWorkspace(self)
            if dialog.choose_mode():dialog.exec()
        except Exception as exc:
            logging.exception('Template Manager could not open')
            QMessageBox.critical(self,'Template Manager gagal dibuka',f'{type(exc).__name__}: {exc!s}' if str(exc) else f'{type(exc).__name__}: Tidak ada detail exception. Periksa log aplikasi.')
        finally:
            self.backdrop.sync_timer()
