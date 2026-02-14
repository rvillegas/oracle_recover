import oracledb

# Configuration
USER = "system"
PASSWORD = "sara1daniel"
DSN = "localhost:1521/MXI_VIVA"

def check_uniqueness():
    try:
        conn = oracledb.connect(user=USER, password=PASSWORD, dsn=DSN)
        cursor = conn.cursor()
        
        print("Checking uniqueness for ORG_HR candidates...")
        
        # Check 1: HR_DB_ID + HR_ID
        cursor.execute("""
            SELECT COUNT(*) 
            FROM (
                SELECT HR_DB_ID, HR_ID, COUNT(*)
                FROM ORG_HR
                GROUP BY HR_DB_ID, HR_ID
                HAVING COUNT(*) > 1
            )
        """)
        duplicates_id = cursor.fetchone()[0]
        
        # Check 2: HR_CD
        cursor.execute("""
            SELECT COUNT(*) 
            FROM (
                SELECT HR_CD, COUNT(*)
                FROM ORG_HR
                GROUP BY HR_CD
                HAVING COUNT(*) > 1
            )
        """)
        duplicates_cd = cursor.fetchone()[0]
        
        print(f"Duplicates for (HR_DB_ID, HR_ID): {duplicates_id}")
        print(f"Duplicates for (HR_CD): {duplicates_cd}")
        
        if duplicates_id == 0:
            print("CONCLUSION: (HR_DB_ID, HR_ID) is a valid Primary Key candidate.")
        elif duplicates_cd == 0:
            print("CONCLUSION: (HR_CD) is a valid Primary Key candidate.")
        else:
            print("CONCLUSION: No obvious unique key found. Data cleanup required.")

        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_uniqueness()
