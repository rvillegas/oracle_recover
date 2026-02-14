import sys
import compare_csv_vs_db_colored

class Tee(object):
    def __init__(self, name, mode):
        self.file = open(name, mode, encoding='utf-8')
        self.stdout = sys.stdout
        sys.stdout = self
    def __del__(self):
        sys.stdout = self.stdout
        self.file.close()
    def write(self, data):
        self.file.write(data)
        self.stdout.write(data)
    def flush(self):
        self.file.flush()
        self.stdout.flush()

if __name__ == '__main__':
    # Force unbuffered output for the file as well
    sys.stdout = Tee('comparison_colored_report.txt', 'w')
    try:
        compare_csv_vs_db_colored.main()
    except Exception as e:
        print(f"Error running comparison: {e}")
