#!/usr/bin/env python3
"""
Recarga solo las 6 tablas que tuvieron errores (ya corregidos)
"""

import subprocess
import os
import glob
from colors import Colors

csv_dir = 'mxi_data'
ctl_dir = 'data_load_scripts'
log_dir = 'data_load_logs'

# Tablas a recargar (con PKs/FKs ya corregidas)
tables_to_reload = [
    'MT_INV_AC_AUTHORITY',
    'UTL_CACHE',
    'UPG_VERSION_HIST',
    'UTL_CONTEXT_SEQUENCE',
    'USER_SHIFT_PATTERN_DAY_SHIFT',
    'FCT_INV_OIL'
]

print(Colors.header("=" * 100))
print(Colors.header("RECARGA DE TABLAS CON ERRORES CORREGIDOS"))
print(Colors.header("=" * 100))
print()

for i, table_name in enumerate(tables_to_reload, 1):
    print(Colors.bold(f"[{i}/{len(tables_to_reload)}] {table_name}"))

    # Truncar tabla
    truncate_cmd = f'sqlplus -s system/sara1daniel@localhost:1521/MXI_VIVA <<EOF\nTRUNCATE TABLE {table_name};\nEXIT;\nEOF'

    try:
        subprocess.run(truncate_cmd, shell=True, check=True, capture_output=True)
        print(Colors.dim(f"  Truncada"))
    except:
        print(Colors.error(f"  ERROR truncando"))

    # Buscar CSV
    csv_file = os.path.join(csv_dir, f"{table_name}.csv")

    if not os.path.exists(csv_file):
        print(Colors.error(f"  ERROR: CSV no encontrado"))
        continue

    # Cargar con SQL*Loader
    ctl_file = os.path.join(ctl_dir, f'{table_name}.ctl')
    log_file = os.path.join(log_dir, f'{table_name}_RELOAD.log')
    bad_file = os.path.join(log_dir, f'{table_name}_RELOAD.bad')
    dsc_file = os.path.join(log_dir, f'{table_name}_RELOAD.dsc')

    cmd = [
        'sqlldr',
        'system/sara1daniel@localhost:1521/MXI_VIVA',
        f'control={ctl_file}',
        f'data={os.path.abspath(csv_file)}',
        f'log={log_file}',
        f'bad={bad_file}',
        f'discard={dsc_file}',
        'errors=999999',
        'skip=1'
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode <= 1:
            # Leer log para contar registros
            if os.path.exists(log_file):
                with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                    log_content = f.read()
                    import re
                    match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
                    if match:
                        rows_loaded = int(match.group(1))
                        print(Colors.success(f"  OK - {rows_loaded:,} registros cargados"))
                    else:
                        print(Colors.success(f"  OK"))
        else:
            print(Colors.error(f"  ERROR (código {result.returncode})"))

    except subprocess.TimeoutExpired:
        print(Colors.error(f"  TIMEOUT (>300s)"))
    except Exception as e:
        print(Colors.error(f"  EXCEPCIÓN: {e}"))

    print()

print(Colors.header("=" * 100))
print(Colors.header("RECARGA COMPLETADA"))
print(Colors.header("=" * 100))
print()
print(Colors.info("Siguiente paso: Verificar resultados"))
print("  python compare_csv_vs_db_colored.py")
print()
