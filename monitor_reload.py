#!/usr/bin/env python3
"""
Monitor de progreso de recarga en tiempo real
"""

import time
import os
import glob
from datetime import datetime
from colors import Colors

def check_reload_status():
    """Verifica el estado actual de la recarga"""

    # Contar archivos de log recientes (últimos 10 minutos)
    log_dir = 'data_load_logs'
    now = time.time()
    recent_logs = []

    for log_file in glob.glob(os.path.join(log_dir, '*.log')):
        mtime = os.path.getmtime(log_file)
        if now - mtime < 600:  # Últimos 10 minutos
            recent_logs.append((log_file, mtime))

    recent_logs.sort(key=lambda x: x[1], reverse=True)

    # Verificar si hay archivos de log en progreso
    in_progress = []
    for log_file, mtime in recent_logs[:5]:
        size = os.path.getsize(log_file)
        if size == 0:
            in_progress.append(os.path.basename(log_file))

    return recent_logs, in_progress

def count_completed_files():
    """Cuenta archivos completados exitosamente"""
    log_dir = 'data_load_logs'
    success_count = 0
    error_count = 0

    # Buscar logs recientes (últimos 15 minutos)
    now = time.time()
    recent_logs = []

    for log_file in glob.glob(os.path.join(log_dir, '*.log')):
        mtime = os.path.getmtime(log_file)
        if now - mtime < 900:  # Últimos 15 minutos
            recent_logs.append(log_file)

    for log_file in recent_logs:
        try:
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            # Buscar indicador de éxito
            if 'Rows successfully loaded' in content:
                # Extraer número de registros cargados
                import re
                match = re.search(r'(\d+)\s+Rows successfully loaded', content)
                if match:
                    loaded = int(match.group(1))
                    if loaded > 0:
                        success_count += 1
                    else:
                        error_count += 1
        except:
            pass

    return success_count, error_count

def main():
    print(Colors.header("=" * 100))
    print(Colors.header("MONITOR DE RECARGA EN TIEMPO REAL"))
    print(Colors.header("=" * 100))
    print()

    print(Colors.info("Objetivo: 34 archivos totales"))
    print(Colors.info("Presiona Ctrl+C para salir"))
    print()

    total_files = 34
    check_interval = 60  # Verificar cada 60 segundos

    try:
        while True:
            os.system('cls' if os.name == 'nt' else 'clear')

            print(Colors.header("=" * 100))
            print(Colors.header(f"MONITOR DE RECARGA - {datetime.now().strftime('%H:%M:%S')}"))
            print(Colors.header("=" * 100))
            print()

            success, errors = count_completed_files()
            completed = success + errors

            # Calcular progreso
            progress_pct = (completed / total_files) * 100 if total_files > 0 else 0

            print(Colors.info(f"Archivos completados: {completed}/{total_files}"))
            print(Colors.success(f"  ✓ Exitosos: {success}"))
            if errors > 0:
                print(Colors.error(f"  ✗ Con errores: {errors}"))
            else:
                print(Colors.dim(f"  ✗ Con errores: {errors}"))

            print()
            print(Colors.percentage(completed, total_files) + f" ({progress_pct:.1f}%)")
            print()

            # Mostrar archivos en progreso
            recent_logs, in_progress = check_reload_status()

            if in_progress:
                print(Colors.warning(f"En progreso: {len(in_progress)} archivo(s)"))
                for log_name in in_progress[:3]:
                    print(Colors.dim(f"  - {log_name}"))
                print()

            # Mostrar últimos 3 completados
            if recent_logs:
                print(Colors.info("Últimos archivos procesados:"))
                for log_file, mtime in recent_logs[:3]:
                    basename = os.path.basename(log_file)
                    time_str = datetime.fromtimestamp(mtime).strftime('%H:%M:%S')
                    size = os.path.getsize(log_file)

                    if size == 0:
                        status = Colors.warning("[EN PROGRESO]")
                    else:
                        # Verificar si tiene errores
                        try:
                            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                                content = f.read()

                            if 'Rows successfully loaded' in content:
                                import re
                                match = re.search(r'(\d+)\s+Rows successfully loaded', content)
                                if match and int(match.group(1)) > 0:
                                    status = Colors.success("[OK]")
                                else:
                                    status = Colors.error("[ERROR]")
                            else:
                                status = Colors.error("[ERROR]")
                        except:
                            status = Colors.dim("[?]")

                    print(Colors.dim(f"  {time_str}") + f" {status} {basename}")
                print()

            # Verificar si completó
            if completed >= total_files:
                print()
                print(Colors.header("=" * 100))
                print(Colors.success("¡RECARGA COMPLETADA!"))
                print(Colors.header("=" * 100))
                print()
                print(Colors.info(f"Total: {success} exitosos, {errors} errores"))
                print()
                print(Colors.warning("Ejecuta 'python compare_csv_vs_db_colored.py' para verificar resultados"))
                break

            print(Colors.dim(f"Próxima actualización en {check_interval}s..."))
            time.sleep(check_interval)

    except KeyboardInterrupt:
        print()
        print(Colors.warning("Monitor detenido por el usuario"))
        print()

if __name__ == "__main__":
    main()
