#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Insertar los 8 registros faltantes de EVT_EVENT con correcciones
"""

import os
import csv
import sys
import oracledb
from datetime import datetime

csv.field_size_limit(10000000)

DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"

# PKs faltantes identificados
MISSING_PKS = [
    (4030000, 1233342),
    (4030000, 1233345),
    (4030000, 1233956),
    (4030000, 1233957),
    (4030000, 1233973),
    (4030000, 1234048),
    (4030000, 1234049),
    (4030000, 1234050),
]

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def get_column_order(cursor):
    """Obtener orden de columnas de la tabla"""
    cursor.execute("""
        SELECT column_name
        FROM user_tab_columns
        WHERE table_name = 'EVT_EVENT'
        ORDER BY column_id
    """)
    return [row[0] for row in cursor.fetchall()]

def clean_value(col_name, value, col_info):
    """Limpiar y convertir valor según tipo de columna"""
    if value is None or value == '':
        return None

    # Límites de longitud para VARCHAR2
    length_limits = {
        'EVENT_TYPE_CD': 8,
        'STAGE_REASON_CD': 16,
        'EVENT_STATUS_CD': 16,
        'EVENT_REASON_CD': 8,
        'SCHED_PRIORITY_CD': 8,
        'DATA_SOURCE_CD': 8,
        'EVENT_SDESC': 500,
        'EXT_KEY_SDESC': 80,
        'CONTACT_INFO_SDESC': 80,
        'EVENT_LDESC': 4000,
        'DOC_REF_SDESC': 80,
        'REVISION_USER': 30,
    }

    # Truncar si es necesario
    if col_name in length_limits:
        max_len = length_limits[col_name]
        if len(value) > max_len:
            log(f"    Truncando {col_name}: {len(value)} -> {max_len} chars")
            value = value[:max_len]

    # Columnas numéricas
    numeric_cols = ['EVENT_DB_ID', 'EVENT_ID', 'H_EVENT_DB_ID', 'H_EVENT_ID',
                    'NH_EVENT_DB_ID', 'NH_EVENT_ID', 'RSTAT_CD', 'CTRL_DB_ID',
                    'REVISION_DB_ID', 'HIST_BOOL', 'EDITOR_HR_DB_ID', 'EDITOR_HR_ID',
                    'DOC_REF_BOOL', 'SUB_EVENT_ORD', 'LOG_HR_DB_ID', 'LOG_HR_ID']

    if col_name in numeric_cols:
        try:
            return int(value)
        except (ValueError, TypeError):
            log(f"    {col_name}: valor inválido '{value[:30]}' -> NULL")
            return None

    # Columnas de fecha
    date_cols = ['ACTUAL_START_DT', 'EVENT_DT', 'SCHED_START_DT', 'SCHED_END_DT',
                 'CREATION_DT', 'REVISION_DT']

    if col_name in date_cols:
        try:
            if value and len(value) >= 19:
                return datetime.strptime(value[:19], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            return None

    # Columnas RAW (ALT_ID)
    if col_name == 'ALT_ID':
        try:
            if value:
                return bytes.fromhex(value.replace('-', ''))
        except ValueError:
            return None

    return value

def get_missing_records():
    """Obtener registros faltantes de CSVs"""
    csv_dir = r'd:\proyectos\py\oracle_recover\mxi_data'
    files = ['EVT_EVENT_1.csv', 'EVT_EVENT_2.csv', 'EVT_EVENT_3.csv']

    missing_pks_set = set(MISSING_PKS)
    found_records = {}

    for f in files:
        path = f'{csv_dir}/{f}'
        log(f"Buscando en {f}...")

        with open(path, 'r', encoding='utf-8', errors='replace') as file:
            reader = csv.DictReader(file, delimiter='|')
            for row in reader:
                try:
                    pk = (int(row['EVENT_DB_ID']), int(row['EVENT_ID']))
                    if pk in missing_pks_set:
                        found_records[pk] = row
                        log(f"  Encontrado: {pk}")
                except:
                    pass

    return found_records

def main():
    log("=" * 80)
    log("INSERCIÓN DE REGISTROS FALTANTES EN EVT_EVENT")
    log("=" * 80)

    # Conectar
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    # Obtener orden de columnas
    columns = get_column_order(cursor)
    log(f"Columnas en tabla: {len(columns)}")

    # Obtener registros faltantes
    log("\nBuscando registros en CSVs...")
    records = get_missing_records()
    log(f"Encontrados: {len(records)} de {len(MISSING_PKS)}")

    if not records:
        log("No se encontraron registros para insertar")
        conn.close()
        return

    # Preparar insert
    placeholders = ', '.join([f':{i+1}' for i in range(len(columns))])
    col_list = ', '.join([f'"{c}"' for c in columns])
    insert_sql = f'INSERT INTO EVT_EVENT ({col_list}) VALUES ({placeholders})'

    # Insertar cada registro
    inserted = 0
    failed = 0

    for pk, row in records.items():
        log(f"\nInsertando {pk}...")

        # Construir valores
        values = []
        for col in columns:
            val = row.get(col, None)
            clean_val = clean_value(col, val, None)
            values.append(clean_val)

        try:
            cursor.execute(insert_sql, values)
            conn.commit()
            inserted += 1
            log(f"  [OK] Insertado")
        except oracledb.Error as e:
            failed += 1
            error_msg = str(e.args[0].message) if e.args else str(e)
            log(f"  [ERROR] {error_msg[:100]}")

            # Intentar identificar el problema
            if 'ORA-01400' in error_msg:  # NULL en NOT NULL
                log(f"    Causa: Campo obligatorio es NULL")
            elif 'ORA-12899' in error_msg:  # Valor muy largo
                log(f"    Causa: Valor excede longitud de columna")
            elif 'ORA-02291' in error_msg:  # FK violation
                log(f"    Causa: Violación de FK (registro padre no existe)")

    # Resumen
    log("\n" + "=" * 80)
    log("RESUMEN")
    log("=" * 80)
    log(f"Insertados: {inserted}")
    log(f"Fallidos: {failed}")

    # Verificar conteo final
    cursor.execute("SELECT COUNT(*) FROM EVT_EVENT")
    final_count = cursor.fetchone()[0]
    log(f"Total en BD ahora: {final_count:,}")

    conn.close()

if __name__ == "__main__":
    main()
