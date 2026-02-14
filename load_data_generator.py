#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script para generar SQL Loader control files y determinar orden de carga
basado en dependencias de Foreign Keys
"""

import csv
import os
from collections import defaultdict, deque
from typing import Dict, List, Set, Tuple
import glob


class DataLoadOrderGenerator:
    """Generador de orden de carga de datos respetando Foreign Keys"""

    def __init__(self, relations_csv: str, fields_csv: str, data_dir: str):
        self.relations_csv = relations_csv
        self.fields_csv = fields_csv
        self.data_dir = data_dir

        # Estructuras de datos
        self.table_dependencies = defaultdict(set)  # {table: set(tables_it_depends_on)}
        self.table_referenced_by = defaultdict(set)  # {table: set(tables_that_reference_it)}
        self.tables_with_data = set()  # Tablas que tienen archivos CSV
        self.table_columns = defaultdict(list)  # {table: [columns]}
        self.column_types = {}  # {table.column: type_info}

        self.load_order = []  # Orden final de carga

    def load_metadata(self):
        """Carga metadatos de campos y relaciones"""
        print("Cargando metadatos...")

        # Cargar definición de campos
        with open(self.fields_csv, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                table = row['TABLE_NAME']
                column = row['COLUMN_NAME']
                self.table_columns[table].append(column)
                key = f"{table}.{column}"
                self.column_types[key] = {
                    'data_type': row['DATA_TYPE'],
                    'nullable': row['NULLABLE']
                }

        # Cargar relaciones (Foreign Keys)
        fk_groups = defaultdict(lambda: {
            'table': '',
            'columns': [],
            'ref_table': ''
        })

        with open(self.relations_csv, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                constraint = row['CONSTRAINT_NAME']
                table = row['TABLE_NAME']
                ref_table = row['R_TABLE_NAME']

                fk_groups[constraint]['table'] = table
                fk_groups[constraint]['columns'].append(row['COLUMN_NAME'])
                fk_groups[constraint]['ref_table'] = ref_table

        # Construir grafo de dependencias
        for fk_info in fk_groups.values():
            table = fk_info['table']
            ref_table = fk_info['ref_table']

            if table != ref_table:  # Evitar auto-referencias
                self.table_dependencies[table].add(ref_table)
                self.table_referenced_by[ref_table].add(table)

        print(f"  - Tablas con definición: {len(self.table_columns)}")
        print(f"  - Dependencias FK: {sum(len(v) for v in self.table_dependencies.values())}")

    def scan_data_files(self):
        """Escanea archivos CSV en el directorio de datos"""
        print(f"\nEscaneando archivos CSV en {self.data_dir}...")

        csv_files = glob.glob(os.path.join(self.data_dir, "*.csv"))

        for csv_file in csv_files:
            filename = os.path.basename(csv_file)
            # Extraer nombre de tabla (remover .csv y números si los hay)
            table_name = filename.replace('.csv', '').upper()

            # Remover sufijos numéricos como _1, _2, etc.
            if '_' in table_name:
                parts = table_name.rsplit('_', 1)
                if len(parts) == 2 and parts[1].isdigit():
                    table_name = parts[0]

            self.tables_with_data.add(table_name)

        print(f"  - Archivos CSV encontrados: {len(csv_files)}")
        print(f"  - Tablas únicas con datos: {len(self.tables_with_data)}")

    def topological_sort(self) -> List[str]:
        """Ordena tablas usando topological sort (Kahn's algorithm)"""
        print("\nCalculando orden de carga...")

        # Filtrar solo tablas que tienen datos
        relevant_tables = self.tables_with_data

        # Calcular grado de entrada (número de dependencias)
        in_degree = defaultdict(int)
        adj_list = defaultdict(set)

        for table in relevant_tables:
            in_degree[table] = 0  # Inicializar

        for table in relevant_tables:
            if table in self.table_dependencies:
                for dep_table in self.table_dependencies[table]:
                    if dep_table in relevant_tables:
                        adj_list[dep_table].add(table)
                        in_degree[table] += 1

        # Cola con tablas que no tienen dependencias
        queue = deque([table for table in relevant_tables if in_degree[table] == 0])
        result = []

        while queue:
            table = queue.popleft()
            result.append(table)

            # Reducir grado de entrada de tablas dependientes
            for dependent in adj_list[table]:
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)

        # Detectar ciclos (dependencias circulares)
        if len(result) < len(relevant_tables):
            remaining = relevant_tables - set(result)
            print(f"\nADVERTENCIA: Dependencias circulares detectadas!")
            print(f"  Tablas con ciclos: {', '.join(sorted(remaining))}")
            print(f"  Estas tablas se cargaran al final (puede requerir deshabilitar FKs)")
            result.extend(sorted(remaining))

        return result

    def generate_sql_loader_control(self, table: str, output_dir: str):
        """Genera archivo de control SQL*Loader para una tabla"""

        if table not in self.table_columns:
            return None

        # Buscar archivos CSV de esta tabla
        csv_pattern = os.path.join(self.data_dir, f"{table}*.csv")
        csv_files = glob.glob(csv_pattern)

        if not csv_files:
            return None

        # IMPORTANTE: Leer el orden de columnas del CSV, NO del DDL
        # El CSV puede tener un orden diferente al de la base de datos
        try:
            with open(csv_files[0], 'r', encoding='utf-8', errors='ignore') as csvf:
                header = csvf.readline().strip()
                columns = [col.strip() for col in header.split('|')]
        except Exception as e:
            print(f"  ERROR leyendo header de {csv_files[0]}: {e}")
            # Fallback al orden del DDL si no se puede leer el CSV
            columns = self.table_columns[table]

        ctl_file = os.path.join(output_dir, f"{table}.ctl")

        with open(ctl_file, 'w', encoding='utf-8') as f:
            f.write(f"-- SQL*Loader Control File para {table}\n")
            f.write(f"-- Archivos de datos: {len(csv_files)} archivo(s)\n\n")

            f.write(f"LOAD DATA\n")
            f.write(f"INFILE 'DATA_PLACEHOLDER'\n")
            f.write(f"BADFILE '{table}.bad'\n")
            f.write(f"DISCARDFILE '{table}.dsc'\n")
            f.write(f"APPEND\n")
            f.write(f"INTO TABLE {table}\n")
            f.write(f"FIELDS TERMINATED BY '|'\n")
            f.write(f"OPTIONALLY ENCLOSED BY '\"'\n")
            f.write(f"TRAILING NULLCOLS\n")
            f.write(f"(\n")

            # Generar definición de columnas
            col_defs = []
            for col in columns:
                key = f"{table}.{col}"

                # Si la columna no existe en los metadatos, usar definición básica
                if key not in self.column_types:
                    col_defs.append(f'    {col}')
                    continue

                col_type = self.column_types[key]['data_type']

                # Manejar tipos especiales
                if col_type in ['DATE', 'TIMESTAMP']:
                    col_def = f'    {col} DATE "YYYY-MM-DD HH24:MI:SS" NULLIF {col}=BLANKS'
                elif 'TIMESTAMP' in col_type:
                    col_def = f'    {col} TIMESTAMP "YYYY-MM-DD HH24:MI:SS.FF6" NULLIF {col}=BLANKS'
                elif col_type == 'RAW':
                    col_def = f'    {col} "HEXTORAW(:{col})"'
                elif col_type in ['VARCHAR2', 'CHAR']:
                    # Para campos de texto, necesitamos CHAR(size) si es >255 y SUBSTR para truncar
                    # Obtener el tamaño del campo (aproximado, usamos 4000 para campos grandes)
                    max_size = 4000
                    col_def = f'    {col} CHAR({max_size}) "SUBSTR(:{col}, 1, {max_size})"'
                elif col_type in ['CLOB', 'BLOB']:
                    # CLOB/BLOB también necesitan CHAR(size) para SQL*Loader
                    max_size = 4000
                    col_def = f'    {col} CHAR({max_size}) "SUBSTR(:{col}, 1, {max_size})"'
                elif col_type in ['NUMBER', 'INTEGER']:
                    col_def = f'    {col}'
                else:
                    col_def = f'    {col}'

                col_defs.append(col_def)

            f.write(",\n".join(col_defs))
            f.write("\n)\n")

        return ctl_file, csv_files

    def generate_load_scripts(self, output_dir: str):
        """Genera scripts de carga de datos"""
        print(f"\nGenerando scripts de carga en {output_dir}/...")

        os.makedirs(output_dir, exist_ok=True)

        # Generar control files
        load_info = {}
        for table in self.load_order:
            result = self.generate_sql_loader_control(table, output_dir)
            if result:
                ctl_file, csv_files = result
                load_info[table] = {
                    'ctl_file': ctl_file,
                    'csv_files': csv_files
                }

        print(f"  - Control files generados: {len(load_info)}")

        # Generar script maestro de carga (shell script para Windows/Linux)
        self._generate_master_load_script(load_info, output_dir)

        # Generar script SQL alternativo usando SQL*Loader
        self._generate_sql_load_script(load_info, output_dir)

        # Generar documentación
        self._generate_load_documentation(load_info, output_dir)

    def _generate_master_load_script(self, load_info: Dict, output_dir: str):
        """Genera script maestro para ejecutar SQL*Loader"""

        # Script para Windows (BAT)
        bat_file = os.path.join(output_dir, "00_load_all_data.bat")
        with open(bat_file, 'w', encoding='utf-8') as f:
            f.write("@echo off\n")
            f.write("REM ============================================================================\n")
            f.write("REM Script para cargar datos en Oracle usando SQL*Loader\n")
            f.write("REM ============================================================================\n\n")
            f.write("SET ORACLE_USER=system\n")
            f.write("SET ORACLE_PASS=tu_password\n")
            f.write("SET ORACLE_TNS=localhost:1521/MXI_VIVA\n\n")
            f.write("echo Iniciando carga de datos...\n")
            f.write("echo.\n\n")

            for i, table in enumerate(self.load_order, 1):
                if table in load_info:
                    csv_files = load_info[table]['csv_files']
                    ctl_file = os.path.basename(load_info[table]['ctl_file'])

                    f.write(f"REM {i}. Cargando tabla {table} ({len(csv_files)} archivo(s))\n")
                    f.write(f"echo [{i}/{len(load_info)}] Cargando {table}...\n")

                    for csv_file in csv_files:
                        csv_basename = os.path.basename(csv_file)
                        f.write(f'sqlldr USERID=%ORACLE_USER%/%ORACLE_PASS%@%ORACLE_TNS% ')
                        f.write(f'CONTROL={ctl_file} DATA=..\\mxi_data\\{csv_basename} ')
                        f.write(f'LOG=..\\data_load_logs\\{table}_{csv_basename}.log ')
                        f.write(f'BAD=..\\data_load_logs\\{table}_{csv_basename}.bad ')
                        f.write(f'DISCARD=..\\data_load_logs\\{table}_{csv_basename}.dsc ')
                        f.write(f'SKIP=1\n')

                    f.write(f'if errorlevel 2 (\n')
                    f.write(f'    echo ERROR: Fallo al cargar {table} - Continuando...\n')
                    f.write(f')\n')
                    f.write("echo.\n\n")

            f.write("echo.\n")
            f.write("echo Carga completada!\n")
            f.write("pause\n")

        # Script para Linux/Unix (SH)
        sh_file = os.path.join(output_dir, "00_load_all_data.sh")
        with open(sh_file, 'w', encoding='utf-8', newline='\n') as f:
            f.write("#!/bin/bash\n")
            f.write("# ============================================================================\n")
            f.write("# Script para cargar datos en Oracle usando SQL*Loader\n")
            f.write("# ============================================================================\n\n")
            f.write("ORACLE_USER=system\n")
            f.write("ORACLE_PASS=tu_password\n")
            f.write("ORACLE_TNS=localhost:1521/MXI_VIVA\n\n")
            f.write("echo 'Iniciando carga de datos...'\n")
            f.write("echo ''\n\n")

            for i, table in enumerate(self.load_order, 1):
                if table in load_info:
                    csv_files = load_info[table]['csv_files']
                    ctl_file = os.path.basename(load_info[table]['ctl_file'])

                    f.write(f"# {i}. Cargando tabla {table} ({len(csv_files)} archivo(s))\n")
                    f.write(f"echo '[{i}/{len(load_info)}] Cargando {table}...'\n")

                    for csv_file in csv_files:
                        csv_basename = os.path.basename(csv_file)
                        f.write(f'sqlldr USERID=$ORACLE_USER/$ORACLE_PASS@$ORACLE_TNS ')
                        f.write(f'CONTROL={ctl_file} DATA=../mxi_data/{csv_basename} ')
                        f.write(f'LOG=../data_load_logs/{table}_{csv_basename}.log ')
                        f.write(f'BAD=../data_load_logs/{table}_{csv_basename}.bad ')
                        f.write(f'DISCARD=../data_load_logs/{table}_{csv_basename}.dsc ')
                        f.write(f'SKIP=1\n')

                    f.write(f'if [ $? -ge 2 ]; then\n')
                    f.write(f'    echo "ERROR: Fallo al cargar {table} - Continuando..."\n')
                    f.write(f'fi\n')
                    f.write("echo ''\n\n")

            f.write("echo ''\n")
            f.write("echo 'Carga completada!'\n")

        print(f"  - Script maestro (Windows): {bat_file}")
        print(f"  - Script maestro (Linux): {sh_file}")

    def _generate_sql_load_script(self, load_info: Dict, output_dir: str):
        """Genera script SQL alternativo usando External Tables"""
        sql_file = os.path.join(output_dir, "01_load_using_external_tables.sql")

        with open(sql_file, 'w', encoding='utf-8') as f:
            f.write("-- ============================================================================\n")
            f.write("-- Carga de datos usando External Tables (alternativa a SQL*Loader)\n")
            f.write("-- ============================================================================\n\n")
            f.write("-- NOTA: Requiere configurar ORACLE_LOADER directory\n")
            f.write("-- CREATE OR REPLACE DIRECTORY DATA_DIR AS 'd:\\proyectos\\py\\oracle_recover\\mxi_data';\n")
            f.write("-- GRANT READ ON DIRECTORY DATA_DIR TO MXI_PDB2;\n\n")
            f.write("SET ECHO ON\n")
            f.write("SET FEEDBACK ON\n")
            f.write("SPOOL load_data.log\n\n")
            f.write("ALTER SESSION SET CURRENT_SCHEMA = MXI_PDB2;\n\n")

            for i, table in enumerate(self.load_order, 1):
                if table in load_info:
                    csv_files = load_info[table]['csv_files']
                    f.write(f"\n-- {i}. Cargando {table} ({len(csv_files)} archivo(s))\n")
                    f.write(f"PROMPT Cargando {table}...\n\n")

                    for csv_file in csv_files:
                        csv_basename = os.path.basename(csv_file)
                        f.write(f"-- Desde archivo: {csv_basename}\n")
                        f.write(f"-- NOTA: Implementar con External Table o usar SQL*Loader\n\n")

            f.write("\nSPOOL OFF\n")
            f.write("PROMPT Carga completada!\n")

        print(f"  - Script SQL (External Tables): {sql_file}")

    def _generate_load_documentation(self, load_info: Dict, output_dir: str):
        """Genera documentación del orden de carga"""
        doc_file = os.path.join(output_dir, "README_LOAD_ORDER.md")

        with open(doc_file, 'w', encoding='utf-8') as f:
            f.write("# Orden de Carga de Datos\n\n")
            f.write("Orden calculado basado en dependencias de Foreign Keys.\n\n")

            f.write("## Resumen\n\n")
            f.write(f"- Total de tablas a cargar: {len(load_info)}\n")
            f.write(f"- Archivos CSV totales: {sum(len(info['csv_files']) for info in load_info.values())}\n\n")

            f.write("## Orden de Carga\n\n")
            f.write("Las tablas deben cargarse en este orden para respetar las dependencias:\n\n")

            for i, table in enumerate(self.load_order, 1):
                if table in load_info:
                    csv_count = len(load_info[table]['csv_files'])
                    deps = self.table_dependencies.get(table, set())
                    deps_with_data = deps & self.tables_with_data

                    f.write(f"### {i}. {table}\n")
                    f.write(f"- Archivos CSV: {csv_count}\n")
                    f.write(f"- Control file: `{os.path.basename(load_info[table]['ctl_file'])}`\n")

                    if deps_with_data:
                        f.write(f"- Depende de: {', '.join(sorted(deps_with_data))}\n")
                    else:
                        f.write(f"- Sin dependencias\n")

                    f.write("\n")

            f.write("\n## Cómo Ejecutar\n\n")
            f.write("### Opción 1: Script Automático\n\n")
            f.write("```bash\n")
            f.write("# Windows\n")
            f.write("00_load_all_data.bat\n\n")
            f.write("# Linux/Unix\n")
            f.write("chmod +x 00_load_all_data.sh\n")
            f.write("./00_load_all_data.sh\n")
            f.write("```\n\n")

            f.write("### Opción 2: Manual con SQL*Loader\n\n")
            f.write("```bash\n")
            f.write("sqlldr USERID=usuario/password@database CONTROL=tabla.ctl DATA=../mxi_data/tabla.csv SKIP=1\n")
            f.write("```\n\n")

            f.write("## Notas Importantes\n\n")
            f.write("1. **SKIP=1**: Salta la primera línea (encabezados)\n")
            f.write("2. **Bad files**: Revisa archivos .bad para registros rechazados\n")
            f.write("3. **Log files**: Revisa archivos .log para errores\n")
            f.write("4. **Dependencias circulares**: Si hay ciclos, puede ser necesario:\n")
            f.write("   - Deshabilitar temporalmente las FKs\n")
            f.write("   - Cargar datos\n")
            f.write("   - Reactivar FKs\n\n")

            f.write("## Deshabilitar/Habilitar Foreign Keys\n\n")
            f.write("```sql\n")
            f.write("-- Deshabilitar todas las FKs\n")
            f.write("BEGIN\n")
            f.write("    FOR c IN (SELECT table_name, constraint_name \n")
            f.write("              FROM user_constraints \n")
            f.write("              WHERE constraint_type = 'R') LOOP\n")
            f.write("        EXECUTE IMMEDIATE 'ALTER TABLE ' || c.table_name || \n")
            f.write("                         ' DISABLE CONSTRAINT ' || c.constraint_name;\n")
            f.write("    END LOOP;\n")
            f.write("END;\n")
            f.write("/\n\n")
            f.write("-- Habilitar todas las FKs\n")
            f.write("BEGIN\n")
            f.write("    FOR c IN (SELECT table_name, constraint_name \n")
            f.write("              FROM user_constraints \n")
            f.write("              WHERE constraint_type = 'R') LOOP\n")
            f.write("        EXECUTE IMMEDIATE 'ALTER TABLE ' || c.table_name || \n")
            f.write("                         ' ENABLE CONSTRAINT ' || c.constraint_name;\n")
            f.write("    END LOOP;\n")
            f.write("END;\n")
            f.write("/\n")
            f.write("```\n")

        print(f"  - Documentación: {doc_file}")

    def generate_all(self, output_dir: str = "data_load_scripts"):
        """Genera todos los scripts de carga"""
        print("\n" + "="*80)
        print("GENERADOR DE SCRIPTS DE CARGA DE DATOS")
        print("="*80)

        self.load_metadata()
        self.scan_data_files()

        self.load_order = self.topological_sort()

        print(f"\n  OK - Orden de carga calculado: {len(self.load_order)} tablas")

        self.generate_load_scripts(output_dir)

        print("\n" + "="*80)
        print("GENERACION COMPLETADA")
        print("="*80)
        print(f"\nArchivos generados en: {output_dir}/")
        print("  - 00_load_all_data.bat          (Script Windows)")
        print("  - 00_load_all_data.sh           (Script Linux)")
        print("  - 01_load_using_external_tables.sql")
        print("  - README_LOAD_ORDER.md          (Documentación)")
        print(f"  - {len([t for t in self.load_order if t in self.tables_with_data])} archivos .ctl (SQL*Loader control files)")
        print()


def main():
    """Función principal"""
    # Archivos de entrada
    relations_csv = "mxi_tables_relations.csv"
    fields_csv = "mxi_tables_fields.csv"
    data_dir = "mxi_data"

    # Directorio de salida
    output_dir = "data_load_scripts"

    # Generar scripts
    generator = DataLoadOrderGenerator(relations_csv, fields_csv, data_dir)
    generator.generate_all(output_dir)


if __name__ == "__main__":
    main()
