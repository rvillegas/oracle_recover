#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regenera el archivo .ctl de INV_INV con el orden correcto de columnas
"""

import oracledb
from colors import Colors

# Configuración de Oracle
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"

TABLE_NAME = "INV_INV"

print(Colors.header("=" * 120))
print(Colors.header(f"REGENERANDO {TABLE_NAME}.ctl CON ORDEN CORRECTO DE COLUMNAS"))
print(Colors.header("=" * 120))
print()

# Conectar a Oracle
print(Colors.info("Conectando a Oracle..."))
connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
cursor = connection.cursor()

# Obtener estructura de la tabla
cursor.execute(f"""
    SELECT column_name, data_type, data_length, nullable
    FROM user_tab_columns
    WHERE table_name = '{TABLE_NAME}'
    ORDER BY column_id
""")

columns = cursor.fetchall()
cursor.close()
connection.close()

print(Colors.success(f"[OK] {len(columns)} columnas encontradas"))
print()

# Generar archivo .ctl
ctl_content = f"""-- SQL*Loader Control File para {TABLE_NAME}
-- Regenerado automáticamente con el orden correcto de columnas

LOAD DATA
INFILE 'DATA_PLACEHOLDER'
BADFILE '{TABLE_NAME}.bad'
DISCARDFILE '{TABLE_NAME}.dsc'
APPEND
INTO TABLE {TABLE_NAME}
FIELDS TERMINATED BY '|'
OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
"""

# Agregar columnas
for i, (col_name, data_type, data_length, nullable) in enumerate(columns):
    # Formato especial para VARCHAR2/CHAR (limitar a longitud de columna)
    if data_type in ('VARCHAR2', 'CHAR'):
        line = f'    {col_name} CHAR(4000) "SUBSTR(:{col_name}, 1, {data_length})"'
    # Formato especial para DATE
    elif data_type == 'DATE':
        line = f'    {col_name} DATE "YYYY-MM-DD HH24:MI:SS"'
    # Formato especial para RAW
    elif data_type == 'RAW':
        line = f'    {col_name} CHAR(32) "HEXTORAW(:{col_name})"'
    else:
        line = f'    {col_name}'

    # Agregar coma si no es el último
    if i < len(columns) - 1:
        line += ','

    ctl_content += line + '\n'

ctl_content += ")\n"

# Guardar archivo
output_file = f"data_load_scripts/{TABLE_NAME}.ctl"
with open(output_file, 'w', encoding='utf-8') as f:
    f.write(ctl_content)

print(Colors.success(f"[OK] Archivo generado: {output_file}"))
print()

# Mostrar primeras 50 líneas
print(Colors.header("PREVIEW DEL ARCHIVO .CTL:"))
print("-" * 120)
lines = ctl_content.split('\n')
for i, line in enumerate(lines[:50], 1):
    print(f"{i:3}. {line}")
if len(lines) > 50:
    print(f"... ({len(lines) - 50} líneas más)")
print()

print(Colors.success("[OK] Archivo .ctl regenerado correctamente"))
print()
print("Siguiente paso:")
print(f"  1. Revisar el archivo: data_load_scripts/{TABLE_NAME}.ctl")
print(f"  2. Probar carga: sqlldr system/sara1daniel@localhost:1521/MXI_VIVA control=data_load_scripts/{TABLE_NAME}.ctl data=mxi_data/{TABLE_NAME}.csv log={TABLE_NAME}_test.log bad={TABLE_NAME}_test.bad skip=1 errors=10")
print()
