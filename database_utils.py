import sqlite3
from PyQt5 import QtWidgets
from calculate import calculate_average, calculate_employee_competence

class DatabaseUtils:
    DB_CONNECTION='eCompetence.db'

    @staticmethod
    def load_combobox_data(combobox_widget, table_name, id_field, name_field, 
                          order_field=None, parent_window=None):
        """
        Универсальная функция для загрузки данных в комбобокс
        
        Parameters:
        - combobox_widget: QComboBox widget
        - table_name: название таблицы в БД
        - id_field: поле с ID
        - name_field: поле с названием
        - order_field: поле для сортировки
        - parent_window: родительское окно для сообщений об ошибках
        """
        try:
            conn = sqlite3.connect(DatabaseUtils.DB_CONNECTION)
            cursor = conn.cursor()
            
            if order_field is None:
                order_field = name_field
                
            query = f'SELECT {id_field}, {name_field} FROM {table_name} ORDER BY {order_field}'
            cursor.execute(query)
            items = cursor.fetchall()
            
            combobox_widget.clear()
            for item_id, item_name in items:
                combobox_widget.addItem(item_name, item_id)
            
            combobox_widget.setVisible(True)
            return True
            
        except Exception as e:
            if parent_window:
                QtWidgets.QMessageBox.critical(parent_window, "Ошибка", 
                                             f"Не удалось загрузить данные: {str(e)}")
            return False
        finally:
            if 'conn' in locals():
                conn.close()

    @staticmethod
    def calculate_and_save_average_marks(parent_window=None):
        """
        Вычисляет и сохраняет средние оценки сотрудников по критериям
        """
        try:
            conn = sqlite3.connect(DatabaseUtils.DB_CONNECTION)
            cursor = conn.cursor()
            
            # 1. Выбираем все уникальные пары employee_id + criteria_id
            cursor.execute('''
                SELECT DISTINCT em.employee_id, em.criteria_id 
                FROM employee_mark em
                WHERE em.mark_min IS NOT NULL OR em.mark_max IS NOT NULL
            ''')
            employee_criteria_pairs = cursor.fetchall()
            
            for employee_id, criteria_id in employee_criteria_pairs:
                # 2. Получаем ВСЕ минимальные и максимальные оценки для этой пары
                cursor.execute('''
                    SELECT mark_min, mark_max FROM employee_mark 
                    WHERE employee_id = ? AND criteria_id = ? 
                    AND (mark_min IS NOT NULL OR mark_max IS NOT NULL)
                ''', (employee_id, criteria_id))
                
                marks = cursor.fetchall()
                
                if not marks:
                    continue
                
                # 3. Разделяем на минимальные и максимальные оценки
                min_marks = []
                max_marks = []
                
                for mark_min, mark_max in marks:
                    if mark_min is not None:
                        min_marks.append(mark_min)
                    if mark_max is not None:
                        max_marks.append(mark_max)
                
                # 4. Вычисляем средние отдельно для мин и макс оценок
                avg_min = calculate_average(*min_marks) if min_marks else None
                avg_max = calculate_average(*max_marks) if max_marks else None
                
                # 5. Вычисляем итоговую оценку только если есть оба значения
                if avg_min is not None and avg_max is not None:
                    # Используем среднее арифметическое между avg_min и avg_max
                    average_mark_s = calculate_average(avg_min, avg_max)
                else:
                    average_mark_s = avg_min if avg_min is not None else avg_max
                
                if average_mark_s is None:
                    continue
                    
                # 6. Сохраняем или обновляем в employee_average_mark
                cursor.execute('''
                    SELECT 1 FROM employee_average_mark 
                    WHERE employee_id = ? AND criteria_id = ?
                ''', (employee_id, criteria_id))
                
                exists = cursor.fetchone()
                
                if exists:
                    # Обновляем существующую запись
                    cursor.execute('''
                        UPDATE employee_average_mark 
                        SET average_mark_s = ?
                        WHERE employee_id = ? AND criteria_id = ?
                    ''', (average_mark_s, employee_id, criteria_id))
                else:
                    # Вставляем новую запись
                    cursor.execute('''
                        INSERT INTO employee_average_mark 
                        (employee_id, criteria_id, average_mark_s)
                        VALUES (?, ?, ?)
                    ''', (employee_id, criteria_id, average_mark_s))
            
            # 7. Удаляем записи где сумма оценок равна 0
            cursor.execute('''
                DELETE FROM employee_average_mark 
                WHERE average_mark_s = 0 OR average_mark_s IS NULL
            ''')
            
            conn.commit()
            
        except Exception as e:
            if 'conn' in locals():
                conn.rollback()
            if parent_window:
                QtWidgets.QMessageBox.critical(parent_window, "Ошибка", 
                                            f"Не удалось рассчитать средние оценки: {str(e)}")
            return False
        finally:
            if 'conn' in locals():
                conn.close()


    @staticmethod
    def calculate_competence_level(parent_window=None):
        """
        Автоматически вычисляет уровни компетентности для всех сотрудников и групп
        и сохраняет оба показателя: уровень компетентности и среднее арифметическое
        """
        try:
            print("Начало расчета уровней компетентности по новой методологии...")
            conn = sqlite3.connect(DatabaseUtils.DB_CONNECTION)
            cursor = conn.cursor()
            
            # 1. Находим все пары (сотрудник, группа) для которых есть данные
            cursor.execute('SELECT id FROM employee')
            employees = cursor.fetchall()
            
            if not employees:
                if parent_window:
                    QtWidgets.QMessageBox.warning(parent_window, "Предупреждение", 
                                                "Не найдено сотрудников!")
                return []
            
            results = []
            successful_calculations = 0
            
            for employee_row in employees:
                employee_id = employee_row[0]
                
                # 2. Находим все группы, для которых есть оценки у этого сотрудника
                cursor.execute('''
                    SELECT DISTINCT c.group_id
                    FROM employee_mark em
                    JOIN criteria c ON em.criteria_id = c.id
                    WHERE em.employee_id = ?
                ''', (employee_id,))
                
                group_ids = [row[0] for row in cursor.fetchall()]
                
                if not group_ids:
                    print(f"Для сотрудника {employee_id} нет данных в группах")
                    continue
                
                for group_id in group_ids:
                    try:
                        print(f"Обработка: employee_id={employee_id}, group_id={group_id}")
                        
                        # 3. Получаем все критерии в этой группе
                        cursor.execute('SELECT id FROM criteria WHERE group_id = ?', (group_id,))
                        criteria_list = [row[0] for row in cursor.fetchall()]
                        print(f"  Найдено критериев: {len(criteria_list)}")
                        
                        if not criteria_list:
                            print(f"  Пропуск: нет критериев для group_id={group_id}")
                            continue
                        
                        beta_values = []
                        min_scores = []
                        max_scores = []
                        has_valid_data = False
                        
                        # 4. Для каждого критерия получаем β_ij, min_score и max_score
                        for criteria_id in criteria_list:
                            # Получаем β_ij из criteria_average_mark
                            cursor.execute('''
                                SELECT average_mark_beta FROM criteria_average_mark 
                                WHERE criteria_id = ?
                            ''', (criteria_id,))
                            
                            beta_result = cursor.fetchone()
                            if not beta_result or beta_result[0] is None:
                                continue
                            
                            beta_val = float(beta_result[0])
                            
                            # Получаем средние значения min и max оценок
                            cursor.execute('''
                                SELECT AVG(mark_min), AVG(mark_max) FROM employee_mark 
                                WHERE employee_id = ? AND criteria_id = ?
                                AND mark_min IS NOT NULL AND mark_max IS NOT NULL
                            ''', (employee_id, criteria_id))
                            
                            score_result = cursor.fetchone()
                            if not score_result or score_result[0] is None or score_result[1] is None:
                                continue
                            
                            avg_min_score = float(score_result[0])
                            avg_max_score = float(score_result[1])
                            
                            beta_values.append(beta_val)
                            min_scores.append(avg_min_score)
                            max_scores.append(avg_max_score)
                            has_valid_data = True
                            print(f"    Критерий {criteria_id}: beta={beta_val}, avg_min={avg_min_score:.2f}, avg_max={avg_max_score:.2f}")
                        
                        print(f"  Валидных критериев: {len(beta_values)}")
                        
                        if not has_valid_data:
                            print(f"  Пропуск: нет данных по критериям для employee_id={employee_id}")
                            continue
                        
                        # 5. Вычисляем оба показателя: уровень компетентности и среднее арифметическое
                        competence_level, average_score = calculate_employee_competence(
                            beta_values=beta_values,
                            min_scores=min_scores,
                            max_scores=max_scores,
                            num_iterations=1000
                        )
                        print(f"  Итоговый уровень компетентности: {competence_level}")
                        print(f"  Среднее арифметическое 1000 значений: {average_score}")
                        
                        # 6. Сохраняем оба результата в employee_result
                        cursor.execute('''
                            SELECT id FROM group_mark WHERE group_id = ? LIMIT 1
                        ''', (group_id,))
                        
                        group_mark_result = cursor.fetchone()
                        if group_mark_result:
                            group_mark_id = group_mark_result[0]
                            
                            # Проверяем, существует ли уже запись
                            cursor.execute('''
                                SELECT id FROM employee_result 
                                WHERE employee_id = ? AND group_mark_id = ?
                            ''', (employee_id, group_mark_id))
                            
                            result_exists = cursor.fetchone()
                            
                            if result_exists:
                                cursor.execute('''
                                    UPDATE employee_result 
                                    SET cl_result = ?, average = ?
                                    WHERE employee_id = ? AND group_mark_id = ?
                                ''', (competence_level, average_score, employee_id, group_mark_id))
                                print(f"  Обновлена существующая запись в employee_result")
                            else:
                                cursor.execute('''
                                    INSERT INTO employee_result (employee_id, group_mark_id, cl_result, average)
                                    VALUES (?, ?, ?, ?)
                                ''', (employee_id, group_mark_id, competence_level, average_score))
                                print(f"  Создана новая запись в employee_result")
                            
                            results.append((employee_id, group_id, competence_level, average_score))
                            successful_calculations += 1
                            print(f"  Успешно обработано!")
                        else:
                            print(f"  Пропуск: нет group_mark для group_id={group_id}")
                        
                    except Exception as e:
                        print(f"Ошибка расчета для сотрудника {employee_id}, группы {group_id}: {str(e)}")
                        import traceback
                        traceback.print_exc()
                        continue
            
            conn.commit()
            print(f"Расчет завершен. Успешно обработано: {successful_calculations}")
            
            return results
            
        except Exception as e:
            print(f"Критическая ошибка в calculate_competence_level: {str(e)}")
            import traceback
            traceback.print_exc()
            
            if 'conn' in locals():
                conn.rollback()
            if parent_window:
                QtWidgets.QMessageBox.critical(parent_window, "Ошибка", 
                                            f"Не удалось рассчитать уровни компетентности: {str(e)}")
            return []
        finally:
            if 'conn' in locals():
                conn.close()
            print("Соединение с БД закрыто")