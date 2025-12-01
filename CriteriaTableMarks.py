from PyQt5 import QtCore, QtGui
from PyQt5.QtCore import Qt
from PyQt5 import QtWidgets
from decimal import Decimal, getcontext

import sqlite3

class CriteriaTableMarks(QtCore.QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_group_id = None
        self.load_data()
        getcontext().prec = 10
        
    def load_data(self, group_id=None):
        try:
            self.conn = sqlite3.connect('eCompetence.db')
            self.cursor = self.conn.cursor()
            
            # Сохраняем ID текущей группы
            self.current_group_id = group_id
            
            # Получаем критерии выбранной группы
            if group_id:
                self.cursor.execute('''
                SELECT id, name FROM criteria 
                WHERE group_id = ? 
                ORDER BY id
                ''', (group_id,))
                self.criteria = self.cursor.fetchall()
            else:
                self.criteria = []
            
            # Получаем экспертов
            self.cursor.execute('SELECT id, name FROM expert ORDER BY id')
            self.experts = self.cursor.fetchall()
            
            # Получаем существующие оценки
            if group_id:
                self.cursor.execute('''
                SELECT criteria_id, expert_id, mark_beta FROM criteria_mark
                WHERE criteria_id IN (
                    SELECT id FROM criteria WHERE group_id = ?
                )
                ''', (group_id,))
                self.marks = {(row[0], row[1]): row[2] for row in self.cursor.fetchall()}
            else:
                self.marks = {}
            
        except Exception as e:
            print(f"Ошибка загрузки данных: {e}")
            app = QtWidgets.QApplication.instance()
            if app:
                QtWidgets.QMessageBox.critical(app.activeWindow(), "Ошибка", 
                                            f"Не удалось загрузить данные: {str(e)}")
        finally:
            if hasattr(self, 'cursor') and self.cursor:
                self.cursor.close()
            if hasattr(self, 'conn') and self.conn:
                self.conn.close()
        
        # Уведомляем представление об изменении данных
        self.layoutChanged.emit()
    
    def rowCount(self, parent=None):
        return len(self.criteria)
    
    def columnCount(self, parent=None):
        return len(self.experts) + 2  # +2 для критерия и среднего
    
    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
            
        row, col = index.row(), index.column()
        
        if role == Qt.DisplayRole or role == Qt.EditRole:
            if col == 0:  # Название критерия
                return self.criteria[row][1]
            elif col == self.columnCount()-1:  # Среднее
                avg = self.calculate_average(row)
                return f"{avg:.3f}" if avg != 0 else ""
            else:  # Оценки экспертов
                expert_id = self.experts[col-1][0]
                criteria_id = self.criteria[row][0]
                mark = self.marks.get((criteria_id, expert_id))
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
                    criteria_id = self.criteria[row][0]
                    self.marks.pop((criteria_id, expert_id), None)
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
                    criteria_id = self.criteria[row][0]
                    self.marks[(criteria_id, expert_id)] = numeric_value
                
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
                    return "Критерии/Эксперты"
                elif section == self.columnCount()-1:
                    return "Среднее"
                else:
                    return self.experts[section-1][1]  # Имя эксперта
            else:
                return str(section + 1)
        return None
    
    def calculate_average(self, row):
        criteria_id = self.criteria[row][0]
        
        # 1. Собираем все оценки текущего критерия (только ненулевые)
        criteria_marks = []
        for (c_id, e_id), mark in self.marks.items():
            if c_id == criteria_id and mark > 0:
                criteria_marks.append((e_id, mark))
        
        if not criteria_marks:
            return Decimal('0.0')  # Возвращаем Decimal нуль
        
        # 2. Для каждого эксперта находим сумму его оценок по ВСЕМ критериям
        expert_totals = {}
        for e_id, mark in criteria_marks:
            if e_id not in expert_totals:
                total = sum(Decimal(str(m)) for (c, e), m in self.marks.items() if e == e_id and m > 0)
                expert_totals[e_id] = total
        
        # 3. Нормализуем оценки с высокой точностью
        normalized_values = []
        for e_id, mark in criteria_marks:
            expert_total = expert_totals[e_id]
            if expert_total > 0:
                normalized = Decimal(str(mark)) / expert_total
                normalized_values.append(normalized)
        
        if not normalized_values:
            return Decimal('0.0')
        
        # 4. Вычисляем среднее с высокой точностью
        avg = sum(normalized_values) / Decimal(str(len(normalized_values)))
                  
        return avg
    
    def criteria_save_to_db(self):
        if not self.current_group_id:
            return False
            
        conn = None
        cursor = None
        try:
            conn = sqlite3.connect('eCompetence.db')
            cursor = conn.cursor()
            
            # 1. Сохраняем оценки экспертов
            for (criteria_id, expert_id), mark in self.marks.items():
                # Сначала проверяем, существует ли запись
                cursor.execute('SELECT 1 FROM criteria_mark WHERE criteria_id = ? AND expert_id = ?', 
                            (criteria_id, expert_id))
                exists = cursor.fetchone()
                
                if exists:
                    # Обновляем существующую запись
                    cursor.execute('''
                    UPDATE criteria_mark 
                    SET mark_beta = ?
                    WHERE criteria_id = ? AND expert_id = ?
                    ''', (mark, criteria_id, expert_id))
                else:
                    # Вставляем новую запись
                    cursor.execute('''
                    INSERT INTO criteria_mark (criteria_id, expert_id, mark_beta)
                    VALUES (?, ?, ?)
                    ''', (criteria_id, expert_id, mark))
            
            # 2. Удаляем удаленные оценки
            cursor.execute('''
            SELECT criteria_id, expert_id FROM criteria_mark
            WHERE criteria_id IN (
                SELECT id FROM criteria WHERE group_id = ?
            )
            ''', (self.current_group_id,))
            db_marks = set(cursor.fetchall())
            ui_marks = set((c_id, e_id) for (c_id, e_id) in self.marks.keys())
            
            for criteria_id, expert_id in (db_marks - ui_marks):
                cursor.execute('''
                DELETE FROM criteria_mark WHERE criteria_id = ? AND expert_id = ?
                ''', (criteria_id, expert_id))
            
            # 3. Сохраняем средние значения для ВСЕХ критериев из criteria в criteria_average_mark
            cursor.execute('SELECT id FROM criteria WHERE group_id = ?', (self.current_group_id,))
            all_criteria_ids = [row[0] for row in cursor.fetchall()]

            for criteria_id in all_criteria_ids:
                # Находим индекс критерия в модели
                criteria_row = next((i for i, c in enumerate(self.criteria) if c[0] == criteria_id), None)
                
                if criteria_row is not None:
                    avg = self.calculate_average(criteria_row)
                    # Проверяем, существует ли запись в criteria_average_mark
                    cursor.execute('SELECT 1 FROM criteria_average_mark WHERE criteria_id = ?', (criteria_id,))
                    exists = cursor.fetchone()
                    
                    if exists:
                        # Обновляем существующую запись
                        cursor.execute('''
                        UPDATE criteria_average_mark 
                        SET average_mark_beta = ?
                        WHERE criteria_id = ?
                        ''', (float(avg), criteria_id))
                    else:
                        # Вставляем новую запись
                        cursor.execute('''
                        INSERT INTO criteria_average_mark (criteria_id, average_mark_beta)
                        VALUES (?, ?)
                        ''', (criteria_id, float(avg)))
                else:
                    # Если критерия нет в модели, устанавливаем среднее значение 0
                    cursor.execute('SELECT 1 FROM criteria_average_mark WHERE criteria_id = ?', (criteria_id,))
                    exists = cursor.fetchone()
                    
                    if exists:
                        cursor.execute('''
                        UPDATE criteria_average_mark 
                        SET average_mark_beta = 0
                        WHERE criteria_id = ?
                        ''', (criteria_id,))
                    else:
                        cursor.execute('''
                        INSERT INTO criteria_average_mark (criteria_id, average_mark_beta)
                        VALUES (?, 0)
                        ''', (criteria_id,))
            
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


    