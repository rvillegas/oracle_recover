#!/usr/bin/env python3
"""
Script para ejecutar consultas SQL y guardar resultados como CSV.

Uso:
    python run_query.py dats_moc.sql
    python run_query.py dats_moc_optimized.sql
    python run_query.py queries/my_query.sql

El script:
- Busca el archivo .sql en el folder 'sql/'
- Ejecuta la consulta en Oracle
- Guarda el resultado en 'csv/' con formato: nombre_consulta_YYYY_MM_DD_HH_MM.csv
"""

import oracledb
import os
import sys
import csv
from datetime import datetime
from pathlib import Path

# Configuración
DB_USER = os.getenv('ORACLE_USER', 'system')
DB_PASSWORD = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
DB_DSN = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

SQL_FOLDER = 'sql'
CSV_FOLDER = 'csv'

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

def find_sql_file(query_name):
    """Busca el archivo SQL en el folder sql/"""
    # Si ya tiene la ruta completa
    if os.path.exists(query_name):
        return query_name

    # Buscar en el folder sql/
    sql_path = os.path.join(SQL_FOLDER, query_name)
    if os.path.exists(sql_path):
        return sql_path

    # Si no tiene extensión .sql, agregarla
    if not query_name.endswith('.sql'):
        sql_path_with_ext = os.path.join(SQL_FOLDER, query_name + '.sql')
        if os.path.exists(sql_path_with_ext):
            return sql_path_with_ext

    return None

