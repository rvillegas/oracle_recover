#!/usr/bin/env python3
"""
Genera CSV de DIM_TIME basado en los IDs requeridos por FCT_INV_OIL
"""

import csv
from datetime import datetime

# Leer DIM_TIME_IDs únicos de FCT_INV_OIL
dim_time_ids = set()

with open('mxi_data/FCT_INV_OIL.csv', 'r', encoding='utf-8', errors='ignore') as f:
    reader = csv.DictReader(f, delimiter='|')
    for row in reader:
        if 'DIM_TIME_ID' in row and row['DIM_TIME_ID']:
            dim_time_ids.add(row['DIM_TIME_ID'])

print(f'DIM_TIME_IDs únicos: {len(dim_time_ids)}')

# Ordenar IDs
sorted_ids = sorted(list(dim_time_ids))

# Generar CSV
output_file = 'mxi_data/DIM_TIME.csv'

with open(output_file, 'w', encoding='utf-8', newline='') as f:
    # Header (13 columnas según DESC DIM_TIME)
    header = [
        'DIM_TIME_ID',
        'DAY_TIMESTAMP',
        'DAY_NUMBERINWEEK',
        'DAY_NUMBERINMONTH',
        'DAY_NUMBERINYEAR',
        'WEEK_NUMBERINYEAR',
        'MONTH_NUMBERINYEAR',
        'YEAR_KEY',
        'RSTAT_CD',
        'CREATION_DT',
        'REVISION_DT',
        'REVISION_DB_ID',
        'REVISION_USER'
    ]

    f.write('|'.join(header) + '\n')

    # Generar registros
    for dim_time_id in sorted_ids:
        # Parsear fecha de DIM_TIME_ID (formato YYYYMMDD)
        try:
            year = int(dim_time_id[:4])
            month = int(dim_time_id[4:6])
            day = int(dim_time_id[6:8])

            date = datetime(year, month, day)

            # Calcular valores
            day_timestamp = date.strftime('%Y-%m-%d 00:00:00')
            day_numberinweek = date.isoweekday()  # 1=Lunes, 7=Domingo
            day_numberinmonth = day
            day_numberinyear = date.timetuple().tm_yday
            week_numberinyear = date.isocalendar()[1]
            month_numberinyear = month
            year_key = year
            rstat_cd = 0  # Activo
            creation_dt = '2025-11-13 22:00:00'
            revision_dt = '2025-11-13 22:00:00'
            revision_db_id = 4030000
            revision_user = 'ADMIN'

            # Escribir fila
            row = [
                str(dim_time_id),
                day_timestamp,
                str(day_numberinweek),
                str(day_numberinmonth),
                str(day_numberinyear),
                str(week_numberinyear),
                str(month_numberinyear),
                str(year_key),
                str(rstat_cd),
                creation_dt,
                revision_dt,
                str(revision_db_id),
                revision_user
            ]

            f.write('|'.join(row) + '\n')

        except Exception as e:
            print(f'Error procesando {dim_time_id}: {e}')
            continue

print(f'\nCSV generado: {output_file}')
print(f'Total de registros: {len(sorted_ids)}')
print(f'\nRango de fechas:')
print(f'  Desde: {sorted_ids[0]} ({datetime.strptime(sorted_ids[0], "%Y%m%d").strftime("%Y-%m-%d")})')
print(f'  Hasta: {sorted_ids[-1]} ({datetime.strptime(sorted_ids[-1], "%Y%m%d").strftime("%Y-%m-%d")})')
print()
print('Siguiente paso: Revisar y ajustar mxi_data/DIM_TIME.csv si es necesario')
print('Luego cargar con:')
print('  sqlldr system/sara1daniel@localhost:1521/MXI_VIVA control=data_load_scripts/DIM_TIME.ctl data=mxi_data/DIM_TIME.csv log=data_load_logs/DIM_TIME.log bad=data_load_logs/DIM_TIME.bad errors=999999 skip=1')
