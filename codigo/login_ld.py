import sys
import os
import cv2
import numpy as np
import time
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QMessageBox, QDialog, QFrame, QDesktopWidget, QProgressBar
)
from PyQt5.QtGui import QPixmap, QImage, QFont, QIcon
from PyQt5.QtCore import QTimer, Qt, pyqtSignal
import os
import sys

def resource_path(relative_path):
    """
    Obtiene la ruta absoluta al recurso, útil para PyInstaller y Nuitka.
    """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# --- Configuración ---
DATA_DIR = "rostros"
ROL_FIJO = "Soporte"
IMG_SIZE = (200, 200)

# 🔹 MEJORA CRÍTICA: Umbrales ajustados correctamente
CONFIDENCE_THRESHOLD = 41.0  # Valor MÁXIMO para aceptar (menor = mejor match)
MIN_SAMPLES_REQUIRED = 4     # Mínimo de imágenes para entrenar
MIN_FACE_SIZE = (80, 80)     # Tamaño mínimo del rostro detectado

# --- Función para centrar ventanas ---
def center_window(window):
    """Centra una ventana en la pantalla."""
    qr = window.frameGeometry()
    cp = QDesktopWidget().availableGeometry().center()
    qr.moveCenter(cp)
    window.move(qr.topLeft())