def read_sql_file(filepath):
    """Lee el contenido del archivo SQL"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        # Eliminar punto y coma al final (Oracle Python API no lo acepta en SELECT)
        content = content.strip()
        if content.endswith(';'):
            content = content[:-1].strip()

        return content
    except Exception as e:
        print(Colors.error(f"Error leyendo archivo SQL: {e}"))
        return None

def clean_sql(sql):
    """Limpia el SQL eliminando comentarios y espacios innecesarios"""
    lines = []
    in_multiline_comment = False

    for line in sql.split('\n'):
        # Manejar comentarios multilínea /* */
        if '/*' in line:
            in_multiline_comment = True
            # Si el comentario termina en la misma línea
            if '*/' in line:
                in_multiline_comment = False
                # Tomar solo lo que está después del */
                line = line.split('*/', 1)[-1]
            else:
                continue

        if in_multiline_comment:
            if '*/' in line:
                in_multiline_comment = False
                line = line.split('*/', 1)[-1]
            else:
                continue

        # Eliminar comentarios de línea --
        if '--' in line:
            line = line.split('--', 1)[0]

        # Agregar la línea si no está vacía
        stripped = line.strip()
        if stripped:
            lines.append(line)

    cleaned = '\n'.join(lines).strip()

    # Remover múltiples espacios en blanco
    import re
    cleaned = re.sub(r'\s+', ' ', cleaned)

    # Restaurar saltos de línea importantes (después de comas, etc)
    cleaned = cleaned.replace(', ', ',\n')

    return cleaned

def execute_query(connection, sql):
    """Ejecuta la consulta y retorna cursor con resultados"""
    try:
        cursor = connection.cursor()

        # Ejecutar la query
        print(Colors.info("   Ejecutando consulta..."))
        cursor.execute(sql)

        return cursor
    except oracledb.Error as e:
        error_obj, = e.args
        print(Colors.error(f"   Error ejecutando query: {error_obj.message}"))
        print(Colors.warning(f"   Código de error: {error_obj.code}"))

        # Mostrar parte de la query donde puede estar el error
        if hasattr(error_obj, 'offset') and error_obj.offset:
            offset = error_obj.offset
            start = max(0, offset - 100)
            end = min(len(sql), offset + 100)
            context = sql[start:end]
            print(Colors.warning(f"   Contexto del error (posición {offset}):"))
            print(f"   ...{context}...")

        return None
    except Exception as e:
        print(Colors.error(f"   Error: {e}"))
        return None

def save_to_csv(cursor, output_path):
    """Guarda los resultados del cursor a un archivo CSV"""
    try:
        # Obtener nombres de columnas
        columns = [desc[0] for desc in cursor.description]

        # Crear folder csv si no existe
        os.makedirs(CSV_FOLDER, exist_ok=True)

        # Escribir CSV
        with open(output_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
            writer = csv.writer(csvfile, delimiter='|')

            # Escribir encabezados
            writer.writerow(columns)

            # Escribir datos
            row_count = 0
            for row in cursor:
                # Convertir valores a string, manejando None y tipos especiales
                row_data = []
                for value in row:
                    if value is None:
                        row_data.append('')
                    elif isinstance(value, (datetime, )):
                        row_data.append(value.strftime('%Y-%m-%d %H:%M:%S'))
                    elif isinstance(value, (int, float)):
                        row_data.append(str(value))
                    else:
                        row_data.append(str(value))

                writer.writerow(row_data)
                row_count += 1

                # Mostrar progreso cada 1000 filas
                if row_count % 1000 == 0:
                    print(f"   Procesadas {row_count:,} filas...", end='\r')

        return row_count
    except Exception as e:
        print(Colors.error(f"   Error guardando CSV: {e}"))
        return None

def main():
    if len(sys.argv) < 2:
        print(Colors.bold("=" * 100))
        print(Colors.bold("EJECUTAR CONSULTA SQL Y GUARDAR COMO CSV"))
        print(Colors.bold("=" * 100))
        print()
        print("Uso:")
        print("  python run_query.py <nombre_consulta.sql>")
        print()
        print("Ejemplos:")
        print("  python run_query.py dats_moc.sql")
        print("  python run_query.py dats_moc_optimized.sql")
        print("  python run_query.py faults.sql")
        print()
        print("Notas:")
        print("  - El script busca el archivo .sql en el folder 'sql/'")
        print("  - El resultado se guarda en 'csv/' con formato: nombre_YYYY_MM_DD_HH_MM.csv")
        print("  - El separador del CSV es '|' (pipe)")
        return

    query_name = sys.argv[1]

    print()
    print(Colors.bold("=" * 100))
    print(Colors.bold("EJECUTAR CONSULTA SQL Y GUARDAR COMO CSV"))
    print(Colors.bold("=" * 100))
    print()

    # Buscar archivo SQL
    print(f"Buscando archivo: {query_name}")
    sql_file = find_sql_file(query_name)

    if not sql_file:
        print(Colors.error(f"Error: No se encontró el archivo '{query_name}' en el folder '{SQL_FOLDER}/'"))
        return

    print(Colors.success(f"   Encontrado: {sql_file}"))
    print()

    # Leer contenido SQL
    print("Leyendo contenido SQL...")
    sql_content = read_sql_file(sql_file)

    if not sql_content:
        return

    print(Colors.success(f"   Leídos {len(sql_content):,} caracteres"))
    print()

    # Generar nombre de archivo de salida
    timestamp = datetime.now().strftime('%Y_%m_%d_%H_%M')
    query_base_name = Path(sql_file).stem  # Nombre sin extensión
    output_filename = f"{query_base_name}_{timestamp}.csv"
    output_path = os.path.join(CSV_FOLDER, output_filename)

    print(f"Archivo de salida: {output_path}")
    print()

    # Conectar a la base de datos
    print("Conectando a la base de datos...")
    try:
        connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
        print(Colors.success("   Conectado exitosamente"))
        print()
    except oracledb.Error as e:
        error_obj, = e.args
        print(Colors.error(f"   Error de conexión: {error_obj.message}"))
        return
    except Exception as e:
        print(Colors.error(f"   Error: {e}"))
        return

    # Ejecutar consulta
    start_time = datetime.now()
    cursor = execute_query(connection, sql_content)

    if not cursor:
        connection.close()
        return

    query_time = (datetime.now() - start_time).total_seconds()
    print(Colors.success(f"   Query ejecutada en {query_time:.2f} segundos"))
    print()

    # Guardar resultados
    print("Guardando resultados...")
    row_count = save_to_csv(cursor, output_path)

    cursor.close()
    connection.close()

    if row_count is not None:
        save_time = (datetime.now() - start_time).total_seconds() - query_time
        total_time = (datetime.now() - start_time).total_seconds()

        print()
        print(Colors.bold("=" * 100))
        print(Colors.bold("RESUMEN"))
        print(Colors.bold("=" * 100))
        print(f"Consulta:              {query_name}")
        print(f"Registros obtenidos:   {row_count:,}")
        print(f"Archivo generado:      {output_path}")
        print(f"Tiempo de query:       {query_time:.2f} segundos")
        print(f"Tiempo de guardado:    {save_time:.2f} segundos")
        print(f"Tiempo total:          {total_time:.2f} segundos")
        print()
        print(Colors.success("Proceso completado exitosamente"))
        print()

if __name__ == '__main__':
    main()
