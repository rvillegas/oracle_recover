variables_type={
'VARCHAR':'Text',
"CHAR":"Text",
"NVARCHAR2":"Text",
"NCHAR":"Text",
'NUMBER':'Number',
'RAW':'Text',
"DATE":"Date",
"Alpha":"Alpha",

}


def save_file(file_name,text):
    try:
        with open(file_name, 'w', encoding='utf-8') as archivo:
            archivo.write(text)
        print(f"El archivo '{file_name}' ha sido actualizado exitosamente.")
    except IOError as e:
        print(f"No se pudo escribir en el archivo: {e}")    

def convert_type(_type):
    for vt,projection_type in variables_type.items():
        if vt in _type:
            return projection_type
    return '?????'
    


def to_pascal_case(name):
    """
    Convierte un nombre con guiones bajos a PascalCase.
    Ejemplo: INV_NO_DB_ID -> InvNoDbId
    """
    return ''.join(word.capitalize() for word in name.lower().split('_'))


def create_views_to_lobbies(sql_file,view_name=None):

    parts=sql_file.rsplit('.',1)
    if len(parts)>1:
        sql_view_file_mxi=parts[0].upper()+'_MXI__VIEW.'+parts[1]
        sql_view_file_ifs=parts[0].upper()+'_IFS__VIEW.'+parts[1]
        parts2=parts[0].split('\\')
        if view_name is None:
            view_name=parts2[-1].upper()
    else:
        sql_view_file='lobbies\\NEW_IFS_VIEW.sql'
    try:
        with open(sql_file, encoding='utf-8') as archivo:
            query = archivo.read()
    except FileNotFoundError:
        print(f"El archivo '{sql_file}' no se encuentra.")
        return
    if view_name is None:
        view_name="TEMP"
    if "alt_id" in query and "org_authority" in query.lower() or "authority_id" in query.lower():
        pass
    else:
        print("Falta org_authority o alt_id alguno de los dos o ambos.")
        return


    
    view_query_in_mxi=f"""

    --
/*
 --> Set the variable with the View Name
 --> Add the query between /* end qry */ /* end qry */
 --> For  inventory add column for authority
 --> -- add join
 -->    LEFT JOIN org_authority oa ON
 -->    ii.authority_db_id = oa.authority_db_id AND
 -->    ii.authority_id = oa.authority_id
--> -- add to column list
--> oa.alt_id AS authority_id
*/
SET DEFINE ON;
DEFINE MXTTViewName = {view_name}

-- *** MAINTENIX SCHEMA ***
-- Create Maintenix Query
-- ----------------------------------------

-- CREATE VIEW IN MX SCHEMA
CREATE OR REPLACE VIEW &MXTTViewName AS
/* start qry */

    {query}

    WITH READ ONLY;

-- Check View in Mx Schema
select * from &MXTTViewName;
-- GRANTS TO MX_VIEW (IN MX SCHEMA)
GRANT SELECT ON &MXTTViewName TO IFSAPP WITH GRANT OPTION;
GRANT SELECT ON &MXTTViewName TO IFSINFO WITH GRANT OPTION;
GRANT SELECT ON &MXTTViewName TO IFSSYS WITH GRANT OPTION;
        
    """
    view_query_in_ifs=f"""-- IFSAPP SCHEMA
    -- ===================================================================

    -- CREATE THE VIEW IN IFSAPP FROM VIEW IN MAINTENIX
    -- -------------------------------------------------------------------
SET DEFINE ON;
DEFINE MXTTViewName = {view_name}
CREATE OR REPLACE VIEW &MXTTViewName AS
    SELECT
    *
    FROM Maintenix.{view_name} {view_name}
    WHERE
    (
    {view_name}.authority_id IS NULL OR EXISTS
    (
    SELECT 1 FROM maintenix.ad_user_authority_dm user_authority
    WHERE User_authority.username=Fnd_Session_API.Get_Fnd_User
    AND (user_authority.authority_id IS NULL
    OR {view_name}.authority_id=
    user_authority.authority_id)
    ));


select * from &MXTTViewName;

-- RUN GRANTS IN IFS CLOUD
GRANT SELECT ON &MXTTViewName TO IFSAPP WITH GRANT OPTION;
GRANT SELECT ON &MXTTViewName TO IFSINFO WITH GRANT OPTION;
GRANT SELECT ON &MXTTViewName TO IFSSYS WITH GRANT OPTION;
    """
    save_file(sql_view_file_mxi,view_query_in_mxi)
    save_file(sql_view_file_ifs,view_query_in_ifs)
