import json
import os

def generate_mxi_er_diagram():
    file_path = 'schema_dump.json'
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    all_tables = data.get('tables', {})
    
    # Get table names from mxi_data folder
    mxi_data_dir = 'mxi_data'
    mxi_table_names = set()
    
    for filename in os.listdir(mxi_data_dir):
        if filename.endswith('.csv'):
            # Extract table name (remove .csv and handle numbered files like EVT_EVENT_1.csv)
            table_name = filename.replace('.csv', '')
            # Remove trailing numbers (e.g., EVT_EVENT_1 -> EVT_EVENT)
            if '_' in table_name:
                parts = table_name.split('_')
                if parts[-1].isdigit():
                    table_name = '_'.join(parts[:-1])
            mxi_table_names.add(table_name)
    
    print(f"Found {len(mxi_table_names)} unique MXI tables from CSV files")
    
    # Filter schema dump to only MXI tables
    mxi_tables = {name: details for name, details in all_tables.items() if name in mxi_table_names}
    
    print(f"Matched {len(mxi_tables)} tables in schema dump")
    
    # Generate Mermaid diagram
    print("\n=== Generating Mermaid Diagram for MXI Tables ===")
    mermaid_lines = ["erDiagram"]
    
    relationships = []
    
    for table_name, details in mxi_tables.items():
        # Find FK relationships within MXI tables
        for constraint in details.get('constraints', []):
            if constraint['type'] == 'R':  # Foreign Key
                ref_constraint = constraint.get('related_constraint')
                if ref_constraint:
                    for ref_table, ref_details in mxi_tables.items():
                        for ref_c in ref_details.get('constraints', []):
                            if ref_c['name'] == ref_constraint and ref_c['type'] == 'P':
                                rel = f'    {ref_table} ||--o{{ {table_name} : "{constraint["name"]}"'
                                if rel not in relationships:
                                    relationships.append(rel)
    
    mermaid_lines.extend(relationships)
    mermaid_content = '\n'.join(mermaid_lines)
    
    with open('mxi_er_diagram.mmd', 'w') as f:
        f.write(mermaid_content)
    
    print(f"Created Mermaid diagram with {len(relationships)} relationships")
    
    # Generate GraphViz DOT with table grouping by prefix
    print("\n=== Generating GraphViz DOT Diagram ===")
    dot_lines = [
        'digraph MXI_Schema {',
        '    rankdir=TB;',
        '    node [shape=record, style=rounded, fontname="Arial", fontsize=10];',
        '    edge [color=gray50, fontsize=8];',
        '    splines=ortho;',
        '    nodesep=0.5;',
        '    ranksep=1.0;',
        ''
    ]
    
    # Group tables by prefix for better organization
    table_groups = {}
    for table_name, details in mxi_tables.items():
        prefix = table_name.split('_')[0] if '_' in table_name else 'OTHER'
        if prefix not in table_groups:
            table_groups[prefix] = []
        table_groups[prefix].append((table_name, details))
    
    # Add tables grouped by prefix
    cluster_id = 0
    colors = ['lightblue', 'lightgreen', 'lightyellow', 'lightcyan', 'lightpink', 'lavender']
    
    for prefix, table_list in sorted(table_groups.items()):
        if len(table_list) > 2:  # Only cluster groups with 3+ tables
            color = colors[cluster_id % len(colors)]
            dot_lines.append(f'    subgraph cluster_{cluster_id} {{')
            dot_lines.append(f'        label = "{prefix} Tables";')
            dot_lines.append('        style=filled;')
            dot_lines.append(f'        color={color};')
            dot_lines.append('        fontsize=12;')
            dot_lines.append('        fontname="Arial Bold";')
            
            for table_name, details in sorted(table_list):
                rows = details.get('num_rows') or 0
                # Count columns, FK constraints
                col_count = len(details.get('columns', []))
                fk_count = len([c for c in details.get('constraints', []) if c['type'] == 'R'])
                pk_count = len([c for c in details.get('constraints', []) if c['type'] == 'P'])
                
                pk_ind = 'PK' if pk_count > 0 else ''
                label = f'{table_name}\\n({rows:,} rows, {col_count} cols)\\n{pk_ind}'
                dot_lines.append(f'        "{table_name}" [label="{label}"];')
            
            dot_lines.append('    }')
            cluster_id += 1
        else:
            for table_name, details in table_list:
                rows = details.get('num_rows') or 0
                col_count = len(details.get('columns', []))
                pk_count = len([c for c in details.get('constraints', []) if c['type'] == 'P'])
                pk_ind = 'PK' if pk_count > 0 else ''
                label = f'{table_name}\\n({rows:,} rows)\\n{pk_ind}'
                dot_lines.append(f'    "{table_name}" [label="{label}"];')
    
    dot_lines.append('')
    
    # Add relationships
    for table_name, details in mxi_tables.items():
        for constraint in details.get('constraints', []):
            if constraint['type'] == 'R':
                ref_constraint = constraint.get('related_constraint')
                if ref_constraint:
                    for ref_table, ref_details in mxi_tables.items():
                        for ref_c in ref_details.get('constraints', []):
                            if ref_c['name'] == ref_constraint and ref_c['type'] == 'P':
                                # Shorten constraint name for label
                                short_name = constraint['name'][:20]
                                dot_lines.append(f'    "{ref_table}" -> "{table_name}" [label="{short_name}"];')
    
    dot_lines.append('}')
    
    dot_content = '\n'.join(dot_lines)
    
    with open('mxi_er_diagram.dot', 'w') as f:
        f.write(dot_content)
    
    print("Created GraphViz DOT diagram")
    
    # Generate summary report
    report_lines = [
        "# MXI Schema ER Diagram Report\n",
        f"Total MXI Tables: {len(mxi_tables)}",
        f"Total Relationships: {len(relationships)}\n",
        "## Table Groups by Prefix\n"
    ]
    
    for prefix, table_list in sorted(table_groups.items(), key=lambda x: len(x[1]), reverse=True):
        report_lines.append(f"\n### {prefix} Tables ({len(table_list)} tables)")
        for table_name, details in sorted(table_list):
            rows = details.get('num_rows') or 0
            pk_count = len([c for c in details.get('constraints', []) if c['type'] == 'P'])
            fk_count = len([c for c in details.get('constraints', []) if c['type'] == 'R'])
            pk_str = 'PK' if pk_count > 0 else 'NO PK'
            report_lines.append(f"  - {table_name}: {rows:,} rows, {fk_count} FKs [{pk_str}]")
    
    with open('mxi_er_report.md', 'w') as f:
        f.write('\n'.join(report_lines))
    
    print("Created MXI ER report")
    
    print("\nFiles created:")
    print("  - mxi_er_diagram.mmd (Mermaid - for VS Code)")
    print("  - mxi_er_diagram.dot (GraphViz)")
    print("  - mxi_er_report.md (Summary report)")
    print("\nTo convert DOT to image:")
    print("  dot -Tpng mxi_er_diagram.dot -o mxi_er_diagram.png")
    print("  dot -Tsvg mxi_er_diagram.dot -o mxi_er_diagram.svg")
    print("  dot -Tpdf mxi_er_diagram.dot -o mxi_er_diagram.pdf")

if __name__ == "__main__":
    generate_mxi_er_diagram()