# ==================== CLASE REGISTRO MEJORADA ====================
class RegistroRostro(QDialog):
    def __init__(self, rol):
        super().__init__()
        self.setWindowTitle(f"Registrar rostro - {rol}")
        self.setFixedSize(680, 600)
        self.rol = rol.lower()
        self.capturas_realizadas = 0
        self.max_capturas = 5  # 🔹 Capturar múltiples imágenes
        
        center_window(self)

        # Estilo mejorado
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #667eea, stop:1 #764ba2);
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(30, 30, 30, 30)

        # Título
        titulo = QLabel(" REGISTRO DE ROSTRO")
        titulo.setFont(QFont("Segoe UI", 18, QFont.Bold))
        titulo.setAlignment(Qt.AlignCenter)
        titulo.setStyleSheet("color: white; background: transparent;")
        main_layout.addWidget(titulo)

        # Frame del video con sombra
        video_frame = QFrame()
        video_frame.setStyleSheet("""
            QFrame {
                background-color: #1a1a2e;
                border-radius: 15px;
                padding: 10px;
            }
        """)
        video_layout = QVBoxLayout(video_frame)

        self.video_label = QLabel("Iniciando cámara...")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setFixedSize(600, 400)
        self.video_label.setStyleSheet("""
            border: 3px solid #4CAF50;
            border-radius: 10px;
            background-color: black;
            color: white;
            font-size: 16px;
        """)
        video_layout.addWidget(self.video_label)

        main_layout.addWidget(video_frame)

        # Barra de progreso
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximum(self.max_capturas)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 2px solid #4CAF50;
                border-radius: 8px;
                text-align: center;
                background-color: #2d2d44;
                color: white;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                border-radius: 6px;
            }
        """)
        main_layout.addWidget(self.progress_bar)

        # Instrucciones
        self.instrucciones = QLabel("Posiciona tu rostro dentro del recuadro verde")
        self.instrucciones.setAlignment(Qt.AlignCenter)
        self.instrucciones.setStyleSheet("""
            color: white;
            font-size: 14px;
            font-weight: bold;
            background: transparent;
        """)
        main_layout.addWidget(self.instrucciones)

        # Botones
        botones_layout = QHBoxLayout()
        
        self.btn_capturar = QPushButton(" CAPTURAR ROSTRO")
        self.btn_capturar.setFixedHeight(50)
        self.btn_capturar.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #56ab2f, stop:1 #a8e063);
                color: white;
                border: none;
                border-radius: 10px;
                padding: 10px;
                font-weight: bold;
                font-size: 15px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #a8e063, stop:1 #56ab2f);
            }
            QPushButton:disabled {
                background-color: #555;
            }
        """)
        self.btn_capturar.clicked.connect(self.capturar_rostro)
        botones_layout.addWidget(self.btn_capturar)

        self.btn_cancelar = QPushButton("✖ CANCELAR")
        self.btn_cancelar.setFixedHeight(50)
        self.btn_cancelar.setStyleSheet("""
            QPushButton {
                background-color: #ef5350;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 10px;
                font-weight: bold;
                font-size: 15px;
            }
            QPushButton:hover {
                background-color: #e53935;
            }
        """)
        self.btn_cancelar.clicked.connect(self.close)
        botones_layout.addWidget(self.btn_cancelar)

        main_layout.addLayout(botones_layout)

        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                raise IOError("No se pudo abrir la cámara.")
            
            # Configurar cámara para mejor calidad
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            
            self.face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            if self.face_cascade.empty():
                raise IOError("No se pudo cargar el clasificador de rostros.")

            self.timer = QTimer(self)
            self.timer.timeout.connect(self.mostrar_frame)
            self.timer.start(30)

        except IOError as e:
            QMessageBox.critical(self, "Error de Inicialización", str(e))
            self.close()

    def mostrar_frame(self):
        ret, frame = self.cap.read()
        if not ret:
            return
        
        # Detectar rostros
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, 
            scaleFactor=1.3, 
            minNeighbors=5,
            minSize=MIN_FACE_SIZE
        )

        # Dibujar rectángulos
        for (x, y, w, h) in faces:
            color = (0, 255, 0) if len(faces) == 1 else (0, 0, 255)
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 3)
            cv2.putText(
                frame, 
                "LISTO" if len(faces) == 1 else "MULTIPLES ROSTROS", 
                (x, y-10), 
                cv2.FONT_HERSHEY_SIMPLEX, 
                0.7, 
                color, 
                2
            )

        # Mostrar
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        self.video_label.setPixmap(QPixmap.fromImage(qimg).scaled(
            self.video_label.width(), 
            self.video_label.height(), 
            Qt.KeepAspectRatio
        ))
        
    def capturar_rostro(self):
        ret, frame = self.cap.read()
        if not ret:
            QMessageBox.warning(self, "Error de Captura", "No se pudo leer el frame de la cámara.")
            return

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, 
            scaleFactor=1.3, 
            minNeighbors=5,
            minSize=MIN_FACE_SIZE
        )
        
        # 🔹 Lógica de captura
        if len(faces) == 1:
            (x, y, w, h) = faces[0]
            
            # Recortar y redimensionar el rostro
            rostro = gray[y:y+h, x:x+w]
            rostro_resample = cv2.resize(rostro, IMG_SIZE, interpolation=cv2.INTER_CUBIC)
            
            # Directorio de usuario/rol
            rol_dir = os.path.join(DATA_DIR, self.rol)
            if not os.path.exists(rol_dir):
                os.makedirs(rol_dir)
            
            # Usaremos el nombre del rol como nombre de usuario (asumiendo que es un único usuario 'soporte')
            nombre_usuario = self.rol 

            # Guardar el archivo con timestamp para evitar duplicados
            timestamp = int(time.time() * 1000)
            nombre_archivo = f"{nombre_usuario}_{timestamp}.png"
            ruta = os.path.join(rol_dir, nombre_archivo)
            
            try:
                cv2.imwrite(ruta, rostro_resample) # 🔹 Guarda la imagen preprocesada
                
                self.capturas_realizadas += 1
                self.progress_bar.setValue(self.capturas_realizadas)
                
                if self.capturas_realizadas < self.max_capturas:
                    self.instrucciones.setText(
                        f" Captura {self.capturas_realizadas}/{self.max_capturas} completada.\n"
                        f"Cambia ligeramente tu posición y captura otra."
                    )
                else:
                    QMessageBox.information(
                        self, 
                        " Registro Completo", 
                        f"Se han capturado {self.max_capturas} imágenes.\n\n"
                        f"El sistema reentrenará automáticamente."
                    )
                    self.close()
            except Exception as e:
                QMessageBox.critical(self, "Error de Guardado", f"No se pudo guardar la imagen: {e}")

        elif len(faces) > 1:
            QMessageBox.warning(self, "Error", "Múltiples rostros detectados. Asegúrese de que solo uno esté visible.")
        else:
            QMessageBox.warning(self, "Error", "Rostro no detectado.")

    def closeEvent(self, event):
        if hasattr(self, 'timer'):
            self.timer.stop()
        if hasattr(self, 'cap') and self.cap.isOpened():
            self.cap.release()
        super().closeEvent(event)

