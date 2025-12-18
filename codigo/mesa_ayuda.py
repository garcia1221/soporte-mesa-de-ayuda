import sys
import sqlite3
from datetime import datetime, timedelta
from PyQt5.QtWidgets import (
    QApplication, QWidget, QMainWindow, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QComboBox, QTextEdit, QRadioButton, QButtonGroup,
    QMessageBox, QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget,
    QGroupBox, QGridLayout, QFrame, QDialog
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QColor
from PyQt5 import QtChart, QtCore, QtGui, QtWidgets
from typing import Dict, Optional # <-- Añade esta línea
from fpdf import FPDF
from PyQt5.QtWidgets import (
    # ... otras clases que ya tienes ...
    QMessageBox, 
    QFileDialog, # <--- ASEGÚRATE DE AÑADIR ESTA LÍNEA
    # ...
)
import speech_recognition as sr
from difflib import SequenceMatcher
import hashlib
from PyQt5.QtWidgets import QMessageBox
import speech_recognition as sr
from difflib import SequenceMatcher
import os
from PyQt5.QtGui import QIcon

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

DB_NAME = "mesa_ayuda.s3db"

CATEGORIA_PREFIJOS = {
    "Plataforma": "0001",
    "Software": "0020",
    "Infraestructura": "0300",
    "Otros": "4000"
}

ERRORES_POR_CATEGORIA = {
    "Plataforma": {
        "Error de inicio de sesión": 2, # Nivel 2
        "Error de carga de interfaz": 2,
        "Falla en autenticación": 3,   # Nivel 3 (Crítico)
        "Error al cargar módulos": 2,
        "Tiempo de espera agotado": 3,
        "Error de conexión al servidor": 3,
        "Permisos incorrectos": 1,     # Nivel 1 (Bajo)
        "Actualización fallida": 2,
        "Error en configuración del sistema": 1,
        "Acceso denegado": 2,
        "otro": 1
    },
    "Software": {
        "Bug en formulario": 1,
        "Error en cálculo de datos": 2,
        "Problema de compatibilidad": 1,
        "Error en guardado de registros": 3, # Crítico
        "Error al exportar información": 2,
        "Caída del módulo principal": 3,
        "Error de validación": 2,
        "Datos duplicados": 2,
        "Inconsistencia en resultados": 3,
        "Error en actualización del sistema": 2,
        "otro": 1
    },
    "Infraestructura": {
        "Servidor no responde": 3,
        "Error de red LAN": 2,
        "Corte de energía": 3,
        "Falla en base de datos": 3,
        "Error en respaldo": 2,
        "Problema en almacenamiento": 2,
        "Latencia en red": 1,
        "IP duplicada": 2,
        "Servidor sobrecargado": 3,
        "Desconexión inesperada": 3,
        "otro": 1
    },
    "Otros": {
        "Error desconocido": 1,
        "Configuración incompleta": 1,
        "Problema general": 1,
        "Solicitud especial": 1,
        "Consulta técnica": 1,
        "Capacitación requerida": 1,
        "Reinstalación de software menor": 1,
        "Problema de periférico no crítico": 1,
        "Reporte de Spam o Phishing": 1,
        "Actualización de datos de contacto": 1,
        "otro": 1
    }
}
# ======================= LOGIN =======================
def get_estado_real(estado_db, fecha_vencimiento_str):
    """
    Determina el estado real de un ticket (Pendiente, Resuelto, Vencido).
    """
    if estado_db == "Resuelto":
        return "Resuelto"
    
    try:
        # Compara la fecha de vencimiento con la fecha y hora actuales
        fecha_vencimiento = datetime.fromisoformat(fecha_vencimiento_str)
        if fecha_vencimiento < datetime.now():
            return "Vencido"
    except (ValueError, TypeError):
        # Si la fecha es inválida, lo dejamos como pendiente
        pass
        
    return "Pendiente"

class ListeningDialog(QDialog):
    """Una ventana simple que indica al usuario que hable."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(" Escuchando...")
        self.setFixedSize(300, 150)
        self.setModal(False) 
        
        layout = QVBoxLayout(self)
        label = QLabel("¡Un Segundo y Habla!")
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("font-size: 24px; font-weight: bold; color: #4CAF50;")
        layout.addWidget(label)
        self.setLayout(layout)


class VoiceLoginSystem:
    """
    Sistema de login con autenticación por voz
    Usa modelo local 'es-ES' (dentro del proyecto) y modo inglés como respaldo.
    """

    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.voice_credentials = {
            "soporte": {"username": "soporte", "password": "Admin123"},
          
        }

    # ----------------------------------------------------------
    # Calcula la similitud entre dos frases
    # ----------------------------------------------------------
    def _similarity(self, phrase1, phrase2):
        return SequenceMatcher(None, phrase1.lower(), phrase2.lower()).ratio()

    # ----------------------------------------------------------
    # Captura de voz (Google primero, luego PocketSphinx local)
    # ----------------------------------------------------------
    def capture_voice(self, duration=5):
        """
        Captura audio del micrófono y lo convierte a texto.
        Primero intenta Google (requiere conexión), luego modelo local offline.
        """
        try:
            with sr.Microphone() as source:
                print(" Ajustando al ruido ambiente...")
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
                print("  Di 'SOPORTE'")
                audio = self.recognizer.listen(source, timeout=duration, phrase_time_limit=4)
                print(" Procesando audio...")

            # 🔹 Primero intenta Google Speech Recognition
            try:
                text = self.recognizer.recognize_google(audio, language="es-ES")
                print(" Reconocido por Google:", text)
                return True, text
            except sr.RequestError:
                print(" Sin conexión — usando PocketSphinx local offline...")

            # 🔹 Si Google falla, usa el modelo local (offline)
            try:
                base_path = os.path.dirname(__file__)
                sphinx_path = os.path.join(base_path, "es-ES")

                if os.path.exists(sphinx_path):
                    text = self.recognizer.recognize_sphinx(audio, language="es-ES")
                    print(" Reconocido offline (modelo español local):", text)
                else:
                    print(" No se encontró el modelo español local, usando inglés...")
                    text = self.recognizer.recognize_sphinx(audio, language="en-US")

                return True, text

            except sr.UnknownValueError:
                return False, "No se pudo entender el audio."
            except Exception as e:
                return False, f"Error inesperado: {e}"

        except sr.WaitTimeoutError:
            return False, "Tiempo de espera agotado."
        except Exception as e:
            return False, f"Error inesperado: {e}"

    # ----------------------------------------------------------
    # Detección de palabra clave ("soporte", "usuario", etc.)
    # ----------------------------------------------------------
    def detect_keyword(self, text):
        """
        Detecta qué usuario se mencionó (maneja errores comunes).
        """
        text_lower = text.lower().strip()

        replacements = {
            "law and you'll be more none": "soporte",
            "claudio womb": "soporte",
            "don't they": "soporte",
            "so i bought it": "soporte",
            "so bloated": "soporte",
            "so i won't be it": "soporte",
            "sole blog be": "soporte",
            "so watergate": "soporte",
            "so poetic": "soporte",
            "why do you oppose": "soporte",
            "in seoul look bigger": "soporte",
            "waddle days": "soporte",
            "so are they": "soporte",
            "or sold or they": "soporte",
            "so i bought a":"soporte",
            "so abating":"soporte",
            "it bobo they":"soporte",
            "so what they":"soporte",
            "so body":"soporte",
            "and so are going":"soporte",
            "so what it":"soporte",
            "so what do you":"soporte",
            "so what am":"soporte",
            "are you so bought it":"soporte",
            "and so bought a new":"soporte",
            "i'm a showboat okay":"soporte",
            "the show boating":"soporte",
            "when so boating":"soporte",
            "so i'm quoting":"soporte",
            "and old loco to":"soporte",
            "so boat in":"soporte",
            "and if the new so bought it":"soporte",
            "that will go dick":"soporte",
            "and show boating":"soporte",
            "you're so what then":"soporte",
            "usually":"soporte",
            "so what the":"soporte",
            "and so do it":"soporte",
            "or and also they":"soporte",
            "now so botha":"soporte",
            "and so got a":"soporte",
            "and so what if":"soporte",
            "ozone and ozone bought it":"soporte",
            "the body":"soporte",
            "so what we":"soporte",
            "so what are they":"soporte",
            "so what did":"soporte",
            "so what if":"soporte",
            "some one thing":"soporte",
            "so what big":"soporte",
            "i think so it won't be around":"soporte",
            "so gloating":"soporte",
            "absolutely":"soporte",
            "so bogged":"soporte",
            "what what are they":"soporte",
            "so look it":"soporte",
            "so bought it":"soporte",
            "so bought it":"soporte",
            "you don't want to":"soporte",
            "so what":"soporte",
            "he saluted":"soporte",
            "so voted on":"soporte",
            "let's go topic":"soporte",
            "and i want to and":"soporte",
            "ooh sow voted on" : "soporte",
            "it go boating" : "soporte",
            "it's so doctor who" : "soporte",
            "it local a the" : "soporte",
            "so voted" : "soporte",
            "so put it" : "soporte",
            "so barley" : "soporte",
            "so noted" : "soporte",
            "so got in" : "soporte",
            "ooh sow voted on" : "soporte",
            "ooh sow voted on" : "soporte",
            "ooh sow voted on" : "soporte",
            
            
        }
        for wrong, correct in replacements.items():
            if wrong in text_lower:
                text_lower = text_lower.replace(wrong, correct)

        # Coincidencia directa
        if text_lower in self.voice_credentials:
            return text_lower, 1.0

        # Coincidencia contenida
        for keyword in self.voice_credentials.keys():
            if keyword in text_lower:
                return keyword, 0.95

        # Coincidencia aproximada
        best_match = None
        best_similarity = 0
        for keyword in self.voice_credentials.keys():
            similarity = self._similarity(text_lower, keyword)
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = keyword

        if best_similarity >= 0.7:
            return best_match, best_similarity
        return None, 0

    # ----------------------------------------------------------
    # Login por voz (MÉTODO MODIFICADO)
    # ----------------------------------------------------------
    def voice_login(self, parent_window): # <-- AÑADIMOS parent_window como argumento
        """
        Inicia sesión mediante voz.
        Retorna (True, credenciales) o (False, mensaje_error)
        """
        # --- LÓGICA DE LA ALERTA VISUAL ---
        dialog = ListeningDialog(parent_window)
        dialog.show()
        QApplication.processEvents() # Forza a que la GUI se actualice y muestre el diálogo
        
        try:
            success, result = self.capture_voice()
            
            # --- CIERRA EL DIÁLOGO DESPUÉS DE CAPTURAR ---
            dialog.close()

            if not success:
                return False, result

            recognized_text = result
            print(f" Texto reconocido: '{recognized_text}'")

            keyword, similarity = self.detect_keyword(recognized_text)
            if keyword:
                credentials = self.voice_credentials[keyword]
                print(f" Palabra clave detectada: '{keyword}' (similitud: {similarity:.2%})")
                return True, {
                    "username": credentials["username"],
                    "password": credentials["password"],
                    "keyword": keyword,
                }
            # return False, f" No se reconoció ningún usuario. Dijiste: '{recognized_text}'"
            return False, f" La Palabra No Coincide"
        
        except Exception as e:
            # Asegúrate de que el diálogo se cierre incluso si hay un error
            dialog.close()
            return False, f"Error inesperado durante el login por voz: {e}"
    
    
# ======================= MODIFICAR LA CLASE LoginWindow =======================
class LoginWindow(QWidget):
    login_exitoso = pyqtSignal(dict)

    def __init__(self, db_conn):
        super().__init__()
        self.conn = db_conn
        self.setWindowIcon(QIcon("icono.ico"))
        self.cursor = self.conn.cursor()

        #  Sistema de autenticación por voz
        self.voice_system = VoiceLoginSystem()

        self.setWindowTitle("Mesa de Ayuda IT")
        
        # --- CORRECCIÓN DE TAMAÑO ---
        # Aumentamos la altura de 470 a 550 para que quepa todo el contenido
        self.setFixedSize(400, 550)
        
        self.setStyleSheet("""
            QWidget {
                background-color: #f5f5f5;
            }
            QLineEdit {
                padding: 10px;
                border: 2px solid #e0e0e0;
                border-radius: 5px;
                font-size: 13px;
                background: white;
            }
            QLineEdit:focus {
                border: 2px solid #1976D2;
            }
            QPushButton {
                background-color: #1976D2;
                color: white;
                padding: 12px;
                border: none;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1565C0;
            }
        """)

        v = QVBoxLayout(self)
        v.setSpacing(15)
        v.setContentsMargins(30, 30, 30, 30)

        # ------------------------------------------------------
        # TÍTULOS
        # ------------------------------------------------------
        title = QLabel("Sistema Mesa de Ayuda IT")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1976D2; background: transparent;")
        v.addWidget(title)

        subtitle = QLabel("Gestión de Tickets y Soporte")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #666; font-size: 12px; background: transparent;")
        v.addWidget(subtitle)

        v.addSpacing(20)

        # ------------------------------------------------------
        # CAMPOS DE LOGIN TRADICIONAL
        # ------------------------------------------------------
        self.user_edit = QLineEdit()
        self.user_edit.setPlaceholderText("Usuario")
        v.addWidget(self.user_edit)

        self.pass_edit = QLineEdit()
        self.pass_edit.setPlaceholderText("Contraseña")
        self.pass_edit.setEchoMode(QLineEdit.Password)
        self.pass_edit.returnPressed.connect(self.login)
        v.addWidget(self.pass_edit)

        btn = QPushButton("INICIAR SESIÓN")
        btn.clicked.connect(self.login)
        v.addWidget(btn)

        # ------------------------------------------------------
        # SEPARADOR
        # ------------------------------------------------------
       

        # ------------------------------------------------------
        # BOTÓN DE VOZ
        # ------------------------------------------------------
        voice_btn = QPushButton(" INICIAR CON VOZ")
        voice_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                padding: 12px;
                border: none;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        voice_btn.clicked.connect(self.voice_login_handler)
        v.addWidget(voice_btn)
        
        # ------------------------------------------------------
        # SEPARADOR
        # ------------------------------------------------------
      

        # ------------------------------------------------------
        # BOTÓN DE LOGIN FACIAL
        # ------------------------------------------------------
        facial_btn = QPushButton(" INICIAR CON RECONOCIMIENTO FACIAL")
        facial_btn.setStyleSheet("""
            QPushButton {
                background-color: #9C27B0;
                color: white;
                padding: 12px;
                border: none;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7B1FA2;
            }
        """)
        facial_btn.clicked.connect(self.facial_login_handler)
        v.addWidget(facial_btn)

        # ------------------------------------------------------
        # INFO DE LOGIN FACIAL
        # ------------------------------------------------------
        facial_info = QLabel("Escanea tu rostro para ingresar")
        facial_info.setAlignment(Qt.AlignCenter)
        facial_info.setStyleSheet("color: #9C27B0; font-size: 11px; margin-top: 5px; background: transparent;")
        v.addWidget(facial_info)

        # ------------------------------------------------------
        # INFO DE VOZ
        # ------------------------------------------------------
        voice_info = QLabel("Di 'SOPORTE' para ingresar")
        voice_info.setAlignment(Qt.AlignCenter)
        voice_info.setStyleSheet("color: #4CAF50; font-size: 11px; margin-top: 5px; background: transparent;")
        v.addWidget(voice_info)

        # ------------------------------------------------------
        # INFO DE USUARIOS DISPONIBLES
        # ------------------------------------------------------
 

    # ----------------------------------------------------------
    # LOGIN TRADICIONAL
    # ----------------------------------------------------------
    def login(self):
        usuario = self.user_edit.text().strip()
        clave = self.pass_edit.text().strip()

        if not usuario or not clave:
            QMessageBox.warning(self, "Error", "Complete todos los campos")
            return

        self.cursor.execute("SELECT id, contrasena, rol FROM usuarios WHERE nombre=?", (usuario,))
        row = self.cursor.fetchone()

        if row and row[1] == clave:
            self.user = {"id": row[0], "nombre": usuario, "rol": row[2]}
            self.login_exitoso.emit(self.user)
            print(f" Login exitoso: {self.user}")
            self.close()
        else:
            QMessageBox.warning(self, "Error", "Usuario o contraseña incorrectos")

     # ----------------------------------------------------------
    # LOGIN POR VOZ (MÉTODO MODIFICADO)
    # ----------------------------------------------------------
    def voice_login_handler(self):
        """Maneja el inicio de sesión por voz"""
        success, result = self.voice_system.voice_login(self)

        if success:
            username = result["username"]
            password = result["password"]

            self.cursor.execute("SELECT id, contrasena, rol FROM usuarios WHERE nombre=?", (username,))
            row = self.cursor.fetchone()

            if row and row[1] == password:
                self.user = {"id": row[0], "nombre": username, "rol": row[2]}
                print(f" Login por voz exitoso: {self.user}")
                self.login_exitoso.emit(self.user)
                self.close()
            else:
                QMessageBox.warning(self, " Error", "Error de autenticación por voz")
        else:
            QMessageBox.warning(self, " Error de Voz", result)
    # ----------------------------------------------------------
    # LOGIN POR RECONOCIMIENTO FACIAL
    # ----------------------------------------------------------
    def facial_login_handler(self):
        """Maneja el inicio de sesión por reconocimiento facial"""
        from login_ld import LoginFacial
        
        # Ocultar temporalmente la ventana de login
        self.hide()
        
        self.facial_window = LoginFacial(self.conn)
        self.facial_window.login_exitoso.connect(self.manejar_login_facial)
        self.facial_window.login_fallido.connect(self.mostrar_login_nuevamente)
        
        # Hacer modal y centrar en la pantalla de login
        self.facial_window.setModal(True)
        self.facial_window.setWindowModality(Qt.ApplicationModal)
        self.facial_window.move(
            self.x() + (self.width() - self.facial_window.width()) // 2,
            self.y() + (self.height() - self.facial_window.height()) // 2
        )
        self.facial_window.exec_()

    def manejar_login_facial(self, user_data):
        """Maneja el resultado del login facial"""
        self.user = user_data
        self.login_exitoso.emit(self.user)
        print(f" Login facial exitoso: {self.user}")
        if hasattr(self, 'facial_window'):
            self.facial_window.close()
        self.close()

    def mostrar_login_nuevamente(self):
        """Muestra nuevamente la ventana de login si falla el reconocimiento facial"""
        self.show()



# ======================= DASHBOARD =======================
class DashboardWidget(QWidget):
    def __init__(self, conn, user_id):
        super().__init__()
        self.conn = conn
        self.cursor = conn.cursor()
        self.user_id = user_id
        self.init_ui()
        self.load_stats()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # Header con título y botón actualizar
        header_layout = QHBoxLayout()
        
        title = QLabel("Panel de Control Interactivo")
        title.setFont(QFont("Arial", 18, QFont.Bold))
        title.setStyleSheet("color: #1976D2; padding: 10px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #e3f2fd, stop:1 #bbdefb); border-radius: 10px;")
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        # Botón actualizar
        refresh_btn = QPushButton(" Actualizar")
        refresh_btn.setFixedHeight(40)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                padding: 8px 20px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        refresh_btn.clicked.connect(self.load_stats)
        header_layout.addWidget(refresh_btn)
        
        layout.addLayout(header_layout)
        
        stats_grid = QGridLayout()
        stats_grid.setSpacing(15)
        
        self.stat_total = self.create_stat_card("Mis Tickets", "0", "#2196F3")
        self.stat_pendientes = self.create_stat_card("Pendientes", "0", "#FF9800")
        self.stat_resueltos = self.create_stat_card("Resueltos", "0", "#4CAF50")
        self.stat_vencidos = self.create_stat_card("Vencidos", "0", "#f44336")
        
        stats_grid.addWidget(self.stat_total, 0, 0)
        stats_grid.addWidget(self.stat_pendientes, 0, 1)
        stats_grid.addWidget(self.stat_resueltos, 0, 2)
        stats_grid.addWidget(self.stat_vencidos, 0, 3)
        
        layout.addLayout(stats_grid)
        
        # Gráfico de pastel para estados de tickets
        self.chart_view = QtChart.QChartView()
        self.chart_view.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform)
        self.chart_view.setStyleSheet("background: white; border-radius: 10px;")
        layout.addWidget(self.chart_view)
        
        layout.addStretch()
    
    def create_stat_card(self, title, value, color):
        card = QFrame()
        card.setStyleSheet(f"""
        QFrame {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 white, stop:1 #f0f0f0);
            border-left: 5px solid {color};
            border-radius: 10px;
            padding: 20px;
        }}
    """)
        
        card_layout = QVBoxLayout(card)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 13px; color: #666; font-weight: bold;")
        card_layout.addWidget(title_label)
        
        value_label = QLabel(value)
        value_label.setObjectName("value")
        value_label.setStyleSheet("font-size: 32px; font-weight: bold; color: #333; margin-top: 5px;")
        card_layout.addWidget(value_label)
        
        return card
    
# Dentro de la clase DashboardWidget

    def load_stats(self):
        print(" Actualizando dashboard de usuario...")
        
        # --- Contadores (tu lógica aquí ya es correcta) ---
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE usuario_id=?", (self.user_id,))
        total = self.cursor.fetchone()[0]
        
        ahora = datetime.now().isoformat()
        self.cursor.execute("""
            SELECT COUNT(*) FROM tickets 
            WHERE usuario_id=? AND estado='Pendiente' AND fecha_vencimiento >= ?
        """, (self.user_id, ahora))
        pendientes = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE usuario_id=? AND estado='Resuelto'", (self.user_id,))
        resueltos = self.cursor.fetchone()[0]
        
        self.cursor.execute("""
            SELECT COUNT(*) FROM tickets 
            WHERE usuario_id=? AND estado='Pendiente' AND fecha_vencimiento < ?
        """, (self.user_id, ahora))
        vencidos = self.cursor.fetchone()[0]

        # --- Actualizar tarjetas ---
        self.stat_total.findChild(QLabel, "value").setText(str(total))
        self.stat_pendientes.findChild(QLabel, "value").setText(str(pendientes))
        self.stat_resueltos.findChild(QLabel, "value").setText(str(resueltos))
        self.stat_vencidos.findChild(QLabel, "value").setText(str(vencidos))
        
        # --- CORRECCIÓN: Actualizar gráfico de pastel ---
        series = QtChart.QPieSeries()
        if total > 0:
            # Añadir solo las categorías que tienen valores
            if pendientes > 0:
                series.append("Pendientes", pendientes).setColor(QColor("#FF9800"))
            if resueltos > 0:
                series.append("Resueltos", resueltos).setColor(QColor("#4CAF50"))
            if vencidos > 0:
                series.append("Vencidos", vencidos).setColor(QColor("#f44336"))
        
        chart = QtChart.QChart()
        chart.addSeries(series)
        chart.setTitle("Distribución de Mis Tickets")
        chart.setAnimationOptions(QtChart.QChart.SeriesAnimations)
        chart.legend().setAlignment(Qt.AlignBottom)
        
        self.chart_view.setChart(chart)
        
        print(f"✓ Dashboard actualizado - Total: {total}, Pendientes: {pendientes}, Resueltos: {resueltos}, Vencidos: {vencidos}")


# ======================= USUARIO NORMAL =======================
class UserWindow(QMainWindow):
    sesion_cerrada = pyqtSignal()
# En mesa_ayuda.py, reemplaza el __init__ de UserWindow con esto:

    def __init__(self, conn, user):
        super().__init__()
        self.conn = conn
        self.cursor = conn.cursor()
        self.setWindowIcon(QIcon("icono.ico"))
        self.user = user
        self.setWindowTitle(f"Mesa de Ayuda IT - {user['nombre']}")
        self.resize(1100, 700)
        
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QTableWidget {
                background-color: white;
                alternate-background-color: #f9f9f9;
                border: 1px solid #e0e0e0;
            }
            QTableWidget::item:selected {
                background-color: #2196F3;
                color: white;
            }
            QHeaderView::section {
                background-color: #1976D2;
                color: white;
                padding: 10px;
                font-weight: bold;
                border: none;
            }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Header
        header = QWidget()
        header.setStyleSheet("background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1976D2, stop:1 #1565C0); color: white;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        title = QLabel("Mesa de Ayuda IT")
        title.setFont(QFont("Arial", 16, QFont.Bold))
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        user_label = QLabel(f" {self.user['nombre']}")
        user_label.setFont(QFont("Arial", 12))
        header_layout.addWidget(user_label)

        # Botón cerrar sesión
        logout_btn = QPushButton("Cerrar Sesión")
        logout_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                padding: 8px 20px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #d32f2f;
            }
        """)
        logout_btn.clicked.connect(self.cerrar_sesion)
        header_layout.addWidget(logout_btn)

        main_layout.addWidget(header)
        
        # Tablas
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background: white;
            }
            QTabBar::tab {
                background-color: #e0e0e0;
                color: #333;
                padding: 12px 25px;
                margin-right: 2px;
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
            }
            QTabBar::tab:selected {
                background-color: white;
                color: #1976D2;
                font-weight: bold;
            }
        """)
        
        # --- BLOQUE CORREGIDO ---
        # Aseguramos que cada variable llame al método correcto.
        
        dashboard_tab = DashboardWidget(conn, user['id'])
        tabs.addTab(dashboard_tab, "Dashboard")
        
        # El método para la pestaña de creación se llama 'create_ticket_tab' (singular)
        crear_ticket_widget = self.create_ticket_tab()
        tabs.addTab(crear_ticket_widget, "Crear Ticket")
        
        # El método para la pestaña de la lista se llama 'create_tickets_tab' (plural)
        mis_tickets_widget = self.create_tickets_tab()
        tabs.addTab(mis_tickets_widget, "Mis Tickets")
        # --- FIN DEL BLOQUE CORREGIDO ---
        
        main_layout.addWidget(tabs)
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.actualizar_tabla)
        self.timer.start(30000)
        
        
    # Pega este método completo dentro de la clase UserWindow en mesa_ayuda.py

    def create_ticket_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)
        
        title = QLabel("Crear Nuevo Ticket")
        title.setFont(QFont("Arial", 16, QFont.Bold))
        title.setStyleSheet("color: #1976D2;")
        layout.addWidget(title)
        
        form = QGroupBox("Información del Ticket")
        form.setStyleSheet("""
        QGroupBox {
            font-weight: bold;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            margin-top: 15px;
            padding: 20px;
            background: white;
        }
        QGroupBox::title {
            color: #1976D2;
        }
        QComboBox, QTextEdit {
            padding: 8px;
            border: 2px solid #e0e0e0;
            border-radius: 5px;
        }
    """)
        form_layout = QVBoxLayout(form)
        form_layout.setSpacing(15)
        
        form_layout.addWidget(QLabel("Categoría:"))
        self.categoria_cb = QComboBox()
        self.categoria_cb.addItems(CATEGORIA_PREFIJOS.keys())
        self.categoria_cb.currentTextChanged.connect(self.cargar_errores)
        form_layout.addWidget(self.categoria_cb)
        
        form_layout.addWidget(QLabel("Tipo de Error:"))
        self.error_cb = QComboBox()
        self.error_cb.currentTextChanged.connect(self.actualizar_prioridad_display)
        form_layout.addWidget(self.error_cb)
        
        pri_layout = QHBoxLayout()
        pri_layout.addWidget(QLabel("Prioridad Asignada:"))
        
        self.prioridad_display = QLabel("N/A")
        self.prioridad_display.setFont(QFont("Arial", 12, QFont.Bold))
        pri_layout.addWidget(self.prioridad_display)
        pri_layout.addStretch()
        
        form_layout.addLayout(pri_layout)
        
        form_layout.addWidget(QLabel("Descripción:"))
        self.desc = QTextEdit()
        self.desc.setPlaceholderText("Describa el problema con detalle...")
        self.desc.setMinimumHeight(150)
        form_layout.addWidget(self.desc)
        
        layout.addWidget(form)
        
        btn = QPushButton("CREAR TICKET")
        btn.setFixedHeight(45)
        btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-size: 15px;
                font-weight: bold;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        btn.clicked.connect(self.crear_ticket)
        layout.addWidget(btn)
        
        layout.addStretch()
        
        self.cargar_errores() # Carga inicial de errores y prioridad
        return widget


        
        

# Dentro de la clase UserWindow en mesa_ayuda.py

    def create_tickets_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        
        header = QHBoxLayout()
        title = QLabel("Mis Tickets")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setStyleSheet("color: #1976D2;")
        header.addWidget(title)
        
        header.addStretch()
        
        header.addWidget(QLabel("Filtrar:"))
        self.filter_estado = QComboBox()
        self.filter_estado.addItems(["Todos", "Pendiente", "Resuelto", "Vencido"])
        self.filter_estado.currentTextChanged.connect(self.actualizar_tabla)
        header.addWidget(self.filter_estado)
        
        refresh_btn = QPushButton("Actualizar")
        refresh_btn.clicked.connect(self.actualizar_tabla)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3; color: white; padding: 8px 15px;
                border: none; border-radius: 5px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1976D2; }
        """)
        header.addWidget(refresh_btn)
        
        layout.addLayout(header)
        
        self.tabla = QTableWidget()
        self.tabla.setColumnCount(8)
        self.tabla.setHorizontalHeaderLabels([
            "ID", "Código", "Categoría", "Error", "Prioridad", "Estado", 
            "Vencimiento", "Respuesta"
        ])
        self.tabla.setColumnHidden(0, True)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.doubleClicked.connect(self.ver_detalle)
        
        # --- LÍNEA CORREGIDA ---
        # Añadimos la tabla al layout para que sea visible.
        layout.addWidget(self.tabla) 
        
        # --- BOTÓN GENERAR PDF (USUARIO) ---
        pdf_btn = QPushButton(" Descargar PDF del Ticket Seleccionado")
        pdf_btn.setStyleSheet("""
            QPushButton {
                background-color: #007bff; color: white; padding: 10px 20px;
                border: none; border-radius: 5px; font-weight: bold; margin-top: 10px;
            }
            QPushButton:hover { background-color: #0056b3; }
        """)
        pdf_btn.clicked.connect(self.generar_pdf_seleccionado_usuario)
        layout.addWidget(pdf_btn)
        
        self.actualizar_tabla()
        return widget


    def cargar_errores(self):
        cat = self.categoria_cb.currentText()
        self.error_cb.clear()
        
        # --- MODIFICACIÓN: Obtener las claves (nombres de error) del diccionario ---
        errores_dict = ERRORES_POR_CATEGORIA.get(cat, {})
        self.error_cb.addItems(errores_dict.keys())
        # ----------------------------------------------------------------------
        
        # Llamar explícitamente para actualizar la prioridad cuando la categoría cambia
        self.actualizar_prioridad_display()

    def generar_codigo(self, categoria, error_texto, error_index, nivel):
        pref = CATEGORIA_PREFIJOS.get(categoria, "9999")
        num_error = error_index + 1
        
        # --- MODIFICACIÓN CLAVE ---
        # Contamos cuántos tickets existen CON ESTA CATEGORÍA Y ESTE ERROR específicos
        self.cursor.execute(
            "SELECT COUNT(*) FROM tickets WHERE categoria=? AND error=?",
            (categoria, error_texto)
        )
        # El contador 'cons' ahora es local para este tipo de error
        cons = self.cursor.fetchone()[0] + 1
        # -------------------------
        
        return f"TK-{pref}{num_error}{nivel}-{cons:05d}"

    def crear_ticket(self):
        cat = self.categoria_cb.currentText()
        err = self.error_cb.currentText()
        desc = self.desc.toPlainText().strip()
        
        if not desc or not cat or not err:
            QMessageBox.warning(self, "Error", "Debe ingresar una descripción y seleccionar una categoría/error.")
            return

        # --- LÓGICA PARA OBTENER NIVEL Y HORAS ---
        errores_dict = ERRORES_POR_CATEGORIA.get(cat, {})
        nivel = errores_dict.get(err) # Obtiene el nivel (1, 2, o 3)
        
        if nivel is None:
            QMessageBox.critical(self, "Error", "No se pudo determinar la prioridad del error.")
            return

        # Determinar horas basándose en el nivel (1, 2, 3)
        horas = 48 if nivel == 1 else (36 if nivel == 2 else 24)
        # ---------------------------------------------------------
        
        # --- CÁLCULO DE error_index (NECESARIO PARA generar_codigo) ---
        # 1. Obtener la lista de errores para la categoría seleccionada
        errores_lista = list(errores_dict.keys())
        # 2. Encontrar el índice del error seleccionado en esa lista
        error_index = errores_lista.index(err)
        # ---------------------------------------------------------------
        
        # LLAMADA CORREGIDA: Ahora se pasan los 4 argumentos requeridos
        codigo = self.generar_codigo(cat, err, error_index, nivel) 

        venc = datetime.now() + timedelta(hours=horas)

        try:
            self.cursor.execute("""
                INSERT INTO tickets (codigo, categoria, error, prioridad, descripcion, 
                                   fecha_creacion, fecha_vencimiento, usuario_id, estado)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (codigo, cat, err, f"N{nivel}", desc, datetime.now().isoformat(), 
                  venc.isoformat(), self.user["id"], "Pendiente"))
            self.conn.commit()

            QMessageBox.information(self, "Éxito", f"Ticket creado:\n{codigo}\nPrioridad: Nivel {nivel} ({horas} horas)")
            self.desc.clear()
            self.actualizar_tabla()
            
        except Exception as e:
            QMessageBox.critical(self, "Error de Base de Datos", f"Ocurrió un error al guardar el ticket: {e}")
            print(f"Error al crear ticket: {e}")



    def actualizar_tabla(self):
        filtro = self.filter_estado.currentText()
        ahora = datetime.now().isoformat()
        
        # --- CORRECCIÓN: Lógica de filtrado mejorada ---
        query = """
            SELECT id, codigo, categoria, error, prioridad, estado, 
                   fecha_vencimiento, COALESCE(respuesta, 'Sin respuesta') 
            FROM tickets WHERE usuario_id=?
        """
        params = [self.user["id"]]

        if filtro == "Pendiente":
            query += " AND estado='Pendiente' AND fecha_vencimiento >= ?"
            params.append(ahora)
        elif filtro == "Resuelto":
            query += " AND estado='Resuelto'"
        elif filtro == "Vencido":
            query += " AND estado='Pendiente' AND fecha_vencimiento < ?"
            params.append(ahora)
            
        query += " ORDER BY id DESC"
        
        self.cursor.execute(query, tuple(params))
        rows = self.cursor.fetchall()
        
        self.tabla.setRowCount(len(rows))
        for i, fila in enumerate(rows):
            # --- CORRECCIÓN: Usar la función get_estado_real ---
            estado_db = fila[5]
            fecha_venc_str = fila[6]
            estado_real = get_estado_real(estado_db, fecha_venc_str)
            
            # Reemplazamos el estado de la BD por el estado real en una nueva tupla
            fila_mostrada = fila[:5] + (estado_real,) + (datetime.fromisoformat(fecha_venc_str).strftime('%Y-%m-%d'),) + fila[7:]

            for j, val in enumerate(fila_mostrada):
                item = QTableWidgetItem(str(val))
                
                # Columna 5 es ahora el "Estado Real"
                if j == 5:
                    if val == "Pendiente":
                        item.setBackground(QColor("#FF9800")) # Naranja
                    elif val == "Resuelto":
                        item.setBackground(QColor("#4CAF50")) # Verde
                    elif val == "Vencido":
                        item.setBackground(QColor("#f44336")) # Rojo
                    item.setForeground(QColor("white"))
                
                self.tabla.setItem(i, j, item)
                
    def generar_pdf_seleccionado_usuario(self):
        # 1. Obtener la fila seleccionada
        selected_row = self.tabla.currentRow()

        # 2. Validar si se seleccionó una fila
        if selected_row < 0:
            QMessageBox.warning(self, "Atención", "Por favor, seleccione un ticket de la tabla para generar el PDF.")
            return

        # 3. Obtener los datos directamente de la fila seleccionada
        try:
            # Asumimos que la columna 0 (oculta) es el ID del ticket
            ticket_id_item = self.tabla.item(selected_row, 0)
            # Asumimos que la columna 5 es el Estado
            estado_item = self.tabla.item(selected_row, 5)
            # Asumimos que la columna 6 es la Fecha de Vencimiento
            vencimiento_item = self.tabla.item(selected_row, 6)

            # Verificar que los items no sean nulos (esto puede pasar si la tabla está mal cargada)
            if not all([ticket_id_item, estado_item, vencimiento_item]):
                QMessageBox.critical(self, "Error", "No se pudieron leer los datos del ticket. Intente de nuevo.")
                return

            ticket_id = int(ticket_id_item.text())
            estado = estado_item.text()
            fecha_vencimiento_str = vencimiento_item.text()

        except (ValueError, AttributeError) as e:
            QMessageBox.critical(self, "Error de Datos", f"No se pudo procesar la información del ticket seleccionado: {e}")
            return

        # 4. Aplicar la regla de negocio: Solo Resuelto o Vencido permiten la descarga.
        
        # El estado 'estado' ya es el estado real (Pendiente, Resuelto, Vencido)
        # gracias a la lógica en actualizar_tabla (línea 1124).
        
        # 5. Generar el PDF si se cumple la condición
        if estado == "Resuelto" or estado == "Vencido":
            self.generar_pdf_ticket(ticket_id)
        else:
            # Si el estado es "Pendiente" (o cualquier otro no permitido)
            QMessageBox.information(self, "Acción no permitida", "Solo puede descargar el PDF de tickets que estén resueltos o vencidos.")
        
    
    def ver_detalle(self):
        fila = self.tabla.currentRow()
        if fila < 0:
            return
        
        codigo = self.tabla.item(fila, 0).text()
        respuesta = self.tabla.item(fila, 6).text()
        
        QMessageBox.information(self, f"Ticket {codigo}", f"Respuesta:\n{respuesta}")
        
    def cerrar_sesion(self):
        """Emite señal para cerrar sesión"""
        respuesta = QMessageBox.question(
            self, 
            "Cerrar Sesión", 
            "¿Está seguro que desea cerrar sesión?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if respuesta == QMessageBox.Yes:
            self.timer.stop()  # Detener el timer
            self.sesion_cerrada.emit()
            
    def actualizar_prioridad_display(self):
        cat = self.categoria_cb.currentText()
        err = self.error_cb.currentText()
        
        if not cat or not err:
            self.prioridad_display.setText("N/A")
            return

        errores_dict = ERRORES_POR_CATEGORIA.get(cat, {})
        nivel = errores_dict.get(err) # Obtiene el nivel (1, 2, o 3)
        
        if nivel == 1:
            horas = 48
            color = "#4CAF50" # Verde (Bajo)
        elif nivel == 2:
            horas = 36
            color = "#FF9800" # Naranja (Medio)
        elif nivel == 3:
            horas = 24
            color = "#f44336" # Rojo (Alto)
        else:
            self.prioridad_display.setText("N/A")
            return

        self.prioridad_display.setText(f"Nivel {nivel} ({horas}h)")
        self.prioridad_display.setStyleSheet(f"font-weight: bold; font-size: 14px; color: {color};")
        
        
    
    def generar_pdf_ticket(self, ticket_id):
        # 1. Obtener datos del ticket
        self.cursor.execute("SELECT codigo, error, descripcion, estado FROM tickets WHERE id=?", (ticket_id,))
        ticket_data = self.cursor.fetchone()

        if not ticket_data:
            QMessageBox.warning(self, "Error", "Ticket no encontrado.")
            return

        codigo, error, descripcion, estado = ticket_data
        
        # 2. Crear el objeto PDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", "B", 16)
        
        # 3. Título
        pdf.set_fill_color(33, 150, 243) # Azul
        pdf.set_text_color(255, 255, 255) # Blanco
        pdf.cell(0, 15, "REPORTE DE TICKET DE MESA DE AYUDA", 0, 1, "C", 1)
        pdf.set_text_color(0, 0, 0) # Negro
        pdf.ln(10)

        # 4. Código del Ticket
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, f"CÓDIGO DE TICKET: {codigo}", 0, 1, "L")
        
        # 5. Estado
        pdf.set_font("Arial", "", 12)
        pdf.cell(0, 5, f"Estado: {estado}", 0, 1, "L")
        pdf.ln(5)

        # 6. Error
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 7, "TIPO DE ERROR:", 0, 1, "L")
        pdf.set_font("Arial", "", 12)
        pdf.multi_cell(0, 7, error)
        pdf.ln(5)

        # 7. Descripción
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 7, "DESCRIPCIÓN DEL PROBLEMA:", 0, 1, "L")
        pdf.set_font("Arial", "", 12)
        # Reemplazar saltos de línea para que FPDF los maneje correctamente
        desc_limpia = descripcion.replace("\r\n", "\n")
        pdf.multi_cell(0, 7, desc_limpia)
        
        # 8. Guardar el archivo con diálogo de selección
        filename = f"Ticket_{codigo}.pdf"
        
        # --- DIÁLOGO DE SELECCIÓN DE ARCHIVO ---
        options = QFileDialog.Options()
        save_path, _ = QFileDialog.getSaveFileName(
            self, 
            "Guardar PDF del Ticket", 
            filename, 
            "Archivos PDF (*.pdf)", 
            options=options
        )
        
        if save_path:
            try:
                pdf.output(save_path)
                QMessageBox.information(self, "PDF Generado", f"El archivo '{save_path}' ha sido guardado con éxito.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar el archivo PDF: {e}")
        else:
            QMessageBox.information(self, "Guardado Cancelado", "La generación del PDF fue cancelada por el usuario.")


# ======================= SOPORTE =======================
class SupportWindow(QMainWindow):
    sesion_cerrada = pyqtSignal()
    def __init__(self, conn, user):
        super().__init__()
        self.conn = conn
        self.cursor = conn.cursor()
        self.setWindowIcon(QIcon("icono.ico"))
        self.user = user
        self.setWindowTitle("Mesa de Ayuda IT - Soporte Técnico")
        self.resize(1200, 700)
        
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QTableWidget {
                background-color: white;
                alternate-background-color: #f9f9f9;
                border: 1px solid #e0e0e0;
            }
            QTableWidget::item:selected {
                background-color: #2196F3;
                color: white;
            }
            QHeaderView::section {
                background-color: #0056b3;
                color: white;
                padding: 10px;
                font-weight: bold;
                border: none;
            }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        header = QWidget()
        header.setStyleSheet("background-color: #0056b3; color: white;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        title = QLabel("Panel de Soporte Técnico")
        title.setFont(QFont("Arial", 18, QFont.Bold))
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        user_label = QLabel(f" {self.user['nombre']}")
        user_label.setFont(QFont("Arial", 12))
        header_layout.addWidget(user_label)

        # Botón cerrar sesión
        logout_btn = QPushButton("Cerrar Sesión")
        logout_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                padding: 8px 20px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #d32f2f;
            }
        """)
        logout_btn.clicked.connect(self.cerrar_sesion)
        header_layout.addWidget(logout_btn)

        main_layout.addWidget(header)
        
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabBar::tab {
                background-color: #e0e0e0;
                color: #333;
                padding: 12px 25px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: white;
                color: #0056b3;
                font-weight: bold;
            }
        """)
        
        dashboard_soporte = self.create_dashboard_soporte()
        tabs.addTab(dashboard_soporte, "Dash")
        
        tickets_tab = self.create_tickets_tab()
        tabs.addTab(tickets_tab, "GestionTickets")
        
        main_layout.addWidget(tabs)
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.actualizar_tabla_soporte)
        self.timer.timeout.connect(self.actualizar_dashboard_soporte)
        self.timer.start(30000)

# Dentro de la clase SupportWindow

    def create_dashboard_soporte(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)
        
        # Header con título y botón actualizar
        header_layout = QHBoxLayout()
        
        title = QLabel("Estadísticas del Sistema")
        title.setFont(QFont("Arial", 16, QFont.Bold))
        title.setStyleSheet("""
            color: #0056b3; 
            padding: 8px;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                        stop:0 #e3f2fd, stop:1 #bbdefb);
            border-radius: 6px;
        """)
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        refresh_btn = QPushButton(" Actualizar")
        refresh_btn.setFixedSize(120, 38)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                padding: 6px 14px;
                border: none;
                border-radius: 6px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        refresh_btn.clicked.connect(self.actualizar_dashboard_soporte)
        header_layout.addWidget(refresh_btn)
        
        layout.addLayout(header_layout)
        
        # Tarjetas de estadísticas
        stats_grid = QGridLayout()
        stats_grid.setSpacing(12)
        stats_grid.setContentsMargins(0, 0, 0, 0)
        
        # Cálculo inicial de estadísticas
        ahora = datetime.now().isoformat()

        self.cursor.execute("SELECT COUNT(*) FROM tickets")
        total = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado='Pendiente' AND fecha_vencimiento >= ?", (ahora,))
        pendientes = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado='Resuelto'")
        resueltos = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado='Pendiente' AND fecha_vencimiento < ?", (ahora,))
        vencidos = self.cursor.fetchone()[0]

        # Crear las 4 tarjetas mejoradas
        self.stat_total_soporte = self.create_stat_card_soporte("📊 Total", str(total), "#2196F3", "#E3F2FD")
        self.stat_pendientes_soporte = self.create_stat_card_soporte("⏳ Pendientes", str(pendientes), "#FF9800", "#FFF3E0")
        self.stat_resueltos_soporte = self.create_stat_card_soporte(" Resueltos", str(resueltos), "#4CAF50", "#E8F5E9")
        self.stat_vencidos_soporte = self.create_stat_card_soporte(" Vencidos", str(vencidos), "#f44336", "#FFEBEE")

        # Guardar datos para el gráfico
        self.stats_data = {
            "total": total,
            "pendientes": pendientes,
            "resueltos": resueltos,
            "vencidos": vencidos
        }

        stats_grid.addWidget(self.stat_total_soporte, 0, 0)
        stats_grid.addWidget(self.stat_pendientes_soporte, 0, 1)
        stats_grid.addWidget(self.stat_resueltos_soporte, 0, 2)
        stats_grid.addWidget(self.stat_vencidos_soporte, 0, 3)
        
        layout.addLayout(stats_grid)
        
        # Contenedor para el gráfico de pastel
        chart_container = QFrame()
        chart_container.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 8px;
                padding: 12px;
                border: 2px solid #e0e0e0;
            }
        """)
        chart_layout = QVBoxLayout(chart_container)
        chart_layout.setContentsMargins(5, 5, 5, 5)
        
        # Título del gráfico
        chart_title = QLabel("📈 Distribución de Tickets por Estado")
        chart_title.setFont(QFont("Arial", 13, QFont.Bold))
        chart_title.setStyleSheet("color: #0056b3; padding: 3px; background: transparent; border: none;")
        chart_title.setAlignment(Qt.AlignCenter)
        chart_layout.addWidget(chart_title)
        
        # Gráfico de pastel - GUARDAR REFERENCIA
        self.pie_chart_view = self.create_pie_chart()
        chart_layout.addWidget(self.pie_chart_view)
        
        layout.addWidget(chart_container)
        layout.addStretch()
        
        return widget


    
    def create_pie_chart(self):
        """Crea un gráfico de pastel mejorado"""
        
        if not hasattr(self, 'stats_data'):
            self.actualizar_dashboard_soporte()
        
        total = self.stats_data["total"]
        resueltos = self.stats_data["resueltos"]
        vencidos = self.stats_data["vencidos"]
        pendientes = self.stats_data["pendientes"]
        
        if total == 0:
            total = 1
            
        # Crear la serie de datos
        series = QtChart.QPieSeries()
        
        # Resueltos
        if resueltos > 0:
            slice_resuelto = series.append(f"Resueltos: {resueltos}", resueltos)
            slice_resuelto.setBrush(QColor("#4CAF50"))
            slice_resuelto.setLabelVisible(True)
            slice_resuelto.setLabelColor(QColor("#000000"))
            slice_resuelto.setLabelFont(QFont("Arial", 10, QFont.Bold))
            # Hacer explotar ligeramente el segmento más grande
            if resueltos == max(resueltos, vencidos, pendientes):
                slice_resuelto.setExploded(True)
                slice_resuelto.setExplodeDistanceFactor(0.05)
        
        # Pendientes
        if pendientes > 0:
            slice_pendiente = series.append(f"Pendientes: {pendientes}", pendientes)
            slice_pendiente.setBrush(QColor("#FF9800"))
            slice_pendiente.setLabelVisible(True)
            slice_pendiente.setLabelColor(QColor("#000000"))
            slice_pendiente.setLabelFont(QFont("Arial", 10, QFont.Bold))
        
        # Vencidos
        if vencidos > 0:
            slice_vencido = series.append(f"Vencidos: {vencidos}", vencidos)
            slice_vencido.setBrush(QColor("#f44336"))
            slice_vencido.setLabelVisible(True)
            slice_vencido.setLabelColor(QColor("#000000"))
            slice_vencido.setLabelFont(QFont("Arial", 10, QFont.Bold))
        
        # Crear el gráfico
        chart = QtChart.QChart()
        chart.addSeries(series)
        chart.setTitle("")  # Sin título porque ya lo tenemos arriba
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignBottom)
        chart.legend().setFont(QFont("Arial", 11))
        chart.setAnimationOptions(QtChart.QChart.SeriesAnimations)
        chart.setBackgroundVisible(False)
        
        # Crear la vista del gráfico
        chart_view = QtChart.QChartView(chart)
        chart_view.setRenderHint(QtGui.QPainter.Antialiasing)
        chart_view.setMinimumHeight(250)
        chart_view.setMaximumHeight(320)
        chart_view.setStyleSheet("border: none; background: transparent;")
        
        return chart_view

    def create_stats_table(self, data, headers):
        """Crea una QTableWidget a partir de los datos de estadísticas."""
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(len(data))
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        
        for i, row in enumerate(data):
            for j, item in enumerate(row):
                table.setItem(i, j, QTableWidgetItem(str(item)))
                
        return table

    def create_stat_card_soporte(self, title, value, color, bg_color):
        """Crea una tarjeta de estadística mejorada"""
        card = QFrame()
        card.setFixedHeight(190)
        card.setStyleSheet(f"""
            QFrame {{
                background-color: white;
                border-left: 5px solid {color};
                border-radius: 8px;
                padding: 15px;
            }}
        """)
        
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(8)
        card_layout.setContentsMargins(10, 10, 10, 10)
        
        # Título
        title_label = QLabel(title)
        title_label.setFont(QFont("Arial", 11, QFont.Bold))
        title_label.setStyleSheet(f"color: {color}; background: transparent; border: none;")
        card_layout.addWidget(title_label)
        
        # Valor
        value_label = QLabel(value)
        value_label.setFont(QFont("Arial", 36, QFont.Bold))
        value_label.setStyleSheet(f"color: {color}; background: transparent; border: none;")
        card_layout.addWidget(value_label)
        
        card_layout.addStretch()
        
        return card
    
    def actualizar_dashboard_soporte(self):
        """Actualiza las estadísticas del dashboard de soporte"""
        print(" Actualizando dashboard de soporte...")
        
        ahora = datetime.now().isoformat()
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets")
        total = self.cursor.fetchone()[0]
        self.stat_total_soporte.findChildren(QLabel)[1].setText(str(total))
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado='Pendiente' AND fecha_vencimiento >= ?", (ahora,))
        pendientes = self.cursor.fetchone()[0]
        self.stat_pendientes_soporte.findChildren(QLabel)[1].setText(str(pendientes))
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE estado='Resuelto'")
        resueltos = self.cursor.fetchone()[0]
        self.stat_resueltos_soporte.findChildren(QLabel)[1].setText(str(resueltos))
        
        self.cursor.execute("""
            SELECT COUNT(*) FROM tickets 
            WHERE estado='Pendiente' AND fecha_vencimiento < ?
        """, (ahora,))
        vencidos = self.cursor.fetchone()[0]
        self.stat_vencidos_soporte.findChildren(QLabel)[1].setText(str(vencidos))
        
        # Actualizar datos para el gráfico
        self.stats_data = {
            "total": total,
            "pendientes": pendientes,
            "resueltos": resueltos,
            "vencidos": vencidos
        }
        
        # ACTUALIZAR EL GRÁFICO DE PASTEL
        nuevo_chart_view = self.create_pie_chart()
        
        # Reemplazar el gráfico antiguo con el nuevo
        if hasattr(self, 'pie_chart_view'):
            # Obtener el layout padre del gráfico
            parent_layout = self.pie_chart_view.parent().layout()
            if parent_layout:
                # Remover el gráfico viejo
                parent_layout.removeWidget(self.pie_chart_view)
                self.pie_chart_view.deleteLater()
                # Agregar el nuevo gráfico
                parent_layout.addWidget(nuevo_chart_view)
                self.pie_chart_view = nuevo_chart_view
        
        print(f"✓ Dashboard actualizado - Total: {total}, Pendientes: {pendientes}, Resueltos: {resueltos}, Vencidos: {vencidos}")
    
    def create_tickets_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        
        # Header compacto
        header = QHBoxLayout()
        
        title = QLabel("Tickets del Sistema")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setStyleSheet("color: #0056b3;")
        header.addWidget(title)
        
        header.addStretch()
        
        refresh_btn = QPushButton("Actualizar")
        refresh_btn.setFixedSize(100, 32)
        refresh_btn.clicked.connect(self.actualizar_tabla_soporte)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                padding: 6px 12px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        header.addWidget(refresh_btn)
        
        layout.addLayout(header)
        
        # Tabla con altura ajustada
        self.tabla = QTableWidget(0, 8)
        self.tabla.setHorizontalHeaderLabels([
            "ID", "Código", "Usuario", "Categoría", "Error", 
            "Prioridad", "Estado", "Respuesta"
        ])
        
        # Configuración de columnas para mejor visualización
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.tabla.setColumnWidth(0, 40)   # ID
        self.tabla.setColumnWidth(1, 140)  # Código
        self.tabla.setColumnWidth(2, 100)  # Usuario
        self.tabla.setColumnWidth(3, 120)  # Categoría
        self.tabla.setColumnWidth(4, 180)  # Error
        self.tabla.setColumnWidth(5, 80)   # Prioridad
        self.tabla.setColumnWidth(6, 90)   # Estado
        self.tabla.setColumnWidth(7, 200)  # Respuesta
        
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        
        # Altura ajustada para que se vea bien con el formulario abajo
        self.tabla.setMinimumHeight(250)
        self.tabla.setMaximumHeight(350)
        
        layout.addWidget(self.tabla)
        
        # Botón PDF compacto
        pdf_btn = QPushButton(" Generar PDF del Ticket Seleccionado")
        pdf_btn.setFixedHeight(36)
        pdf_btn.setStyleSheet("""
            QPushButton {
                background-color: #007bff;
                color: white;
                padding: 8px 16px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #0056b3;
            }
        """)
        pdf_btn.clicked.connect(self.generar_pdf_seleccionado)
        layout.addWidget(pdf_btn)
        
        # Sección de respuesta más compacta
        response_group = QGroupBox("Responder al Ticket")
        response_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 12px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                margin-top: 8px;
                padding: 10px;
                background: white;
            }
            QGroupBox::title {
                color: #0056b3;
            }
        """)
        response_layout = QVBoxLayout(response_group)
        response_layout.setSpacing(8)
        
        self.respuesta = QTextEdit()
        self.respuesta.setPlaceholderText("Escriba la solución...")
        self.respuesta.setMaximumHeight(80)  # Reducido de 100 a 80
        self.respuesta.setStyleSheet("""
            QTextEdit {
                border: 2px solid #e0e0e0;
                border-radius: 5px;
                padding: 8px;
                font-size: 12px;
            }
            QTextEdit:focus {
                border: 2px solid #2196F3;
            }
        """)
        response_layout.addWidget(self.respuesta)
        
        btn_resp = QPushButton("RESPONDER Y RESOLVER")
        btn_resp.setFixedHeight(40)
        btn_resp.clicked.connect(self.responder_ticket)
        btn_resp.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                padding: 10px 24px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        response_layout.addWidget(btn_resp)
        
        layout.addWidget(response_group)
        
        # Sin stretch al final para que todo quede compacto
        
        self.actualizar_tabla_soporte()
        return widget

    def actualizar_tabla_soporte(self):
        self.cursor.execute("""
            SELECT t.id, t.codigo, u.nombre, t.categoria, t.error, t.prioridad, 
                   t.estado, t.fecha_vencimiento, COALESCE(t.respuesta, '')
            FROM tickets t
            JOIN usuarios u ON t.usuario_id = u.id
            ORDER BY t.id DESC
        """)
        rows = self.cursor.fetchall()
        
        self.tabla.setRowCount(len(rows))
        for i, fila in enumerate(rows):
            # --- CORRECCIÓN: Usar la función get_estado_real ---
            estado_db = fila[6]
            fecha_venc_str = fila[7]
            estado_real = get_estado_real(estado_db, fecha_venc_str)
            
            # Reemplazamos el estado en la fila que se va a mostrar
            fila_mostrada = fila[:6] + (estado_real,) + fila[8:]

            for j, val in enumerate(fila_mostrada):
                item = QTableWidgetItem(str(val))
                
                # Columna 6 es ahora el "Estado Real"
                if j == 6:
                    if val == "Pendiente":
                        item.setBackground(QColor("#FF9800")) # Naranja
                    elif val == "Resuelto":
                        item.setBackground(QColor("#4CAF50")) # Verde
                    elif val == "Vencido":
                        item.setBackground(QColor("#f44336")) # Rojo
                    item.setForeground(QColor("white"))
                
                self.tabla.setItem(i, j, item)
    
    def generar_pdf_seleccionado(self):
        fila = self.tabla.currentRow()
        if fila < 0:
            QMessageBox.warning(self, "Atención", "Seleccione un ticket para generar el PDF")
            return

        # NOTA: Asumo que la columna 0 es el ID
        ticket_id = int(self.tabla.item(fila, 0).text())
        # El rol de soporte puede generar cualquier PDF sin restricciones
        self.generar_pdf_ticket(ticket_id)

    def responder_ticket(self):
        fila = self.tabla.currentRow()
        if fila < 0:
            QMessageBox.warning(self, "Atención", "Seleccione un ticket")
            return

        ticket_id = int(self.tabla.item(fila, 0).text())
        texto = self.respuesta.toPlainText().strip()
        
        if not texto:
            QMessageBox.warning(self, "Error", "Debe escribir una respuesta")
            return

        try:
            self.cursor.execute("""
                UPDATE tickets SET respuesta=?, estado='Resuelto' WHERE id=?
            """, (texto, ticket_id))
            self.conn.commit()

            QMessageBox.information(self, "Éxito", "Respuesta registrada correctamente")
            self.respuesta.clear()
            self.actualizar_tabla_soporte()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error: {str(e)}")
            
            
    def cerrar_sesion(self):
        """Emite señal para cerrar sesión"""
        respuesta = QMessageBox.question(
            self, 
            "Cerrar Sesión", 
            "¿Está seguro que desea cerrar sesión?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if respuesta == QMessageBox.Yes:
            self.timer.stop()  # Detener el timer
            self.sesion_cerrada.emit()
            
    
    def generar_pdf_ticket(self, ticket_id):
        # 1. Obtener datos del ticket
        self.cursor.execute("SELECT codigo, error, descripcion, estado FROM tickets WHERE id=?", (ticket_id,))
        ticket_data = self.cursor.fetchone()

        if not ticket_data:
            QMessageBox.warning(self, "Error", "Ticket no encontrado.")
            return

        codigo, error, descripcion, estado = ticket_data
        
        # 2. Crear el objeto PDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", "B", 16)
        
        # 3. Título
        pdf.set_fill_color(33, 150, 243) # Azul
        pdf.set_text_color(255, 255, 255) # Blanco
        pdf.cell(0, 15, "REPORTE DE TICKET DE MESA DE AYUDA", 0, 1, "C", 1)
        pdf.set_text_color(0, 0, 0) # Negro
        pdf.ln(10)

        # 4. Código del Ticket
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, f"CÓDIGO DE TICKET: {codigo}", 0, 1, "L")
        
        # 5. Estado
        pdf.set_font("Arial", "", 12)
        pdf.cell(0, 5, f"Estado: {estado}", 0, 1, "L")
        pdf.ln(5)

        # 6. Error
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 7, "TIPO DE ERROR:", 0, 1, "L")
        pdf.set_font("Arial", "", 12)
        pdf.multi_cell(0, 7, error)
        pdf.ln(5)

        # 7. Descripción
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 7, "DESCRIPCIÓN DEL PROBLEMA:", 0, 1, "L")
        pdf.set_font("Arial", "", 12)
        # Reemplazar saltos de línea para que FPDF los maneje correctamente
        desc_limpia = descripcion.replace("\r\n", "\n")
        pdf.multi_cell(0, 7, desc_limpia)
        
        # 8. Guardar el archivo con diálogo de selección
        filename = f"Ticket_{codigo}.pdf"
        
        # --- DIÁLOGO DE SELECCIÓN DE ARCHIVO ---
        options = QFileDialog.Options()
        save_path, _ = QFileDialog.getSaveFileName(
            self, 
            "Guardar PDF del Ticket", 
            filename, 
            "Archivos PDF (*.pdf)", 
            options=options
        )
        
        if save_path:
            try:
                pdf.output(save_path)
                QMessageBox.information(self, "PDF Generado", f"El archivo '{save_path}' ha sido guardado con éxito.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar el archivo PDF: {e}")
        else:
            QMessageBox.information(self, "Guardado Cancelado", "La generación del PDF fue cancelada por el usuario.")


# ======================= CONFIGURAR DB =======================
def ensure_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT UNIQUE NOT NULL,
            contrasena TEXT NOT NULL,
            rol TEXT NOT NULL
        )
    """)
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            categoria TEXT,
            error TEXT,
            prioridad TEXT,
            descripcion TEXT,
            estado TEXT DEFAULT 'Pendiente',
            fecha_creacion TEXT,
            fecha_vencimiento TEXT,
            respuesta TEXT,
            usuario_id INTEGER,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)
    
    c.execute("SELECT COUNT(*) FROM usuarios")
    if c.fetchone()[0] == 0:
        usuarios_default = [
            ("soporte", "Admin123", "soporte"),
            ("usuario1", "Usu123", "usuario"),
            ("usuario2", "Usu456", "usuario"),
            ("usuario3", "Usu789", "usuario")
        ]
        c.executemany("INSERT INTO usuarios (nombre, contrasena, rol) VALUES (?, ?, ?)", usuarios_default)
        conn.commit()
    
    return conn


