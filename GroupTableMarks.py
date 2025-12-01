from PyQt5 import QtCore, QtGui
from PyQt5.QtCore import Qt
from PyQt5 import QtWidgets
from decimal import Decimal, getcontext

import sqlite3

class GroupTableMarks(QtCore.QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.load_data()
        getcontext().prec = 10
        
    def load_data(self):
        try:
            self.conn = sqlite3.connect('eCompetence.db')
            self.cursor = self.conn.cursor()
            
            # Получаем группы компетенций
            self.cursor.execute('SELECT id, name, description FROM competence_group ORDER BY id')
            self.groups = self.cursor.fetchall()
            
            # Получаем экспертов
            self.cursor.execute('SELECT id, name FROM expert ORDER BY id')
            self.experts = self.cursor.fetchall()
            
            # Получаем существующие оценки
            self.cursor.execute('SELECT group_id, expert_id, mark_alfa FROM group_mark')
            self.marks = {(row[0], row[1]): row[2] for row in self.cursor.fetchall()}
            
        except Exception as e:
            print(f"Ошибка загрузки данных: {e}")
            # Используем QApplication.instance() для получения главного окна
            app = QtWidgets.QApplication.instance()
            if app:
                QtWidgets.QMessageBox.critical(app.activeWindow(), "Ошибка", 
                                            f"Не удалось загрузить данные: {str(e)}")
        finally:
            if hasattr(self, 'cursor') and self.cursor:
                self.cursor.close()
            if hasattr(self, 'conn') and self.conn:
                self.conn.close()
    
    def rowCount(self, parent=None):
        return len(self.groups)
    
    def columnCount(self, parent=None):
        return len(self.experts) + 2  # +2 для группы и среднего
    
    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
            
        row, col = index.row(), index.column()
        
        if role == Qt.DisplayRole or role == Qt.EditRole:
            if col == 0:  # Название группы
                return f"{self.groups[row][1]}\n{self.groups[row][2]}"
            elif col == self.columnCount()-1:  # Среднее
                avg = self.calculate_average(row)
                # Увеличиваем точность отображения до 3 знаков после запятой
                return f"{avg:.3f}" if avg != 0 else ""
            else:  # Оценки экспертов
                expert_id = self.experts[col-1][0]
                group_id = self.groups[row][0]
                mark = self.marks.get((group_id, expert_id))
                return str(mark) if mark is not None else ""
        
        elif role == Qt.TextAlignmentRole:
            return Qt.AlignCenter | Qt.AlignVCenter
            
        elif role == Qt.BackgroundRole and col == self.columnCount()-1:
            return QtGui.QBrush(QtGui.QColor(230, 230, 230))
        
        return None
        

    def setData(self, index, value, role=Qt.EditRole):
        if not index.isValid() or role != Qt.EditRole:
            return False
            
        row, col = index.row(), index.column()
        
        # Проверяем, что редактируется ячейка с оценкой эксперта (столбцы 1..N экспертов)
        if 1 <= col <= len(self.experts):
            try:
                # Если пустое значение - удаляем оценку
                if value == "":
                    expert_id = self.experts[col-1][0]
                    group_id = self.groups[row][0]
                    self.marks.pop((group_id, expert_id), None)
                else:
                    # Проверяем что введено число
                    numeric_value = int(value)
                    
                    # Проверяем диапазон оценки (1-10)
                    if numeric_value < 1 or numeric_value > 10:
                        QtWidgets.QMessageBox.warning(
                            None,
                            "Недопустимая оценка",
                            "Оценка должна быть от 1 до 10 баллов!",
                            QtWidgets.QMessageBox.Ok
                        )
                        return False
                    
                    # Сохраняем оценку
                    expert_id = self.experts[col-1][0]
                    group_id = self.groups[row][0]
                    self.marks[(group_id, expert_id)] = numeric_value
                
                # Обновляем отображение
                self.dataChanged.emit(index, index)
                
                # Обновляем среднее значение
                avg_index = self.index(row, self.columnCount()-1)
                self.dataChanged.emit(avg_index, avg_index)
                
                return True
                
            except ValueError:
                QtWidgets.QMessageBox.warning(
                    None,
                    "Ошибка ввода",
                    "Введите целое число от 1 до 10!",
                    QtWidgets.QMessageBox.Ok
                )
                return False
                
        return False

    def flags(self, index):
            base_flags = super().flags(index)
            col = index.column()
            
            # Только оценки можно редактировать
            if 1 <= col <= len(self.experts):
                return base_flags | Qt.ItemIsEditable
            return base_flags & ~Qt.ItemIsEditable
    
    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal:
                if section == 0:
                    return "Группа компетенций/Эксперты"
                elif section == self.columnCount()-1:
                    return "Среднее"
                else:
                    return self.experts[section-1][1]  # Имя эксперта
            else:
                return str(section + 1)
        return None
    
    def calculate_average(self, row):
        group_id = self.groups[row][0]
        
        # 1. Собираем все оценки текущей группы (только ненулевые)
        group_marks = []
        for (g_id, e_id), mark in self.marks.items():
            if g_id == group_id and mark > 0:
                group_marks.append((e_id, mark))
        
        if not group_marks:
            return Decimal('0.0')  # Возвращаем Decimal нуль
        
        # 2. Для каждого эксперта находим сумму его оценок во ВСЕХ группах
        expert_totals = {}
        for e_id, mark in group_marks:
            if e_id not in expert_totals:
                total = sum(Decimal(str(m)) for (g, e), m in self.marks.items() if e == e_id and m > 0)
                expert_totals[e_id] = total
        
        # 3. Нормализуем оценки с высокой точностью
        normalized_values = []
        for e_id, mark in group_marks:
            expert_total = expert_totals[e_id]
            if expert_total > 0:
                normalized = Decimal(str(mark)) / expert_total
                normalized_values.append(normalized)
        
        if not normalized_values:
            return Decimal('0.0')
        
        # 4. Вычисляем среднее с высокой точностью
        avg = sum(normalized_values) / Decimal(str(len(normalized_values)))
                  
        return avg
    
    def group_save_to_db(self):
        conn = None
        cursor = None
        try:
            conn = sqlite3.connect('eCompetence.db')
            cursor = conn.cursor()
            
            # 1. Сохраняем оценки экспертов
            for (group_id, expert_id), mark in self.marks.items():
                # Сначала проверяем, существует ли запись
                cursor.execute('SELECT 1 FROM group_mark WHERE group_id = ? AND expert_id = ?', 
                            (group_id, expert_id))
                exists = cursor.fetchone()
                
                if exists:
                    # Обновляем существующую запись
                    cursor.execute('''
                    UPDATE group_mark 
                    SET mark_alfa = ?
                    WHERE group_id = ? AND expert_id = ?
                    ''', (mark, group_id, expert_id))
                else:
                    # Вставляем новую запись
                    cursor.execute('''
                    INSERT INTO group_mark (group_id, expert_id, mark_alfa)
                    VALUES (?, ?, ?)
                    ''', (group_id, expert_id, mark))
            
            # 2. Удаляем удаленные оценки
            cursor.execute('SELECT group_id, expert_id FROM group_mark')
            db_marks = set(cursor.fetchall())
            ui_marks = set((g_id, e_id) for (g_id, e_id) in self.marks.keys())
            
            for group_id, expert_id in (db_marks - ui_marks):
                cursor.execute('''
                DELETE FROM group_mark WHERE group_id = ? AND expert_id = ?
                ''', (group_id, expert_id))
            
            
            # 3. Сохраняем средние значения для ВСЕХ групп из competence_group в group_average_mark
            cursor.execute('SELECT id FROM competence_group')
            all_group_ids = [row[0] for row in cursor.fetchall()]

            for group_id in all_group_ids:
                # Находим индекс группы в модели
                group_row = next((i for i, g in enumerate(self.groups) if g[0] == group_id), None)
                
                if group_row is not None:
                    avg = self.calculate_average(group_row)
                    # Проверяем, существует ли запись в group_average_mark
                    cursor.execute('SELECT 1 FROM group_average_mark WHERE group_id = ?', (group_id,))
                    exists = cursor.fetchone()
                    
                    if exists:
                        # Обновляем существующую запись
                        cursor.execute('''
                        UPDATE group_average_mark 
                        SET average_mark_alfa = ?
                        WHERE group_id = ?
                        ''', (float(avg), group_id))
                    else:
                        # Вставляем новую запись
                        cursor.execute('''
                        INSERT INTO group_average_mark (group_id, average_mark_alfa)
                        VALUES (?, ?)
                        ''', (group_id, float(avg)))
                else:
                    # Если группы нет в модели, устанавливаем среднее значение 0
                    cursor.execute('SELECT 1 FROM group_average_mark WHERE group_id = ?', (group_id,))
                    exists = cursor.fetchone()
                    
                    if exists:
                        cursor.execute('''
                        UPDATE group_average_mark 
                        SET average_mark_alfa = 0
                        WHERE group_id = ?
                        ''', (group_id,))
                    else:
                        cursor.execute('''
                        INSERT INTO group_average_mark (group_id, average_mark_alfa)
                        VALUES (?, 0)
                        ''', (group_id,))
            
            conn.commit()
            
            # Показываем сообщение об успешном сохранении
            QtWidgets.QMessageBox.information(
                None,
                "Сохранение",
                "Данные успешно сохранены!",
                QtWidgets.QMessageBox.Ok
            )
            return True
            
        except Exception as e:
            print(f"Ошибка сохранения: {str(e)}")
            if conn:
                conn.rollback()
            
            # Показываем сообщение об ошибке
            QtWidgets.QMessageBox.critical(
                None,
                "Ошибка сохранения",
                f"Не удалось сохранить данные: {str(e)}",
                QtWidgets.QMessageBox.Ok
            )
            return False
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
    
    def on_combobox_selected(combobox_widget, model, table_widget, parent_window=None):
        """
        Универсальная функция для обработки выбора в комбобоксе
        
        Parameters:
        - combobox_widget: QComboBox widget
        - model: модель данных (должна иметь метод load_data)
        - table_widget: QTableView widget для отображения
        - parent_window: родительское окно для сообщений об ошибках
        """
        try:
            index = combobox_widget.currentIndex()
            if index >= 0:
                selected_id = combobox_widget.currentData()
                if selected_id is not None:
                    # Обновляем модель с новыми данными
                    model.load_data(selected_id)
                    
                    # Обновляем отображение таблицы
                    table_widget.viewport().update()
                    table_widget.resizeRowsToContents()
                    
                    # Принудительное обновление заголовков
                    table_widget.horizontalHeader().reset()
                    table_widget.verticalHeader().reset()
                    
                    return True
            return False
            
        except Exception as e:
            if parent_window:
                QtWidgets.QMessageBox.critical(parent_window, "Ошибка", 
                                             f"Не удалось обновить данные: {str(e)}")
            return False