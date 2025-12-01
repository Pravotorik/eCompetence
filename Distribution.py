from PyQt5.QtChart import QChart, QChartView, QLineSeries, QValueAxis
from PyQt5.QtGui import QPainter, QFont, QColor, QPen
from PyQt5.QtCore import Qt, QMargins
import sqlite3
import numpy as np
from PyQt5 import QtWidgets
from scipy.stats import norm

class DistributionManager:
    def __init__(self, parent=None):
        self.parent = parent

        # Общие цвета для сотрудников (одинаковые для всех групп)
        self.employee_colors = [
            QColor(52, 152, 219),   # Синий - Сотрудник 1
            QColor(46, 204, 113),   # Зеленый - Сотрудник 2
            QColor(155, 89, 182),   # Фиолетовый - Сотрудник 3
            QColor(241, 196, 15),   # Желтый - Сотрудник 4
            QColor(230, 126, 34)    # Оранжевый - Сотрудник 5
        ]
       
    
    def create_chart_view(self):
        """Создает и настраивает ChartView в едином стиле"""
        chart_view = QChartView()
        chart_view.setRenderHint(QPainter.Antialiasing)
        chart_view.setBackgroundBrush(Qt.white)
        chart_view.setFrameShape(QtWidgets.QFrame.NoFrame)
        return chart_view
    
    def get_all_employees_data(self):
        """Получает данные всех сотрудников для создания общей легенды"""
        conn = None
        try:
            conn = sqlite3.connect('eCompetence.db')
            cursor = conn.cursor()
            
            # Получаем список всех сотрудников
            cursor.execute('SELECT id, name FROM employee ORDER BY name LIMIT 5')
            employees = cursor.fetchall()
            
            employee_names = [emp[1] for emp in employees]
            return employee_names
            
        except Exception as e:
            print(f"Ошибка получения данных сотрудников: {e}")
            return ["Сотрудник 1", "Сотрудник 2", "Сотрудник 3", "Сотрудник 4", "Сотрудник 5"]
        finally:
            if conn:
                conn.close()
    
    def get_employee_distribution_data(self, group_id):
        """Получает данные для построения распределения по каждому сотруднику в группе"""
        conn = None
        try:
            conn = sqlite3.connect('eCompetence.db')
            cursor = conn.cursor()
            
            # Получаем название группы
            cursor.execute('SELECT name FROM competence_group WHERE id = ?', (group_id,))
            group_result = cursor.fetchone()
            group_name = group_result[0] if group_result else f"Группа {group_id}"
            
            # Получаем результаты каждого сотрудника для этой группы
            cursor.execute('''
                SELECT e.id, e.name, er.cl_result 
                FROM employee_result er
                JOIN employee e ON er.employee_id = e.id
                JOIN group_mark gm ON er.group_mark_id = gm.id
                WHERE gm.group_id = ?
                AND er.cl_result IS NOT NULL
                ORDER BY e.name
            ''', (group_id,))
            
            employee_data = {}
            for employee_id, employee_name, cl_result in cursor.fetchall():
                if employee_id not in employee_data:
                    employee_data[employee_id] = {
                        'name': employee_name,
                        'results': []
                    }
                employee_data[employee_id]['results'].append(cl_result)
            
            return group_name, employee_data
            
        except Exception as e:
            print(f"Ошибка получения данных распределения для группы {group_id}: {e}")
            return f"Группа {group_id}", {}
        finally:
            if conn:
                conn.close()
    
    def create_smooth_distribution_curve(self, values, num_points=300):
        """
        Если values содержит всего 1 число, строим «гладкую» кривую
        1-F(x) для нормального распределения N(value, 0.3).
        Иначе – строим по реальным данным (ваш прежний код).
        """
        if not values:
            return [], []

        if len(values) == 1:
            mu = values[0]
            sigma = 0.1 # «погрешность» 0.1
            x = np.linspace(0, 10, num_points)
            y = 1 - norm.cdf(x, loc=mu, scale=sigma)
            return x.tolist(), y.tolist()
    
    def calculate_optimal_x_range(self, all_values):
        """Вычисляет оптимальный диапазон для оси X"""
        if not all_values:
            return 0, 10
        
        min_val = min(all_values)
        max_val = max(all_values)
        
        # Если все значения в узком диапазоне, расширяем его для лучшей видимости
        if max_val - min_val < 2:
            # Находим "красивые" границы
            range_padding = 1.0
            x_min = max(0, min_val - range_padding)
            x_max = min(10, max_val + range_padding)
            
            # Округляем до ближайших 0.5 для "красивых" меток
            x_min = round(x_min * 2) / 2
            x_max = round(x_max * 2) / 2
        else:
            # Добавляем стандартные отступы
            range_padding = (max_val - min_val) * 0.15
            x_min = max(0, min_val - range_padding)
            x_max = min(10, max_val + range_padding)
        
        return x_min, x_max

    def create_employee_distribution_chart(self, group_id):
        """Создает график интегрального распределения 1-F(x) для каждого сотрудника"""
        group_name, employee_data = self.get_employee_distribution_data(group_id)
        
        if not employee_data:
            return self.create_empty_chart(f"{group_name} - нет данных")
        
        # Собираем все значения
        all_values = []
        series_list = []
        
        chart = QChart()
        chart.setTitle(f"{group_name}")
        chart.setTitleFont(QFont("Segoe UI", 10, QFont.Bold))
        chart.setTitleBrush(QColor(44, 62, 80))
        chart.legend().setVisible(False)
        
        # Проходим по сотрудникам и создаем серии
        for i, (employee_id, data) in enumerate(employee_data.items()):
            if i >= len(self.employee_colors):
                break
                
            results = data['results']
            all_values.extend(results)
            
            series = QLineSeries()
            series.setName(data['name'])
            
            x_values, y_values = self.create_smooth_distribution_curve(results)
            
            # Добавляем точки
            for x, y in zip(x_values, y_values):
                series.append(x, y)
            
            # Настраиваем стиль
            pen = QPen(self.employee_colors[i])
            pen.setWidth(2)
            series.setPen(pen)
            
            chart.addSeries(series)
            series_list.append(series)
        
        # Вычисляем оптимальный диапазон
        x_min, x_max = self.calculate_optimal_x_range(all_values)
        
        # Настраиваем оси
        axis_x = QValueAxis()
        axis_x.setRange(x_min, x_max)
        axis_x.setGridLineVisible(True)
        axis_x.setGridLineColor(QColor(200, 200, 200, 100))
        axis_x.setLinePenColor(QColor(100, 100, 100))
        
        axis_y = QValueAxis()
        axis_y.setRange(0, 1.0)
        axis_y.setGridLineVisible(True)
        axis_y.setGridLineColor(QColor(200, 200, 200, 100))
        axis_y.setLinePenColor(QColor(100, 100, 100))
        axis_y.setLabelFormat("%.2f")
        
        chart.addAxis(axis_x, Qt.AlignBottom)
        chart.addAxis(axis_y, Qt.AlignLeft)
        
        # Прикрепляем оси ко всем сериям
        for series in series_list:
            series.attachAxis(axis_x)
            series.attachAxis(axis_y)
        
        chart.setMargins(QMargins(0, 5, 0, 0))
        chart.setBackgroundRoundness(0)
        
        return chart
    
    def setup_legend(self, legend_widget):   # новое универсальное имя
        """Рисует легенду 5 сотрудников в любом QWidget"""
        if legend_widget.layout() is not None:
            # Очищаем существующий layout
            for i in reversed(range(legend_widget.layout().count())):
                item = legend_widget.layout().itemAt(i)
                if item.widget():
                    item.widget().deleteLater()
                legend_widget.layout().removeItem(item)
        else:
            legend_widget.setLayout(QtWidgets.QVBoxLayout())
        
        layout = legend_widget.layout()
        layout.setContentsMargins(3, 3, 3, 1)
        layout.setSpacing(1)
        
        # Заголовок легенды
        title_label = QtWidgets.QLabel("Легенда")
        title_label.setObjectName("title_label")
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)
                    
        # Получаем имена сотрудников из БД
        employee_names = self.get_all_employees_data()
        
        # Добавляем элементы легенды для всех сотрудников
        for i, employee_name in enumerate(employee_names):
            if i >= len(self.employee_colors):
                break
                
            legend_dist_item = QtWidgets.QHBoxLayout()
            legend_dist_item.setSpacing(3)
            legend_dist_item.setContentsMargins(2, 2, 2, 2)
            
            # Цветной квадратик
            color_label = QtWidgets.QLabel()
            color_label.setObjectName(f"color_label_{i}")  # Важно: устанавливаем objectName для стилей
            color_label.setFixedSize(10, 10)
            
            # Имя сотрудника (сокращаем если слишком длинное)
            display_name = employee_name
            if len(employee_name) > 18:
                display_name = employee_name[:15] + "..."
                
            name_label = QtWidgets.QLabel(display_name)
            name_label.setObjectName(f"name_label_{i}")
            name_label.setWordWrap(True)
            
            legend_dist_item.addWidget(color_label)
            legend_dist_item.addWidget(name_label)
            legend_dist_item.addStretch()
            
            layout.addLayout(legend_dist_item)
        
        layout.addStretch()
    
    def create_empty_chart(self, message):
        """Создает пустую диаграмму с сообщением"""
        chart = QChart()
        chart.setTitle(message)
        chart.setTitleFont(QFont("Segoe UI", 10, QFont.Bold))
        chart.setTitleBrush(QColor(44, 62, 80))
        return chart