import json

def generate_er_diagram():
    file_path = 'schema_dump.json'
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    tables = data.get('tables', {})
    
    # Filter to tables with significant data (> 100 rows) or important empty tables
    important_tables = {}
    for name, details in tables.items():
        rows = details.get('num_rows') or 0
        has_constraints = len(details.get('constraints', [])) > 0
        
        # Include if: has many rows OR has constraints (relationships)
        if rows > 100 or (has_constraints and not name.startswith('LOGMNR') and not name.startswith('MVIEW$')):
            important_tables[name] = details
    
    print(f"Selected {len(important_tables)} important tables out of {len(tables)} total")
    
    # Generate Mermaid diagram
    print("\n=== Generating Mermaid Diagram ===")
    mermaid_lines = ["erDiagram"]
    
    # Track relationships to avoid duplicates
    relationships = []
    
    for table_name, details in important_tables.items():
        # Add table with some key columns
        columns = details.get('columns', [])[:5]  # First 5 columns only
        
        # Find FK relationships
        for constraint in details.get('constraints', []):
            if constraint['type'] == 'R':  # Foreign Key
                # Try to find the referenced table
                ref_constraint = constraint.get('related_constraint')
                if ref_constraint:
                    # Find which table has this constraint
                    for ref_table, ref_details in important_tables.items():
                        for ref_c in ref_details.get('constraints', []):
                            if ref_c['name'] == ref_constraint and ref_c['type'] == 'P':
                                # Found the relationship
                                rel = f'    {ref_table} ||--o{{ {table_name} : "references"'
                                if rel not in relationships:
                                    relationships.append(rel)
    
    mermaid_lines.extend(relationships)
    
    mermaid_content = '\n'.join(mermaid_lines)
    
    with open('schema_er_diagram.mmd', 'w') as f:
        f.write(mermaid_content)
    
    print(f"Created Mermaid diagram with {len(relationships)} relationships")
    
    # Generate GraphViz DOT diagram
    print("\n=== Generating GraphViz DOT Diagram ===")
    dot_lines = [
        'digraph Schema {',
        '    rankdir=LR;',
        '    node [shape=record, fontname="Helvetica"];',
        ''
    ]
    
    # Add tables as nodes
    for table_name, details in important_tables.items():
        rows = details.get('num_rows') or 0
        # Simple representation with row count
        label = f'{table_name}\\n({rows:,} rows)'
        dot_lines.append(f'    "{table_name}" [label="{label}"];')
    
    dot_lines.append('')
    
    # Add relationships as edges
    for table_name, details in important_tables.items():
        for constraint in details.get('constraints', []):
            if constraint['type'] == 'R':  # Foreign Key
                ref_constraint = constraint.get('related_constraint')
                if ref_constraint:
                    for ref_table, ref_details in important_tables.items():
                        for ref_c in ref_details.get('constraints', []):
                            if ref_c['name'] == ref_constraint and ref_c['type'] == 'P':
                                dot_lines.append(f'    "{ref_table}" -> "{table_name}";')
    
    dot_lines.append('}')
    
    dot_content = '\n'.join(dot_lines)
    
    with open('schema_er_diagram.dot', 'w') as f:
        f.write(dot_content)
    
    print("Created GraphViz DOT diagram")
    print("\nTo convert DOT to image (if GraphViz is installed):")
    print("  dot -Tpng schema_er_diagram.dot -o schema_er_diagram.png")
    print("  dot -Tsvg schema_er_diagram.dot -o schema_er_diagram.svg")
    
    # Generate a simplified text report of relationships
    print("\n=== Generating Relationship Report ===")
    report_lines = [
        "# Schema Relationships Report",
        f"\nTotal Tables Analyzed: {len(important_tables)}",
        f"Total Relationships: {len(relationships)}",
        "\n## Foreign Key Relationships\n"
    ]
    
    for table_name, details in sorted(important_tables.items()):
        fks = [c for c in details.get('constraints', []) if c['type'] == 'R']
        if fks:
            report_lines.append(f"\n### {table_name}")
            for fk in fks:
                report_lines.append(f"  - {fk['name']}")
    
    with open('schema_relationships.txt', 'w') as f:
        f.write('\n'.join(report_lines))
    
    print("Created relationship report")
    print("\nFiles created:")
    print("  - schema_er_diagram.mmd (Mermaid)")
    print("  - schema_er_diagram.dot (GraphViz)")
    print("  - schema_relationships.txt (Text report)")

if __name__ == "__main__":
    generate_er_diagram()
