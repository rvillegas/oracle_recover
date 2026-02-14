#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Corregir PKs faltantes con nombres de columnas correctos
"""

import oracledb
from datetime import datetime

DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"

# Mapeo de correcciones de PKs
# tabla: (columnas_correctas)
PK_CORRECTIONS = {
    "ACFT_GROUP": ("ID",),
    "ARC_ASSET": ("ID",),
    "ARC_FAULT": ("ID",),
    "ARC_INV_MAP": ("ID",),
    "ARC_MESSAGE": ("ID",),
    "ARC_TASK": ("ID",),
    "CAPACITY_PATTERN": ("CAPACITY_PATTERN_DB_ID", "CAPACITY_PATTERN_ID"),
    "EQP_PART_VENDOR": ("VENDOR_DB_ID", "VENDOR_ID", "PART_NO_DB_ID", "PART_NO_ID"),
    "EVT_EVENT": ("EVENT_DB_ID", "EVENT_ID"),  # Ya tiene PK? Verificar
    "FAIL_DEFER_REF": ("FAIL_DEFER_REF_DB_ID", "FAIL_DEFER_REF_ID"),
    "FC_MODEL": ("MODEL_DB_ID", "MODEL_ID"),
    "FL_LEG_NOTE": ("FLIGHT_NOTE_ID",),
    "INV_KIT": ("INV_NO_DB_ID", "INV_NO_ID"),
    "INV_OIL_STATUS_LOG": ("INV_NO_DB_ID", "INV_NO_ID", "OIL_STATUS_LOG_ID"),
    "MIM_DB": ("DB_ID",),
    "ORG_CREW_SCHEDULE": ("CREW_SCHEDULE_ID",),
    "ORG_HR": ("HR_DB_ID", "HR_ID"),
    "ORG_VENDOR_ACCOUNT": ("VENDOR_DB_ID", "VENDOR_ID", "ACCOUNT_CD"),
    "PPC_ACTIVITY": ("ACTIVITY_ID",),
    "PPC_LOC_CAPACITY": ("LOCATION_CAPACITY_ID",),
    "PPC_MILESTONE": ("MILESTONE_ID",),
    "PPC_PLAN": ("PLAN_ID",),
    "RECXFR_ASSET": ("ID",),
    "RECXFR_FAULT": ("ID",),
    "RECXFR_INV_MAP": ("ID",),
    "RECXFR_TASK": ("ID",),
    "REF_ACFT_CAP_LEVEL": ("ACFT_CAP_DB_ID", "ACFT_CAP_CD", "ACFT_CAP_LEVEL_DB_ID", "ACFT_CAP_LEVEL_CD"),
    "REF_ENG_UNIT": ("ENG_UNIT_DB_ID", "ENG_UNIT_CD"),
    "REF_INV_COND": ("INV_COND_DB_ID", "INV_COND_CD"),
    "REF_LRP_CONFIG_SEV": ("LRP_CONFIG_SEV_DB_ID", "LRP_CONFIG_SEV_CD"),
    "REF_LRP_DURATION_MODE": ("LRP_DURATION_MODE_CD",),
    "REF_PO_AUTH_LVL_STATUS": ("PO_AUTH_LVL_STATUS_DB_ID", "PO_AUTH_LVL_STATUS_CD"),
    "REF_PO_PAYMENT_INFO": ("PAYMENT_INFO_DB_ID", "PAYMENT_INFO_CD"),
    "REF_QUICKTEXT_TYPE": ("QUICKTEXT_TYPE_CD",),
    "REF_REFERENCE_REQUEST_STATUS": ("REFERENCE_REQUEST_STATUS_CD",),
    "REF_WARRANTY_EVAL_STATUS": ("WARRANTY_EVAL_STATUS_DB_ID", "WARRANTY_EVAL_STATUS_CD"),
    "REF_WARRANTY_STATUS": ("WARRANTY_STATUS_DB_ID", "WARRANTY_STATUS_CD"),
    "REF_WARRANTY_TERMS_STATE": ("WARRANTY_TERMS_STATE_DB_ID", "WARRANTY_TERMS_STATE_CD"),
    "SCHED_PART": ("SCHED_DB_ID", "SCHED_ID", "SCHED_PART_ID"),
    "SD_FAULT_REFERENCE": ("FAULT_REF_DB_ID", "FAULT_REF_ID"),
    "TASK_DEFN": ("TASK_DEFN_DB_ID", "TASK_DEFN_ID"),
    "TASK_SCHED_RULE": ("TASK_DB_ID", "TASK_ID", "DATA_TYPE_DB_ID", "DATA_TYPE_ID"),
    "UTL_PERM_SET": ("ID",),
    "UTL_USER": ("USER_ID",),
    "UTL_WORK_ITEM_TYPE": ("NAME",),
    "WPL_WORK_PACKAGE_SETUP_BLOB": ("ID",),
}

def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)

def main():
    log("=" * 70)
    log("CORRECCIÓN DE PRIMARY KEYS FALTANTES")
    log("=" * 70)

    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    # Verificar PKs actuales
    cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_type = 'P'")
    initial_pks = cursor.fetchone()[0]
    log(f"PKs actuales: {initial_pks}")
    log("")

    created = 0
    failed = 0
    already_exists = 0

    for table, cols in PK_CORRECTIONS.items():
        col_list = ", ".join(cols)
        pk_name = f"PK_{table}"

        stmt = f"ALTER TABLE {table} ADD CONSTRAINT {pk_name} PRIMARY KEY ({col_list})"

        try:
            cursor.execute(stmt)
            created += 1
            log(f"  [OK] {table} ({col_list})")
        except oracledb.Error as e:
            code = e.args[0].code if e.args else 0
            msg = str(e.args[0].message)[:60] if e.args else str(e)[:60]

            if code in [2260, 2261, 2264]:  # Already exists
                already_exists += 1
                log(f"  [--] {table} (ya tiene PK)")
            elif code == 2437:  # Duplicates
                log(f"  [!!] {table}: Datos duplicados - necesita limpieza")
                failed += 1
            else:
                log(f"  [XX] {table}: {msg}")
                failed += 1

    conn.commit()

    # Verificar PKs finales
    cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_type = 'P'")
    final_pks = cursor.fetchone()[0]

    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  PKs iniciales: {initial_pks}")
    log(f"  PKs finales:   {final_pks}")
    log(f"  Creadas:       {created}")
    log(f"  Ya existían:   {already_exists}")
    log(f"  Fallidas:      {failed}")

    conn.close()

if __name__ == "__main__":
    main()
