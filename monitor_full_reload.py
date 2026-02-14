#!/usr/bin/env python3
"""
Monitor de recarga completa - Reporta cada 2 minutos
"""

import time
import os
import glob
import re
from datetime import datetime, timedelta
from colors import Colors

def count_logs_with_data():
    """Cuenta archivos .log que tienen registros cargados"""
    log_dir = 'data_load_logs'
    success_count = 0
    error_count = 0
    total_loaded = 0
    total_rejected = 0

    # Buscar logs recientes (últimos 30 minutos)
    now = time.time()
    recent_logs = []

    for log_file in glob.glob(os.path.join(log_dir, '*.log')):
        mtime = os.path.getmtime(log_file)
        if now - mtime < 1800:  # Últimos 30 minutos
            recent_logs.append(log_file)

    for log_file in recent_logs:
        try:
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            # Extraer estadísticas
            loaded_match = re.search(r'(\d+)\s+Rows successfully loaded', content)
            rejected_match = re.search(r'(\d+)\s+Rows not loaded due to data errors', content)

            if loaded_match:
                loaded = int(loaded_match.group(1))
                rejected = int(rejected_match.group(1)) if rejected_match else 0

                total_loaded += loaded
                total_rejected += rejected

                if loaded > 0 and rejected < loaded:
                    success_count += 1
                elif rejected > loaded:
                    error_count += 1
        except:
            pass

    return {
        'success': success_count,
        'error': error_count,
        'total': success_count + error_count,
        'loaded': total_loaded,
        'rejected': total_rejected
    }

def get_latest_files():
    """Obtiene los últimos 5 archivos procesados"""
    log_dir = 'data_load_logs'
    logs = []

    for log_file in glob.glob(os.path.join(log_dir, '*.log')):
        mtime = os.path.getmtime(log_file)
        size = os.path.getsize(log_file)
        logs.append((log_file, mtime, size))

    logs.sort(key=lambda x: x[1], reverse=True)
    return logs[:5]

def format_duration(seconds):
    """Formatea duración en formato legible"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"

def main():
    print(Colors.header("=" * 100))
    print(Colors.header("MONITOR DE RECARGA COMPLETA"))
    print(Colors.header("=" * 100))
    print()

    print(Colors.info("Iniciando monitoreo - Reporte cada 2 minutos"))
    print(Colors.info("Presiona Ctrl+C para detener el monitoreo"))
    print()

    start_time = time.time()
    cycle = 0

    try:
        while True:
            cycle += 1
            current_time = datetime.now().strftime('%H:%M:%S')
            elapsed = time.time() - start_time

            # Limpiar pantalla
            os.system('cls' if os.name == 'nt' else 'clear')

            print(Colors.header("=" * 100))
            print(Colors.header(f"RECARGA COMPLETA - {current_time} (Ciclo #{cycle})"))
            print(Colors.header("=" * 100))
            print()

            # Obtener estadísticas
            stats = count_logs_with_data()
            latest_files = get_latest_files()

            # Mostrar progreso
            print(Colors.bold("PROGRESO:"))
            print(f"  Tiempo transcurrido: {Colors.info(format_duration(elapsed))}")
            print(f"  Archivos procesados: {Colors.success(str(stats['total']))}")
            print(f"    - Exitosos: {Colors.success(str(stats['success']))}")
            if stats['error'] > 0:
                print(f"    - Con errores: {Colors.error(str(stats['error']))}")
            print()

            # Mostrar registros
            print(Colors.bold("REGISTROS CARGADOS:"))
            print(f"  Total cargados: {Colors.success(f\"{stats['loaded']:,}\")}")
            if stats['rejected'] > 0:
                print(f"  Total rechazados: {Colors.warning(f\"{stats['rejected']:,}\")}")
                pct = (stats['loaded'] / (stats['loaded'] + stats['rejected']) * 100) if (stats['loaded'] + stats['rejected']) > 0 else 0
                print(f"  Tasa de éxito: {Colors.percentage(stats['loaded'], stats['loaded'] + stats['rejected'])}")
            print()

            # Mostrar últimos archivos
            print(Colors.bold("ÚLTIMOS ARCHIVOS PROCESADOS:"))
            for log_file, mtime, size in latest_files:
                basename = os.path.basename(log_file)
                time_str = datetime.fromtimestamp(mtime).strftime('%H:%M:%S')

                if size == 0:
                    status = Colors.warning("[EN PROGRESO]")
                else:
                    # Verificar si tiene errores
                    try:
                        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()

                        loaded_match = re.search(r'(\d+)\s+Rows successfully loaded', content)
                        if loaded_match:
                            loaded = int(loaded_match.group(1))
                            if loaded > 0:
                                status = Colors.success(f"[OK - {loaded:,} registros]")
                            else:
                                status = Colors.error("[ERROR]")
                        else:
                            status = Colors.dim("[?]")
                    except:
                        status = Colors.dim("[?]")

                print(f"  {Colors.dim(time_str)} {status} {basename}")
            print()

            print(Colors.dim("=" * 100))
            print(Colors.dim("Próximo reporte en 2 minutos..."))

            # Esperar 2 minutos
            time.sleep(120)

    except KeyboardInterrupt:
        print()
        print()
        print(Colors.warning("Monitor detenido por el usuario"))
        print()
        print(Colors.info("Resumen final:"))
        stats = count_logs_with_data()
        print(f"  Archivos procesados: {stats['total']}")
        print(f"  Registros cargados: {stats['loaded']:,}")
        print(f"  Tiempo total: {format_duration(time.time() - start_time)}")
        print()

if __name__ == "__main__":
    main()
