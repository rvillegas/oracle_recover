import os
print(f"CWD: {os.getcwd()}")
with open(r'd:\proyectos\py\oracle_recover\test_write_abs.txt', 'w') as f:
    f.write('hello absolute')
