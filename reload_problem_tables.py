#!/usr/bin/env python3
"""
Genera scripts para recargar solo las tablas con problemas
"""

import os

# Tablas con problemas críticos que necesitan recarga
PROBLEM_TABLES = [
    'EVT_STAGE',         # 0.8% cargado - fechas con microsegundos
    'EVT_EVENT',         # 81.1% cargado - faltan 400K registros
    'EVT_INV_USAGE',     # 0.0% cargado
    'EVT_SCHED_DEAD',    # 0.5% cargado
    'INV_INV',           # 0.0% cargado
    'INV_CURR_USAGE',    # 0.0% cargado
    'INV_LOC_BIN',       # 1.3% cargado
    'INV_LOC_STOCK',     # 0.1% cargado
    'MIM_PART_NUMDATA',  # 0.3% cargado
    'MAINT_PRGM_TASK',   # 0.1% cargado
    'UTL_ALERT',         # Fechas con microsegundos
    'UTL_USER_ALERT',    # Fechas con microsegundos
]

def find_csv_files_for_table(table_name, csv_dir='mxi_data'):
    """Encuentra todos los archivos CSV para una tabla (incluyendo _1, _2, etc.)"""
    csv_files = []
    for filename in sorted(os.listdir(csv_dir)):
        if not filename.endswith('.csv'):
            continue

        # Quitar .csv
        base = filename[:-4].upper()

        # Verificar si coincide con el nombre de la tabla
        if base == table_name:
            csv_files.append(filename)
        # O si es un archivo numerado (tabla_1, tabla_2, etc.)
        elif base.startswith(table_name + '_') and base[len(table_name)+1:].isdigit():
            csv_files.append(filename)

    return csv_files

def generate_load_script(table_name, csv_files, output_dir='data_load_scripts'):
    """Genera un script .bat para cargar una tabla"""
    bat_file = os.path.join(output_dir, f'reload_{table_name}.bat')

    with open(bat_file, 'w') as f:
        f.write('@echo off\n')
        f.write('REM Script de recarga para tabla con problemas: %s\n' % table_name)
        f.write('REM Generado automaticamente\n')
        f.write('\n')
        f.write('echo ========================================\n')
        f.write('echo RECARGANDO: %s\n' % table_name)
        f.write('echo Archivos CSV: %d\n' % len(csv_files))
        f.write('echo ========================================\n')
        f.write('echo.\n')
        f.write('\n')

        for i, csv_file in enumerate(csv_files, 1):
            csv_path = os.path.abspath(os.path.join('mxi_data', csv_file))
            ctl_file = f'{table_name}.ctl'
            log_file = f'..\\data_load_logs\\{table_name}_{csv_file}.log'
            bad_file = f'..\\data_load_logs\\{table_name}_{csv_file}.bad'
            dsc_file = f'..\\data_load_logs\\{table_name}_{csv_file}.dsc'

            f.write(f'echo [{i}/{len(csv_files)}] Cargando {csv_file}...\n')
            f.write(f'sqlldr system/sara1daniel@localhost:1521/MXI_VIVA control={ctl_file} data="{csv_path}" log={log_file} bad={bad_file} discard={dsc_file} errors=999999 skip=1\n')
            f.write('if errorlevel 1 (\n')
            f.write(f'    echo ERROR al cargar {csv_file}\n')
            f.write(')\n')
            f.write('echo.\n')
            f.write('\n')

        f.write('echo ========================================\n')
        f.write('echo RECARGA COMPLETADA: %s\n' % table_name)
        f.write('echo ========================================\n')
        f.write('pause\n')

    return bat_file

