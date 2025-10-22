import sys
import os
import cv2
import pytesseract
import re
import time
from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QLabel, QFrame, QLineEdit,
                            QFileDialog, QProgressBar, QTextEdit, QVBoxLayout, QFileDialog, QDialog,
                            QHBoxLayout, QWidget, QMessageBox)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, Qt
from PyQt6.QtGui import QFont, QIcon, QPixmap, QColor, QPalette, QBrush

# Determinar la ruta base de la aplicación
# Si está empaquetado con PyInstaller, usa la ruta temporal
# Si no, usa la ruta del directorio actual
if getattr(sys, 'frozen', False):
    application_path = sys._MEIPASS
else:
    application_path = os.path.dirname(os.path.abspath(__file__))

# Configuración de la ruta de Tesseract OCR
# Debe apuntar a la instalación de Tesseract en tu sistema
pytesseract.pytesseract.tesseract_cmd = r"C:/"

# Constantes de configuración
CODIGO_DESBLOQUEO = "2525"
CONFIG_FILE = "config.txt"
CONFIG_TIME = "time.txt"

class AyudaDialog(QDialog):
    """Ventana de diálogo con consejos y ayuda para el usuario"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ayuda y Consejos")
        self.setFixedSize(500, 400)
        
        layout = QVBoxLayout()
        
        # Título de la ventana
        titulo = QLabel("Consejos para el Extractor de Folios")
        titulo_font = QFont("Arial", 14, QFont.Weight.Bold)
        titulo.setFont(titulo_font)
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(titulo)
        
        # Área de texto con los consejos
        consejos_text = QTextEdit()
        consejos_text.setReadOnly(True)
        
        # Contenido de ayuda en HTML
        consejos = """
<h3>Consejos importantes:</h3>

<h4>1. Nombres de archivos</h4>
<p>Evita usar caracteres especiales NI ESPACIOS (tildes, ñ, símbolos) en los nombres de archivos. 
Estos pueden causar problemas al procesar las imágenes.</p>

<h4>2. Calidad de imágenes</h4>
<p>Para mejor reconocimiento de texto:</p>
<ul>
<li>Use imágenes con buena resolución</li>
<li>Asegúrese de que el texto sea claro y legible</li>
<li>Evite imágenes con fondos muy oscuros o patrones que dificulten la lectura</li>
</ul>

<h4>3. Formatos soportados</h4>
<p>El programa puede procesar varios formatos de imagen:</p>
<ul>
<li>JPG/JPEG</li>
<li>PNG</li>
<li>BMP</li>
</ul>

<h4>4. Ubicación de folios/guías</h4>
<p>El reconocimiento funciona mejor cuando los números de folio o guía están claramente visibles y no superpuestos con otros elementos.</p>

