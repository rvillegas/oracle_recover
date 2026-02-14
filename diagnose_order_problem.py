#!/usr/bin/env python3
"""
Diagnostica problemas de orden de columnas comparando CSV vs CTL
"""

import os
import re

def get_csv_header(csv_file):
    """Lee el header de un CSV"""
    try:
        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
            header = f.readline().strip()
            return [col.strip() for col in header.split('|')]
    except:
        return None

def get_ctl_columns(ctl_file):
    """Lee las columnas del archivo CTL"""
    try:
        with open(ctl_file, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # Buscar sección entre paréntesis
        match = re.search(r'\((.*?)\)', content, re.DOTALL)
        if not match:
            return None

        columns_section = match.group(1)
        columns = []

        for line in columns_section.split('\n'):
            line = line.strip()
            if not line or line.startswith('--'):
                continue

            # Extraer nombre de columna (antes de coma, espacio, DATE, TIMESTAMP, etc.)
            # Remover coma final si existe
            line = line.rstrip(',')

            col_match = re.match(r'(\w+)', line)
            if col_match:
                col_name = col_match.group(1)
                # Evitar duplicados
                if col_name not in columns:
                    columns.append(col_name)

        return columns
    except:
        return None

def main():
    print("DIAGNÓSTICO DE ORDEN DE COLUMNAS")
    print("=" * 100)
    print()

    # Tablas problemáticas conocidas
    problem_tables = [
        'EVT_EVENT',
        'EVT_STAGE',
        'INV_INV',
        'INV_CURR_USAGE',
        'EVT_INV_USAGE',
        'EVT_SCHED_DEAD'
    ]

    for table in problem_tables:
        print(f"\n{table}:")
        print("-" * 100)

        # Buscar primer CSV
        csv_file = None
        for fname in os.listdir('mxi_data'):
            if fname.startswith(table) and fname.endswith('.csv'):
                csv_file = os.path.join('mxi_data', fname)
                break

        if not csv_file:
            print(f"  No se encontró CSV")
            continue

        ctl_file = os.path.join('data_load_scripts', f'{table}.ctl')
        if not os.path.exists(ctl_file):
            print(f"  No se encontró CTL")
            continue

        csv_cols = get_csv_header(csv_file)
        ctl_cols = get_ctl_columns(ctl_file)

        if not csv_cols or not ctl_cols:
            print(f"  Error leyendo archivos")
            continue

        print(f"  CSV: {len(csv_cols)} columnas")
        print(f"  CTL: {len(ctl_cols)} columnas")

        # Comparar
        if len(csv_cols) != len(ctl_cols):
            print(f"  [ERROR] DIFERENTE NUMERO DE COLUMNAS")
        else:
            mismatches = []
            for i, (csv_col, ctl_col) in enumerate(zip(csv_cols, ctl_cols)):
                if csv_col != ctl_col:
                    mismatches.append((i, csv_col, ctl_col))

            if mismatches:
                print(f"  [ERROR] {len(mismatches)} COLUMNAS EN ORDEN INCORRECTO:")
                for pos, csv_col, ctl_col in mismatches[:5]:
                    print(f"     Posicion {pos}: CSV={csv_col}, CTL={ctl_col}")
                if len(mismatches) > 5:
                    print(f"     ... y {len(mismatches)-5} mas")
            else:
                print(f"  [OK] Orden correcto")

        # Verificar caso específico ALT_ID/RSTAT_CD
        if 'ALT_ID' in csv_cols and 'RSTAT_CD' in csv_cols:
            csv_alt_idx = csv_cols.index('ALT_ID')
            csv_rstat_idx = csv_cols.index('RSTAT_CD')
            ctl_alt_idx = ctl_cols.index('ALT_ID') if 'ALT_ID' in ctl_cols else -1
            ctl_rstat_idx = ctl_cols.index('RSTAT_CD') if 'RSTAT_CD' in ctl_cols else -1

            print(f"\n  ALT_ID/RSTAT_CD:")
            print(f"    CSV:  ALT_ID={csv_alt_idx}, RSTAT_CD={csv_rstat_idx}")
            print(f"    CTL:  ALT_ID={ctl_alt_idx}, RSTAT_CD={ctl_rstat_idx}")

            if csv_alt_idx != ctl_alt_idx or csv_rstat_idx != ctl_rstat_idx:
                print(f"    [ERROR] ORDEN INCORRECTO - Esto causa ORA-01722")

if __name__ == "__main__":
    main()
