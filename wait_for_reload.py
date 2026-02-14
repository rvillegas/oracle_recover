#!/usr/bin/env python3
"""
Espera a que termine la recarga y ejecuta verificación
"""

import time
import os
import glob
import subprocess
from datetime import datetime
from colors import Colors

def count_recent_logs():
    """Cuenta archivos de log recientes (últimos 20 minutos)"""
    log_dir = 'data_load_logs'
    now = time.time()
    count = 0

    for log_file in glob.glob(os.path.join(log_dir, '*.log')):
        mtime = os.path.getmtime(log_file)
        # Archivos de los últimos 20 minutos
        if now - mtime < 1200:
            size = os.path.getsize(log_file)
            if size > 0:  # Solo contar completados
                count += 1

    return count

def check_if_running():
    """Verifica si hay archivos .log recientes de tamaño 0 (en progreso)"""
    log_dir = 'data_load_logs'
    now = time.time()

    for log_file in glob.glob(os.path.join(log_dir, '*.log')):
        mtime = os.path.getmtime(log_file)
        # Solo últimos 5 minutos
        if now - mtime < 300:
            size = os.path.getsize(log_file)
            if size == 0:
                return True, os.path.basename(log_file)

    return False, None

def main():
    print(Colors.header("=" * 100))
    print(Colors.header("ESPERANDO FINALIZACIÓN DE RECARGA"))
    print(Colors.header("=" * 100))
    print()

    total_expected = 34
    last_count = 0
    no_change_cycles = 0

    while True:
        current_count = count_recent_logs()
        is_running, current_file = check_if_running()

        timestamp = datetime.now().strftime('%H:%M:%S')

        if current_count != last_count:
            print(f"{Colors.info(timestamp)} - Completados: {current_count}/{total_expected} ({Colors.percentage(current_count, total_expected)})")
            last_count = current_count
            no_change_cycles = 0

        if is_running:
            if no_change_cycles % 6 == 0:  # Cada 6 ciclos (6 minutos)
                print(f"{Colors.dim(timestamp)} - En progreso: {current_file}")
            no_change_cycles += 1
        else:
            # No hay archivos en progreso
            if current_count >= total_expected:
                print()
                print(Colors.header("=" * 100))
                print(Colors.success("¡RECARGA COMPLETADA!"))
                print(Colors.header("=" * 100))
                print()
                break
            else:
                # Puede ser que ya terminó pero aún no procesó todos
                if no_change_cycles > 3:  # 3 minutos sin cambios
                    print()
                    print(Colors.warning(f"No hay actividad reciente. Completados: {current_count}/{total_expected}"))
                    print()
                    break
                no_change_cycles += 1

        time.sleep(60)  # Verificar cada minuto

    # Ejecutar verificación
    print(Colors.info("Ejecutando verificación de resultados..."))
    print()

    try:
        subprocess.run(['python', 'compare_csv_vs_db_colored.py'], check=True)
    except Exception as e:
        print(Colors.error(f"Error ejecutando verificación: {e}"))
        print(Colors.warning("Ejecuta manualmente: python compare_csv_vs_db_colored.py"))

if __name__ == "__main__":
    main()
