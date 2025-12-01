import sys
from PyQt5.QtCore import Qt
from PyQt5 import QtWidgets
from config import resource_path
from window_utils import WindowUtils
from main_window import MainWindow

def main():
    # Настройка DPI для приложения
    QtWidgets.QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    
    app = QtWidgets.QApplication(sys.argv)
    
    # Загрузка стилей для всего приложения (опционально)
    try:
        WindowUtils.load_styles(app, resource_path("styles.qss"))
    except FileNotFoundError:
        print("Файл стилей 'styles.qss' не найден. Используются стандартные стили Qt.")
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()