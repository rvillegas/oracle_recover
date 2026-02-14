#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recarga completa de INV_XFER
1.3 millones de registros
"""

import subprocess
import os
import re
from colors import Colors
from csv_utils import get_table_csv_files

TABLE_NAME = "INV_XFER"
CSV_DIR = "mxi_data"
CTL_FILE = "data_load_scripts/INV_XFER.ctl"
LOG_DIR = "data_load_logs"

print(Colors.header("=" * 120))
print(Colors.header(f"RECARGA COMPLETA DE {TABLE_NAME}"))
print(Colors.header("=" * 120))
print()

# Encontrar archivos CSV
csv_files = get_table_csv_files(TABLE_NAME, CSV_DIR)
print(Colors.info(f"Archivos CSV encontrados: {len(csv_files)}"))
for csv_file in csv_files:
    size_mb = os.path.getsize(csv_file) / (1024 * 1024)
    print(f"  - {os.path.basename(csv_file)} ({size_mb:.1f} MB)")
print()

# Paso 1: Limpiar datos existentes
print(Colors.info("Paso 1: Limpiando datos existentes..."))

cmd = ['sqlplus', '-S', 'system/sara1daniel@localhost:1521/MXI_VIVA']
sql_delete = f"DELETE FROM {TABLE_NAME}; COMMIT;"

result = subprocess.run(cmd, input=sql_delete + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success(f"[OK] Datos eliminados de {TABLE_NAME}"))
else:
    print(Colors.error(f"[ERROR] {result.stderr}"))
    exit(1)

print()

# Paso 2: Cargar datos con SQL*Loader
print(Colors.info("Paso 2: Cargando datos con SQL*Loader..."))
print()

total_loaded = 0
total_rejected = 0

for csv_idx, csv_file in enumerate(csv_files, 1):
    csv_basename = os.path.basename(csv_file)
    log_file = os.path.join(LOG_DIR, f"{TABLE_NAME}_{csv_idx}.log")
    bad_file = os.path.join(LOG_DIR, f"{TABLE_NAME}_{csv_idx}.bad")

    print(Colors.info(f"[{csv_idx}/{len(csv_files)}] Cargando: {csv_basename}"))

    sqlldr_cmd = [
        'sqlldr',
        'system/sara1daniel@localhost:1521/MXI_VIVA',
        f'control={CTL_FILE}',
        f'data={os.path.abspath(csv_file)}',
        f'log={log_file}',
        f'bad={bad_file}',
        'errors=999999',
        'skip=1',
        'rows=10000',  # Commit cada 10,000 registros
        'bindsize=20000000',  # 20MB buffer
        'readsize=20000000'
    ]

    try:
        result = subprocess.run(sqlldr_cmd, capture_output=True, text=True, timeout=1800)  # 30 min timeout

        if result.returncode <= 2:
            # Leer log para obtener resultados
            if os.path.exists(log_file):
                with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                    log_content = f.read()

                # Extraer registros cargados
                match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
                rows_loaded = int(match.group(1)) if match else 0

                # Extraer registros rechazados
                match = re.search(r'(\d+)\s+Rows not loaded due to data errors', log_content)
                rows_rejected = int(match.group(1)) if match else 0

                total_loaded += rows_loaded
                total_rejected += rows_rejected

                print(Colors.success(f"  [OK] Cargados: {rows_loaded:,}"))
                if rows_rejected > 0:
                    print(Colors.warning(f"  [!] Rechazados: {rows_rejected:,}"))

                # Mostrar primeros errores si hay
                if rows_rejected > 0 and 'ORA-' in log_content:
                    errors = re.findall(r'(ORA-\d+:[^\n]+)', log_content)
                    if errors:
                        unique_errors = list(set(errors))[:3]
                        print(Colors.dim(f"      Errores: {', '.join(unique_errors)}"))
            else:
                print(Colors.error(f"  [ERROR] No se encontró log: {log_file}"))
        else:
            print(Colors.error(f"  [ERROR] sqlldr falló con código {result.returncode}"))
            print(result.stderr)

    except subprocess.TimeoutExpired:
        print(Colors.error("  [ERROR] Timeout (>30min)"))
    except Exception as e:
        print(Colors.error(f"  [ERROR] Excepción: {e}"))

    print()

# Paso 3: Verificar carga
print(Colors.info("Paso 3: Verificando carga..."))

sql_count = f"SELECT COUNT(*) FROM {TABLE_NAME};"
result = subprocess.run(cmd, input="SET HEADING OFF\n" + sql_count + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    count = int(result.stdout.strip())
    expected = 1363642  # Total en CSV
    pct = 100 * count / expected if expected > 0 else 0

    print(f"Registros en {TABLE_NAME}: {count:,} de {expected:,} ({pct:.1f}%)")

    if pct >= 99:
        print(Colors.success("[OK] Carga exitosa (>99%)"))
    elif pct >= 90:
        print(Colors.warning(f"[!] Carga parcial - faltan {expected - count:,} registros"))
    else:
        print(Colors.error(f"[XX] Carga baja - faltan {expected - count:,} registros"))

print()
print(Colors.header("=" * 120))
print(Colors.header("RESUMEN FINAL"))
print(Colors.header("=" * 120))
print()
print(f"Archivos procesados:       {len(csv_files):>15,}")
print(f"Registros cargados:        {Colors.success(f'{total_loaded:>15,}')}")
print(f"Registros rechazados:      {Colors.warning(f'{total_rejected:>15,}')}")
print()

if total_loaded > 0:
    success_rate = 100 * total_loaded / (total_loaded + total_rejected) if (total_loaded + total_rejected) > 0 else 0
    print(f"Tasa de éxito: {Colors.percentage(total_loaded, total_loaded + total_rejected)}")
print()
