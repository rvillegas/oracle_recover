#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script para ejecutar la creacion de tablas en MAINTENIX
"""

import oracledb
import pandas as pd
import os
import time
from datetime import datetime

# Configuracion
DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"
NEW_MXI_DIR = "new_mxi"

# Mapeo de tipos de datos Oracle
def get_column_definition(row):
    """Generar definicion de columna SQL"""
    col_name = row['COLUMN_NAME']
    data_type = str(row['DATA_TYPE']).upper().strip()

    # Manejar tipos especiales
    if 'TIMESTAMP' in data_type:
        if 'TIME ZONE' in data_type:
            col_def = 'TIMESTAMP(6) WITH TIME ZONE'
        else:
            col_def = 'TIMESTAMP(6)'
    elif 'INTERVAL' in data_type:
        col_def = data_type
    elif data_type in ('VARCHAR2', 'NVARCHAR2', 'CHAR', 'NCHAR', 'RAW'):
        length = row.get('DATA_LENGTH', 255)
        if pd.isna(length) or length == 0:
            length = 255
        col_def = f"{data_type}({int(length)})"
    elif data_type == 'NUMBER':
        precision = row.get('DATA_PRECISION')
        scale = row.get('DATA_SCALE')
        if pd.notna(precision) and precision > 0:
            if pd.notna(scale) and scale > 0:
                col_def = f"NUMBER({int(precision)},{int(scale)})"
            else:
                col_def = f"NUMBER({int(precision)})"
        else:
            col_def = "NUMBER"
    elif data_type == 'FLOAT':
        precision = row.get('DATA_PRECISION')
        if pd.notna(precision) and precision > 0:
            col_def = f"FLOAT({int(precision)})"
        else:
            col_def = "FLOAT"
    else:
        col_def = data_type

    return f"{col_name} {col_def}"

def create_tables():
    """Crear todas las tablas"""
    print("=" * 70)
    print("CREACION DE TABLAS - MAINTENIX")
    print("=" * 70)
    print()

    # Cargar CSV
    csv_path = os.path.join(NEW_MXI_DIR, "maintenix_fields_table.csv")
    df = pd.read_csv(csv_path)
    print(f"[OK] Cargadas {len(df)} columnas de {csv_path}")

    # Conectar
    print(f"Conectando a {DB_DSN} como {DB_USER}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()
    print("[OK] Conectado")
    print()

    # Agrupar por tabla
    tables = df.groupby('TABLE_NAME')
    total_tables = len(tables)
    print(f"Total de tablas a crear: {total_tables}")
    print()

    created = 0
    errors = []
    start_time = time.time()

    for table_name, columns in tables:
        # Ordenar columnas
        if 'COLUMN_ID' in columns.columns:
            columns = columns.sort_values('COLUMN_ID')

        # Construir CREATE TABLE
        col_defs = []
        for _, row in columns.iterrows():
            col_defs.append(get_column_definition(row))

        sql = f"CREATE TABLE {table_name} (\n    " + ",\n    ".join(col_defs) + "\n)"

        try:
            cursor.execute(sql)
            created += 1
            if created % 100 == 0:
                print(f"  [{created}/{total_tables}] tablas creadas...")
        except Exception as e:
            error_msg = str(e).split('\n')[0]
            errors.append((table_name, error_msg))

    conn.commit()
    elapsed = time.time() - start_time

    print()
    print("=" * 70)
    print("RESULTADO")
    print("=" * 70)
    print(f"  Tablas creadas: {created}/{total_tables}")
    print(f"  Errores: {len(errors)}")
    print(f"  Tiempo: {elapsed:.2f} segundos")

    if errors:
        print()
        print("Errores encontrados:")
        for table, err in errors[:20]:
            print(f"  - {table}: {err}")
        if len(errors) > 20:
            print(f"  ... y {len(errors) - 20} errores mas")

    conn.close()
    return created, errors

def create_primary_keys():
    """Crear claves primarias"""
    print()
    print("=" * 70)
    print("CREACION DE CLAVES PRIMARIAS")
    print("=" * 70)
    print()

    # Cargar CSV
    csv_path = os.path.join(NEW_MXI_DIR, "maintenix_primary_keys.csv")
    df = pd.read_csv(csv_path)
    print(f"[OK] Cargadas {len(df)} registros de {csv_path}")

    # Conectar
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    # Agrupar por tabla y PK
    pks = df.groupby(['TABLA', 'NOMBRE_PK'])
    total_pks = len(pks)
    print(f"Total de PKs a crear: {total_pks}")
    print()

    created = 0
    errors = []

    for (table_name, pk_name), columns in pks:
        columns = columns.sort_values('POSICION')
        col_list = ", ".join(columns['COLUMNA'].tolist())

        sql = f"ALTER TABLE {table_name} ADD CONSTRAINT {pk_name} PRIMARY KEY ({col_list})"

        try:
            cursor.execute(sql)
            created += 1
            if created % 100 == 0:
                print(f"  [{created}/{total_pks}] PKs creadas...")
        except Exception as e:
            error_msg = str(e).split('\n')[0]
            errors.append((table_name, pk_name, error_msg))

    conn.commit()

    print()
    print(f"  PKs creadas: {created}/{total_pks}")
    print(f"  Errores: {len(errors)}")

    if errors:
        print()
        print("Errores encontrados:")
        for table, pk, err in errors[:20]:
            print(f"  - {table}.{pk}: {err}")

    conn.close()
    return created, errors

def create_indexes():
    """Crear indices"""
    print()
    print("=" * 70)
    print("CREACION DE INDICES")
    print("=" * 70)
    print()

    # Cargar CSV
    csv_path = os.path.join(NEW_MXI_DIR, "maintenix_indexes.csv")
    df = pd.read_csv(csv_path)
    print(f"[OK] Cargados {len(df)} registros de {csv_path}")

    # Conectar
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    # Agrupar por tabla e indice
    indexes = df.groupby(['TABLA', 'NOMBRE_INDICE'])
    total_idx = len(indexes)
    print(f"Total de indices a crear: {total_idx}")
    print()

    created = 0
    skipped = 0
    errors = []

    for (table_name, idx_name), columns in indexes:
        # Saltar indices PK (ya creados con las PKs)
        if idx_name.upper().startswith('PK_'):
            skipped += 1
            continue

        columns = columns.sort_values('ORDEN_COLUMNA')
        col_list = ", ".join(columns['COLUMNA'].tolist())

        idx_type = columns['TIPO'].iloc[0] if 'TIPO' in columns.columns else 'NORMAL'
        unique_str = "UNIQUE " if str(idx_type).upper() == 'UNIQUE' else ""

        sql = f"CREATE {unique_str}INDEX {idx_name} ON {table_name} ({col_list})"

        try:
            cursor.execute(sql)
            created += 1
            if created % 200 == 0:
                print(f"  [{created}] indices creados...")
        except Exception as e:
            error_msg = str(e).split('\n')[0]
            if 'ORA-01408' not in error_msg and 'ORA-00955' not in error_msg:
                errors.append((table_name, idx_name, error_msg))

    conn.commit()

    print()
    print(f"  Indices creados: {created}")
    print(f"  Saltados (PK): {skipped}")
    print(f"  Errores: {len(errors)}")

    if errors and len(errors) <= 20:
        print()
        print("Errores encontrados:")
        for table, idx, err in errors:
            print(f"  - {table}.{idx}: {err}")

    conn.close()
    return created, errors

def main():
    print()
    print("=" * 70)
    print("CREACION DE BASE DE DATOS MAINTENIX")
    print(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print()

    # Paso 1: Crear tablas
    tables_created, table_errors = create_tables()

    # Paso 2: Crear PKs
    pks_created, pk_errors = create_primary_keys()

    # Paso 3: Crear indices
    idx_created, idx_errors = create_indexes()

    # Resumen final
    print()
    print("=" * 70)
    print("RESUMEN FINAL")
    print("=" * 70)
    print(f"  Tablas creadas:  {tables_created} (errores: {len(table_errors)})")
    print(f"  PKs creadas:     {pks_created} (errores: {len(pk_errors)})")
    print(f"  Indices creados: {idx_created} (errores: {len(idx_errors)})")
    print()
    print("SIGUIENTE PASO: Cargar datos desde mxi_data/")
    print()

if __name__ == "__main__":
    main()
