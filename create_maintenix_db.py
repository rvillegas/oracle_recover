#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script para crear la base de datos MAINTENIX desde los archivos CSV
Genera scripts SQL para:
1. Crear usuario/esquema MAINTENIX
2. Crear todas las tablas
3. Crear indices
4. Crear claves primarias
5. Crear claves foraneas
"""

import pandas as pd
import os
from collections import defaultdict

# Directorios
NEW_MXI_DIR = "new_mxi"
OUTPUT_DIR = "sql/schema"

# Mapeo de tipos de datos Oracle
TYPE_MAPPING = {
    'VARCHAR2': 'VARCHAR2',
    'NUMBER': 'NUMBER',
    'DATE': 'DATE',
    'TIMESTAMP': 'TIMESTAMP',
    'CLOB': 'CLOB',
    'BLOB': 'BLOB',
    'RAW': 'RAW',
    'FLOAT': 'FLOAT',
    'CHAR': 'CHAR',
    'LONG': 'LONG',
    'NVARCHAR2': 'NVARCHAR2',
    'NCHAR': 'NCHAR',
    'TIMESTAMP(6)': 'TIMESTAMP(6)',
    'TIMESTAMP(6) WITH TIME ZONE': 'TIMESTAMP(6) WITH TIME ZONE',
    'INTERVAL DAY(2) TO SECOND(6)': 'INTERVAL DAY(2) TO SECOND(6)',
}

def ensure_output_dir():
    """Crear directorio de salida si no existe"""
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
    print(f"[OK] Directorio de salida: {OUTPUT_DIR}")

def load_tables_columns():
    """Cargar definicion de tablas y columnas"""
    csv_path = os.path.join(NEW_MXI_DIR, "maintenix_fields_table.csv")
    df = pd.read_csv(csv_path)
    print(f"[OK] Cargadas {len(df)} columnas de {csv_path}")
    return df

def load_indexes():
    """Cargar definicion de indices"""
    csv_path = os.path.join(NEW_MXI_DIR, "maintenix_indexes.csv")
    df = pd.read_csv(csv_path)
    print(f"[OK] Cargados {len(df)} registros de indices de {csv_path}")
    return df

def load_primary_keys():
    """Cargar definicion de claves primarias"""
    csv_path = os.path.join(NEW_MXI_DIR, "maintenix_primary_keys.csv")
    df = pd.read_csv(csv_path)
    print(f"[OK] Cargadas {len(df)} claves primarias de {csv_path}")
    return df

def load_foreign_keys():
    """Cargar definicion de claves foraneas"""
    csv_path = os.path.join(NEW_MXI_DIR, "maintenix_relations.csv")
    df = pd.read_csv(csv_path)
    print(f"[OK] Cargadas {len(df)} claves foraneas de {csv_path}")
    return df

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

    # Agregar NOT NULL si aplica
    nullable = row.get('NULLABLE', 'Y')
    if nullable == 'N':
        col_def += " NOT NULL"

    return f"    {col_name} {col_def}"

def generate_create_schema():
    """Generar script para crear el esquema/usuario MAINTENIX"""
    script = """-- ============================================================================
-- Script: 01_create_schema.sql
-- Descripcion: Crear usuario/esquema MAINTENIX
-- Ejecutar como: SYSDBA
-- ============================================================================

-- Verificar si el usuario existe y eliminarlo
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM dba_users WHERE username = 'MAINTENIX';
    IF v_count > 0 THEN
        EXECUTE IMMEDIATE 'DROP USER MAINTENIX CASCADE';
        DBMS_OUTPUT.PUT_LINE('Usuario MAINTENIX eliminado');
    END IF;
END;
/

-- Crear usuario MAINTENIX
CREATE USER MAINTENIX IDENTIFIED BY "Maintenix2024!"
    DEFAULT TABLESPACE USERS
    TEMPORARY TABLESPACE TEMP
    QUOTA UNLIMITED ON USERS;

-- Otorgar permisos
GRANT CONNECT, RESOURCE TO MAINTENIX;
GRANT CREATE SESSION TO MAINTENIX;
GRANT CREATE TABLE TO MAINTENIX;
GRANT CREATE VIEW TO MAINTENIX;
GRANT CREATE SEQUENCE TO MAINTENIX;
GRANT CREATE PROCEDURE TO MAINTENIX;
GRANT CREATE TRIGGER TO MAINTENIX;
GRANT CREATE TYPE TO MAINTENIX;
GRANT CREATE MATERIALIZED VIEW TO MAINTENIX;
GRANT CREATE SYNONYM TO MAINTENIX;
GRANT CREATE INDEX TO MAINTENIX;

-- Permisos adicionales para importacion de datos
GRANT READ, WRITE ON DIRECTORY DATA_PUMP_DIR TO MAINTENIX;

COMMIT;

