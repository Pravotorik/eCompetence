from PyQt5.QtChart import (
    QChart, QBarSeries, QBarSet,
    QBarCategoryAxis, QValueAxis, QLineSeries
)
from PyQt5.QtGui import QFont, QColor, QPainter, QPen
from PyQt5.QtCore import Qt, QMargins
from PyQt5 import QtWidgets, QtGui
import sqlite3
from PyQt5.QtChart import QChartView
import numpy as np
from scipy.stats import norm


class IntegralManager:
    def __init__(self, parent=None):
        self.parent = parent

    # ---------- расчет интегральной оценки ----------
    def calculate_integral_results(self, parent_window=None):
        """
        Расчет интегральной оценки для каждого сотрудника:
        integral_result = sum(alfa_mark_i * cl_result_i)
        """
        try:
            print("Начало расчета интегральных оценок...")
            conn = sqlite3.connect('eCompetence.db')
            cursor = conn.cursor()
            
            # Получаем всех сотрудников
            cursor.execute('SELECT id, name FROM employee')
            employees = cursor.fetchall()
            
            if not employees:
                if parent_window:
                    QtWidgets.QMessageBox.warning(parent_window, "Предупреждение", 
                                                "Не найдено сотрудников!")
                return []
            
            results = []
            
            for employee_id, employee_name in employees:
                try:
                    # Получаем все cl_result для сотрудника с соответствующими alfa_mark
                    cursor.execute('''
                        SELECT 
                            er.cl_result,
                            gam.average_mark_alfa,
                            cg.name as group_name
                        FROM employee_result er
                        JOIN group_mark gm ON er.group_mark_id = gm.id
                        JOIN competence_group cg ON gm.group_id = cg.id
                        JOIN group_average_mark gam ON cg.id = gam.group_id
                        WHERE er.employee_id = ?
                        AND er.cl_result IS NOT NULL
                        AND gam.average_mark_alfa IS NOT NULL
                    ''', (employee_id,))
                    
                    group_data = cursor.fetchall()
                    
                    if not group_data:
                        print(f"Для сотрудника {employee_name} нет данных для расчета интегральной оценки")
                        continue
                    
                    # Вычисляем интегральную оценку
                    integral_result = 0.0
                    calculation_details = []
                    
                    for cl_result, alfa_mark, group_name in group_data:
                        try:
                            cl_val = float(cl_result) if cl_result is not None else 0.0
                            alfa_val = float(alfa_mark) if alfa_mark is not None else 0.0
                            product = cl_val * alfa_val
                            integral_result += product
                            calculation_details.append(f"{group_name}: {cl_val:.2f} * {alfa_val:.2f} = {product:.2f}")
                        except (ValueError, TypeError) as e:
                            print(f"Ошибка преобразования данных для сотрудника {employee_name}: {e}")
                            continue
                    
                    integral_result = round(integral_result, 2)
                    print(f"Сотрудник {employee_name}: интегральная оценка = {integral_result:.2f}")
                    
                    # Сохраняем результат в employee_integral_result
                    cursor.execute('''
                        SELECT id FROM employee_integral_result 
                        WHERE employee_id = ?
                    ''', (employee_id,))
                    
                    exists = cursor.fetchone()
                    
                    if exists:
                        cursor.execute('''
                            UPDATE employee_integral_result 
                            SET integral_result = ?
                            WHERE employee_id = ?
                        ''', (integral_result, employee_id))
                    else:
                        cursor.execute('''
                            INSERT INTO employee_integral_result (employee_id, integral_result)
                            VALUES (?, ?)
                        ''', (employee_id, integral_result))
                    
                    results.append({
                        'employee_id': employee_id,
                        'employee_name': employee_name,
                        'integral_result': integral_result,
                        'details': calculation_details
                    })
                    
                except Exception as e:
                    print(f"Ошибка расчета для сотрудника {employee_id}: {str(e)}")
                    continue
            
            conn.commit()
            print(f"Расчет интегральных оценок завершен. Успешно обработано: {len(results)} сотрудников")
            
            return results
            
        except Exception as e:
            print(f"Критическая ошибка в calculate_integral_results: {str(e)}")
            if 'conn' in locals():
                conn.rollback()
            if parent_window:
                QtWidgets.QMessageBox.critical(parent_window, "Ошибка", 
                                            f"Не удалось рассчитать интегральные оценки: {str(e)}")
            return []
        finally:
            if 'conn' in locals():
                conn.close()

    # ---------- получение данных для диаграммы ----------
    def get_integral_data_from_db(self):
        """
        Получает данные для построения диаграммы интегральных оценок
        """
        conn = None
        try:
            conn = sqlite3.connect('eCompetence.db')
            cur = conn.cursor()

            cur.execute('''
                SELECT e.name, eir.integral_result
                FROM employee_integral_result eir
                JOIN employee e ON eir.employee_id = e.id
                WHERE eir.integral_result IS NOT NULL
                ORDER BY e.id
            ''')
            data = cur.fetchall()
            
            # Отладочный вывод для проверки порядка
            print("Данные из БД (по убыванию интегральной оценки):")
            for i, (name, score) in enumerate(data):
                print(f"{i+1}: {name} - {score}")
                
            return data

        except Exception as e:
            print(f"Ошибка получения интегральных данных: {e}")
            return []
        finally:
            if conn:
                conn.close()

    # ---------- создание диаграммы интегральных оценок ----------
    def create_integral_chart(self):
        """
        Создает столбчатую диаграмму интегральных оценок с подписями значений НАД СТОЛБЦАМИ
        """
        data = self.get_integral_data_from_db()

        if not data:
            return self.create_empty_integral_chart("Нет данных интегральных оценок")

        series = QBarSeries()
        bar_set = QBarSet("Интегральная оценка")

        # Настройка цвета столбцов
        bar_set.setColor(QColor(52, 152, 219))
        bar_set.setBorderColor(QColor(36, 113, 163))

        categories = []
        max_value = 0

        for emp_name, integral_result in data:
            # Обрезаем длинные имена для лучшего отображения
            short_name = emp_name[:12] + "..." if len(emp_name) > 12 else emp_name
            categories.append(short_name)
            
            try:
                val = float(integral_result) if integral_result is not None else 0.0
            except ValueError:
                val = 0.0
            
            bar_set.append(round(val, 2))
            max_value = max(max_value, val)

        series.append(bar_set)
        
        # ПОДПИСИ ЗНАЧЕНИЙ НАД СТОЛБЦАМИ
        series.setLabelsVisible(True)
        series.setLabelsFormat("@value")
        series.setLabelsPosition(QBarSeries.LabelsCenter)

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle("Интегральные оценки сотрудников")
        chart.setTitleFont(QFont("Segoe UI", 8, QFont.Bold))
        chart.setTitleBrush(QColor(44, 62, 80))
        chart.setAnimationOptions(QChart.SeriesAnimations)

        chart.legend().setVisible(False)
        chart.setMargins(QMargins(5, 15, 5, 5))
        chart.setBackgroundRoundness(0)

        # Ось X
        axis_x = QBarCategoryAxis()
        axis_x.append(categories)
        axis_x.setLabelsAngle(-90)
        axis_x.setLabelsFont(QFont("Segoe UI", 8))
        axis_x.setGridLineVisible(False)
        chart.addAxis(axis_x, Qt.AlignBottom)
        series.attachAxis(axis_x)

        # Ось Y
        axis_y = QValueAxis()
        y_max = max(10, max_value * 1.15) if max_value > 0 else 10
        axis_y.setRange(0, y_max)
        axis_y.setLabelsFont(QFont("Segoe UI", 8))
        axis_y.setGridLineVisible(True)
        axis_y.setGridLineColor(QColor(200, 200, 200, 100))
        chart.addAxis(axis_y, Qt.AlignLeft)
        series.attachAxis(axis_y)

        return chart

    # ---------- создание пустой диаграммы ----------
    def create_empty_integral_chart(self, message):
        """
        Создает пустую диаграмму с сообщением
        """
        chart = QChart()
        chart.setTitle(message)
        chart.setTitleFont(QFont("Segoe UI", 8, QFont.Bold))
        chart.setTitleBrush(QColor(44, 62, 80))
        return chart

    
    def update_integral_chart(self, integral_column_widget):
        """
        Обновляет виджет integral_column новой диаграммой
        """
        try:
            # Проверяем существование виджета
            if integral_column_widget is None:
                print("Ошибка: integral_column_widget is None")
                return
                
            # Создаем layout если его нет
            if integral_column_widget.layout() is None:
                integral_column_widget.setLayout(QtWidgets.QVBoxLayout())
            
            layout = integral_column_widget.layout()
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)
            
            # Очищаем предыдущий контент
            for i in reversed(range(layout.count())):
                item = layout.itemAt(i)
                if item and item.widget():
                    item.widget().deleteLater()
            
            # Создаем новую диаграмму
            chart = self.create_integral_chart()
            chart_view = QChartView(chart)
            chart_view.setRenderHint(QtGui.QPainter.Antialiasing)
            chart_view.setBackgroundBrush(Qt.white)
            chart_view.setFrameShape(QtWidgets.QFrame.NoFrame)

            # Добавляем на виджет
            layout.addWidget(chart_view)
            
            # Принудительное обновление
            chart_view.update()
            integral_column_widget.update()
            
            print("Диаграмма интегральных оценок успешно создана")
            
        except Exception as e:
            print(f"Ошибка в update_integral_chart: {e}")
            import traceback
            traceback.print_exc()

    # ---------- получение интегральных данных для распределения ----------
    def update_integral_distribution_chart(self):
        """График распределения ИНТЕГРАЛЬНЫХ оценок + легенда ПОД графиком."""
        print("   update_integral_distribution_chart start")

        w = self.ui.integral_distribution
        if w is None:
            return

        # 1. создаём/очищаем layout
        if w.layout() is None:
            w.setLayout(QtWidgets.QVBoxLayout())
        lay = w.layout()
        while lay.count():
            item = lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # 2. график
        chart = self.integral_manager.create_integral_distribution_chart()
        view = QChartView(chart)
        view.setRenderHint(QtGui.QPainter.Antialiasing)
        view.setMinimumHeight(250)
        lay.addWidget(view, stretch=1)   # растягиваем график

        # 3. легенда под графиком
        legend_w = QtWidgets.QWidget()
        self.integral_manager.setup_distribution_legend(legend_w)
        lay.addWidget(legend_w)          # фиксированная высота

        print("       integral_distribution готов")

    # ---------- создание гладкой кривой распределения 1-F(x) ----------
    def create_smooth_distribution_curve(self, integral_value, num_points=300):
        """
        Создает гладкую кривую 1-F(x) для нормального распределения
        с центром в integral_value
        """
        if integral_value is None:
            return [], []
        
        # Параметры нормального распределения
        mu = integral_value
        sigma = 0.3  # стандартное отклонение для "размытия" кривой
        
        # Диапазон по X (от 0 до 10, как в вашей системе оценок)
        x = np.linspace(0, 10, num_points)
        
        # Вычисляем 1-F(x) = 1 - CDF(x)
        y = 1 - norm.cdf(x, loc=mu, scale=sigma)
        
        return x.tolist(), y.tolist()

    def get_integral_distribution_data(self):
        """Возвращает словарь {emp_id: {'name': ..., 'integral_result': ...}}"""
        conn = None
        try:
            conn = sqlite3.connect('eCompetence.db')
            cur = conn.cursor()
            cur.execute("""
                SELECT e.id, e.name, eir.integral_result
                FROM employee_integral_result eir
                JOIN employee e ON eir.employee_id = e.id
                WHERE eir.integral_result IS NOT NULL
                ORDER BY e.id
                LIMIT 5
            """)
            rows = cur.fetchall()
            return {row[0]: {'name': row[1], 'integral_result': float(row[2])}
                    for row in rows}
        except Exception as e:
            print('get_integral_distribution_data error:', e)
            return {}
        finally:
            if conn:
                conn.close()

    # ---------- создание графика распределения интегральных оценок ----------
    def create_integral_distribution_chart(self):
        """
        Создает график распределения 1-F(x) для интегральных оценок 5 сотрудников
        """
        try:
            employee_data = self.get_integral_distribution_data()
            
            if not employee_data:
                return self.create_empty_integral_chart("Нет интегральных данных для распределения")
            
            chart = QChart()
            chart.setTitle("Распределение интегральных оценок")
            chart.setTitleFont(QFont("Segoe UI", 8, QFont.Bold))
            chart.setTitleBrush(QColor(44, 62, 80))
            chart.setAnimationOptions(QChart.SeriesAnimations)
            chart.legend().setVisible(False)
            
            # Цвета для разных сотрудников
            colors = [
                QColor(52, 152, 219),   # Синий
                QColor(46, 204, 113),   # Зеленый
                QColor(155, 89, 182),   # Фиолетовый
                QColor(241, 196, 15),   # Желтый
                QColor(230, 126, 34)    # Оранжевый
            ]
            
            series_list = []
            
            # Создаем серии для каждого сотрудника
            for i, (emp_id, data) in enumerate(employee_data.items()):
                if i >= len(colors):
                    break
                    
                integral_value = data['integral_result']
                employee_name = data['name']
                
                # Создаем гладкую кривую распределения
                x_values, y_values = self.create_smooth_distribution_curve(integral_value)
                
                if not x_values or not y_values:
                    continue
                
                # Создаем серию
                series = QLineSeries()
                # Убираем интегральную оценку из названия в легенде
                series.setName(f"{employee_name}")
                
                # Добавляем точки в серию
                for x, y in zip(x_values, y_values):
                    series.append(x, y)
                
                # Настраиваем стиль линии
                pen = QPen(colors[i])
                pen.setWidth(2)
                series.setPen(pen)
                
                chart.addSeries(series)
                series_list.append(series)
            
            if not series_list:
                return self.create_empty_integral_chart("Не удалось построить кривые распределения")
            
            # Настраиваем оси
            axis_x = QValueAxis()
            axis_x.setTitleText("Значение оценки (x)")
            axis_x.setTitleFont(QFont("Segoe UI", 8))
            axis_x.setLabelsFont(QFont("Segoe UI", 8))
            axis_x.setRange(0, 10)  # Фиксированный диапазон для оценок
            axis_x.setGridLineVisible(True)
            axis_x.setGridLineColor(QColor(200, 200, 200, 100))
            
            axis_y = QValueAxis()
            axis_y.setTitleText("1-F(x)")
            axis_y.setTitleFont(QFont("Segoe UI", 8))
            axis_y.setLabelsFont(QFont("Segoe UI", 8))
            axis_y.setRange(0, 1.0)  # Вероятность от 0 до 1
            axis_y.setGridLineVisible(True)
            axis_y.setGridLineColor(QColor(200, 200, 200, 100))
            axis_y.setLabelFormat("%.2f")
            
            chart.addAxis(axis_x, Qt.AlignBottom)
            chart.addAxis(axis_y, Qt.AlignLeft)
            
            # Прикрепляем оси ко всем сериям
            for series in series_list:
                series.attachAxis(axis_x)
                series.attachAxis(axis_y)
            
            chart.setMargins(QMargins(5, 5, 5, 5))
            chart.setBackgroundRoundness(0)
            
            return chart
            
        except Exception as e:
            print(f"Ошибка при создании графика распределения интегральных оценок: {e}")
            import traceback
            traceback.print_exc()
            return self.create_empty_integral_chart("Ошибка при создании графика распределения")

    # ---------- обновление графика распределения ----------
    def update_integral_distribution_chart(self, distribution_widget):
        """
        Обновляет виджет distribution_widget новым графиком распределения
        """
        try:
            if distribution_widget is None:
                print("Ошибка: distribution_widget is None")
                return
                
            # Создаем layout если его нет
            if distribution_widget.layout() is None:
                distribution_widget.setLayout(QtWidgets.QVBoxLayout())
            
            layout = distribution_widget.layout()
            layout.setContentsMargins(3, 3, 3, 3)
            layout.setSpacing(3)
            
            # Очищаем предыдущий контент
            for i in reversed(range(layout.count())):
                item = layout.itemAt(i)
                if item and item.widget():
                    item.widget().deleteLater()
            
            # Создаем новый график распределения
            chart = self.create_integral_distribution_chart()
            chart_view = QChartView(chart)
            chart_view.setRenderHint(QPainter.Antialiasing)
            chart_view.setBackgroundBrush(Qt.white)
            chart_view.setFrameShape(QtWidgets.QFrame.NoFrame)

            # Добавляем на виджет
            layout.addWidget(chart_view)
            
            # Принудительное обновление
            chart_view.update()
            distribution_widget.update()
            
            print("График распределения интегральных оценок успешно создан")
            
        except Exception as e:
            print(f"Ошибка в update_integral_distribution_chart: {e}")
            import traceback
            traceback.print_exc()

    # ---------- ВЕРТИКАЛЬНАЯ ЛЕГЕНДА ДЛЯ ГРАФИКА РАСПРЕДЕЛЕНИЯ ----------
    def setup_distribution_legend(self, legend_widget):
        """Легенда строго ПОД графиком, вертикальными строками."""
        lay = legend_widget.layout()
        if not lay:
            lay = QtWidgets.QVBoxLayout(legend_widget)
        else:
            for i in reversed(range(lay.count())):
                item = lay.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)

        # контейнер для имён-цветов
        inner = QtWidgets.QVBoxLayout()
        inner.setSpacing(2)

        colors = [QColor(52, 152, 219), QColor(46, 204, 113), QColor(155, 89, 182),
                QColor(241, 196, 15), QColor(230, 126, 34)]
        emp_data = self.get_integral_distribution_data()

        for i, (emp_id, data) in enumerate(emp_data.items()):
            if i >= len(colors):
                break
            hbox = QtWidgets.QHBoxLayout()
            hbox.setSpacing(4)

            # Создаем QLabel для цветного квадратика и применяем стили
            color_lbl = QtWidgets.QLabel()
            color_lbl.setFixedSize(12, 12)
            color_lbl.setStyleSheet(f"""
                background-color: {colors[i].name()};
                border: 1px solid black;
                border-radius: 3px;
            """)

            name_lbl = QtWidgets.QLabel(data['name'])
            name_lbl.setStyleSheet("font-size:8pt;")
            hbox.addWidget(color_lbl)
            hbox.addWidget(name_lbl, 1)
            inner.addLayout(hbox)

        lay.addLayout(inner)
        lay.addStretch()