# ==================== CLASE LOGIN FACIAL MEJORADA ====================
class LoginFacial(QDialog):
    login_exitoso = pyqtSignal(dict)
    login_fallido = pyqtSignal()
    
    def __init__(self, db_conn):
        super().__init__()
        self.conn = db_conn
        self.cursor = self.conn.cursor()
        self.setWindowTitle(" Login con Reconocimiento Facial")
        self.setFixedSize(750, 700)
        # self.setWindowIcon(QIcon("icono.ico")) # Descomentar si tienes el archivo
        center_window(self)
        
        # 🔹 Variables de control para la estabilidad del login
        self.cap = None
        self.recognizer = None
        self.labels_map = {}
        self.frames_consecutivos = 0
        self.reconocimiento_confirmado = False
        self.ultimo_reconocimiento = None
        self._login_exitoso_emitido = False # Para controlar el cierre
        
        # Estilo mejorado con gradiente
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                    stop:0 #667eea, stop:1 #764ba2);
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(30, 30, 30, 30)

        # Título
        titulo = QLabel(" ACCESO FACIAL")
        titulo.setFont(QFont("Segoe UI", 20, QFont.Bold))
        titulo.setAlignment(Qt.AlignCenter)
        titulo.setStyleSheet("color: white; background: transparent;")
        main_layout.addWidget(titulo)

        # Frame del video
        video_frame = QFrame()
        video_frame.setStyleSheet("""
            QFrame {
                background-color: #1a1a2e;
                border-radius: 15px;
                padding: 10px;
            }
        """)
        video_layout = QVBoxLayout(video_frame)
        self.video_label = QLabel("Modelo no cargado. Presione INICIAR.")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setFixedSize(680, 480)
        self.video_label.setStyleSheet("""
            border: 3px solid #764ba2;
            border-radius: 10px;
            background-color: black;
            color: white;
            font-size: 18px;
        """)
        video_layout.addWidget(self.video_label)
        main_layout.addWidget(video_frame)

        # Etiqueta de estado
        self.estado = QLabel("Esperando...")
        self.estado.setAlignment(Qt.AlignCenter)
        self.estado.setStyleSheet("color: #a8e063; font-size: 16px; font-weight: bold; background: transparent;")
        main_layout.addWidget(self.estado)

        # Botones
        botones_layout = QHBoxLayout()
        self.btn_iniciar = QPushButton(" INICIAR ESCANEO")
        self.btn_iniciar.setFixedHeight(50)
        self.btn_iniciar.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 10px;
                font-weight: bold;
                font-size: 15px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        self.btn_iniciar.clicked.connect(self.toggle_camara)
        botones_layout.addWidget(self.btn_iniciar)
        
        self.btn_entrenar = QPushButton(" ENTRENAR MODELO")
        self.btn_entrenar.setFixedHeight(50)
        self.btn_entrenar.setStyleSheet("""
            QPushButton {
                background-color: #FFC107;
                color: #333;
                border: none;
                border-radius: 10px;
                padding: 10px;
                font-weight: bold;
                font-size: 15px;
            }
            QPushButton:hover {
                background-color: #FFB300;
            }
        """)
        self.btn_entrenar.clicked.connect(self.iniciar_registro)
        botones_layout.addWidget(self.btn_entrenar)
        
        main_layout.addLayout(botones_layout)

        # Inicializar cascada y timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.actualizar_frame)
        
        try:
            self.face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            if self.face_cascade.empty():
                raise IOError("No se pudo cargar el clasificador de rostros.")
        except IOError as e:
            QMessageBox.critical(self, "Error de Inicialización", str(e))
            self.close()

        # Entrenar modelo al inicio
        self.entrenar_modelo()

    def iniciar_registro(self):
        """Abre la ventana de registro de rostros."""
        self.detener_camara()
        
        # 🔹 Aseguramos que solo se registre para el ROL_FIJO (Soporte)
        registro = RegistroRostro(ROL_FIJO) 
        registro.exec_()
        
        # Reentrenar el modelo después del registro
        self.entrenar_modelo()

    def toggle_camara(self):
        if self.recognizer is None:
             QMessageBox.warning(self, "Advertencia", "El modelo no está entrenado. Por favor, registre un rostro primero.")
             return
             
        if self.cap is None:
            try:
                self.cap = cv2.VideoCapture(0)
                if not self.cap.isOpened():
                    raise IOError()
                
                # Configurar cámara
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                self.timer.start(30)
                self.estado.setText(f" Escaneando rostro para rol: {ROL_FIJO}...")
                self.btn_iniciar.setText(" DETENER ESCANEO")
                
                # Resetear control
                self.frames_consecutivos = 0
                self.reconocimiento_confirmado = False
                self.ultimo_reconocimiento = None
                
            except IOError:
                QMessageBox.critical(self, "Error", "No se pudo acceder a la cámara.")
                self.cap = None
        else:
            self.detener_camara()

    def detener_camara(self):
        self.timer.stop()
        if self.cap is not None:
            self.cap.release()
            self.cap = None
            self.video_label.setText("Cámara desactivada")
            self.video_label.setPixmap(QPixmap())
            self.btn_iniciar.setText(" INICIAR ESCANEO")

    def entrenar_modelo(self):
        self.recognizer = None
        self.labels_map = {}
        
        if not os.path.exists(DATA_DIR):
            self.estado.setText(" No hay datos. Registre un rostro primero.")
            return

        print(" Iniciando entrenamiento del modelo...")
        
        rostros = []
        etiquetas = []
        id_actual = 0
        id_map = {} # {nombre_usuario: id}

        # Iterar sobre las carpetas de usuario (ej: 'rostros/soporte')
        for nombre_rol in os.listdir(DATA_DIR):
            ruta_rol = os.path.join(DATA_DIR, nombre_rol)
            if not os.path.isdir(ruta_rol):
                continue
            
            # Se asume que el nombre del directorio es el nombre del usuario/rol
            if nombre_rol not in id_map:
                id_map[nombre_rol] = id_actual
                self.labels_map[id_actual] = nombre_rol # {id: nombre_usuario}
                id_actual += 1

            for nombre_archivo in os.listdir(ruta_rol):
                if nombre_archivo.endswith((".png", ".jpg")):
                    ruta_imagen = os.path.join(ruta_rol, nombre_archivo)
                    
                    # Cargar imagen en escala de grises 
                    img_gray = cv2.imread(ruta_imagen, cv2.IMREAD_GRAYSCALE)
                    
                    if img_gray is None:
                        print(f" ERROR: No se pudo cargar la imagen {ruta_imagen}")
                        continue
                    
                    # Asegurar el tamaño IMG_SIZE (200x200)
                    if img_gray.shape != IMG_SIZE:
                        img_resized = cv2.resize(img_gray, IMG_SIZE, interpolation=cv2.INTER_CUBIC)
                    else:
                        img_resized = img_gray

                    rostros.append(np.array(img_resized, 'uint8'))
                    etiquetas.append(id_map[nombre_rol])

        if len(rostros) < MIN_SAMPLES_REQUIRED:
            self.estado.setText(
                f" Se necesitan al menos {MIN_SAMPLES_REQUIRED} imágenes. "
                f"Actualmente: {len(rostros)}"
            )
            return

        # Entrenar modelo
        self.recognizer = cv2.face.LBPHFaceRecognizer_create(
            radius=1,
            neighbors=8,
            grid_x=8,
            grid_y=8
        )
        self.recognizer.train(rostros, np.array(etiquetas))
        
        # Mostrar estadísticas
        usuarios_entrenados = len(id_map)
        self.estado.setText(
            f" Modelo entrenado con {len(rostros)} imágenes "
            f"de {usuarios_entrenados} usuario(s). Inicie Escaneo."
        )
        
        print(f" Entrenamiento completado:")
        print(f"   - Imágenes: {len(rostros)}")
        print(f"   - Usuarios: {usuarios_entrenados}")
        print(f"   - Mapeo: {self.labels_map}")


    def actualizar_frame(self):
        if self.cap is None:
            return

        ret, frame = self.cap.read()
        if not ret:
            return

        # Convertir a escala de grises
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Detección de rostros
        faces = self.face_cascade.detectMultiScale(
            gray, 
            scaleFactor=1.3, 
            minNeighbors=5,
            minSize=MIN_FACE_SIZE
        )

        nombre_reconocido_frame = None
        
        if self.recognizer:
            for (x, y, w, h) in faces:
                # Recortar y redimensionar el rostro para la predicción
                rostro_roi = gray[y:y+h, x:x+w]
                
                # Manejar el caso de que el recorte sea demasiado pequeño
                if rostro_roi.shape[0] < IMG_SIZE[0] or rostro_roi.shape[1] < IMG_SIZE[1]:
                    continue # Saltar si el recorte es muy pequeño

                rostro_resample = cv2.resize(rostro_roi, IMG_SIZE, interpolation=cv2.INTER_CUBIC)
                
                # Predicción
                label, confidence = self.recognizer.predict(rostro_resample)
                
                # Determinar nombre y color
                if confidence < CONFIDENCE_THRESHOLD:
                    nombre = self.labels_map.get(label, "USUARIO DESCONOCIDO")
                    # Se verifica que el nombre pertenezca al ROL_FIJO (Soporte)
                    if nombre.lower() == ROL_FIJO.lower():
                        color = (0, 255, 0) # Verde
                        nombre_reconocido_frame = nombre
                    else:
                        color = (0, 165, 255) # Naranja (Reconocido pero Rol Incorrecto)
                        nombre = f"{nombre} (ROL INCORRECTO)"
                else:
                    color = (0, 0, 255) # Rojo
                    nombre = "DESCONOCIDO"

                # Dibujar rectángulo y texto
                cv2.rectangle(frame, (x, y), (x+w, y+h), color, 3)
                cv2.putText(
                    frame, 
                    f"{nombre} ({confidence:.1f})", 
                    (x, y-10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    0.7, 
                    color, 
                    2
                )
        else:
             # Si el reconocedor no está entrenado, solo dibujar detección
             for (x, y, w, h) in faces:
                 cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 255, 0), 2)
                 cv2.putText(
                    frame, 
                    "MODELO NO ENTRENADO", 
                    (x, y-10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    0.6, 
                    (255, 255, 0), 
                    2
                )

        # 🔹 Lógica de confirmación por frames consecutivos
        if nombre_reconocido_frame:
            # Si se reconoció el mismo usuario en el frame anterior
            if nombre_reconocido_frame == self.ultimo_reconocimiento:
                self.frames_consecutivos += 1
            else:
                self.ultimo_reconocimiento = nombre_reconocido_frame
                self.frames_consecutivos = 1
            
            # Confirmación después de N frames
            CONFIRMATION_FRAMES = 10 
            if self.frames_consecutivos >= CONFIRMATION_FRAMES and not self.reconocimiento_confirmado:
                self.reconocimiento_confirmado = True
                self._login_exitoso_emitido = True # Marcar para evitar login_fallido en closeEvent
                self.detener_camara()
                self.autenticar_usuario(nombre_reconocido_frame)
                return

            # Actualizar estado de la GUI
            if not self.reconocimiento_confirmado:
                self.estado.setText(
                    f" {nombre_reconocido_frame} detectado. Confirmando... "
                    f"({self.frames_consecutivos}/{CONFIRMATION_FRAMES})"
                )
            
        else:
            self.ultimo_reconocimiento = None
            self.frames_consecutivos = 0
            if not self.reconocimiento_confirmado:
                 self.estado.setText(f" Escaneando rostro para rol: {ROL_FIJO}...")


        # Mostrar frame
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        self.video_label.setPixmap(QPixmap.fromImage(qimg).scaled(
            self.video_label.width(), 
            self.video_label.height(), 
            Qt.KeepAspectRatio
        ))


    def autenticar_usuario(self, nombre_usuario):
        rol_seleccionado = ROL_FIJO.lower()
        
        # Buscar el usuario en la base de datos
        self.cursor.execute(
             "SELECT id, nombre, rol, contrasena FROM usuarios WHERE nombre=? AND rol=?", 
             (nombre_usuario.lower(), rol_seleccionado)
        )
        user_data = self.cursor.fetchone()
        
        if user_data:
            # Autenticación exitosa.
            user = {
                "id": user_data[0], 
                "nombre": user_data[1], 
                "rol": user_data[2],
                "contrasena": user_data[3]
            }
            self.estado.setText(f" Acceso concedido ({user['nombre']})")
            QMessageBox.information(
                self, 
                " Acceso Exitoso", 
                f"Bienvenido, {user['nombre']} (Rol: {user['rol']})"
            )
            self.login_exitoso.emit(user)
            self.close()
        else:
            self.estado.setText(f" Usuario no encontrado o rol incorrecto.")
            QMessageBox.critical(
                self, 
                " Acceso Denegado", 
                f"El rostro fue reconocido como '{nombre_usuario}', pero no corresponde al rol '{ROL_FIJO}' en la base de datos."
            )
            self.close()

    def closeEvent(self, event):
        self.detener_camara()
        if not hasattr(self, '_login_exitoso_emitido') or not self._login_exitoso_emitido:
            self.login_fallido.emit()
        super().closeEvent(event)


# ==================== EJECUCIÓN DE PRUEBA ====================
if __name__ == "__main__":
    # La ejecución principal debería estar en mesa_ayuda.py, pero se incluye un test
    # para asegurar que la clase se puede inicializar.
    print("Este script es un módulo. Ejecute mesa_ayuda.py.")
    
    # Simulación de la base de datos para probar la clase LoginFacial
    import sqlite3
    conn = sqlite3.connect(':memory:')
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY,
            nombre TEXT NOT NULL UNIQUE,
            contrasena TEXT NOT NULL,
            rol TEXT NOT NULL
        )
    """)
    # Insertar el usuario de prueba 'soporte' que se usará en el reconocimiento
    c.execute("INSERT OR IGNORE INTO usuarios (nombre, contrasena, rol) VALUES (?, ?, ?)", ("soporte", "Admin123", "soporte"))
    conn.commit()

    app = QApplication(sys.argv)
    window = LoginFacial(conn)
    window.show()
    sys.exit(app.exec_())




# # ==================== EJECUCIÓN DE PRUEBA ====================
# if __name__ == "__main__":
#     class FakeConn:
#         def cursor(self): return self
#         def execute(self, *args): pass
#         def fetchone(self): return (1, 'soporte', 'soporte')

#     app = QApplication(sys.argv)
#     ventana = LoginFacial(db_conn=FakeConn())
#     ventana.show()
#     sys.exit(app.exec_())
