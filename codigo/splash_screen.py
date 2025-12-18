import sys
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QProgressBar
)
from PyQt5.QtGui import QMovie, QFont

import os
import sys

def resource_path(relative_path):
    """
    Obtiene la ruta absoluta al recurso, útil para PyInstaller y Nuitka.
    """
    try:
        # Ruta cuando se ejecuta desde PyInstaller o Nuitka (sys._MEIPASS es un directorio temporal)
        base_path = sys._MEIPASS
    except Exception:
        # Ruta cuando se ejecuta normalmente desde el script de Python
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

class SplashScreen(QWidget):
    # Señal que se emitirá al terminar de cargar
    carga_completa = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Cargando...")
        self.setFixedSize(400, 300)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setStyleSheet("background-color: #0E2A47; color: white;")

        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)
        self.setLayout(layout)

        # # GIF animado
        # self.gif = QMovie("loading.gif")
        # gif_label = QLabel()
        # gif_label.setMovie(self.gif)
        # self.gif.start()

        static_icon_label = QLabel ()
        static_icon_label.setFont(QFont("Segoe UI Emoji", 10))
        static_icon_label.setAlignment(Qt.AlignCenter)

        # Texto
        title = QLabel("Iniciando Mesa de Ayuda...")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)

        # Barra de progreso
        self.progress = QProgressBar()
        self.progress.setMaximum(100)
        self.progress.setStyleSheet("""
            QProgressBar {
                border: 2px solid #00BFFF;
                border-radius: 10px;
                text-align: center;
                color: white;
            }
            QProgressBar::chunk {
                background-color: #00BFFF;
                border-radius: 10px;
            }
        """)

        layout.addWidget(static_icon_label)
        layout.addWidget(title)
        layout.addWidget(self.progress)

        self.counter = 0
        self.timer = QTimer()
        self.timer.timeout.connect(self.cargar)
        self.timer.start(50)  # velocidad de carga

    def cargar(self):
        self.counter += 1
        self.progress.setValue(self.counter)
        if self.counter >= 100:
            self.timer.stop()
            self.carga_completa.emit()  # 🔹 Emite la señal cuando termina
            self.close()