PROMPT [OK] Usuario MAINTENIX creado exitosamente
"""

    output_path = os.path.join(OUTPUT_DIR, "01_create_schema.sql")
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(script)
    print(f"[OK] Generado: {output_path}")

def generate_create_tables(df_columns):
    """Generar script para crear todas las tablas"""
    # Agrupar columnas por tabla
    tables = df_columns.groupby('TABLE_NAME')

    script_lines = [
        "-- ============================================================================",
        "-- Script: 02_create_tables.sql",
        "-- Descripcion: Crear todas las tablas del esquema MAINTENIX",
        "-- Ejecutar como: MAINTENIX",
        f"-- Total de tablas: {len(tables)}",
        "-- ============================================================================",
        "",
        "SET DEFINE OFF;",
        ""
    ]

    table_count = 0
    for table_name, columns in tables:
        table_count += 1

        # Ordenar columnas por COLUMN_ID si existe
        if 'COLUMN_ID' in columns.columns:
            columns = columns.sort_values('COLUMN_ID')

        script_lines.append(f"-- Tabla {table_count}: {table_name}")
        script_lines.append(f"CREATE TABLE {table_name} (")

        col_defs = []
        for _, row in columns.iterrows():
            col_defs.append(get_column_definition(row))

        script_lines.append(",\n".join(col_defs))
        script_lines.append(");")
        script_lines.append("")

    script_lines.append(f"PROMPT [OK] {table_count} tablas creadas")
    script_lines.append("COMMIT;")

    output_path = os.path.join(OUTPUT_DIR, "02_create_tables.sql")
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(script_lines))
    print(f"[OK] Generado: {output_path} ({table_count} tablas)")

def generate_create_primary_keys(df_pks):
    """Generar script para crear claves primarias"""
    script_lines = [
        "-- ============================================================================",
        "-- Script: 03_create_primary_keys.sql",
        "-- Descripcion: Crear claves primarias",
        "-- Ejecutar como: MAINTENIX",
        "-- ============================================================================",
        "",
        "SET DEFINE OFF;",
        ""
    ]

    # Agrupar por tabla y nombre de PK
    pks = df_pks.groupby(['TABLA', 'NOMBRE_PK'])

    pk_count = 0
    for (table_name, pk_name), columns in pks:
        pk_count += 1

        # Ordenar por posicion
        columns = columns.sort_values('POSICION')
        col_list = ", ".join(columns['COLUMNA'].tolist())

        script_lines.append(f"-- PK {pk_count}: {table_name}")
        script_lines.append(f"ALTER TABLE {table_name} ADD CONSTRAINT {pk_name} PRIMARY KEY ({col_list});")
        script_lines.append("")

    script_lines.append(f"PROMPT [OK] {pk_count} claves primarias creadas")
    script_lines.append("COMMIT;")

    output_path = os.path.join(OUTPUT_DIR, "03_create_primary_keys.sql")
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(script_lines))
    print(f"[OK] Generado: {output_path} ({pk_count} PKs)")

def generate_create_indexes(df_indexes):
    """Generar script para crear indices"""
    script_lines = [
        "-- ============================================================================",
        "-- Script: 04_create_indexes.sql",
        "-- Descripcion: Crear indices",
        "-- Ejecutar como: MAINTENIX",
        "-- ============================================================================",
        "",
        "SET DEFINE OFF;",
        ""
    ]

    # Agrupar por tabla y nombre de indice
    indexes = df_indexes.groupby(['TABLA', 'NOMBRE_INDICE'])

    idx_count = 0
    for (table_name, idx_name), columns in indexes:
        idx_count += 1

        # Ordenar por orden de columna
        columns = columns.sort_values('ORDEN_COLUMNA')
        col_list = ", ".join(columns['COLUMNA'].tolist())

        # Verificar si es unico
        idx_type = columns['TIPO'].iloc[0] if 'TIPO' in columns.columns else 'NORMAL'
        unique_str = "UNIQUE " if idx_type == 'UNIQUE' else ""

        script_lines.append(f"-- Indice {idx_count}: {table_name}.{idx_name}")
        script_lines.append(f"CREATE {unique_str}INDEX {idx_name} ON {table_name} ({col_list});")
        script_lines.append("")

    script_lines.append(f"PROMPT [OK] {idx_count} indices creados")
    script_lines.append("COMMIT;")

    output_path = os.path.join(OUTPUT_DIR, "04_create_indexes.sql")
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(script_lines))
    print(f"[OK] Generado: {output_path} ({idx_count} indices)")

def generate_create_foreign_keys(df_fks):
    """Generar script para crear claves foraneas"""
    script_lines = [
        "-- ============================================================================",
        "-- Script: 05_create_foreign_keys.sql",
        "-- Descripcion: Crear claves foraneas",
        "-- Ejecutar como: MAINTENIX",
        "-- NOTA: Ejecutar DESPUES de cargar datos para evitar errores de integridad",
        "-- ============================================================================",
        "",
        "SET DEFINE OFF;",
        ""
    ]

    fk_count = 0
    for _, row in df_fks.iterrows():
        fk_count += 1

        table_name = row['TABLE_NAME']
        column_name = row['COLUMN_NAME']
        constraint_name = row['CONSTRAINT_NAME']
        ref_table = row['R_TABLE_NAME']
        ref_column = row.get('R_PK', column_name)  # Usar la misma columna si no se especifica

        script_lines.append(f"-- FK {fk_count}: {table_name}.{column_name} -> {ref_table}")
        script_lines.append(f"ALTER TABLE {table_name} ADD CONSTRAINT {constraint_name}")
        script_lines.append(f"    FOREIGN KEY ({column_name}) REFERENCES {ref_table}({ref_column});")
        script_lines.append("")

    script_lines.append(f"PROMPT [OK] {fk_count} claves foraneas creadas")
    script_lines.append("COMMIT;")

    output_path = os.path.join(OUTPUT_DIR, "05_create_foreign_keys.sql")
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(script_lines))
    print(f"[OK] Generado: {output_path} ({fk_count} FKs)")

def generate_master_script():
    """Generar script maestro que ejecuta todos los demas"""
    script = """-- ============================================================================
