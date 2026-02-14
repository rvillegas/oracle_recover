#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recarga las tablas padre críticas que bloquean la carga de muchas otras tablas
Orden basado en análisis de dependencias
"""

import subprocess
import os
import re
from colors import Colors
from csv_utils import get_table_csv_files

# Tablas padre críticas en orden de prioridad
CRITICAL_PARENT_TABLES = [
    'MIM_RSTAT',          # 4 registros, bloquea 643 tablas
    'SCHED_STASK',        # 1 registro, bloquea 41 tablas
    'EQP_ASSMBL',         # 7 registros, bloquea 29 tablas
    'REF_LABOUR_SKILL',   # 27 registros, bloquea 20 tablas
    'ORG_ORG',            # 7 registros, bloquea 18 tablas
    'FNC_ACCOUNT',        # 40 registros, bloquea 16 tablas
    'ORG_CARRIER',        # 2 registros, bloquea 11 tablas
    'REF_QTY_UNIT',       # 34 registros, bloquea 12 tablas
    'REF_ATTACH_TYPE',    # 12 registros, bloquea 8 tablas
    'REF_WORK_TYPE',      # 39 registros, bloquea 8 tablas
]

CSV_DIR = "mxi_data"
CTL_DIR = "data_load_scripts"
LOG_DIR = "data_load_logs"

def load_table(table_name):
    """Carga una tabla usando SQL*Loader"""
    print(Colors.info(f"Cargando: {table_name}"))

    # Buscar CSV
    csv_files = get_table_csv_files(table_name, CSV_DIR)

    if not csv_files:
        print(Colors.warning(f"  [!] No se encontraron CSVs para {table_name}"))
        return False

    # Buscar CTL
    ctl_file = os.path.join(CTL_DIR, f"{table_name}.ctl")
    if not os.path.exists(ctl_file):
        print(Colors.warning(f"  [!] No se encontró archivo .ctl: {ctl_file}"))
        return False

    # Limpiar datos existentes
    cmd = ['sqlplus', '-S', 'system/sara1daniel@localhost:1521/MXI_VIVA']
    sql_delete = f"DELETE FROM {table_name}; COMMIT;"

    result = subprocess.run(cmd, input=sql_delete + '\nEXIT;', capture_output=True, text=True)

    if result.returncode != 0:
        print(Colors.error(f"  [XX] Error limpiando tabla: {result.stderr}"))
        return False

    # Cargar cada CSV
    total_loaded = 0
    total_rejected = 0

    for csv_idx, csv_file in enumerate(csv_files, 1):
        csv_basename = os.path.basename(csv_file)
        log_file = os.path.join(LOG_DIR, f"{table_name}_{csv_idx}.log")
        bad_file = os.path.join(LOG_DIR, f"{table_name}_{csv_idx}.bad")

        sqlldr_cmd = [
            'sqlldr',
            'system/sara1daniel@localhost:1521/MXI_VIVA',
            f'control={ctl_file}',
            f'data={os.path.abspath(csv_file)}',
            f'log={log_file}',
            f'bad={bad_file}',
            'errors=999999',
            'skip=1'
        ]

        try:
            result = subprocess.run(sqlldr_cmd, capture_output=True, text=True, timeout=300)

            if result.returncode <= 2:
                # Leer log
                if os.path.exists(log_file):
                    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        log_content = f.read()

                    match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
                    rows_loaded = int(match.group(1)) if match else 0

                    match = re.search(r'(\d+)\s+Rows not loaded due to data errors', log_content)
                    rows_rejected = int(match.group(1)) if match else 0

                    total_loaded += rows_loaded
                    total_rejected += rows_rejected

        except Exception as e:
            print(Colors.error(f"  [XX] Error: {e}"))
            return False

    # Verificar carga
    sql_count = f"SELECT COUNT(*) FROM {table_name};"
    result = subprocess.run(cmd, input="SET HEADING OFF\n" + sql_count + '\nEXIT;', capture_output=True, text=True)

    if result.returncode == 0:
        count = int(result.stdout.strip())

        if count > 0:
            print(Colors.success(f"  [OK] Cargados: {count:,} registros"))
            return True
        else:
            print(Colors.error(f"  [XX] No se cargaron registros"))
            return False
    else:
        print(Colors.error(f"  [XX] Error verificando: {result.stderr}"))
        return False

print(Colors.header("=" * 120))
print(Colors.header("RECARGA DE TABLAS PADRE CRÍTICAS"))
print(Colors.header("=" * 120))
print()

success_count = 0
skip_count = 0
error_count = 0

for table_name in CRITICAL_PARENT_TABLES:
    if load_table(table_name):
        success_count += 1
    else:
        # No es error crítico si no hay CSV o CTL
        skip_count += 1

    print()

# Resumen
print(Colors.header("=" * 120))
print(Colors.header("RESUMEN"))
print(Colors.header("=" * 120))
print()
print(f"Tablas procesadas:         {len(CRITICAL_PARENT_TABLES):>10}")
print(f"Cargadas exitosamente:     {Colors.success(f'{success_count:>10}')}")
print(f"Sin CSV/CTL:               {Colors.warning(f'{skip_count:>10}')}")
print()

if success_count > 0:
    print(Colors.success(f"[OK] {success_count} tablas padre críticas cargadas"))
    print()
    print("Estas tablas ahora permitirán la carga de cientos de tablas dependientes.")
print()
