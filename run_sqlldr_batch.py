#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Ejecuta SQL*Loader para todas las tablas pendientes
"""

import subprocess
import os
import glob
import time
from datetime import datetime

# Configuracion
CTL_DIR = "data_load_scripts"
DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"
LOG_FILE = "sqlldr_batch.log"

def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line, flush=True)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(line + "\n")

def run_sqlldr(ctl_file):
    """Ejecutar SQL*Loader para un archivo de control"""
    table_name = os.path.basename(ctl_file).replace('.ctl', '')
    log_file = os.path.join(CTL_DIR, f"{table_name}.log")
    bad_file = os.path.join(CTL_DIR, f"{table_name}.bad")

    cmd = [
        'sqlldr',
        f'{DB_USER}/{DB_PASSWORD}@{DB_DSN}',
        f'control={ctl_file}',
        f'log={log_file}',
        f'bad={bad_file}',
        'direct=true',
        'rows=10000',
        'errors=1000',
        'silent=header,feedback'
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        # Buscar numero de filas en el log
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                if 'Rows successfully loaded' in content:
                    for line in content.split('\n'):
                        if 'Rows successfully loaded' in line:
                            return True, line.strip()

        if result.returncode == 0:
            return True, "OK"
        else:
            return False, result.stderr[:100] if result.stderr else "Error desconocido"

    except subprocess.TimeoutExpired:
        return False, "Timeout"
    except Exception as e:
        return False, str(e)[:100]

def main():
    # Limpiar log
    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        f.write("")

    log("=" * 70)
    log("CARGA CON SQL*LOADER")
    log("=" * 70)
    log("")

    # Obtener archivos CTL
    ctl_files = sorted(glob.glob(os.path.join(CTL_DIR, "*.ctl")))
    log(f"Archivos de control encontrados: {len(ctl_files)}")
    log("")

    loaded = 0
    failed = 0
    total_rows = 0
    start_time = time.time()

    for i, ctl_file in enumerate(ctl_files):
        table_name = os.path.basename(ctl_file).replace('.ctl', '')
        print(f"  [{i+1}/{len(ctl_files)}] {table_name}... ", end="", flush=True)

        success, msg = run_sqlldr(ctl_file)

        if success:
            loaded += 1
            # Extraer numero de filas
            if 'Rows successfully loaded' in msg:
                try:
                    rows = int(msg.split()[0])
                    total_rows += rows
                    print(f"{rows:,} filas")
                except:
                    print("OK")
            else:
                print("OK")
        else:
            failed += 1
            print(f"ERROR: {msg}")

        # Progreso cada 50 tablas
        if (i + 1) % 50 == 0:
            elapsed = time.time() - start_time
            rate = total_rows / elapsed if elapsed > 0 else 0
            log(f"  >>> Progreso: {loaded} tablas, {total_rows:,} filas, {rate:.0f} filas/seg")

    elapsed = time.time() - start_time

    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  Tablas procesadas: {len(ctl_files)}")
    log(f"  Tablas cargadas: {loaded}")
    log(f"  Tablas fallidas: {failed}")
    log(f"  Total filas: {total_rows:,}")
    log(f"  Tiempo: {elapsed:.1f} segundos")
    if elapsed > 0:
        log(f"  Velocidad: {total_rows/elapsed:.0f} filas/segundo")
    log("")

if __name__ == "__main__":
    main()