-- Script: 00_master_create_maintenix.sql
-- Descripcion: Script maestro para crear la base de datos MAINTENIX completa
-- ============================================================================

PROMPT ============================================
PROMPT CREACION DE BASE DE DATOS MAINTENIX
PROMPT ============================================
PROMPT

-- Paso 1: Crear esquema (ejecutar como SYSDBA)
PROMPT [1/5] Creando esquema MAINTENIX...
@01_create_schema.sql

-- Conectar como MAINTENIX para el resto
CONNECT MAINTENIX/Maintenix2024!@localhost:1521/MXI_VIVA

-- Paso 2: Crear tablas
PROMPT [2/5] Creando tablas...
@02_create_tables.sql

-- Paso 3: Crear claves primarias
PROMPT [3/5] Creando claves primarias...
@03_create_primary_keys.sql

-- Paso 4: Crear indices
PROMPT [4/5] Creando indices...
@04_create_indexes.sql

-- Paso 5: Crear claves foraneas (despues de cargar datos)
-- PROMPT [5/5] Creando claves foraneas...
-- @05_create_foreign_keys.sql

PROMPT ============================================
PROMPT CREACION COMPLETADA
PROMPT ============================================
PROMPT
PROMPT NOTA: Las claves foraneas se crearan DESPUES de cargar los datos.
PROMPT Ejecute: @05_create_foreign_keys.sql cuando los datos esten cargados.
"""

    output_path = os.path.join(OUTPUT_DIR, "00_master_create_maintenix.sql")
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(script)
    print(f"[OK] Generado: {output_path}")

def main():
    print("=" * 70)
    print("GENERADOR DE SCRIPTS PARA BASE DE DATOS MAINTENIX")
    print("=" * 70)
    print()

    # Crear directorio de salida
    ensure_output_dir()
    print()

    # Cargar datos de los CSV
    print("Cargando archivos CSV...")
    df_columns = load_tables_columns()
    df_indexes = load_indexes()
    df_pks = load_primary_keys()
    df_fks = load_foreign_keys()
    print()

    # Generar scripts
    print("Generando scripts SQL...")
    generate_create_schema()
    generate_create_tables(df_columns)
    generate_create_primary_keys(df_pks)
    generate_create_indexes(df_indexes)
    generate_create_foreign_keys(df_fks)
    generate_master_script()
    print()

    # Resumen
    print("=" * 70)
    print("RESUMEN")
    print("=" * 70)
    print(f"  Tablas:           {df_columns['TABLE_NAME'].nunique()}")
    print(f"  Columnas:         {len(df_columns)}")
    print(f"  Indices:          {df_indexes.groupby(['TABLA', 'NOMBRE_INDICE']).ngroups}")
    print(f"  Claves Primarias: {df_pks.groupby(['TABLA', 'NOMBRE_PK']).ngroups}")
    print(f"  Claves Foraneas:  {len(df_fks)}")
    print()
    print(f"Scripts generados en: {OUTPUT_DIR}/")
    print()
    print("ORDEN DE EJECUCION:")
    print("  1. 01_create_schema.sql     (como SYSDBA)")
    print("  2. 02_create_tables.sql     (como MAINTENIX)")
    print("  3. 03_create_primary_keys.sql")
    print("  4. 04_create_indexes.sql")
    print("  5. [Cargar datos]")
    print("  6. 05_create_foreign_keys.sql")
    print()

if __name__ == "__main__":
    main()
