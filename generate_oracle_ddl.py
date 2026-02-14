#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script para generar DDL de Oracle 19c desde archivos CSV
Archivos de entrada:
- mxi_tables_fields.csv: Definición de columnas
- mxi_tables_relations.csv: Foreign Keys y relaciones

Genera:
1. CREATE TABLE statements
2. PRIMARY KEY constraints (inferidas)
3. FOREIGN KEY constraints
4. SEQUENCES para columnas _ID
5. INDICES para mejorar rendimiento
"""

import csv
import os
from collections import defaultdict, OrderedDict
from typing import Dict, List, Set, Tuple


class OracleDDLGenerator:
    """Generador de scripts DDL para Oracle 19c"""

    def __init__(self, fields_csv: str, relations_csv: str):
        self.fields_csv = fields_csv
        self.relations_csv = relations_csv

        # Estructuras de datos
        self.tables = OrderedDict()  # {table_name: [columns]}
        self.columns_info = {}  # {table.column: {type, length, precision, scale, nullable}}
        self.foreign_keys = defaultdict(list)  # {table_name: [FK_info]}
        self.primary_keys = {}  # {table_name: [columns]}
        self.sequences_needed = set()  # Columnas que necesitan secuencias

        # Configuración
        self.schema_name = "MXI_PDB2"

    def load_data(self):
        """Carga los datos desde los archivos CSV"""
        print("Cargando datos desde CSV...")
        self._load_fields()
        self._load_relations()
        self._infer_primary_keys()
        print(f"  - Tablas cargadas: {len(self.tables)}")
        print(f"  - Foreign Keys: {sum(len(v) for v in self.foreign_keys.values())}")
        print(f"  - Primary Keys inferidas: {len(self.primary_keys)}")

    def _load_fields(self):
        """Carga la definición de campos"""
        with open(self.fields_csv, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                table_name = row['TABLE_NAME']
                column_name = row['COLUMN_NAME']

                # Inicializar tabla si no existe
                if table_name not in self.tables:
                    self.tables[table_name] = []

                # Agregar columna
                self.tables[table_name].append(column_name)

                # Guardar info de la columna
                key = f"{table_name}.{column_name}"
                self.columns_info[key] = {
                    'data_type': row['DATA_TYPE'],
                    'data_length': row['DATA_LENGTH'],
                    'data_precision': row['DATA_PRECISION'],
                    'data_scale': row['DATA_SCALE'],
                    'nullable': row['NULLABLE']
                }

                # Identificar columnas que podrían necesitar secuencias
                if column_name.endswith('_ID') and row['DATA_TYPE'] == 'NUMBER':
                    self.sequences_needed.add(f"{table_name}.{column_name}")

    def _load_relations(self):
        """Carga las relaciones (Foreign Keys)"""
        # Agrupar por constraint para manejar FKs compuestas
        fk_groups = defaultdict(lambda: {
            'table': '',
            'columns': [],
            'ref_table': '',
            'ref_pk': '',
            'constraint_name': ''
        })

        with open(self.relations_csv, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                constraint = row['CONSTRAINT_NAME']
                fk_groups[constraint]['table'] = row['TABLE_NAME']
                fk_groups[constraint]['columns'].append(row['COLUMN_NAME'])
                fk_groups[constraint]['ref_table'] = row['R_TABLE_NAME']
                fk_groups[constraint]['ref_pk'] = row['R_PK']
                fk_groups[constraint]['constraint_name'] = constraint

        # Convertir a estructura final
        for constraint, info in fk_groups.items():
            self.foreign_keys[info['table']].append(info)

    def _infer_primary_keys(self):
        """Infiere las Primary Keys basándose en:
        1. Análisis de FK que apuntan a esta tabla (más confiable)
        2. Patrón de nomenclatura: primeras columnas que terminan en _ID/_DB_ID y son NOT NULL
        3. Columnas llamadas simplemente 'ID'
        4. Primeras columnas NOT NULL como último recurso
        """
        # Primero, obtener columnas PK desde las referencias FK
        # Mapeo: tabla -> {pk_name: [columnas]}
        referenced_pk_columns = defaultdict(lambda: defaultdict(list))

        for table_name, table_fks in self.foreign_keys.items():
            for fk_info in table_fks:
                ref_table = fk_info['ref_table']
                ref_pk_name = fk_info['ref_pk']
                fk_columns = fk_info['columns']

                # Las columnas FK corresponden a las PK de la tabla referenciada
                # Guardamos por nombre de PK para agrupar
                if ref_pk_name:
                    referenced_pk_columns[ref_table][ref_pk_name] = fk_columns

        # Inferir PK para cada tabla
        for table_name, columns in self.tables.items():
            pk_candidates = []

            # Estrategia 1: Si esta tabla es referenciada, usar esas columnas
            if table_name in referenced_pk_columns:
                # Obtener el conjunto de PKs más común
                pk_sets = list(referenced_pk_columns[table_name].values())
                if pk_sets:
                    # Usar el primer conjunto de PKs encontrado
                    pk_candidates = pk_sets[0]

            # Estrategia 2: Buscar columna llamada simplemente 'ID' (muy común)
            if not pk_candidates:
                for col in columns[:5]:  # Revisar primeras columnas
                    if col == 'ID' or col.endswith('_ID'):
                        key = f"{table_name}.{col}"
                        col_info = self.columns_info[key]
                        if col_info['nullable'] == 'N':
                            pk_candidates.append(col)
                            # Para PKs simples, solo una columna ID
                            if col == 'ID':
                                break
                            # Para PKs compuestas, limitar a columnas consecutivas _ID
                            if len(pk_candidates) >= 3:
                                break

            # Estrategia 3: Buscar patrón tabla_ID o TABLA_DB_ID + TABLA_ID
            if not pk_candidates:
                # Buscar patrón común: XXX_DB_ID, XXX_ID
                for col in columns[:5]:
                    if col.endswith('_DB_ID') or col.endswith('_ID'):
                        key = f"{table_name}.{col}"
                        col_info = self.columns_info[key]
                        if col_info['nullable'] == 'N':
                            pk_candidates.append(col)
                            if len(pk_candidates) >= 2:  # Máximo 2 para este caso
                                break

            # Estrategia 4: Primeras columnas NOT NULL (último recurso)
            if not pk_candidates:
                for col in columns[:3]:  # Solo primeras 3 columnas
                    key = f"{table_name}.{col}"
                    if self.columns_info[key]['nullable'] == 'N':
                        pk_candidates.append(col)
                        if len(pk_candidates) >= 1:  # Una columna suficiente
                            break

            # Estrategia 5: Si todo falla, usar primera columna
            if not pk_candidates and columns:
                pk_candidates = [columns[0]]

            if pk_candidates:
                self.primary_keys[table_name] = pk_candidates

    def get_column_definition(self, table_name: str, column_name: str) -> str:
        """Genera la definición SQL de una columna"""
        key = f"{table_name}.{column_name}"
        info = self.columns_info[key]

        data_type = info['data_type']
        nullable = info['nullable']

        # Construir tipo de dato con precisión/longitud
        if data_type in ['NUMBER']:
            if info['data_precision'] and info['data_precision'] != '':
                if info['data_scale'] and info['data_scale'] != '' and info['data_scale'] != '0':
                    type_def = f"NUMBER({info['data_precision']},{info['data_scale']})"
                else:
                    type_def = f"NUMBER({info['data_precision']})"
            else:
                type_def = "NUMBER"
        elif data_type in ['VARCHAR2', 'CHAR', 'NVARCHAR2', 'NCHAR']:
            type_def = f"{data_type}({info['data_length']})"
        elif data_type in ['RAW']:
            type_def = f"RAW({info['data_length']})"
        elif 'TIMESTAMP' in data_type:
            # TIMESTAMP(6), TIMESTAMP(6) WITH TIME ZONE, etc.
            type_def = data_type
        else:
            # DATE, CLOB, BLOB, etc.
            type_def = data_type

        # NULL/NOT NULL
        null_constraint = "NOT NULL" if nullable == 'N' else "NULL"

        return f"{column_name:40s} {type_def:25s} {null_constraint}"

    def generate_tables_sql(self, output_file: str):
        """Genera el script SQL para crear las tablas"""
        print(f"\nGenerando CREATE TABLE statements en {output_file}...")

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("-- ============================================================================\n")
            f.write("-- Oracle 19c Database Schema - CREATE TABLES\n")
            f.write("-- Generado automáticamente desde archivos CSV\n")
            f.write("-- ============================================================================\n\n")
            f.write("-- Configurar esquema\n")
            f.write(f"-- ALTER SESSION SET CURRENT_SCHEMA = {self.schema_name};\n\n")

            for table_name, columns in self.tables.items():
                f.write(f"\n-- Tabla: {table_name}\n")
                f.write(f"CREATE TABLE {table_name} (\n")

                # Columnas
                column_defs = []
                for col in columns:
                    col_def = "    " + self.get_column_definition(table_name, col)
                    column_defs.append(col_def)

                f.write(",\n".join(column_defs))
                f.write("\n);\n")

            f.write(f"\n-- Total de tablas creadas: {len(self.tables)}\n")

        print(f"  OK - Generadas {len(self.tables)} tablas")

    def generate_primary_keys_sql(self, output_file: str):
        """Genera el script SQL para las Primary Keys"""
        print(f"\nGenerando PRIMARY KEY constraints en {output_file}...")

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("-- ============================================================================\n")
            f.write("-- Oracle 19c Database Schema - PRIMARY KEYS\n")
            f.write("-- Primary Keys inferidas basadas en análisis de columnas\n")
            f.write("-- ============================================================================\n\n")

            for table_name, pk_columns in sorted(self.primary_keys.items()):
                pk_name = f"PK_{table_name}"
                columns_str = ", ".join(pk_columns)

                f.write(f"-- PK para {table_name}\n")
                f.write(f"ALTER TABLE {table_name}\n")
                f.write(f"    ADD CONSTRAINT {pk_name}\n")
                f.write(f"    PRIMARY KEY ({columns_str});\n\n")

            f.write(f"-- Total de Primary Keys creadas: {len(self.primary_keys)}\n")

        print(f"  OK - Generadas {len(self.primary_keys)} Primary Keys")

    def generate_foreign_keys_sql(self, output_file: str):
        """Genera el script SQL para las Foreign Keys"""
        print(f"\nGenerando FOREIGN KEY constraints en {output_file}...")

        total_fks = 0
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("-- ============================================================================\n")
            f.write("-- Oracle 19c Database Schema - FOREIGN KEYS\n")
            f.write("-- Relaciones entre tablas\n")
            f.write("-- ============================================================================\n\n")

            for table_name in sorted(self.foreign_keys.keys()):
                fks = self.foreign_keys[table_name]

                f.write(f"\n-- Foreign Keys para {table_name}\n")

                for fk_info in fks:
                    fk_name = fk_info['constraint_name']
                    columns_str = ", ".join(fk_info['columns'])
                    ref_table = fk_info['ref_table']

                    # Inferir columnas referenciadas (normalmente las PK de la tabla ref)
                    if ref_table in self.primary_keys:
                        ref_columns = self.primary_keys[ref_table]
                        # Ajustar si la FK tiene más/menos columnas que la PK
                        if len(fk_info['columns']) == len(ref_columns):
                            ref_columns_str = ", ".join(ref_columns)
                        else:
                            # Usar mismos nombres de columnas si no coinciden
                            ref_columns_str = columns_str
                    else:
                        ref_columns_str = columns_str

                    f.write(f"ALTER TABLE {table_name}\n")
                    f.write(f"    ADD CONSTRAINT {fk_name}\n")
                    f.write(f"    FOREIGN KEY ({columns_str})\n")
                    f.write(f"    REFERENCES {ref_table}({ref_columns_str});\n\n")

                    total_fks += 1

            f.write(f"-- Total de Foreign Keys creadas: {total_fks}\n")

        print(f"  OK - Generadas {total_fks} Foreign Keys")

    def generate_sequences_sql(self, output_file: str):
        """Genera secuencias para columnas _ID"""
        print(f"\nGenerando SEQUENCES en {output_file}...")

        # Agrupar por tabla
        sequences_by_table = defaultdict(list)
        for col_key in sorted(self.sequences_needed):
            table, column = col_key.split('.')
            sequences_by_table[table].append(column)

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("-- ============================================================================\n")
            f.write("-- Oracle 19c Database Schema - SEQUENCES\n")
            f.write("-- Secuencias para generación automática de IDs\n")
            f.write("-- ============================================================================\n\n")

            seq_count = 0
            for table_name in sorted(sequences_by_table.keys()):
                columns = sequences_by_table[table_name]

                f.write(f"\n-- Sequences para {table_name}\n")

                for col in columns:
                    seq_name = f"SEQ_{table_name}_{col}"

                    # Limitar nombre a 30 caracteres (límite Oracle)
                    if len(seq_name) > 30:
                        # Abreviar nombre de tabla si es muy largo
                        table_abbrev = ''.join([word[0] for word in table_name.split('_')])
                        seq_name = f"SEQ_{table_abbrev}_{col}"
                        if len(seq_name) > 30:
                            seq_name = seq_name[:30]

                    f.write(f"CREATE SEQUENCE {seq_name}\n")
                    f.write(f"    START WITH 1\n")
                    f.write(f"    INCREMENT BY 1\n")
                    f.write(f"    NOMAXVALUE\n")
                    f.write(f"    NOCYCLE\n")
                    f.write(f"    CACHE 20;\n\n")

                    seq_count += 1

            f.write(f"-- Total de secuencias creadas: {seq_count}\n")

        print(f"  OK - Generadas {seq_count} secuencias")

    def generate_indexes_sql(self, output_file: str):
        """Genera índices basados en Foreign Keys"""
        print(f"\nGenerando INDEXES en {output_file}...")

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("-- ============================================================================\n")
            f.write("-- Oracle 19c Database Schema - INDEXES\n")
            f.write("-- Índices para mejorar rendimiento de Foreign Keys\n")
            f.write("-- ============================================================================\n\n")

            idx_count = 0
            for table_name in sorted(self.foreign_keys.keys()):
                fks = self.foreign_keys[table_name]

                f.write(f"\n-- Índices para {table_name}\n")

                for fk_info in fks:
                    columns = fk_info['columns']
                    columns_str = ", ".join(columns)

                    # Nombre del índice basado en constraint
                    idx_name = f"IDX_{fk_info['constraint_name']}"
                    if idx_name.startswith('IDX_FK_'):
                        idx_name = idx_name.replace('IDX_FK_', 'IX_')

                    # Limitar a 30 caracteres
                    if len(idx_name) > 30:
                        idx_name = idx_name[:30]

                    f.write(f"CREATE INDEX {idx_name}\n")
                    f.write(f"    ON {table_name}({columns_str});\n\n")

                    idx_count += 1

            f.write(f"-- Total de indices creados: {idx_count}\n")

        print(f"  OK - Generados {idx_count} indices")

    def generate_master_script(self, output_file: str):
        """Genera script maestro que ejecuta todo en orden"""
        print(f"\nGenerando script maestro en {output_file}...")

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("-- ============================================================================\n")
            f.write("-- Oracle 19c Database Schema - MASTER SCRIPT\n")
            f.write("-- Script maestro para crear la base de datos completa\n")
            f.write("-- ============================================================================\n\n")
            f.write("-- Configurar ambiente\n")
            f.write("SET ECHO ON\n")
            f.write("SET FEEDBACK ON\n")
            f.write("SET TIMING ON\n")
            f.write("WHENEVER SQLERROR CONTINUE\n\n")
            f.write(f"-- Configurar esquema\n")
            f.write(f"ALTER SESSION SET CURRENT_SCHEMA = {self.schema_name};\n\n")
            f.write("SPOOL create_database.log\n\n")

            f.write("-- ============================================================================\n")
            f.write("-- PASO 1: Crear Secuencias\n")
            f.write("-- ============================================================================\n")
            f.write("PROMPT *** Creando secuencias...\n")
            f.write("@@04_create_sequences.sql\n\n")

            f.write("-- ============================================================================\n")
            f.write("-- PASO 2: Crear Tablas\n")
            f.write("-- ============================================================================\n")
            f.write("PROMPT *** Creando tablas...\n")
            f.write("@@01_create_tables.sql\n\n")

            f.write("-- ============================================================================\n")
            f.write("-- PASO 3: Crear Primary Keys\n")
            f.write("-- ============================================================================\n")
            f.write("PROMPT *** Creando Primary Keys...\n")
            f.write("@@02_create_primary_keys.sql\n\n")

            f.write("-- ============================================================================\n")
            f.write("-- PASO 4: Crear Foreign Keys\n")
            f.write("-- ============================================================================\n")
            f.write("PROMPT *** Creando Foreign Keys...\n")
            f.write("@@03_create_foreign_keys.sql\n\n")

            f.write("-- ============================================================================\n")
            f.write("-- PASO 5: Crear Índices\n")
            f.write("-- ============================================================================\n")
            f.write("PROMPT *** Creando índices...\n")
            f.write("@@05_create_indexes.sql\n\n")

            f.write("SPOOL OFF\n\n")
            f.write("PROMPT\n")
            f.write("PROMPT *** Creacion de base de datos completada!\n")
            f.write("PROMPT *** Revise el archivo create_database.log para detalles\n")

        print(f"  OK - Script maestro generado")

    def generate_all(self, output_dir: str = "."):
        """Genera todos los scripts SQL"""
        print("\n" + "="*80)
        print("GENERADOR DE SCRIPTS DDL PARA ORACLE 19c")
        print("="*80)

        self.load_data()

        # Crear directorio de salida si no existe
        os.makedirs(output_dir, exist_ok=True)

        # Generar cada script
        self.generate_sequences_sql(os.path.join(output_dir, "04_create_sequences.sql"))
        self.generate_tables_sql(os.path.join(output_dir, "01_create_tables.sql"))
        self.generate_primary_keys_sql(os.path.join(output_dir, "02_create_primary_keys.sql"))
        self.generate_foreign_keys_sql(os.path.join(output_dir, "03_create_foreign_keys.sql"))
        self.generate_indexes_sql(os.path.join(output_dir, "05_create_indexes.sql"))
        self.generate_master_script(os.path.join(output_dir, "00_master.sql"))

        print("\n" + "="*80)
        print("GENERACION COMPLETADA")
        print("="*80)
        print(f"\nArchivos generados en: {output_dir}/")
        print("  - 00_master.sql              (Script maestro)")
        print("  - 01_create_tables.sql       (CREATE TABLE)")
        print("  - 02_create_primary_keys.sql (PRIMARY KEYS)")
        print("  - 03_create_foreign_keys.sql (FOREIGN KEYS)")
        print("  - 04_create_sequences.sql    (SEQUENCES)")
        print("  - 05_create_indexes.sql      (INDEXES)")
        print("\nPara ejecutar:")
        print("  sqlplus usuario/password@database @00_master.sql")
        print()


def main():
    """Función principal"""
    # Archivos de entrada
    fields_csv = "mxi_tables_fields.csv"
    relations_csv = "mxi_tables_relations.csv"

    # Directorio de salida
    output_dir = "generated_sql"

    # Generar scripts
    generator = OracleDDLGenerator(fields_csv, relations_csv)
    generator.generate_all(output_dir)


if __name__ == "__main__":
    main()
