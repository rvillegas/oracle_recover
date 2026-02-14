#!/usr/bin/env python3
"""
Genera script SQL para corregir Primary Keys basándose en los CSVs originales
"""

import os
import glob
import re

log_dir = 'data_load_logs'
csv_dir = 'mxi_data'

# Tablas con ORA-00001 y sus PKs correctas (inferidas del CSV)
pk_fixes = {}

# Buscar logs con ORA-00001
print("Analizando logs con ORA-00001...")
print()

for log_file in glob.glob(os.path.join(log_dir, '*.log')):
    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()
        if 'ORA-00001' in content:
            # Extraer nombre de tabla del nombre del log
            # Formato: TABLA_ARCHIVO.csv.log
            basename = os.path.basename(log_file)
            parts = basename.replace('.csv.log', '').split('_')

            # Encontrar el nombre de la tabla (antes del último _N o sin _)
            table_name = None
            for i in range(len(parts), 0, -1):
                candidate = '_'.join(parts[:i])
                csv_pattern = f"{candidate}.csv"
                if glob.glob(os.path.join(csv_dir, csv_pattern)):
                    table_name = candidate
                    break

            if not table_name:
                continue

            # Leer header del CSV
            csv_files = glob.glob(os.path.join(csv_dir, f"{table_name}.csv"))
            if not csv_files:
                csv_files = glob.glob(os.path.join(csv_dir, f"{table_name}_1.csv"))

            if csv_files:
                with open(csv_files[0], 'r', encoding='utf-8', errors='ignore') as csvf:
                    header = csvf.readline().strip()
                    columns = [col.strip() for col in header.split('|')]

                    # Inferir PK basándose en las primeras 2-3 columnas
                    # Heurística: Las PKs suelen estar al inicio
                    # y contener _DB_ID, _ID, _CD, etc.
                    potential_pk = []
                    for col in columns[:5]:  # Revisar primeras 5 columnas
                        if any(suffix in col for suffix in ['_DB_ID', '_ID', '_CD', '_NO']):
                            potential_pk.append(col)
                        if len(potential_pk) >= 3:  # Máximo 3 columnas en PK
                            break

                    if table_name not in pk_fixes:
                        pk_fixes[table_name] = {
                            'columns': columns,
                            'suggested_pk': potential_pk[:3] if potential_pk else columns[:2]
                        }
                        print(f"Tabla: {table_name}")
                        print(f"  Columnas CSV: {', '.join(columns[:10])}...")
                        print(f"  PK sugerida: {', '.join(pk_fixes[table_name]['suggested_pk'])}")
                        print()

print(f"\nTotal de tablas con ORA-00001: {len(pk_fixes)}")
print()
print("=" * 100)
print("GENERANDO SCRIPT SQL...")
print("=" * 100)

# Generar SQL
sql_script = """-- ========================================
-- CORREGIR PRIMARY KEYS
-- ========================================
-- Basado en análisis de CSVs originales
-- Fecha: 2025-11-13

SET ECHO ON
SET FEEDBACK ON

"""

for table_name, info in sorted(pk_fixes.items()):
    pk_cols = ', '.join(info['suggested_pk'])
    constraint_name = f"PK_{table_name}"[:30]  # Oracle limita a 30 chars

    sql_script += f"""
-- Tabla: {table_name}
-- PK sugerida: {pk_cols}
BEGIN
    -- Eliminar PK actual si existe
    FOR c IN (SELECT constraint_name FROM user_constraints
              WHERE table_name = '{table_name}' AND constraint_type = 'P') LOOP
        EXECUTE IMMEDIATE 'ALTER TABLE {table_name} DROP CONSTRAINT ' || c.constraint_name;
        DBMS_OUTPUT.PUT_LINE('  Eliminada PK anterior: ' || c.constraint_name);
    END LOOP;

    -- Crear nueva PK
    EXECUTE IMMEDIATE 'ALTER TABLE {table_name} ADD CONSTRAINT {constraint_name} PRIMARY KEY ({pk_cols})';
    DBMS_OUTPUT.PUT_LINE('  Creada PK: {constraint_name} ({pk_cols})');
EXCEPTION
    WHEN OTHERS THEN
        DBMS_OUTPUT.PUT_LINE('  ERROR en {table_name}: ' || SQLERRM);
END;
/
"""

sql_script += """
PROMPT
PROMPT ========================================
PROMPT CORRECCIÓN COMPLETADA
PROMPT ========================================
PROMPT

EXIT;
"""

# Guardar script
output_file = 'generated_sql/17_fix_primary_keys.sql'
with open(output_file, 'w', encoding='utf-8') as f:
    f.write(sql_script)

print(f"\nScript generado: {output_file}")
print(f"Tablas a corregir: {len(pk_fixes)}")
print()
print("Para aplicar los cambios:")
print(f"  sqlplus system/sara1daniel@localhost:1521/MXI_VIVA @{output_file}")