def generate_master_script(problem_tables, output_dir='data_load_scripts'):
    """Genera un script maestro para recargar todas las tablas con problemas"""
    master_bat = os.path.join(output_dir, 'reload_all_problem_tables.bat')

    with open(master_bat, 'w') as f:
        f.write('@echo off\n')
        f.write('REM Script maestro para recargar todas las tablas con problemas\n')
        f.write('REM Generado automaticamente\n')
        f.write('\n')
        f.write('echo ============================================================\n')
        f.write('echo RECARGA DE TABLAS CON PROBLEMAS\n')
        f.write('echo ============================================================\n')
        f.write('echo Total de tablas a recargar: %d\n' % len(problem_tables))
        f.write('echo.\n')
        f.write('echo IMPORTANTE:\n')
        f.write('echo 1. Asegurese de haber ejecutado 13_truncate_problem_tables.sql\n')
        f.write('echo 2. Las FKs deben estar deshabilitadas\n')
        f.write('echo.\n')
        f.write('pause\n')
        f.write('\n')

        for i, table_name in enumerate(problem_tables, 1):
            f.write(f'echo.\n')
            f.write(f'echo ============================================================\n')
            f.write(f'echo [{i}/{len(problem_tables)}] RECARGANDO: {table_name}\n')
            f.write(f'echo ============================================================\n')
            f.write(f'call reload_{table_name}.bat\n')
            f.write('\n')

        f.write('echo.\n')
        f.write('echo ============================================================\n')
        f.write('echo RECARGA COMPLETA\n')
        f.write('echo ============================================================\n')
        f.write('echo.\n')
        f.write('echo Ahora ejecute el script de analisis para verificar los resultados:\n')
        f.write('echo   python analyze_load_by_table.py\n')
        f.write('echo   python compare_csv_vs_db_direct.py\n')
        f.write('echo.\n')
        f.write('pause\n')

    return master_bat

def main():
    print("=" * 100)
    print("GENERACIÓN DE SCRIPTS DE RECARGA PARA TABLAS CON PROBLEMAS")
    print("=" * 100)
    print()

    csv_dir = 'mxi_data'
    output_dir = 'data_load_scripts'

    problem_tables_with_files = []

    # Verificar qué tablas tienen archivos CSV
    for table_name in PROBLEM_TABLES:
        csv_files = find_csv_files_for_table(table_name, csv_dir)

        if csv_files:
            print(f"  {table_name}: {len(csv_files)} archivo(s) CSV")
            problem_tables_with_files.append((table_name, csv_files))
        else:
            print(f"  {table_name}: SIN ARCHIVOS CSV ENCONTRADOS")

    print()
    print(f"Tablas con archivos CSV: {len(problem_tables_with_files)}")
    print()

    # Generar scripts individuales
    print("Generando scripts de recarga individuales...")
    for table_name, csv_files in problem_tables_with_files:
        bat_file = generate_load_script(table_name, csv_files, output_dir)
        print(f"  Creado: {bat_file}")

    print()

    # Generar script maestro
    print("Generando script maestro...")
    master_bat = generate_master_script([t for t, _ in problem_tables_with_files], output_dir)
    print(f"  Creado: {master_bat}")
    print()

    print("=" * 100)
    print("INSTRUCCIONES DE USO:")
    print("=" * 100)
    print()
    print("1. Truncar las tablas con problemas:")
    print("   sqlplus system/sara1daniel@localhost:1521/MXI_VIVA @generated_sql\\13_truncate_problem_tables.sql")
    print()
    print("2. Deshabilitar FKs (si aún no lo hizo):")
    print("   sqlplus system/sara1daniel@localhost:1521/MXI_VIVA @generated_sql\\11_disable_fks_simple.sql")
    print()
    print("3. Ejecutar la recarga:")
    print("   cd data_load_scripts")
    print("   reload_all_problem_tables.bat")
    print()
    print("4. Habilitar FKs:")
    print("   sqlplus system/sara1daniel@localhost:1521/MXI_VIVA @generated_sql\\12_enable_fks_simple.sql")
    print()
    print("5. Analizar resultados:")
    print("   python analyze_load_by_table.py")
    print("   python compare_csv_vs_db_direct.py")
    print()

if __name__ == "__main__":
    main()
