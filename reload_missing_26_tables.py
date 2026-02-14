#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Carga las 26 tablas que nunca fueron procesadas en el reload ordenado
Total: 6.2 millones de registros
"""

import subprocess
import os
import glob
import re
from colors import Colors

csv_dir = 'mxi_data'
ctl_dir = 'data_load_scripts'
log_dir = 'data_load_logs'

# Tablas que NO EXISTEN en la BD (excluir del reload)
TABLES_NOT_IN_DB = {
    'LDR_TT_TASK_ACCOUNT', 'LDR_TT_TASK_LICENSE', 'LDR_TT_TASK_EXTENSION',
    'LDR_TT_CHARGE_VENDOR', 'LDR_TT_VENDOR_TAX', 'LDR_TT_HR_SHIFT_PLAN',
    'LDR_TT_OIL_RATES', 'LDR_TT_CHARGE', 'LDR_TT_TAX',
    'REF_USER_TYPE', 'USER_PRIVILEGE_MAP', 'EXT_BATCH_UPLOAD',
    'LIC_DEFN', 'UPG_VERSION', 'UPG_CONFIG_PARM', 'UPG_VERSION_HIST',
    'SHIFT_SHIFT', 'FNC_ACCOUNT', 'TAX'
}

# Las 26 tablas que nunca fueron cargadas (ordenadas por impacto)
# EXCLUYENDO las que NO existen en BD
tables_to_load = [
    'EVT_LOC',           # 2,869,149 registros
    'EVT_INV',           # 1,822,184
    'EVT_INV_USAGE',     # 388,935
    'INV_CURR_USAGE',    # 272,719
    'INT_ERROR_LOG',     # 245,355
    'INV_INV',           # 169,277
    'FL_LEG_NOTE',       # 117,510
    'FL_LEG_STATUS_LOG', # 117,510
    'EVT_IETM',          # 75,108
    'EVT_ATTACH',        # 33,971
    'FL_LEG',            # 19,443
    'FL_LEG_DISRUPT',    # 14,091
    'FL_LEG_DISRUPT_TYPE', # 14,091
    'IETM_TOPIC',        # 13,385
    'IETM_TOPIC_CARRIER', # 13,385
    'INV_INSTALL',       # 9,154
    'INV_REMOVE',        # 7,588
    'INV_SYNC_QUEUE',    # 5,165
    'INV_PARM_DATA',     # 4,115
    'INV_OIL_STATUS_RATE', # 3,140
    'INV_LOC_STOCK',     # 3,003
    'INV_ADVSRY',        # 2,508
    'INV_ATTACH',        # 2,294
    'EQP_TASK_PANEL',    # 2,215
    'EQP_PART_ROTABLE_ADJUST', # 2,080
    'INV_INV_OEM_ASSMBL', # 1,732
]

# Filtrar tablas que NO existen
tables_to_load = [t for t in tables_to_load if t not in TABLES_NOT_IN_DB]

print(Colors.header("=" * 120))
print(Colors.header("CARGA DE 26 TABLAS NUNCA PROCESADAS"))
print(Colors.header("=" * 120))
print()
print(Colors.info(f"Total de tablas a cargar: {len(tables_to_load)}"))
print(Colors.info("Estimado: ~6.2 millones de registros"))
print()

# Verificar archivos .ctl existen
missing_ctl = []
for table_name in tables_to_load:
    ctl_file = os.path.join(ctl_dir, f'{table_name}.ctl')
    if not os.path.exists(ctl_file):
        missing_ctl.append(table_name)

if missing_ctl:
    print(Colors.error(f"ERROR: {len(missing_ctl)} tablas no tienen archivo .ctl:"))
    for table in missing_ctl:
        print(f"  - {table}")
    print()
    print("Abortando...")
    exit(1)

print(Colors.success("[OK] Todos los archivos .ctl encontrados"))
print()

# Comenzar carga
results = {
    'success': [],
    'partial': [],
    'failed': [],
    'no_csv': []
}

total_loaded = 0
total_rejected = 0

for i, table_name in enumerate(tables_to_load, 1):
    print(Colors.header("=" * 120))
    print(Colors.bold(f"[{i}/{len(tables_to_load)}] {table_name}"))
    print(Colors.header("=" * 120))

    # Buscar CSV(s) para esta tabla
    csv_files = []

    # Patrón 1: TABLE.csv
    csv_pattern1 = os.path.join(csv_dir, f"{table_name}.csv")
    if os.path.exists(csv_pattern1):
        csv_files.append(csv_pattern1)

    # Patrón 2: TABLE_*.csv
    csv_pattern2 = os.path.join(csv_dir, f"{table_name}_*.csv")
    csv_files.extend(glob.glob(csv_pattern2))

    if not csv_files:
        print(Colors.error(f"  ERROR: No se encontró CSV para {table_name}"))
        results['no_csv'].append(table_name)
        print()
        continue

    print(Colors.info(f"  Encontrados {len(csv_files)} archivo(s) CSV"))
    for csv_file in csv_files:
        print(Colors.dim(f"    - {os.path.basename(csv_file)}"))
    print()

    # Procesar cada CSV
    table_total_loaded = 0
    table_total_rejected = 0
    had_error = False

    for csv_idx, csv_file in enumerate(csv_files, 1):
        csv_basename = os.path.basename(csv_file)

        if len(csv_files) > 1:
            print(Colors.dim(f"  Procesando archivo {csv_idx}/{len(csv_files)}: {csv_basename}"))

        ctl_file = os.path.join(ctl_dir, f'{table_name}.ctl')
        log_file = os.path.join(log_dir, f'{table_name}_MISSING.log')
        bad_file = os.path.join(log_dir, f'{table_name}_MISSING.bad')
        dsc_file = os.path.join(log_dir, f'{table_name}_MISSING.dsc')

        # Si hay múltiples CSVs, agregar sufijo al log
        if len(csv_files) > 1:
            log_file = os.path.join(log_dir, f'{table_name}_MISSING_{csv_idx}.log')
            bad_file = os.path.join(log_dir, f'{table_name}_MISSING_{csv_idx}.bad')
            dsc_file = os.path.join(log_dir, f'{table_name}_MISSING_{csv_idx}.dsc')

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
            # Timeout de 5 minutos por archivo
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            # SQL*Loader retorna 0 (éxito total), 1 (éxito con errores), 2 (warnings), 3+ (error fatal)
            if result.returncode <= 2:
                # Leer log para obtener estadísticas
                if os.path.exists(log_file):
                    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        log_content = f.read()

                    # Extraer registros cargados
                    match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
                    rows_loaded = int(match.group(1)) if match else 0

                    # Extraer registros rechazados
                    match = re.search(r'(\d+)\s+Rows not loaded due to data errors', log_content)
                    rows_rejected = int(match.group(1)) if match else 0

                    table_total_loaded += rows_loaded
                    table_total_rejected += rows_rejected

                    if rows_loaded > 0:
                        print(Colors.success(f"    [+] Cargados: {rows_loaded:,} registros"))
                    if rows_rejected > 0:
                        print(Colors.warning(f"    [!] Rechazados: {rows_rejected:,} registros"))
                        had_error = True

                        # Mostrar primeros errores
                        if 'ORA-' in log_content:
                            errors = re.findall(r'(ORA-\d+:[^\n]+)', log_content)
                            if errors:
                                print(Colors.dim(f"      Error: {errors[0][:80]}..."))

            else:
                print(Colors.error(f"    [X] ERROR (codigo {result.returncode})"))
                had_error = True

        except subprocess.TimeoutExpired:
            print(Colors.error(f"    [X] TIMEOUT (>300s)"))
            had_error = True
        except Exception as e:
            print(Colors.error(f"    [X] EXCEPCION: {e}"))
            had_error = True

    # Resumen de la tabla
    print()
    total_loaded += table_total_loaded
    total_rejected += table_total_rejected

    if table_total_loaded > 0 and not had_error:
        print(Colors.success(f"  [OK] {table_name}: {table_total_loaded:,} registros cargados exitosamente"))
        results['success'].append((table_name, table_total_loaded, 0))
    elif table_total_loaded > 0 and had_error:
        print(Colors.warning(f"  [!!] {table_name}: {table_total_loaded:,} cargados, {table_total_rejected:,} rechazados"))
        results['partial'].append((table_name, table_total_loaded, table_total_rejected))
    else:
        print(Colors.error(f"  [XX] {table_name}: Fallo completamente"))
        results['failed'].append(table_name)

    print()

# Resumen final
print(Colors.header("=" * 120))
print(Colors.header("RESUMEN FINAL"))
print(Colors.header("=" * 120))
print()

print(f"Total de tablas procesadas:      {len(tables_to_load):>10}")

success_count = len(results['success'])
partial_count = len(results['partial'])
failed_count = len(results['failed'])
no_csv_count = len(results['no_csv'])

print(f"Éxito completo:                  {Colors.success(str(success_count).rjust(10))}")
print(f"Carga parcial (con rechazos):    {Colors.warning(str(partial_count).rjust(10))}")
print(f"Fallos:                          {Colors.error(str(failed_count).rjust(10))}")
print(f"Sin CSV:                         {Colors.error(str(no_csv_count).rjust(10))}")
print()
print(f"Total registros cargados:        {Colors.success(f'{total_loaded:>10,}')}")
print(f"Total registros rechazados:      {Colors.warning(f'{total_rejected:>10,}')}")
print()

if results['success']:
    print(Colors.success(f"TABLAS CON EXITO COMPLETO ({len(results['success'])}):"))
    for table, loaded, _ in results['success']:
        print(f"  [OK] {table:<35} {loaded:>10,} registros")
    print()

if results['partial']:
    print(Colors.warning(f"TABLAS CON CARGA PARCIAL ({len(results['partial'])}):"))
    for table, loaded, rejected in results['partial']:
        pct = 100 * loaded / (loaded + rejected) if (loaded + rejected) > 0 else 0
        print(f"  [!!] {table:<35} {loaded:>10,} cargados, {rejected:>10,} rechazados ({pct:.1f}%)")
    print()

if results['failed']:
    print(Colors.error(f"TABLAS FALLIDAS ({len(results['failed'])}):"))
    for table in results['failed']:
        print(f"  [XX] {table}")
    print()

if results['no_csv']:
    print(Colors.error(f"TABLAS SIN CSV ({len(results['no_csv'])}):"))
    for table in results['no_csv']:
        print(f"  - {table}")
    print()

print(Colors.header("=" * 120))
print()
print("Siguiente paso: Ejecutar compare_csv_vs_db_colored.py para verificar resultados")
print()
