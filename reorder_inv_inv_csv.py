#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reorganiza el CSV de INV_INV para que coincida con el orden de columnas de la tabla Oracle
"""

import oracledb
import csv
import os
from colors import Colors

# Configuración
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"
TABLE_NAME = "INV_INV"

CSV_FILE = "mxi_data/INV_INV.csv"
OUTPUT_FILE = "mxi_data/INV_INV_fixed.csv"
BACKUP_FILE = "mxi_data/INV_INV_original.csv"

print(Colors.header("=" * 120))
print(Colors.header(f"REORGANIZAR CSV DE {TABLE_NAME}"))
print(Colors.header("=" * 120))
print()

# 1. Obtener orden correcto de columnas desde Oracle
print(Colors.info("1. Obteniendo orden de columnas desde Oracle..."))
connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
cursor = connection.cursor()

cursor.execute(f"""
    SELECT column_name
    FROM user_tab_columns
    WHERE table_name = '{TABLE_NAME}'
    ORDER BY column_id
""")

db_columns = [row[0] for row in cursor.fetchall()]
cursor.close()
connection.close()

print(Colors.success(f"[OK] {len(db_columns)} columnas en orden Oracle"))
print()

# 2. Leer header del CSV
print(Colors.info("2. Leyendo header del CSV..."))
with open(CSV_FILE, 'r', encoding='utf-8') as f:
    csv_reader = csv.reader(f, delimiter='|')
    csv_header = next(csv_reader)

print(Colors.success(f"[OK] {len(csv_header)} columnas en CSV"))
print()

# 3. Crear mapeo de índices
print(Colors.info("3. Creando mapeo de columnas..."))
# Mapear: posición en DB -> posición en CSV
csv_col_index = {col: i for i, col in enumerate(csv_header)}
reorder_map = []

missing_cols = []
for db_col in db_columns:
    if db_col in csv_col_index:
        reorder_map.append(csv_col_index[db_col])
    else:
        reorder_map.append(None)
        missing_cols.append(db_col)

if missing_cols:
    print(Colors.warning(f"[!] {len(missing_cols)} columnas de BD no están en CSV:"))
    for col in missing_cols[:5]:
        print(f"    - {col}")
    if len(missing_cols) > 5:
        print(f"    ... y {len(missing_cols) - 5} más")
    print()

print(Colors.success(f"[OK] Mapeo creado: {len(reorder_map)} columnas"))
print()

# 4. Mostrar diferencias en las primeras 40 columnas
print(Colors.header("COMPARACIÓN DE ORDEN (primeras 40 columnas):"))
print("-" * 120)
print(f"{'#':>3} {'CSV Orden':<30} {'DB Orden':<30} {'Status'}")
print("-" * 120)

for i in range(min(40, len(db_columns))):
    csv_col = csv_header[i] if i < len(csv_header) else 'N/A'
    db_col = db_columns[i]
    status = Colors.success('MATCH') if csv_col == db_col else Colors.warning('DIFF')
    print(f"{i+1:>3} {csv_col:<30} {db_col:<30} {status}")

print()

# 5. Backup del CSV original
if not os.path.exists(BACKUP_FILE):
    print(Colors.info("4. Creando backup del CSV original..."))
    import shutil
    shutil.copy2(CSV_FILE, BACKUP_FILE)
    print(Colors.success(f"[OK] Backup guardado: {BACKUP_FILE}"))
    print()
else:
    print(Colors.dim("4. Backup ya existe, omitiendo..."))
    print()

# 6. Reorganizar CSV
print(Colors.info("5. Reorganizando CSV..."))
row_count = 0
with open(CSV_FILE, 'r', encoding='utf-8') as fin:
    with open(OUTPUT_FILE, 'w', encoding='utf-8', newline='') as fout:
        reader = csv.reader(fin, delimiter='|')
        writer = csv.writer(fout, delimiter='|', quoting=csv.QUOTE_MINIMAL)

        # Saltar header del CSV original
        next(reader)

        # Escribir nuevo header (orden de DB)
        writer.writerow(db_columns)

        # Reorganizar cada fila
        for row in reader:
            new_row = []
            for idx in reorder_map:
                if idx is not None and idx < len(row):
                    new_row.append(row[idx])
                else:
                    new_row.append('')  # Columna faltante

            writer.writerow(new_row)
            row_count += 1

            if row_count % 10000 == 0:
                print(Colors.dim(f"  Procesadas: {row_count:,} filas"))

print(Colors.success(f"[OK] {row_count:,} filas reorganizadas"))
print()

# 7. Resumen
print(Colors.header("=" * 120))
print(Colors.header("RESUMEN"))
print(Colors.header("=" * 120))
print()
print(f"Archivo original:     {CSV_FILE}")
print(f"Backup guardado en:   {BACKUP_FILE}")
print(f"Archivo reorganizado: {OUTPUT_FILE}")
print(f"Total de filas:       {row_count:,}")
print()
print(Colors.success("[OK] CSV reorganizado exitosamente"))
print()
print("Siguientes pasos:")
print(f"  1. Verificar el nuevo CSV: head {OUTPUT_FILE}")
print(f"  2. Reemplazar original: mv {OUTPUT_FILE} {CSV_FILE}")
print(f"  3. Recargar tabla con el nuevo .ctl y CSV reorganizado")
print()
