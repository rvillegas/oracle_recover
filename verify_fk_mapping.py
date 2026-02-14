import csv

print("=== VERIFICACIÓN DEL MAPEO DE FK_TASKSTEP_SCHEDSTEP ===\n")

# Leer la FK
print("1. DEFINICIÓN DE LA FK_TASKSTEP_SCHEDSTEP:")
print("   Campos de SCHED_STEP que forman la FK:")

fk_fields = []
with open('mxi_tables_relations.csv', 'r', encoding='utf-8') as f:
    reader = csv.reader(f)
    header = next(reader)
    for row in reader:
        if 'FK_TASKSTEP_SCHEDSTEP' in row[2]:
            fk_fields.append(row[1])
            print(f"   - SCHED_STEP.{row[1]}")

# Ahora veamos los datos reales
print("\n2. DATOS DE SCHED_STEP con error (registro 215883):")
with open('errors/SCHED_STEP.csv', 'r', encoding='utf-8') as f:
    reader = csv.reader(f, delimiter='|')
    header = next(reader)

    # Mostrar header con índices
    print("   Columnas de SCHED_STEP:")
    for i, col in enumerate(header):
        if col in ['SCHED_DB_ID', 'SCHED_ID', 'STEP_ID', 'TASK_DB_ID', 'TASK_ID', 'TASK_STEP_ID']:
            print(f"   [{i}] {col}")

    # Leer el registro de la línea 6
    for i, row in enumerate(reader):
        if i == 4:  # Línea 6 del archivo (índice 4, ya que header es 0)
            print(f"\n   Registro problemático (línea 6):")
            print(f"   - SCHED_DB_ID = {row[0]}")
            print(f"   - SCHED_ID = {row[1]}")
            print(f"   - STEP_ID = {row[2]}")
            print(f"   - TASK_DB_ID = {row[6]}")
            print(f"   - TASK_ID = {row[7]}")
            print(f"   - TASK_STEP_ID = {row[8]}")

            fk_ref = (row[6], row[7], row[8])
            break

print("\n3. BÚSQUEDA EN TASK_STEP:")
print(f"   La FK intenta buscar en TASK_STEP:")
print(f"   - TASK_DB_ID = {fk_ref[0]}")
print(f"   - TASK_ID = {fk_ref[1]}")
print(f"   - TASK_STEP_ID = {fk_ref[2]}")

print("\n4. PROBLEMA IDENTIFICADO:")
print("   La FK está buscando:")
print("   SCHED_STEP(TASK_DB_ID, TASK_ID, TASK_STEP_ID)")
print("   -> TASK_STEP(TASK_DB_ID, TASK_ID, ???)")

print("\n   Pero la PK de TASK_STEP es:")
print("   TASK_STEP(TASK_DB_ID, TASK_ID, STEP_ID)")

print("\n   [!] MISMATCH DETECTADO:")
print("   SCHED_STEP.TASK_STEP_ID debería mapear a TASK_STEP.STEP_ID")
print("   pero el valor 215883 no es un STEP_ID válido para esa combinación")

# Buscar qué hay en TASK_STEP
print("\n5. VERIFICACIÓN EN TASK_STEP.csv:")
with open('mxi_data/TASK_STEP.csv', 'r', encoding='utf-8') as f:
    reader = csv.reader(f, delimiter='|')
    header = next(reader)

    print(f"   Buscando TASK_STEP con:")
    print(f"   - TASK_DB_ID = {fk_ref[0]}")
    print(f"   - TASK_ID = {fk_ref[1]}")
    print(f"   - STEP_ID = {fk_ref[2]} (el valor de SCHED_STEP.TASK_STEP_ID)")

    found = False
    for row in reader:
        if row[0] == fk_ref[0] and row[1] == fk_ref[1] and row[2] == fk_ref[2]:
            print(f"\n   [OK] ENCONTRADO:")
            print(f"   - TASK_DB_ID = {row[0]}")
            print(f"   - TASK_ID = {row[1]}")
            print(f"   - STEP_ID = {row[2]}")
            print(f"   - STEP_ORD = {row[3]}")
            print(f"   - STEP_LDESC = {row[4][:60]}...")
            found = True
            break

    if not found:
        print(f"\n   [X] NO ENCONTRADO")
        print(f"\n   Buscando registros con TASK_DB_ID={fk_ref[0]} y TASK_ID={fk_ref[1]}:")

        # Resetear el archivo
        f.seek(0)
        next(reader)  # Skip header

        count = 0
        for row in reader:
            if row[0] == fk_ref[0] and row[1] == fk_ref[1]:
                count += 1
                if count <= 10:
                    print(f"   - STEP_ID={row[2]}, STEP_ORD={row[3]}, LDESC={row[4][:40]}...")

        print(f"\n   Total encontrados con esa TASK: {count}")

print("\n6. CONCLUSIÓN:")
print("   La FK FK_TASKSTEP_SCHEDSTEP mapea:")
print("   SCHED_STEP.TASK_STEP_ID -> TASK_STEP.STEP_ID")
print("\n   Si el registro existe en TASK_STEP.csv pero falla la FK,")
print("   entonces TASK_STEP no está completamente cargado en la BD")
print("   o hay un problema con la definición de la FK en Oracle.")