#    try:
#        with open(sql_view_file_mxi, 'w', encoding='utf-8') as archivo:
#            archivo.write(view_query_in_mxi)
#        print(f"El archivo '{sql_view_file_mxi}' ha sido actualizado exitosamente.")
#        with open(sql_view_file_ifs, 'w', encoding='utf-8') as archivo:
#            archivo.write(view_query_in_ifs)
#        print(f"El archivo '{sql_view_file_ifs}' ha sido actualizado exitosamente.")
#    except IOError as e:
#        print(f"No se pudo escribir en el archivo: {e}")    
        
def capitalize(text):
    text=text.lower()
    words=text.split(' ')
    cap_words=[]
    for word in words:
        cap_words.append(word[0].upper()+word[1:].lower())
    return ' '.join(cap_words)


def create_projection_and_client(sql_file, view_name=None, folder='lobbies', component='MXCORE', layer='Cust'):
    """
    Crea una vista temporal y extrae la información de los campos.
    Retorna una lista de diccionarios con name y type de cada columna.
    """
    import oracledb

    DB_USER = "C##MAINTENIX"
    DB_PASSWORD = "Maintenix2024"
    DB_DSN = "localhost:1521/MXI_VIVA"

    # Usar nombre de vista por defecto si no se proporciona
    parts=sql_file.rsplit('.',1)
    if len(parts)>1:
        sql_view_file_mxi=parts[0].upper()+'_MXI__VIEW.'+parts[1]
        sql_view_file_ifs=parts[0].upper()+'_IFS__VIEW.'+parts[1]
        parts2=parts[0].split('\\')
        if view_name is None:
            view_name=parts2[-1].upper()
            client=to_pascal_case(view_name)
            label_name=capitalize(parts2[-1].replace('_',' ')).replace('Mxtt ','')

    else:
        sql_view_file='lobbies\\NEW_IFS_VIEW.sql'
    query_name=to_pascal_case(view_name)+'Query'
    list_name=to_pascal_case(view_name)+'List'
    try:
        with open(sql_file, encoding='utf-8') as archivo:
            query = archivo.read()
    except FileNotFoundError:
        print(f"El archivo '{sql_file}' no se encuentra.")
        return None

    # Conectar a la base de datos
    try:
        conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
        cursor = conn.cursor()
    except oracledb.Error as e:
        print(f"Error de conexión: {e}")
        return None

    # Crear la vista temporal
    view_sql = f"""CREATE OR REPLACE VIEW {view_name} AS
    {query}
    WITH READ ONLY"""
    # print(view_sql)
    try:
        cursor.execute(view_sql)
        print(f"Vista {view_name} creada exitosamente.")
    except oracledb.Error as e:
        print(f"Error al crear la vista: {e}")
        conn.close()
        return None

    # Extraer información de las columnas
    columns_query = f"""
        SELECT column_name, data_type, data_length, data_precision, data_scale, nullable
        FROM user_tab_columns
        WHERE table_name = '{view_name}'
        ORDER BY column_id
    """

    try:
        cursor.execute(columns_query)
        rows = cursor.fetchall()

        columns_info = []
        for row in rows:
            col_name = row[0]
            data_type = row[1]
            data_length = row[2]
            data_precision = row[3]
            data_scale = row[4]
            nullable = row[5]

            # Formatear el tipo de dato
            if data_type == 'NUMBER':
                if data_precision and data_scale:
                    type_str = f"NUMBER({data_precision},{data_scale})"
                elif data_precision:
                    type_str = f"NUMBER({data_precision})"
                else:
                    type_str = "NUMBER"
            elif data_type in ('VARCHAR2', 'CHAR', 'RAW'):
                type_str = f"{data_type}({data_length})"
            elif data_type == 'TIMESTAMP(6)':
                type_str = "TIMESTAMP"
            else:
                type_str = data_type

            columns_info.append({
                'proj_name':to_pascal_case(col_name),
                'proj_type':convert_type(type_str),
                'name': col_name,
                'type': type_str,
                'nullable': nullable == 'Y'
            })

        print(f"\nColumnas encontradas: {len(columns_info)}")
        print("-" * 50)
        for col in columns_info:
            null_str = "" if col['nullable'] else " NOT NULL"
            print(f"{col['name']:<30} {col['type']}{null_str}")

        fields=''
        for col in columns_info:
            fields+=f"""  attribute {col['proj_name']}  {col['proj_type']};\n"""

        proj_def=f"""projection {client};
component {component};
layer {layer};
description "{label_name}";
category Users;

--------------------------------- FRAGMENTS ---------------------------------

----------------------------- MAIN ENTRY POINTS -----------------------------
entityset {query_name}Set for {query_name};

------------------------------ ENTITY DETAILS -------------------------------


------------------------------- ENUMERATIONS --------------------------------


---------------------------------- QUERIES ----------------------------------
query {query_name} {{
  from = "{view_name}";
  lu = none;

{fields}
 }}
---------------------------------- ACTIONS ----------------------------------


--------------------------------- FUNCTIONS ---------------------------------


-------------------------------- STRUCTURES ---------------------------------


--------------------------------- VIRTUALS ----------------------------------


--------------------------------- SUMMARIES ---------------------------------


-------------------------------- SINGLETONS ---------------------------------
"""
        save_file(f"{folder}\\{client}-{layer}.projection",proj_def)

        # create .client
        fields=''
        for col in columns_info:
            fields+=f"""  field {col['proj_name']} {{\n"""
            fields+=f"""    label = "{col['proj_name']}";\n"""
            fields+="  }\n\n"
        fields+="}"
        cli_def=f"""client {client};
component {component};
layer {layer};
description "{label_name}";

--------------------------------- FRAGMENTS ---------------------------------

----------------------------- NAVIGATOR ENTRIES -----------------------------
entry {client}ListNavEntry parent UserTasks.MyAdministration at index XXX {{
   label = "{label_name}";
   page {client}Page;
}}
-------------------------------- MAIN PAGES ---------------------------------

page {client}Page using {query_name}Set   {{
   label = "{label_name}";
   list {list_name};
}}
--------------------------------- COMMANDS ----------------------------------


--------------------------------- SELECTORS ---------------------------------


---------------------------------- GROUPS -----------------------------------


----------------------------------- LISTS -----------------------------------
list {list_name} for {query_name} {{
  label = "{label_name}";

{fields}
---------------------------------- DIALOGS ----------------------------------


-------------------------------- SINGLETONS ---------------------------------


---------------------------------- CHARTS -----------------------------------


--------------------------------- CALENDERS ---------------------------------


---------------------------------- SHEETS -----------------------------------


----------------------------- STATE INDICATORS ------------------------------


----------------------------------- TREES -----------------------------------


---------------------------------- PLUGINS ----------------------------------


------------------------------- IMAGE VIEWERS -------------------------------"""

        save_file(f"{folder}\\{client}-{layer}.client",cli_def)

        return columns_info

    except oracledb.Error as e:
        print(f"Error al obtener columnas: {e}")
        return None
    finally:
        conn.close()


if __name__ == "__main__":
        sql_list=[  "lobbies\\mxtt_aircraft_faults.sql",
                   #"lobbies\\mxtt_faultsource.sql",
                    #"lobbies\\mxtt_aircraft_usage.sql",
                   #"lobbies\\mxtt_ad_status.sql",
                   #"lobbies\\mxtt_faults.sql",
                   #"lobbies\\mxtt_assemblies_tr.sql",
                   #"lobbies\\mxtt_task_partreq.sql",
                   #"lobbies\\mxtt_all_faults.sql",
                   #"lobbies\\mxtt_open_task.sql",
                   #"lobbies\\mxtt_dats.sql"
                  ]

        for sql_file in sql_list:
            create_views_to_lobbies(sql_file,view_name=None)
            print(create_projection_and_client(sql_file,view_name=None))



