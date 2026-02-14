#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Carga EVT_STAGE desde los 21 archivos CSV usando Python + oracledb
Evita el error SQL*Loader-951 de SQL recursivo
"""

import oracledb
import pandas as pd
import glob
import time
from datetime import datetime

# Configuracion
DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"
BATCH_SIZE = 5000

def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)

def convert_timestamp(val):
    """Convertir valor a timestamp"""
    if pd.isna(val) or val == '' or val is None:
        return None
    try:
        return pd.to_datetime(val).to_pydatetime()
    except:
        return None

def convert_number(val):
    """Convertir valor a numero"""
    if pd.isna(val) or val == '' or val is None:
        return None
    try:
        return int(float(val))
    except:
        return None

def convert_raw(val):
    """Convertir ALT_ID (RAW)"""
    if pd.isna(val) or val == '' or val is None:
        return None
    try:
        # Si es hex string, convertir a bytes
        if isinstance(val, str):
            return bytes.fromhex(val.replace('-', ''))
        return val
    except:
        return None

def main():
    log("=" * 70)
    log("CARGA DE EVT_STAGE")
    log("=" * 70)

    # Conectar
    log(f"Conectando a {DB_DSN}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()
    cursor.arraysize = BATCH_SIZE
    log("[OK] Conectado")

    # Verificar filas actuales
    cursor.execute("SELECT COUNT(*) FROM EVT_STAGE")
    initial_count = cursor.fetchone()[0]
    log(f"Filas actuales en EVT_STAGE: {initial_count:,}")

    # Obtener archivos CSV ordenados correctamente
    csv_files = sorted(glob.glob("mxi_data/EVT_STAGE_*.csv"),
                       key=lambda x: int(x.split('_')[-1].replace('.csv', '')))

    log(f"Archivos CSV encontrados: {len(csv_files)}")

    # SQL de insercion
    sql = """
        INSERT INTO EVT_STAGE (
            EVENT_DB_ID, EVENT_ID, STAGE_ID, EVENT_STATUS_DB_ID, EVENT_STATUS_CD,
            STAGE_REASON_DB_ID, STAGE_REASON_CD, STAGE_EVENT_DB_ID, STAGE_EVENT_ID,
            HR_DB_ID, HR_ID, STAGE_DT, STAGE_GDT, STAGE_NOTE, SYSTEM_BOOL,
            RSTAT_CD, CREATION_DT, REVISION_DT, REVISION_DB_ID, REVISION_USER, ALT_ID
        ) VALUES (
            :1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13, :14, :15,
            :16, :17, :18, :19, :20, :21
        )
    """

    total_inserted = 0
    total_errors = 0
    start_time = time.time()

    for file_idx, csv_file in enumerate(csv_files):
        file_start = time.time()
        log(f"\n[{file_idx+1}/{len(csv_files)}] Procesando: {csv_file}")

        try:
            # Leer CSV en chunks
            chunk_size = 100000
            file_rows = 0
            file_errors = 0

            for chunk in pd.read_csv(csv_file, sep='|', chunksize=chunk_size,
                                     low_memory=False, on_bad_lines='skip', dtype=str):
                # Normalizar nombres de columnas
                chunk.columns = [c.upper().strip() for c in chunk.columns]

                # Preparar todos los datos del chunk
                all_records = []
                for _, row in chunk.iterrows():
                    try:
                        record = (
                            convert_number(row.get('EVENT_DB_ID')),
                            convert_number(row.get('EVENT_ID')),
                            convert_number(row.get('STAGE_ID')),
                            convert_number(row.get('EVENT_STATUS_DB_ID')),
                            str(row.get('EVENT_STATUS_CD', ''))[:16] if pd.notna(row.get('EVENT_STATUS_CD')) else None,
                            convert_number(row.get('STAGE_REASON_DB_ID')),
                            str(row.get('STAGE_REASON_CD', ''))[:16] if pd.notna(row.get('STAGE_REASON_CD')) else None,
                            convert_number(row.get('STAGE_EVENT_DB_ID')),
                            convert_number(row.get('STAGE_EVENT_ID')),
                            convert_number(row.get('HR_DB_ID')),
                            convert_number(row.get('HR_ID')),
                            convert_timestamp(row.get('STAGE_DT')),
                            convert_timestamp(row.get('STAGE_GDT')),
                            str(row.get('STAGE_NOTE', ''))[:4000] if pd.notna(row.get('STAGE_NOTE')) else None,
                            convert_number(row.get('SYSTEM_BOOL')),
                            convert_number(row.get('RSTAT_CD')),
                            convert_timestamp(row.get('CREATION_DT')),
                            convert_timestamp(row.get('REVISION_DT')),
                            convert_number(row.get('REVISION_DB_ID')),
                            str(row.get('REVISION_USER', ''))[:30] if pd.notna(row.get('REVISION_USER')) else None,
                            convert_raw(row.get('ALT_ID'))
                        )
                        all_records.append(record)
                    except Exception as e:
                        file_errors += 1
                        continue

                # Insertar en batches de BATCH_SIZE
                for i in range(0, len(all_records), BATCH_SIZE):
                    batch = all_records[i:i+BATCH_SIZE]
                    try:
                        cursor.executemany(sql, batch)
                        file_rows += len(batch)
                    except oracledb.Error as e:
                        # Fallback uno por uno
                        for rec in batch:
                            try:
                                cursor.execute(sql, rec)
                                file_rows += 1
                            except:
                                file_errors += 1

                conn.commit()

                # Mostrar progreso
                log(f"     ... {file_rows:,} filas procesadas del archivo")

            total_inserted += file_rows
            total_errors += file_errors
            elapsed = time.time() - file_start
            rate = file_rows / elapsed if elapsed > 0 else 0

            log(f"  -> {file_rows:,} filas insertadas ({file_errors} errores) en {elapsed:.1f}s ({rate:.0f}/s)")
            log(f"  -> Total acumulado: {total_inserted:,} filas")

        except Exception as e:
            log(f"  ERROR en archivo: {str(e)[:100]}")

    # Resumen final
    elapsed = time.time() - start_time
    cursor.execute("SELECT COUNT(*) FROM EVT_STAGE")
    final_count = cursor.fetchone()[0]

    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  Filas iniciales: {initial_count:,}")
    log(f"  Filas insertadas: {total_inserted:,}")
    log(f"  Filas con error: {total_errors:,}")
    log(f"  Filas finales: {final_count:,}")
    log(f"  Tiempo total: {elapsed:.1f} segundos")
    log(f"  Velocidad: {total_inserted/elapsed:.0f} filas/segundo" if elapsed > 0 else "")

    conn.close()

if __name__ == "__main__":
    main()
