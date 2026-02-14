#!/usr/bin/env python3
"""
Script para eliminar registros duplicados de tablas Oracle.
Un duplicado se define como registros donde TODOS los campos son iguales.

Uso:
    python remove_duplicates.py TABLA1 TABLA2 TABLA3
    python remove_duplicates.py --file tables.txt
    python remove_duplicates.py --all

"""

import oracledb
import os
import sys
import argparse
from datetime import datetime

# Configuración
DB_USER = os.getenv('ORACLE_USER', 'system')
DB_PASSWORD = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
DB_DSN = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

class Colors:
    @staticmethod
    def success(text): return f"\033[92m{text}\033[0m"
    @staticmethod
    def error(text): return f"\033[91m{text}\033[0m"
    @staticmethod
    def warning(text): return f"\033[93m{text}\033[0m"
    @staticmethod
    def info(text): return f"\033[94m{text}\033[0m"
    @staticmethod
    def bold(text): return f"\033[1m{text}\033[0m"
    @staticmethod
    def dim(text): return f"\033[2m{text}\033[0m"

def get_table_columns(connection, table_name):
    """Obtiene todas las columnas de una tabla"""
    cursor = connection.cursor()
    cursor.execute("""
        SELECT column_name
        FROM user_tab_columns
        WHERE table_name = :1
        ORDER BY column_id
    """, [table_name.upper()])

    columns = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return columns

def find_duplicates(connection, table_name):
    """Encuentra registros duplicados en una tabla"""
    print(f"   Analizando duplicados...")

    columns = get_table_columns(connection, table_name)
    if not columns:
        print(Colors.error(f"   [ERROR] No se encontraron columnas para {table_name}"))
        return 0, None

    # Construir lista de columnas para comparación
    # Usamos NVL para tratar NULL como valor comparable
    col_comparison = ', '.join([f"NVL(TO_CHAR({col}), 'NULL')" for col in columns])
    col_list = ', '.join(columns)

    # Query para encontrar duplicados
    # Agrupa por TODOS los campos y cuenta cuántos hay
    query = f"""
        SELECT {col_list}, COUNT(*) as cnt
        FROM {table_name}
        GROUP BY {col_list}
        HAVING COUNT(*) > 1
    """

    cursor = connection.cursor()
    cursor.execute(query)
    duplicates = cursor.fetchall()
    cursor.close()

    total_duplicate_rows = sum(row[-1] - 1 for row in duplicates)  # -1 porque dejamos uno

    return total_duplicate_rows, duplicates

def remove_duplicates(connection, table_name, dry_run=False):
    """Elimina duplicados de una tabla dejando solo un registro por grupo"""

    print()
    print(Colors.bold("=" * 100))
    print(Colors.bold(f"PROCESANDO: {table_name}"))
    print(Colors.bold("=" * 100))

    try:
        # Verificar que la tabla existe
        cursor = connection.cursor()
        cursor.execute("""
            SELECT COUNT(*)
            FROM user_tables
            WHERE table_name = :1
        """, [table_name.upper()])

        if cursor.fetchone()[0] == 0:
            print(Colors.error(f"   [ERROR] La tabla {table_name} no existe"))
            cursor.close()
            return

        # Contar registros totales
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        total_before = cursor.fetchone()[0]
        print(f"   Registros totales: {total_before:,}")

        cursor.close()

        # Encontrar duplicados
        duplicate_count, duplicates = find_duplicates(connection, table_name)

        if duplicate_count == 0:
            print(Colors.success(f"   [OK] No se encontraron duplicados"))
            return

        print(Colors.warning(f"   [!] Encontrados {duplicate_count:,} registros duplicados"))
        print(f"   Grupos de duplicados: {len(duplicates):,}")

        if dry_run:
            print(Colors.info("   [DRY-RUN] No se eliminarán registros (modo simulación)"))
            # Mostrar algunos ejemplos
            print()
            print("   Ejemplos de duplicados (primeros 3 grupos):")
            for i, dup in enumerate(duplicates[:3], 1):
                count = dup[-1]
                print(f"      Grupo {i}: {count} registros duplicados")
            return

        # Eliminar duplicados usando ROWID
        # Mantenemos el registro con el ROWID más pequeño (primero insertado)
        columns = get_table_columns(connection, table_name)
        col_list = ', '.join(columns)

        # Construir DELETE usando analítica ROW_NUMBER
        delete_query = f"""
            DELETE FROM {table_name}
            WHERE ROWID IN (
                SELECT rid FROM (
                    SELECT ROWID rid,
                           ROW_NUMBER() OVER (PARTITION BY {col_list} ORDER BY ROWID) rn
                    FROM {table_name}
                )
                WHERE rn > 1
            )
        """

        print(f"   Eliminando {duplicate_count:,} registros duplicados...")

        cursor = connection.cursor()
        cursor.execute(delete_query)
        deleted = cursor.rowcount
        connection.commit()
        cursor.close()

        # Verificar resultado
        cursor = connection.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        total_after = cursor.fetchone()[0]
        cursor.close()

        print()
        print(Colors.success(f"   [OK] Eliminados: {deleted:,} registros"))
        print(f"   Registros antes:  {total_before:,}")
        print(f"   Registros después: {total_after:,}")
        print(f"   Diferencia:       {total_before - total_after:,}")

    except oracledb.Error as e:
        error_obj, = e.args
        print(Colors.error(f"   [ERROR] Oracle: {error_obj.message}"))
        connection.rollback()
    except Exception as e:
        print(Colors.error(f"   [ERROR] {e}"))
        connection.rollback()

