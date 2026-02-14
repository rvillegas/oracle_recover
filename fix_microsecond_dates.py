#!/usr/bin/env python3
"""
Actualiza los archivos .ctl para manejar fechas con microsegundos
"""

import os
import re

def fix_control_file(ctl_file):
    """Actualiza un archivo .ctl para manejar microsegundos en fechas"""
    try:
        with open(ctl_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # Reemplazar DATE "YYYY-MM-DD HH24:MI:SS" por TIMESTAMP "YYYY-MM-DD HH24:MI:SS.FF6"
        # para manejar microsegundos
        original = content

        # Buscar patrones DATE con el formato sin microsegundos
        content = re.sub(
            r'DATE "YYYY-MM-DD HH24:MI:SS"',
            'TIMESTAMP "YYYY-MM-DD HH24:MI:SS.FF6"',
            content
        )

        # También reemplazar DATE con .FF6 por TIMESTAMP (en caso de que ya se haya ejecutado antes)
        content = re.sub(
            r'DATE "YYYY-MM-DD HH24:MI:SS\.FF6"',
            'TIMESTAMP "YYYY-MM-DD HH24:MI:SS.FF6"',
            content
        )

        if content != original:
            with open(ctl_file, 'w', encoding='utf-8') as f:
                f.write(content)
            return True
        return False

    except Exception as e:
        print(f"Error procesando {ctl_file}: {e}")
        return False

def main():
    # Leer lista de tablas con microsegundos
    with open('tables_with_microseconds.txt', 'r') as f:
        tables = [line.strip() for line in f if line.strip()]

    print("=" * 100)
    print("ACTUALIZANDO ARCHIVOS .CTL PARA MANEJAR MICROSEGUNDOS")
    print("=" * 100)
    print()

    ctl_dir = 'data_load_scripts'
    updated = 0
    not_found = 0

    for table_name in sorted(tables):
        ctl_file = os.path.join(ctl_dir, f"{table_name}.ctl")

        if not os.path.exists(ctl_file):
            print(f"  [NO ENCONTRADO] {table_name}.ctl")
            not_found += 1
            continue

        if fix_control_file(ctl_file):
            print(f"  [ACTUALIZADO] {table_name}.ctl")
            updated += 1
        else:
            print(f"  [SIN CAMBIOS] {table_name}.ctl")

    print()
    print(f"Archivos actualizados: {updated}")
    print(f"Archivos no encontrados: {not_found}")
    print()

if __name__ == "__main__":
    main()