# ======================= MAIN =======================
def main():
    import ctypes
    import sys
    
    # ====== CONFIGURACIÓN CRÍTICA PARA WINDOWS ======
    # Esto DEBE ir ANTES de crear QApplication
    if sys.platform == 'win32':
        myappid = 'mesaayuda.sistema.helpdesk.1.0'
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except:
            pass
    # ================================================
    
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # Establecer el icono de la aplicación globalmente
    icono_path = "icono.ico"
    if os.path.exists(icono_path):
        icono = QIcon(icono_path)
        app.setWindowIcon(icono)
    else:
        print(f" ADVERTENCIA: No se encontró el archivo {icono_path}")
    
    conn = ensure_db()

    login = LoginWindow(conn)
    
    # Asegurar que el login también tenga el icono
    if os.path.exists(icono_path):
        login.setWindowIcon(QIcon(icono_path))
    
    login.show()
    app.exec_()

    if not hasattr(login, "user"):
        return

    user = login.user

    if user["rol"] == "soporte":
        ventana = SupportWindow(conn, user)
    else:
        ventana = UserWindow(conn, user)

    # Asegurar que la ventana principal también tenga el icono
    if os.path.exists(icono_path):
        ventana.setWindowIcon(QIcon(icono_path))
    
    ventana.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()