def read_tables_from_file(filepath):
    """Lee lista de tablas desde un archivo de texto"""
    tables = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    table_name = line.split()[0].upper()
                    tables.append(table_name)
        return tables
    except FileNotFoundError:
        print(Colors.error(f"Error: No se encontró el archivo {filepath}"))
        return []
    except Exception as e:
        print(Colors.error(f"Error leyendo archivo: {e}"))
        return []

def get_all_tables(connection):
    """Obtiene todas las tablas del usuario"""
    cursor = connection.cursor()
    cursor.execute("""
        SELECT table_name
        FROM user_tables
        ORDER BY table_name
    """)
    tables = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return tables

def main():
    parser = argparse.ArgumentParser(
        description='Elimina registros duplicados de tablas Oracle',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python remove_duplicates.py TABLA1 TABLA2
  python remove_duplicates.py --file tables.txt
  python remove_duplicates.py --all --dry-run

El archivo de tablas debe tener un nombre de tabla por línea.
Las líneas que empiezan con # son ignoradas.
        """
    )

    parser.add_argument('tables', nargs='*', help='Nombres de las tablas a procesar')
    parser.add_argument('--file', '-f', help='Archivo con lista de tablas')
    parser.add_argument('--all', '-a', action='store_true', help='Procesar todas las tablas')
    parser.add_argument('--dry-run', '-d', action='store_true', help='Simular sin eliminar')

    args = parser.parse_args()

    # Validar argumentos
    if not args.tables and not args.file and not args.all:
        parser.print_help()
        return

    # Determinar lista de tablas a procesar
    tables = []

    if args.all:
        print(Colors.info("Modo: Procesar todas las tablas"))
        try:
            connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
            tables = get_all_tables(connection)
            connection.close()
            print(f"Encontradas {len(tables)} tablas")
        except Exception as e:
            print(Colors.error(f"Error conectando a la BD: {e}"))
            return
    elif args.file:
        print(Colors.info(f"Leyendo tablas desde: {args.file}"))
        tables = read_tables_from_file(args.file)
    else:
        tables = [t.upper() for t in args.tables]

    if not tables:
        print(Colors.error("No se especificaron tablas para procesar"))
        return

    # Banner
    print()
    print(Colors.bold("=" * 100))
    print(Colors.bold("ELIMINACIÓN DE REGISTROS DUPLICADOS"))
    print(Colors.bold("=" * 100))
    print()

    if args.dry_run:
        print(Colors.warning("MODO DRY-RUN: No se eliminarán registros (solo simulación)"))
        print()

    print(f"Tablas a procesar: {len(tables)}")
    print(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    # Procesar cada tabla
    try:
        connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)

        total_deleted = 0
        tables_processed = 0
        tables_with_duplicates = 0

        for table in tables:
            try:
                # Contar duplicados antes
                dup_count, _ = find_duplicates(connection, table)

                if dup_count > 0:
                    tables_with_duplicates += 1

                remove_duplicates(connection, table, dry_run=args.dry_run)
                tables_processed += 1

                if not args.dry_run and dup_count > 0:
                    total_deleted += dup_count

            except Exception as e:
                print(Colors.error(f"Error procesando {table}: {e}"))
                continue

        connection.close()

        # Resumen final
        print()
        print(Colors.bold("=" * 100))
        print(Colors.bold("RESUMEN FINAL"))
        print(Colors.bold("=" * 100))
        print(f"Tablas procesadas:        {tables_processed:>10,}")
        print(f"Tablas con duplicados:    {tables_with_duplicates:>10,}")
        if not args.dry_run:
            print(Colors.success(f"Total registros eliminados: {total_deleted:>10,}"))
        else:
            print(Colors.info(f"Registros que se eliminarían: {total_deleted:>10,}"))
        print()

    except oracledb.Error as e:
        error_obj, = e.args
        print(Colors.error(f"Error de Oracle: {error_obj.message}"))
    except Exception as e:
        print(Colors.error(f"Error: {e}"))

if __name__ == '__main__':
    main()
