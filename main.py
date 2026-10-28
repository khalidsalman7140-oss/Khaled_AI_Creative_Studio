"""
Khaled AI Creative Studio — desktop prototype
Owner: Khaled Salman | © 2027
Real webcam preview + hand tracking + particle canvas.
"""
import os, sys, math, random, time
from dataclasses import dataclass
from typing import Optional

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

import cv2
import numpy as np
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QPointF
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QFont, QBrush
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QFrame, QComboBox, QSlider, QLineEdit, QMessageBox,
    QSplitter, QGridLayout
)

APP_NAME = "Khaled AI Creative Studio"
OWNER = "المهندس خالد سلمان"
COPYRIGHT = "Khaled AI Creative Studio © 2027 — جميع الحقوق محفوظة للمهندس خالد سلمان"
CONTACT = "783701365"

try:
    import mediapipe as mp
    MP_AVAILABLE = True
except Exception:
    MP_AVAILABLE = False


@dataclass
class HandState:
    x: float = 0.5
    y: float = 0.5
    detected: bool = False
    pinch: bool = False
    fist: bool = False
    peace: bool = False
    fingers: int = 0


class CameraWorker(QThread):
    frame_ready = Signal(object, object, str)
    error = Signal(str)

    def __init__(self, camera_index=0):
        super().__init__()
        self.camera_index = camera_index
        self.running = True
        self.last_state = HandState()
        self._hands = None
        if MP_AVAILABLE:
            try:
                self._hands = mp.solutions.hands.Hands(
                    static_image_mode=False, max_num_hands=2,
                    model_complexity=0, min_detection_confidence=0.55,
                    min_tracking_confidence=0.5)
            except Exception:
                self._hands = None

    def stop(self):
        self.running = False
        self.wait(1500)

    def run(self):
        cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened():
            self.error.emit("تعذر فتح الكاميرا. تحقق من الإذن وعدم استخدام تطبيق آخر لها.")
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        while self.running:
            ok, frame = cap.read()
            if not ok:
                self.msleep(20)
                continue
            frame = cv2.flip(frame, 1)
            state = HandState()
            status = "الكاميرا تعمل — ثبّت يدك داخل الإطار"
            if self._hands is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                try:
                    result = self._hands.process(rgb)
                    if result.multi_hand_landmarks:
                        hand = result.multi_hand_landmarks[0]
                        lm = hand.landmark
                        # Index fingertip is the cursor; thumb-index distance is pinch.
                        ix, iy = lm[8].x, lm[8].y
                        tx, ty = lm[4].x, lm[4].y
                        state.x, state.y = ix, iy
                        state.detected = True
                        state.pinch = math.hypot(ix-tx, iy-ty) < 0.055
                        tips = [8, 12, 16, 20]
                        bases = [6, 10, 14, 18]
                        extended = sum(1 for t,b in zip(tips,bases) if lm[t].y < lm[b].y)
                        state.fingers = extended
                        state.peace = lm[8].y < lm[6].y and lm[12].y < lm[10].y and lm[16].y > lm[14].y and lm[20].y > lm[18].y
                        state.fist = extended == 0 and not state.pinch
                        # Draw landmarks ourselves to avoid dependence on drawing helpers.
                        h, w = frame.shape[:2]
                        for point in lm:
                            cv2.circle(frame, (int(point.x*w), int(point.y*h)), 3, (50, 230, 180), -1)
                        cv2.circle(frame, (int(ix*w), int(iy*h)), 10, (0, 220, 255), 2)
                        status = "يد مكتشفة | قرصة: ضغط/رسم | ✌: I LOVE YOU | قبضة: مسح"
                except Exception:
                    status = "تتبّع اليد جارٍ إعادة المحاولة..."
            else:
                status = "الكاميرا تعمل؛ ثبّت MediaPipe لتفعيل تتبّع اليد" if not MP_AVAILABLE else "الكاميرا تعمل؛ تتبّع اليد غير متاح"
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            self.frame_ready.emit(rgb, state, status)
            self.msleep(12)
        cap.release()
        if self._hands:
            try: self._hands.close()
            except Exception: pass


