import json
import sys

def inspect_table(table_name):
    file_path = 'schema_dump.json'
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    tables = data.get('tables', {})
    if table_name not in tables:
        print(f"Table {table_name} not found in dump.")
        return

    t = tables[table_name]
    print(f"\n=== TABLE: {table_name} ===")
    print(f"Rows: {t['num_rows']}")
    
    print("\n--- Columns ---")
    for col in t['columns']:
        nullable = "NULL" if col['nullable'] == 'Y' else "NOT NULL"
        print(f"{col['name']:<30} {col['type']}({col['length']}) {nullable}")

    print("\n--- Indexes ---")
    if t['indexes']:
        for idx in t['indexes']:
            uniq = "UNIQUE" if idx['unique'] == 'UNIQUE' else "NON-UNIQUE"
            print(f"{idx['name']} ({uniq}): {', '.join(idx['columns'])}")
    else:
        print("No indexes found.")

    print("\n--- Constraints ---")
    if t['constraints']:
        for c in t['constraints']:
            print(f"{c['name']} ({c['type']})")
    else:
        print("No constraints found.")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        for t in sys.argv[1:]:
            inspect_table(t)
