import json

def generate_top_tables_er():
    file_path = 'schema_dump.json'
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    tables = data.get('tables', {})
    
    # Get top 50 tables by row count
    sorted_tables = sorted(
        [(name, details) for name, details in tables.items()],
        key=lambda x: x[1].get('num_rows') or 0,
        reverse=True
    )[:50]
    
    top_tables = {name: details for name, details in sorted_tables}
    
    print(f"Selected top {len(top_tables)} tables by row count")
    
    # Generate Mermaid diagram
    mermaid_lines = ["erDiagram"]
    
    relationships = []
    
    for table_name, details in top_tables.items():
        # Find FK relationships within top tables
        for constraint in details.get('constraints', []):
            if constraint['type'] == 'R':  # Foreign Key
                ref_constraint = constraint.get('related_constraint')
                if ref_constraint:
                    for ref_table, ref_details in top_tables.items():
                        for ref_c in ref_details.get('constraints', []):
                            if ref_c['name'] == ref_constraint and ref_c['type'] == 'P':
                                rel = f'    {ref_table} ||--o{{ {table_name} : "has"'
                                if rel not in relationships:
                                    relationships.append(rel)
    
    mermaid_lines.extend(relationships)
    mermaid_content = '\n'.join(mermaid_lines)
    
    with open('schema_er_top50.mmd', 'w') as f:
        f.write(mermaid_content)
    
    print(f"Created Mermaid diagram for top 50 tables with {len(relationships)} relationships")
    
    # Generate GraphViz DOT with clusters for table groups
    dot_lines = [
        'digraph SchemaTop50 {',
        '    rankdir=TB;',
        '    node [shape=box, style=rounded, fontname="Arial"];',
        '    edge [color=gray50];',
        ''
    ]
    
    # Group tables by prefix
    table_groups = {}
    for table_name in top_tables.keys():
        prefix = table_name.split('_')[0] if '_' in table_name else 'OTHER'
        if prefix not in table_groups:
            table_groups[prefix] = []
        table_groups[prefix].append(table_name)
    
    # Add tables grouped by prefix
    cluster_id = 0
    for prefix, table_list in sorted(table_groups.items()):
        if len(table_list) > 1:  # Only create clusters for groups with multiple tables
            dot_lines.append(f'    subgraph cluster_{cluster_id} {{')
            dot_lines.append(f'        label = "{prefix} Tables";')
            dot_lines.append('        style=filled;')
            dot_lines.append('        color=lightgrey;')
            for table_name in table_list:
                rows = top_tables[table_name].get('num_rows') or 0
                label = f'{table_name}\\n{rows:,} rows'
                dot_lines.append(f'        "{table_name}" [label="{label}"];')
            dot_lines.append('    }')
            cluster_id += 1
        else:
            # Single tables outside clusters
            table_name = table_list[0]
            rows = top_tables[table_name].get('num_rows') or 0
            label = f'{table_name}\\n{rows:,} rows'
            dot_lines.append(f'    "{table_name}" [label="{label}"];')
    
    dot_lines.append('')
    
    # Add relationships
    for table_name, details in top_tables.items():
        for constraint in details.get('constraints', []):
            if constraint['type'] == 'R':
                ref_constraint = constraint.get('related_constraint')
                if ref_constraint:
                    for ref_table, ref_details in top_tables.items():
                        for ref_c in ref_details.get('constraints', []):
                            if ref_c['name'] == ref_constraint and ref_c['type'] == 'P':
                                dot_lines.append(f'    "{ref_table}" -> "{table_name}" [label="{constraint["name"][:20]}"];')
    
    dot_lines.append('}')
    
    dot_content = '\n'.join(dot_lines)
    
    with open('schema_er_top50.dot', 'w') as f:
        f.write(dot_content)
    
    print("Created GraphViz DOT diagram for top 50 tables")
    
    # Create detailed table list
    report_lines = [
        "# Top 50 Tables by Row Count\n",
        "| Rank | Table Name | Row Count | Primary Key | Foreign Keys |",
        "|------|------------|-----------|-------------|--------------|"
    ]
    
    for i, (table_name, details) in enumerate(sorted_tables[:50], 1):
        rows = details.get('num_rows') or 0
        
        # Find PK
        pk_constraints = [c for c in details.get('constraints', []) if c['type'] == 'P']
        pk = 'Yes' if pk_constraints else 'No'
        
        # Count FKs
        fk_count = len([c for c in details.get('constraints', []) if c['type'] == 'R'])
        
        report_lines.append(f"| {i} | {table_name} | {rows:,} | {pk} | {fk_count} |")
    
    with open('top50_tables_report.md', 'w') as f:
        f.write('\n'.join(report_lines))
    
    print("Created top 50 tables report")
    
    print("\nTo visualize:")
    print("  1. Open schema_er_top50.mmd in VS Code with Mermaid extension")
    print("  2. Or convert DOT to image:")
    print("     dot -Tpng schema_er_top50.dot -o schema_er_top50.png")
    print("     dot -Tsvg schema_er_top50.dot -o schema_er_top50.svg")

if __name__ == "__main__":
    generate_top_tables_er()
