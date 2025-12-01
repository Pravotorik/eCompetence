import ctypes
from PyQt5.QtCore import Qt
from PyQt5 import QtWidgets

class DPIScaling:
    @staticmethod
    def setup_dpi_scaling():
        """Настройка масштабирования для высоких DPI"""
        try:
            if hasattr(ctypes, 'windll'):
                user32 = ctypes.windll.user32
                screen_dpi = user32.GetDpiForSystem()
                scale_factor = screen_dpi / 96.0
                
                QtWidgets.QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
                QtWidgets.QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
                return scale_factor
        except Exception as e:
            print(f"Ошибка настройки DPI: {e}")
            return 1.0