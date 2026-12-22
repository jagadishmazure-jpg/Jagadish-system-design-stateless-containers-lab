import sys,pathlib; sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from stateless_containers.scenario import run
print('\n'.join(run()))
