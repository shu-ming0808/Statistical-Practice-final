"""Rebuild the analyses from the four aggregate Parquet files."""
import os,sys,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent
os.environ['PYTHONUTF8']='1'
if __name__=='__main__':
    for command in (['-m','unittest','discover','-s','tests','-v'], *(
            ['src/'+name+'.py'] for name in ['networks','episodes','forecast','evaluate','diagnostics','spatial','stream','figures','verify'])):
        print(' '.join(command),flush=True)
        subprocess.run([sys.executable,'-u',*command],check=True,cwd=root)
