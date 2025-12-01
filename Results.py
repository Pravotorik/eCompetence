from PyQt5.QtChart import (
    QChart, QChartView, QBarSeries, QBarSet,
    QBarCategoryAxis, QValueAxis, QAbstractBarSeries
)
from PyQt5.QtGui import QPainter, QFont, QColor, QBrush
from PyQt5.QtCore import Qt, QMargins, QPointF
from PyQt5.QtWidgets import QGraphicsTextItem
from PyQt5 import QtWidgets
import sqlite3


class ChartManager:
    def __init__(self, parent=None):
        self.parent = parent

    # ---------- базовые вспомогательные методы ----------
    def create_chart_view(self):
        view = QChartView()
        view.setRenderHint(QPainter.Antialiasing)
        view.setBackgroundBrush(Qt.white)
        view.setFrameShape(QtWidgets.QFrame.NoFrame)
        return view

    def get_group_data_from_db(self, group_id):
        conn = None
        try:
            conn = sqlite3.connect('eCompetence.db')
            cur = conn.cursor()

            cur.execute('SELECT name FROM competence_group WHERE id = ?', (group_id,))
            row = cur.fetchone()
            group_name = row[0] if row else f"Группа {group_id}"

            cur.execute('''
                SELECT e.name, er.cl_result, er.average
                FROM employee_result er
                JOIN employee e ON er.employee_id = e.id
                JOIN group_mark gm ON er.group_mark_id = gm.id
                WHERE gm.group_id = ?
                ORDER BY e.name
            ''', (group_id,))
            data = cur.fetchall()
            return group_name, data

        except Exception as e:
            print(f"Ошибка получения данных для группы {group_id}: {e}")
            return f"Группа {group_id}", []
        finally:
            if conn:
                conn.close()

    # ---------- основной метод создания диаграммы ----------
    def create_group_chart(self, group_id):
        group_name, data = self.get_group_data_from_db(group_id)

        if not data:
            return self.create_empty_chart(f"{group_name} – нет данных"), None, None, None

        series = QBarSeries()

        bar_set_cl  = QBarSet("Балльные оценки")
        bar_set_avg = QBarSet("Средняя оценка")

        bar_set_cl.setColor(QColor(52, 152, 219))
        bar_set_cl.setBorderColor(QColor(36, 113, 163))
        
        bar_set_avg.setColor(QColor (230, 126, 34))  # Оранжевый для average
        bar_set_avg.setBorderColor(QColor (192, 57, 43))
        categories = []

        for emp, cl, avg in data:
            categories.append(emp)

            # cl
            try:
                val = float(str(cl).replace(',', '.').strip()) if cl is not None else 0.0
            except ValueError:
                val = 0.0
            bar_set_cl.append(round(val, 1))

            # avg
            try:
                val = float(str(avg).replace(',', '.').strip()) if avg is not None else 0.0
            except ValueError:
                val = 0.0
            bar_set_avg.append(round(val, 1))

        series.append(bar_set_cl)
        series.append(bar_set_avg)

        # встроенные метки выключаем – рисуем сверху вручную
        series.setLabelsVisible(False)

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle(group_name)
        chart.setTitleFont(QFont("Segoe UI", 9, QFont.Bold))
        chart.setTitleBrush(Qt.black)
        chart.setAnimationOptions(QChart.SeriesAnimations)

        chart.legend().setVisible(False)
        chart.setMargins(QMargins(0, 5, 0, 0))
        chart.setBackgroundRoundness(0)

        # оси
        axis_x = QBarCategoryAxis()
        axis_x.append(categories)
        axis_x.setLabelsAngle(-90)
        axis_x.setLabelsFont(QFont("Segoe UI", 7))
        axis_x.setGridLineVisible(True)
        chart.addAxis(axis_x, Qt.AlignBottom)
        series.attachAxis(axis_x)

        axis_y = QValueAxis()
        axis_y.setRange(0, 10)
        axis_y.setLabelsFont(QFont("Arial", 8))
        axis_y.setTitleFont(QFont("Arial", 9))
        axis_y.setGridLineVisible(True)
        axis_y.setGridLineColor(QColor(200, 200, 200, 100))
        chart.addAxis(axis_y, Qt.AlignLeft)
        series.attachAxis(axis_y)

        return chart, series, bar_set_cl, bar_set_avg

    # ---------- ручные подписи над столбцами ----------
    def add_custom_labels(self, chart, series, bar_set_cl, bar_set_avg):
        """Цифры над столбцами: cl – левее, avg – правее."""
        scene = chart.scene()
        if not scene:
            return

        # убираем старые
        for item in scene.items():
            if isinstance(item, QGraphicsTextItem) and item.data(0) == "custom_label":
                scene.removeItem(item)

        axis_x = chart.axes(Qt.Horizontal)[0]
        axis_y = chart.axes(Qt.Vertical)[0]

        cats = axis_x.categories()
        if not cats:
            return

        plot_w = chart.plotArea().width()
        unit_w = plot_w / len(cats)  # пикселей на категория

        dx_left  = -7   # смещение cl
        dx_right = +7   # смещение avg
        dy_up    = -13   

        font = QFont("Arial", 6)

        for i, cat in enumerate(cats):
            cx = chart.plotArea().left() + unit_w * (i + 0.5)

            v_cl  = bar_set_cl.at(i)
            v_avg = bar_set_avg.at(i)

            y_cl_px  = chart.plotArea().bottom() - (v_cl  / 10.0) * chart.plotArea().height()
            y_avg_px = chart.plotArea().bottom() - (v_avg / 10.0) * chart.plotArea().height()

            # cl
            txt_cl = scene.addText(f"{v_cl:.1f}", font)
            txt_cl.setData(0, "custom_label")
            txt_cl.setPos(cx + dx_left - txt_cl.boundingRect().width() / 2,
                          y_cl_px + dy_up)

            # avg
            txt_avg = scene.addText(f"{v_avg:.1f}", font)
            txt_avg.setData(0, "custom_label")
            txt_avg.setPos(cx + dx_right - txt_avg.boundingRect().width() / 2,
                           y_avg_px + dy_up)

    # ---------- легенда ----------
    def setup_legend_column(self, legend_widget):
        if legend_widget.layout() is not None:
            for i in reversed(range(legend_widget.layout().count())):
                item = legend_widget.layout().itemAt(i)
                if item.widget():
                    item.widget().deleteLater()
                legend_widget.layout().removeItem(item)
        else:
            legend_widget.setLayout(QtWidgets.QVBoxLayout())

        lay = legend_widget.layout()
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(2)

        title = QtWidgets.QLabel("Легенда столбцов")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lay.addWidget(title)

        # cl
        h_cl = QtWidgets.QHBoxLayout()
        h_cl.setSpacing(5)
        color_cl = QtWidgets.QLabel()
        color_cl.setFixedSize(10, 10)
        color_cl.setStyleSheet("background-color: #3498db; border: 1px solid #000000; border-radius:3px;")
        name_cl = QtWidgets.QLabel("Балльные оценки")
        name_cl.setWordWrap(True)
        h_cl.addWidget(color_cl)
        h_cl.addWidget(name_cl)
        h_cl.addStretch()
        lay.addLayout(h_cl)

        # avg
        h_avg = QtWidgets.QHBoxLayout()
        h_avg.setSpacing(5)
        color_avg = QtWidgets.QLabel()
        color_avg.setFixedSize(10, 10)
        color_avg.setStyleSheet("background-color: #e67e22; border: 1px solid #000000; border-radius:3px")
        name_avg = QtWidgets.QLabel("Средняя оценка")
        name_avg.setWordWrap(True)
        h_avg.addWidget(color_avg)
        h_avg.addWidget(name_avg)
        h_avg.addStretch()
        lay.addLayout(h_avg)

        lay.addStretch()

    # ---------- список групп ----------
    def get_all_groups(self):
        try:
            conn = sqlite3.connect('eCompetence.db')
            cur = conn.cursor()
            cur.execute('SELECT id, name FROM competence_group ORDER BY id')
            return cur.fetchall()
        except Exception as e:
            print(f"Ошибка получения списка групп: {e}")
            return []
        finally:
            if conn:
                conn.close()

    # ---------- заглушка ----------
    def create_empty_chart(self, message):
        chart = QChart()
        chart.setTitle(message)
        return chart