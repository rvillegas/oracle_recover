import csv

print("=== DIAGNÓSTICO FINAL DEL PROBLEMA FK_TASKSTEP_SCHEDSTEP ===\n")

print("DATOS CONFIRMADOS:")
print("1. TASK_STEP tiene 131,228 registros en la BD (100% cargado)")
print("2. SELECT COUNT(*) FROM TASK_STEP retorna todos los registros")
print("3. El orden de carga es correcto (TASK_STEP antes de SCHED_STEP)")
print("4. 541,346 registros de SCHED_STEP fallan con FK_TASKSTEP_SCHEDSTEP")
print()

# Analizar un caso específico
print("ANÁLISIS DEL CASO ESPECÍFICO (STEP_ID=215883):")
print()
print("SCHED_STEP intentando insertar:")
print("  SCHED_DB_ID=4030000, SCHED_ID=1315858, STEP_ID=1100882")
print("  TASK_DB_ID=4030000, TASK_ID=126632, TASK_STEP_ID=215883")
print()

print("TASK_STEP en CSV:")
print("  TASK_DB_ID=4030000, TASK_ID=126632, STEP_ID=215883")
print("  STEP_ORD=5, STEP_LDESC='Close-up SUBTASK...'")
print()

print("=" * 70)
print("HIPÓTESIS DE PROBLEMAS POSIBLES:")
print("=" * 70)
print()

print("HIPÓTESIS 1: FK apunta a columnas incorrectas en Oracle")
print("-" * 70)
print("Si la FK en Oracle está definida como:")
print("  SCHED_STEP(TASK_DB_ID, TASK_ID, TASK_STEP_ID)")
print("  -> TASK_STEP(TASK_DB_ID, TASK_ID, ???)")
print()
print("Pero TASK_STEP NO tiene columna TASK_STEP_ID, tiene STEP_ID")
print()
print("VERIFICAR con SQL:")
print("  SELECT column_name, position FROM user_cons_columns")
print("  WHERE constraint_name = 'PK_TASK_STEP'")
print("  ORDER BY position;")
print()
print("SOLUCIÓN: Recrear la FK apuntando a las columnas correctas")
print()

print("HIPÓTESIS 2: Columnas en orden incorrecto")
print("-" * 70)
print("La FK podría estar mapeando columnas en orden incorrecto:")
print("  SCHED_STEP.TASK_DB_ID -> TASK_STEP.TASK_ID (INCORRECTO)")
print("  SCHED_STEP.TASK_ID -> TASK_STEP.STEP_ID (INCORRECTO)")
print("  SCHED_STEP.TASK_STEP_ID -> TASK_STEP.TASK_DB_ID (INCORRECTO)")
print()
print("VERIFICAR con SQL:")
print("  SELECT * FROM check_fk_in_oracle.sql")
print()
print("SOLUCIÓN: Recrear la FK con el orden correcto")
print()

print("HIPÓTESIS 3: TASK_STEP se cargó pero luego se truncó/eliminó parcialmente")
print("-" * 70)
print("Es poco probable dado que COUNT(*) muestra 131,228 registros")
print()

print("HIPÓTESIS 4: La FK fue creada ANTES de cargar TASK_STEP")
print("-" * 70)
print("Si las FK se crearon antes de cargar los datos, entonces:")
print("  - TASK_STEP se carga OK (porque no tiene FKs que fallen)")
print("  - SCHED_STEP falla porque la FK ya existe y valida")
print()
print("VERIFICAR: Orden de creación de constraints vs carga de datos")
print()

# Verificar el mapeo de la FK según mxi_tables_relations
print("=" * 70)
print("VERIFICACIÓN DEL MAPEO SEGÚN mxi_tables_relations.csv:")
print("=" * 70)
print()

with open('mxi_tables_relations.csv', 'r', encoding='utf-8') as f:
    reader = csv.reader(f)
    header = next(reader)

    fk_cols = []
    for row in reader:
        if 'FK_TASKSTEP_SCHEDSTEP' in row[2]:
            fk_cols.append({
                'child_table': row[0],
                'child_column': row[1],
                'fk_name': row[2],
                'parent_table': row[5],
                'parent_pk': row[6]
            })

print("Mapeo de FK según el diccionario:")
for i, col in enumerate(fk_cols, 1):
    print(f"{i}. {col['child_table']}.{col['child_column']} -> {col['parent_table']}.{col['parent_pk']}")

print()
print("El archivo solo dice que apunta a PK_TASK_STEP, pero no dice")
print("CUÁL columna de SCHED_STEP apunta a CUÁL columna de TASK_STEP")
print()

print("=" * 70)
print("SOLUCIÓN RECOMENDADA:")
print("=" * 70)
print()
print("1. Ejecutar check_fk_in_oracle.sql para ver la definición exacta")
print()
print("2. Si la FK está mal definida:")
print("   ALTER TABLE SCHED_STEP DROP CONSTRAINT FK_TASKSTEP_SCHEDSTEP;")
print()
print("   ALTER TABLE SCHED_STEP ADD CONSTRAINT FK_TASKSTEP_SCHEDSTEP")
print("   FOREIGN KEY (TASK_DB_ID, TASK_ID, TASK_STEP_ID)")
print("   REFERENCES TASK_STEP(TASK_DB_ID, TASK_ID, STEP_ID);")
print()
print("3. Volver a cargar SCHED_STEP desde el archivo de errores")
print()

print("=" * 70)
print("COMANDO PARA INVESTIGAR:")
print("=" * 70)
print()
print("sqlplus system/Oradoc_db1@localhost:1521/FREEPDB1 @check_fk_in_oracle.sql")
