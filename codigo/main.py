import ctypes
import sys
from PyQt5.QtWidgets import QApplication
from splash_screen import SplashScreen
from mesa_ayuda import ensure_db, LoginWindow, UserWindow, SupportWindow
from PyQt5.QtGui import QIcon
import sys, os


import os
import sys

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)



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



if sys.platform == 'win32':
    myappid = 'mesaayuda.sistema.helpdesk.1.0'
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
    except:
        pass

class AppController:
    """Controlador principal de la aplicación"""
    
    def __init__(self):
        self.app = QApplication(sys.argv)
        icono = QIcon(resource_path("icono.ico"))
        self.app.setWindowIcon(icono)
        self.app.setWindowIcon(icono)
        self.app.setWindowIcon(QIcon("icono.ico"))
        self.app.setStyle("Fusion")
        self.conn = None
        self.ventana_principal = None
        self.login = None
    
    def iniciar(self):
        """Inicia la aplicación con el splash screen"""
        print(" Iniciando aplicación...")
        # Configurar base de datos
        self.conn = ensure_db()
        print(" Base de datos lista")
        
        # Mostrar splash
        self.splash = SplashScreen()
        self.splash.carga_completa.connect(self.abrir_login)
        self.splash.show()
        print(" Splash mostrado")
        
        return self.app.exec_()
    
    def abrir_login(self):
        """Abre la ventana de login"""
        print(" Abriendo login...")
        self.login = LoginWindow(self.conn)
        
        # Conectar señal de login exitoso
        self.login.login_exitoso.connect(self.abrir_dashboard)
        print(" Señal conectada")
        
        self.login.show()
        print(" Login mostrado")
    
    def abrir_dashboard(self, user):
        """Abre el dashboard según el rol del usuario"""
        print(f" Señal recibida! Abriendo dashboard para: {user['nombre']} ({user['rol']})")
        
        if user["rol"] == "soporte":
            self.ventana_principal = SupportWindow(self.conn, user)
        else:
            self.ventana_principal = UserWindow(self.conn, user)
        
        print(" Ventana principal creada")
        
        # Conectar señal de cerrar sesión
        self.ventana_principal.sesion_cerrada.connect(self.cerrar_sesion)
        print(" Señal de cerrar sesión conectada")
        
        self.ventana_principal.showMaximized()  # <--- CAMBIAR ESTA LÍNEA (línea 48)
        print(" Dashboard mostrado en pantalla completa!")
    
    def cerrar_sesion(self):
        """Cierra la sesión actual y vuelve al login"""
        print(" Cerrando sesión...")
        if self.ventana_principal:
            self.ventana_principal.close()
            self.ventana_principal = None
        self.abrir_login()


def main():
    """Punto de entrada principal"""
    print("=== INICIANDO SISTEMA ===")
    controller = AppController()
    sys.exit(controller.iniciar())



if __name__ == "__main__":
    main()