#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Carga todos los archivos EVT_STAGE usando SQL*Loader DIRECT
"""
import subprocess
import glob
import time
from datetime import datetime

def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)

# Plantilla CTL
CTL_TEMPLATE = """OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=100000, ROWS=50000)
LOAD DATA
CHARACTERSET UTF8
INFILE '{csv_file}'
APPEND
INTO TABLE EVT_STAGE
FIELDS TERMINATED BY '|'
OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    EVENT_DB_ID,
    EVENT_ID,
    STAGE_ID,
    EVENT_STATUS_DB_ID,
    EVENT_STATUS_CD CHAR(16),
    STAGE_REASON_DB_ID,
    STAGE_REASON_CD CHAR(16),
    STAGE_EVENT_DB_ID,
    STAGE_EVENT_ID,
    HR_DB_ID,
    HR_ID,
    STAGE_DT TIMESTAMP "YYYY-MM-DD HH24:MI:SS.FF6",
    STAGE_GDT TIMESTAMP "YYYY-MM-DD HH24:MI:SS.FF6",
    STAGE_NOTE CHAR(4000),
    SYSTEM_BOOL,
    ALT_ID CHAR(32),
    RSTAT_CD,
    CREATION_DT DATE "YYYY-MM-DD HH24:MI:SS",
    REVISION_DT DATE "YYYY-MM-DD HH24:MI:SS",
    REVISION_DB_ID,
    REVISION_USER CHAR(30)
)
"""

def main():
    log("=" * 70)
    log("CARGA EVT_STAGE - 21 ARCHIVOS CON SQL*LOADER DIRECT")
    log("=" * 70)

    # Obtener archivos ordenados
    csv_files = sorted(glob.glob("mxi_data/EVT_STAGE_*.csv"),
                      key=lambda x: int(x.split('_')[-1].replace('.csv', '')))

    log(f"Archivos encontrados: {len(csv_files)}")

    total_loaded = 0
    total_errors = 0
    start_time = time.time()

    for i, csv_file in enumerate(csv_files):
        csv_full = f"D:\\proyectos\\py\\oracle_recover\\{csv_file.replace('/', '\\')}"

        log(f"\n[{i+1}/{len(csv_files)}] {csv_file}")

        # Crear CTL temporal
        ctl_content = CTL_TEMPLATE.format(csv_file=csv_full)
        ctl_file = f"data_load_scripts/EVT_STAGE_temp.ctl"
        with open(ctl_file, 'w') as f:
            f.write(ctl_content)

        # Ejecutar SQL*Loader
        cmd = [
            'sqlldr',
            'C##MAINTENIX/Maintenix2024@localhost:1521/MXI_VIVA',
            f'control={ctl_file}',
            'log=data_load_scripts/EVT_STAGE_temp.log',
            'bad=data_load_scripts/EVT_STAGE_temp.bad'
        ]

        file_start = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True)
        elapsed = time.time() - file_start

        # Parsear resultado del log
        try:
            with open('data_load_scripts/EVT_STAGE_temp.log', 'r') as f:
                log_content = f.read()

            # Buscar filas cargadas
            import re
            match = re.search(r'(\d+) Rows successfully loaded', log_content)
            if match:
                loaded = int(match.group(1))
                total_loaded += loaded
                log(f"   -> {loaded:,} filas cargadas en {elapsed:.1f}s")

            match = re.search(r'(\d+) Rows not loaded due to data errors', log_content)
            if match:
                errors = int(match.group(1))
                total_errors += errors
                if errors > 0:
                    log(f"   -> {errors:,} errores")
        except:
            log(f"   -> Error leyendo log")

        log(f"   -> Total acumulado: {total_loaded:,} filas")

    elapsed = time.time() - start_time
    log("")
    log("=" * 70)
    log("RESUMEN FINAL")
    log("=" * 70)
    log(f"  Total filas cargadas: {total_loaded:,}")
    log(f"  Total errores: {total_errors:,}")
    log(f"  Tiempo total: {elapsed:.1f} segundos ({elapsed/60:.1f} minutos)")
    log(f"  Velocidad: {total_loaded/elapsed:.0f} filas/segundo" if elapsed > 0 else "")

if __name__ == "__main__":
    main()