<h4>5. Solución de problemas</h4>
<p>Si algún archivo da error, intente:</p>
<ul>
<li>Renombrar el archivo sin caracteres especiales</li>
<li>Verificar que la imagen no esté dañada</li>
<li>Mejorar la calidad/nitidez de la imagen</li>
</ul>
"""
        consejos_text.setHtml(consejos)
        layout.addWidget(consejos_text)
        
        # Botón para cerrar la ventana
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.accept)
        layout.addWidget(btn_cerrar)
        
        self.setLayout(layout)


class ExtractionWorker(QThread):
    """
    Hilo de trabajo para procesar imágenes en segundo plano.
    Evita que la interfaz se congele durante el procesamiento.
    """
    
    # Señales para comunicarse con la interfaz principal
    progressSignal = pyqtSignal(int)
    resultSignal = pyqtSignal(str)
    finishedSignal = pyqtSignal()
    
    def __init__(self, image_files, output_folder):
        super().__init__()
        self.image_files = image_files
        self.output_folder = output_folder

    def run(self):
        """Método principal que se ejecuta en el hilo separado"""
        total_files = len(self.image_files)
        processed = 0
        
        for image_path in self.image_files:
            try:
                # Cargar la imagen usando OpenCV
                imagen = cv2.imread(image_path)
                if imagen is None:
                    self.resultSignal.emit(f"Error: No se pudo cargar la imagen {os.path.basename(image_path)}")
                    continue
                
                # Convertir a escala de grises para mejorar el reconocimiento OCR
                gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
                
                # Extraer texto de la imagen usando Tesseract OCR
                texto_extraido = pytesseract.image_to_string(gris)
                
                # Buscar números de folio y guía en el texto extraído
                numero_guia = self.extraer_numero_guia(texto_extraido)
                numero_folio = self.extraer_numero_folio(texto_extraido)
                
                # Determinar el nombre del archivo basado en lo que se encontró
                if numero_folio != "No se encontró número de folio":
                    nuevo_nombre = f"{numero_folio}.jpg"
                    identificador = f"folio {numero_folio}"
                elif numero_guia != "No se encontró número de guía":
                    nuevo_nombre = f"{numero_guia}.jpg"
                    identificador = f"guía {numero_guia}"
                else:
                    nuevo_nombre = f"Sin_identificar_{os.path.basename(image_path)}"
                    identificador = "sin identificador"
                
                # Guardar la imagen con el nuevo nombre en la carpeta de destino
                ruta_destino = os.path.join(self.output_folder, nuevo_nombre)
                cv2.imwrite(ruta_destino, imagen)
                
                self.resultSignal.emit(f"Procesado: {os.path.basename(image_path)} → {nuevo_nombre} ({identificador})")
            
            except Exception as e:
                self.resultSignal.emit(f"Error al procesar {os.path.basename(image_path)}: {str(e)}")
            
            # Actualizar el progreso
            processed += 1
            progress_percentage = int((processed / total_files) * 100)
            self.progressSignal.emit(progress_percentage)
        
        # Señalar que el procesamiento ha terminado
        self.finishedSignal.emit()

    def extraer_numero_guia(self, texto):
        """
        Busca el número de guía en el texto extraído.
        Busca el patrón 'N°' seguido de un número de 4 a 6 dígitos.
        """
        patron = r'N°\s*(\d{4,6})'
        resultado = re.search(patron, texto, re.IGNORECASE)
        
        if resultado:
            return resultado.group(1)
        else:
            return "No se encontró número de folio"

    def extraer_numero_folio(self, texto):
        """
        Busca el número de folio en el texto extraído.
        Intenta dos estrategias:
        1. Buscar después de la palabra "folio"
        2. Buscar antes de la palabra "CLIENTE"
        """
        # Estrategia 1: Buscar después de "folio"
        patron_folio = r'folio\s*(\d+)'
        resultado_folio = re.search(patron_folio, texto, re.IGNORECASE)

        # Estrategia 2: Buscar antes de "CLIENTE"
        patron_cliente = r'(\d+)\s*CLIENTE'
        resultado_cliente = re.search(patron_cliente, texto, re.IGNORECASE)

        if resultado_folio:
            return resultado_folio.group(1)
        elif resultado_cliente:
            return resultado_cliente.group(1)
        else:
            return "No se encontró número de folio"


class ExtractorApp(QMainWindow):
    """Clase principal de la aplicación con interfaz gráfica"""
    
    def __init__(self):
        super().__init__()
        self.image_files = []
        self.output_folder = ""
        self.initUI()

    def initUI(self):
        """Inicializa y configura toda la interfaz gráfica"""
        
        self.tiempox = 3600
        
        # Variables de estado de la aplicación
        self.bloqueado = not self.verificar_desbloqueo_previo()
        self.inicio_tiempo = time.time()
        self.archivos_imagen = []
        self.carpeta_salida = ""

        # Configuración de la ventana principal
        self.setWindowTitle("Speed Cargo Extractor")
        self.setGeometry(100, 100, 800, 600)
        
        # Aplicar estilos CSS a la interfaz
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QPushButton {
                background-color: #2980b9;
                color: white;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3498db;
            }
            QPushButton:pressed {
                background-color: #1c6ea4;
            }
            QPushButton#start_btn {
                background-color: #27ae60;
                font-size: 14px;
                padding: 10px 20px;
            }
            QPushButton#start_btn:hover {
                background-color: #2ecc71;
            }
            QPushButton#start_btn:disabled {
                background-color: #95a5a6;
            }
            QLabel {
                color: #2c3e50;
            }
            QLabel#title_label {
                color: #2980b9;
                font-weight: bold;
            }
            QProgressBar {
                border: 1px solid #bdc3c7;
                border-radius: 3px;
                background-color: #ffffff;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #3498db;
                width: 20px;
            }
            QTextEdit {
                border: 1px solid #bdc3c7;
                border-radius: 3px;
                background-color: #ffffff;
                padding: 4px;
            }
        """)
        
        # Widget central con estilo de tarjeta
        central_widget = QWidget()
        central_widget.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 8px;
            }
        """)
        self.setCentralWidget(central_widget)
        
        # Layout principal
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        # Crear cabecera
        header_layout = QVBoxLayout()
        header_layout.setSpacing(2)
        header_layout.setContentsMargins(0, 0, 0, 0)

        # Botón de ayuda
        self.help_btn = QPushButton(" Ayuda")
        self.help_btn.setIcon(QIcon("icons/help.png"))
        self.help_btn.setFixedWidth(100)
        self.help_btn.clicked.connect(self.mostrar_ayuda)
        header_layout.addWidget(self.help_btn, alignment=Qt.AlignmentFlag.AlignRight)
        self.help_btn.setStyleSheet("""
            QWidget {
                background-color: #ABABAB;
                border-radius: 5px;
                color: #ffffff;
                font-weight: bold;
            }
        """)
        main_layout.addLayout(header_layout)

        # Título principal
        title_label = QLabel("SPEED CARGO")
        title_label.setObjectName("title_label")
        title_font = QFont("Segoe UI", 24, QFont.Weight.Bold)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        header_layout.addWidget(title_label)

        # Subtítulo
        title_label2 = QLabel("Extractor")
        title_label2.setObjectName("title_label")
        title_font2 = QFont("Segoe UI", 14, QFont.Weight.Bold)
        title_label2.setFont(title_font2)
        title_label2.setAlignment(Qt.AlignmentFlag.AlignLeft)
        header_layout.addWidget(title_label2)

        # Campo de entrada para código de desbloqueo
        self.input_desbloqueo = QLineEdit(self)
        self.input_desbloqueo.setPlaceholderText("Ingrese código para desbloquear")
        self.input_desbloqueo.setEchoMode(QLineEdit.EchoMode.Password)

        self.btn_desbloquear = QPushButton("Desbloquear", self)
        self.btn_desbloquear.setFixedWidth(100)
        self.btn_desbloquear.clicked.connect(self.verificar_codigo)
        self.btn_desbloquear.setStyleSheet("""
            QWidget {
                background-color: #ABABAB;
                border-radius: 5px;
                color: #ffffff;
                font-weight: bold;
                height: 20px;
                width: 120px;
            }
        """)
        main_layout.addWidget(self.input_desbloqueo)
        main_layout.addWidget(self.btn_desbloquear)

        # Separador visual
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        separator.setStyleSheet("background-color: #e0e0e0; max-height: 1px;")
        main_layout.addWidget(separator)
        
        # Área de contenido principal
        content_layout = QVBoxLayout()
        content_layout.setSpacing(20)
        
        # Botón de selección de archivos
        files_layout = QHBoxLayout()
        self.select_files_btn = QPushButton(" SELECCIONAR ARCHIVOS DE IMAGEN")
        self.select_files_btn.setIcon(QIcon("icons/folder.png"))
        self.select_files_btn.setMinimumHeight(50)
        self.select_files_btn.clicked.connect(self.select_files)
        self.select_files_btn.setStyleSheet("""
            QWidget {
                background-color: #2980b9;
                border-radius: 5px;
                color: #ffffff;
                font-weight: bold;
            }
        """)
        files_layout.addWidget(self.select_files_btn)
        content_layout.addLayout(files_layout)
        
        # Etiqueta indicadora de archivos seleccionados
        self.files_label = QLabel("No hay archivos seleccionados")
        self.files_label.setStyleSheet("color: #7f8c8d; font-style: italic; font-weight: bold;")
        content_layout.addWidget(self.files_label)
        
        # Botón de selección de carpeta de destino
        output_layout = QHBoxLayout()
        self.select_output_btn = QPushButton(" SELECCIONAR CARPETA DE DESTINO")
        self.select_output_btn.setIcon(QIcon("icons/destination.png"))
        self.select_output_btn.setMinimumHeight(50)
        self.select_output_btn.clicked.connect(self.select_output_folder)
        self.select_output_btn.setStyleSheet("""
            QWidget {
                background-color: #2980b9;
                border-radius: 5px;
                color: #ffffff;
                font-weight: bold;
            }
        """)
        output_layout.addWidget(self.select_output_btn)
        content_layout.addLayout(output_layout)
        
        # Etiqueta indicadora de carpeta seleccionada
        self.output_label = QLabel("No hay carpeta de destino seleccionada")
        self.output_label.setStyleSheet("color: #7f8c8d; font-style: italic; font-weight: bold;")
        content_layout.addWidget(self.output_label)
        
        # Botón para iniciar el escaneo
        self.start_btn = QPushButton(" COMENZAR ESCANEO")
        self.start_btn.setObjectName("start_btn")
        self.start_btn.setIcon(QIcon("icons/scan.png"))
        self.start_btn.setMinimumHeight(50)
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.start_extraction)
        self.start_btn.setStyleSheet("""
            QWidget {
                background-color: #2980b9;
                border-radius: 5px;
                color: #ffffff;
                font-weight: bold;
            }
        """)
        content_layout.addWidget(self.start_btn)
        
        main_layout.addLayout(content_layout)
        
        # Área de resultados
        results_group = QWidget()
        results_group.setStyleSheet("""
            QWidget {
                background-color: #f8f9fa;
                border-radius: 5px;
                border: 1px solid #e0e0e0;
            }
        """)
        results_layout = QVBoxLayout(results_group)
        
        # Título de la sección de resultados
        results_label = QLabel("Resultados:")
        results_label.setStyleSheet("font-weight: bold; color: #2c3e50;")
        results_layout.addWidget(results_label)
        
        # Área de texto para mostrar resultados
        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setMinimumHeight(200)
        self.results_text.setStyleSheet("border: none; background-color: white; border-radius: 3px;")
        results_layout.addWidget(self.results_text)
        
        # Etiqueta de progreso
        progress_label = QLabel("Progreso:")
        progress_label.setStyleSheet("font-weight: bold; color: #2c3e50;")
        results_layout.addWidget(progress_label)
        
        # Barra de progreso
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p%")
        results_layout.addWidget(self.progress_bar)

        main_layout.addWidget(results_group)
        
        # Pie de página con versión
        footer_layout = QHBoxLayout()
        footer_layout.addStretch()
        
        version_label = QLabel("Extractor de Folios v1.0")
        version_label.setStyleSheet("color: #95a5a6; font-size: 10px;")
        version_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        footer_layout.addWidget(version_label)
        
        main_layout.addLayout(footer_layout)

        # Ocultar controles de desbloqueo si ya está desbloqueado
        if not self.bloqueado:
            self.ocultar_desbloqueo()
        else:
            self.verificar_tiempo_prueba()

    def verificar_desbloqueo_previo(self):
        """Verifica si el programa ya ha sido desbloqueado previamente"""
        return os.path.exists(CONFIG_FILE)

    def guardar_desbloqueo(self):
        """Guarda en un archivo que el programa ha sido desbloqueado"""
        with open(CONFIG_FILE, "w") as file:
            file.write("desbloqueado")

    def bloquear_interfaz(self):
        """Bloquea todos los elementos de la interfaz excepto el campo de desbloqueo"""
        self.select_files_btn.setEnabled(False)
        self.select_output_btn.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.results_text.append("Aplicación bloqueada. Ingrese el código para continuar.")

    def verificar_tiempo_prueba(self):
        """
        Verifica y gestiona el tiempo de prueba de la aplicación.
        Crea el archivo de tiempo si no existe, reduce el tiempo en cada uso.
        """
        if not os.path.exists(CONFIG_TIME):
            # Crear archivo con tiempo inicial de 360 minutos
            with open(CONFIG_TIME, "w") as file:
                file.write("360")
            return 360

        # Leer el tiempo actual del archivo
        with open(CONFIG_TIME, "r") as file:
            try:
                tiempo_actual = int(file.read().strip())
            except ValueError:
                tiempo_actual = 360

        # Si el tiempo se agotó, bloquear la aplicación
        if tiempo_actual <= 0:
            print("Tiempo de prueba agotado. Programa bloqueado.")
            self.bloquear_interfaz()
            return 0

        # Restar 90 minutos al tiempo disponible
        nuevo_tiempo = tiempo_actual - 90

        # Guardar el nuevo tiempo
        with open(CONFIG_TIME, "w") as file:
            file.write(str(nuevo_tiempo))

        return nuevo_tiempo

    def ocultar_desbloqueo(self):
        """Oculta los elementos de desbloqueo después de validar el código"""
        self.input_desbloqueo.hide()
        self.btn_desbloquear.hide()

    def mostrar_ayuda(self):
        """Muestra la ventana de ayuda con consejos"""
        dialogo = AyudaDialog(self)
        dialogo.exec()

    def verificar_codigo(self):
        """Verifica el código de desbloqueo ingresado por el usuario"""
        if self.input_desbloqueo.text() == CODIGO_DESBLOQUEO:
            self.bloqueado = False
            self.select_files_btn.setEnabled(True)
            self.select_output_btn.setEnabled(True)
            self.start_btn.setEnabled(True)
            self.results_text.append("Aplicación desbloqueada.")
            self.tiempox = 90000
            self.guardar_desbloqueo()
            self.ocultar_desbloqueo()
        else:
            self.results_text.append("Código incorrecto.")

    def select_files(self):
        """Abre el diálogo para seleccionar archivos de imagen"""
        files, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar Imágenes", "",
            "Archivos de Imagen (*.jpg *.jpeg *.png *.bmp);;Todos los Archivos (*)"
        )
        
        if files:
            # Verificar nombres de archivo con caracteres problemáticos
            problematicos = []
            for file in files:
                nombre = os.path.basename(file)
                if re.search(r'[áéíóúüñÁÉÍÓÚÜÑ\s]', nombre):
                    problematicos.append(nombre)
            
            # Advertir sobre archivos con nombres problemáticos
            if problematicos:
                mensaje = "Los siguientes archivos tienen caracteres especiales que podrían causar errores:\n\n"
                mensaje += "\n".join(problematicos)
                mensaje += "\n\n¿Desea continuar de todos modos? (Recomendamos cambiar los nombres)"
                
                respuesta = QMessageBox.warning(self, "Archivos con nombres problemáticos",
                                            mensaje, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                
                if respuesta == QMessageBox.StandardButton.No:
                    return
            
            self.image_files = files
            self.files_label.setText(f"{len(files)} archivos seleccionados")
            self.check_ready()
    
    def select_output_folder(self):
        """Abre el diálogo para seleccionar la carpeta de destino"""
        folder = QFileDialog.getExistingDirectory(
            self, "Seleccionar Carpeta de Destino"
        )
        
        if folder:
            self.output_folder = folder
            self.output_label.setText(f"Destino: {folder}")
            self.check_ready()
    
    def check_ready(self):
        """Verifica si se puede habilitar el botón de inicio del proceso"""
        self.start_btn.setEnabled(len(self.image_files) > 0 and self.output_folder != "")
    
    def start_extraction(self):
        """Inicia el proceso de extracción de folios"""
        if not self.image_files or not self.output_folder:
            QMessageBox.warning(self, "Error", "Debe seleccionar imágenes y carpeta de destino")
            return
        
        # Deshabilitar botones durante el procesamiento
        self.select_files_btn.setEnabled(False)
        self.select_output_btn.setEnabled(False)
        self.start_btn.setEnabled(False)
        
        # Limpiar resultados anteriores
        self.results_text.clear()
        self.progress_bar.setValue(0)
        
        # Crear y ejecutar el hilo de trabajo
        self.worker = ExtractionWorker(self.image_files, self.output_folder)
        self.worker.progressSignal.connect(self.update_progress)
        self.worker.resultSignal.connect(self.update_results)
        self.worker.finishedSignal.connect(self.extraction_finished)
        self.worker.start()
    
    def update_progress(self, value):
        """Actualiza la barra de progreso con el valor recibido"""
        self.progress_bar.setValue(value)
    
    def update_results(self, text):
        """Añade texto al área de resultados"""
        self.results_text.append(text)
        # Desplazar automáticamente hacia abajo
        scrollbar = self.results_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def extraction_finished(self):
        """Se ejecuta cuando el procesamiento ha terminado"""
        self.update_results("\n=== PROCESO COMPLETADO ===")
        
        # Reactivar botones
        self.select_files_btn.setEnabled(True)
        self.select_output_btn.setEnabled(True)
        self.start_btn.setEnabled(True)
        
        # Mostrar mensaje de finalización
        QMessageBox.information(self, "Proceso Completado",
                               f"Se han procesado {len(self.image_files)} imágenes.\n"
                               f"Los archivos se han guardado en: {self.output_folder}")


def main():
    """Función principal que inicia la aplicación"""
    app = QApplication(sys.argv)
    window = ExtractorApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()