class ArtCanvas(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 360)
        self.setMouseTracking(True)
        self.points = []
        self.particles = []
        self.color = QColor("#ff426d")
        self.mode = "رسم بالجسيمات"
        self.brush_size = 7
        self.cursor = QPointF(-100, -100)
        self.is_drawing = False
        self.last_point = None
        self.max_particles = 3000
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.animate)
        self._timer.start(16)

    def set_color(self, value):
        self.color = QColor(value)
        self.update()

    def set_mode(self, value):
        self.mode = value
        if value == "قلب":
            self.spawn_shape("heart")
        elif value == "وردة":
            self.spawn_shape("flower")
        elif value == "مجرة":
            self.spawn_shape("galaxy")

    def set_quality(self, value):
        self.max_particles = {"منخفضة":1000, "متوسطة":3000, "عالية":8000, "خرافية":15000}.get(value,3000)
        self.particles = self.particles[-self.max_particles:]

    def spawn(self, x, y, count=16, spread=12, color=None):
        c = color or self.color
        for _ in range(count):
            if len(self.particles) >= self.max_particles:
                self.particles.pop(0)
            a = random.random()*math.tau
            speed = random.uniform(0.4, 3.0)
            self.particles.append([x, y, math.cos(a)*speed, math.sin(a)*speed,
                                   random.uniform(2, max(3, self.brush_size)), 1.0,
                                   QColor(c)])

    def spawn_shape(self, shape):
        w, h = max(1,self.width()), max(1,self.height())
        cx, cy = w*0.5, h*0.48
        pts=[]
        if shape == "heart":
            for i in range(240):
                t = i/240*math.tau
                x = 16*math.sin(t)**3
                y = 13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t)
                pts.append((cx+x*8, cy-y*8))
        elif shape == "flower":
            for i in range(360):
                t=i/360*math.tau
                r=70+35*math.cos(6*t)
                pts.append((cx+r*math.cos(t), cy+r*math.sin(t)))
        else:
            for i in range(600):
                t=i/600*math.tau*9
                r=8+i/600*150
                pts.append((cx+r*math.cos(t), cy+r*math.sin(t)))
        for x,y in pts:
            self.spawn(x,y,1, color=self.color)
        self.update()

    def clear_art(self):
        self.points.clear()
        self.particles.clear()
        self.update()

    def draw_at(self, x, y):
        self.cursor = QPointF(x,y)
        self.spawn(x,y, 5 if self.is_drawing else 2)
        if self.is_drawing:
            if self.last_point:
                self.points.append((self.last_point[0], self.last_point[1], x, y, QColor(self.color), self.brush_size))
            self.last_point=(x,y)
        else:
            self.last_point=None
        self.update()

    def mousePressEvent(self, event):
        self.is_drawing=True
        self.last_point=(event.position().x(),event.position().y())
        self.draw_at(event.position().x(),event.position().y())
    def mouseMoveEvent(self, event):
        self.draw_at(event.position().x(),event.position().y())
    def mouseReleaseEvent(self, event):
        self.is_drawing=False
        self.last_point=None

    def animate(self):
        alive=[]
        for p in self.particles:
            p[0]+=p[2]; p[1]+=p[3]; p[3]+=0.015; p[5]-=0.006
            if p[5]>0 and -30<p[0]<self.width()+30 and -30<p[1]<self.height()+30:
                alive.append(p)
        self.particles=alive[-self.max_particles:]
        self.update()

    def paintEvent(self, event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#090b16"))
        # subtle star field
        painter.setPen(QPen(QColor(55,65,100,100),1))
        for i in range(60):
            x=(i*97+31)%max(1,self.width()); y=(i*53+17)%max(1,self.height())
            painter.drawPoint(x,y)
        for x1,y1,x2,y2,c,width in self.points:
            painter.setPen(QPen(c,width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
            painter.drawLine(QPointF(x1,y1),QPointF(x2,y2))
        for x,y,vx,vy,r,life,c in self.particles:
            c.setAlpha(max(0,min(255,int(255*life))))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(c))
            painter.drawEllipse(QPointF(x,y),r,r)
        painter.setPen(QPen(QColor("#d8b56d"),1))
        painter.drawRoundedRect(self.rect().adjusted(1,1,-2,-2),12,12)
        painter.setPen(QColor("#e9d5a3"))
        painter.setFont(QFont("Segoe UI",10))
        painter.drawText(16,24,"CREATIVE PARTICLE SPACE")
        painter.end()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1400, 850)
        self.setMinimumSize(1000,650)
        self.hand_state=HandState()
        self.last_gesture=""
        self.last_gesture_time=0
        self.voice_enabled=False
        self._build_ui()
        self.camera=CameraWorker()
        self.camera.frame_ready.connect(self.on_frame)
        self.camera.error.connect(self.on_camera_error)
        self.camera.start()
        self.gesture_timer=QTimer(self)
        self.gesture_timer.timeout.connect(self.process_gestures)
        self.gesture_timer.start(30)

    def _build_ui(self):
        root=QWidget(); root.setObjectName("root")
        layout=QVBoxLayout(root); layout.setContentsMargins(16,14,16,12); layout.setSpacing(10)
        top=QHBoxLayout()
        title=QLabel("✦ KHALED AI CREATIVE STUDIO")
        title.setObjectName("title")
        subtitle=QLabel("فنّك يبدأ من حركة يدك")
        subtitle.setObjectName("subtitle")
        top.addWidget(title); top.addStretch(); top.addWidget(subtitle)
        layout.addLayout(top)

        splitter=QSplitter(Qt.Orientation.Horizontal)
        left=QFrame(); left.setObjectName("panel")
        lv=QVBoxLayout(left)
        camtitle=QLabel("① الكاميرا — أنت والتحكم باليد"); camtitle.setObjectName("panelTitle")
        lv.addWidget(camtitle)
        self.camera_label=QLabel("جارٍ فتح الكاميرا…")
        self.camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_label.setMinimumSize(320,300); self.camera_label.setObjectName("camera")
        lv.addWidget(self.camera_label,1)
        self.status=QLabel("بدء تشغيل الكاميرا…"); self.status.setWordWrap(True); self.status.setObjectName("status")
        lv.addWidget(self.status)
        help_lbl=QLabel("السبابة: المؤشر  •  قرصة: رسم/اختيار  •  ✌: I LOVE YOU  •  قبضة: مسح")
        help_lbl.setWordWrap(True); help_lbl.setObjectName("hint"); lv.addWidget(help_lbl)
        splitter.addWidget(left)

        right=QFrame(); right.setObjectName("panel")
        rv=QVBoxLayout(right)
        arthead=QHBoxLayout()
        art_title=QLabel("② مساحة الإبداع — الرسم والجسيمات"); art_title.setObjectName("panelTitle")
        arthead.addWidget(art_title); arthead.addStretch()
        self.canvas=ArtCanvas()
        rv.addLayout(arthead); rv.addWidget(self.canvas,1)
        controls=QGridLayout()
        self.text_input=QLineEdit(); self.text_input.setPlaceholderText("اكتب أي اسم أو عبارة… / Type any text")
        text_btn=QPushButton("إظهار النص"); text_btn.clicked.connect(self.show_text)
        controls.addWidget(self.text_input,0,0,1,3); controls.addWidget(text_btn,0,3)
        for col,(label,color) in enumerate([("أحمر","#ff3158"),("أخضر","#42e6a4"),("أزرق","#4b9cff"),("ذهبي","#e7c36d"),("أصفر","#ffe45e")]):
            b=QPushButton(label); b.setStyleSheet(f"background:{color};color:#111;font-weight:700;")
            b.clicked.connect(lambda checked=False,c=color:self.canvas.set_color(c))
            controls.addWidget(b,1,col)
        self.mode_combo=QComboBox(); self.mode_combo.addItems(["رسم بالجسيمات","قلب","وردة","مجرة"])
        self.mode_combo.currentTextChanged.connect(self.canvas.set_mode)
        self.quality_combo=QComboBox(); self.quality_combo.addItems(["منخفضة","متوسطة","عالية","خرافية"])
        self.quality_combo.setCurrentText("متوسطة"); self.quality_combo.currentTextChanged.connect(self.canvas.set_quality)
        controls.addWidget(self.mode_combo,2,0,1,2); controls.addWidget(self.quality_combo,2,2)
        clear=QPushButton("مسح اللوحة"); clear.clicked.connect(self.canvas.clear_art)
        controls.addWidget(clear,2,3)
        rv.addLayout(controls)
        splitter.addWidget(right); splitter.setSizes([440,900])
        layout.addWidget(splitter,1)

        bottom=QHBoxLayout()
        self.voice_button=QPushButton("الصوت: غير مفعّل")
        self.voice_button.setToolTip("التعرف الصوتي يحتاج إضافة اختيارية موضحة في README")
        self.voice_button.clicked.connect(self.voice_info)
        bottom.addWidget(self.voice_button)
        bottom.addStretch()
        portrait=QLabel("Khaled Salman  •  AI Solutions Engineering")
        portrait.setObjectName("owner")
        bottom.addWidget(portrait)
        layout.addLayout(bottom)
        copyright_lbl=QLabel(COPYRIGHT+"  |  التواصل: "+CONTACT)
        copyright_lbl.setObjectName("copyright"); copyright_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(copyright_lbl)
        self.setCentralWidget(root)
        self.setStyleSheet("""
        QWidget#root {background:#080a12;color:#f2eee4;font-family:'Segoe UI',Arial;}
        QLabel#title {font-size:23px;font-weight:800;color:#e9c878;letter-spacing:1px;}
        QLabel#subtitle {font-size:14px;color:#b9a67c;}
        QFrame#panel {background:#111522;border:1px solid #393044;border-radius:14px;}
        QLabel#panelTitle {font-size:15px;font-weight:700;color:#f0d58d;padding:4px;}
        QLabel#camera {background:#05060a;border:1px solid #75603b;border-radius:10px;color:#aaa;}
        QLabel#status {color:#7de8c0;padding:5px;}
        QLabel#hint {color:#c6c5d0;font-size:11px;padding:4px;}
        QLabel#owner {color:#e8cb7e;font-weight:700;padding:5px;}
        QLabel#copyright {color:#9d8b68;font-size:10px;padding-top:3px;}
        QPushButton {background:#252a3b;color:#f7f1e5;border:1px solid #62533c;border-radius:8px;padding:8px 10px;font-weight:600;}
        QPushButton:hover {background:#3b3044;border-color:#e6c16d;}
        QLineEdit,QComboBox {background:#0b0e18;color:#f6f1e7;border:1px solid #55472f;border-radius:7px;padding:8px;}
        QComboBox QAbstractItemView {background:#151827;color:#fff;}
        """)

    def on_frame(self, rgb, state, status):
        self.hand_state=state
        h,w,ch=rgb.shape
        image=QImage(rgb.data,w,h,ch*w,QImage.Format.Format_RGB888).copy()
        pix=QPixmap.fromImage(image).scaled(self.camera_label.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        self.camera_label.setPixmap(pix)
        self.status.setText(status)

    def on_camera_error(self, message):
        self.camera_label.setText(message)
        self.status.setText(message)

    def process_gestures(self):
        s=self.hand_state
        if not s.detected:
            return
        x=max(0,min(self.canvas.width()-1,int(s.x*self.canvas.width())))
        y=max(0,min(self.canvas.height()-1,int(s.y*self.canvas.height())))
        now=time.time()
        self.canvas.cursor=QPointF(x,y)
        # Continuous particle trail follows the index fingertip.
        if s.pinch:
            self.canvas.is_drawing=True
            self.canvas.draw_at(x,y)
        else:
            self.canvas.is_drawing=False
            self.canvas.last_point=None
            self.canvas.spawn(x,y,1)
        if s.fist and now-self.last_gesture_time>1.0:
            self.canvas.clear_art(); self.last_gesture="fist"; self.last_gesture_time=now
        elif s.peace and now-self.last_gesture_time>1.2:
            self.canvas.text_input_dummy = None if hasattr(self.canvas,"text_input_dummy") else None
            self.canvas.spawn_shape("heart")
            self.canvas.last_gesture_time=now
            self.last_gesture="peace"; self.last_gesture_time=now

    def show_text(self):
        text=self.text_input.text().strip()
        if not text: return
        # Native Qt text supports arbitrary Unicode; rendered to particle points.
        pix=QPixmap(max(500,len(text)*75),160); pix.fill(Qt.GlobalColor.transparent)
        painter=QPainter(pix); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font=QFont("Segoe UI",58,QFont.Weight.Bold); painter.setFont(font)
        painter.setPen(QColor("#ffffff")); painter.drawText(pix.rect(),Qt.AlignmentFlag.AlignCenter,text); painter.end()
        image=pix.toImage().convertToFormat(QImage.Format.Format_ARGB32)
        points=[]
        for y in range(0,image.height(),4):
            for x in range(0,image.width(),4):
                if QColor.fromRgba(image.pixel(x,y)).alpha()>20:
                    points.append((x,y))
        if not points: return
        # Fit the text bitmap into the canvas and turn pixels into colored particles.
        scale=min((self.canvas.width()*0.8)/pix.width(),(self.canvas.height()*0.45)/pix.height())
        ox=(self.canvas.width()-pix.width()*scale)/2; oy=(self.canvas.height()-pix.height()*scale)/2
        for x,y in points[::max(1,len(points)//min(1600,self.canvas.max_particles))]:
            self.canvas.spawn(ox+x*scale,oy+y*scale,1)
        self.status.setText(f"تم تحويل النص إلى جسيمات: {text}")

    def voice_info(self):
        QMessageBox.information(self,"التحكم الصوتي","التحكم الصوتي غير موصول في هذه النسخة الأساسية؛ لا يتم تفعيل زر وهمي. راجع README لمعرفة مسار الإضافة الاختياري.")

    def closeEvent(self,event):
        if hasattr(self,"camera") and self.camera.isRunning():
            self.camera.stop()
        event.accept()


def main():
    app=QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    win=MainWindow()
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
