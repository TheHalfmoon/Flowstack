"""Compile into a chosen scratch folder. No install or network access."""
from pathlib import Path
import sys,platform,subprocess
src=Path(__file__).resolve().parent
dest=Path(sys.argv[1]).resolve()
dest.mkdir(parents=True,exist_ok=True)
suffix={'Windows':'.dll','Darwin':'.dylib'}.get(platform.system(),'.so')
link='-dynamiclib' if sys.platform=='darwin' else '-shared'
extra=['-static-libgcc','-static-libstdc++'] if sys.platform=='win32' else []
for tag,cmd in [
    ('c',['gcc','-std=c11','-O3',link,'-fPIC',str(src/'delta.c')]),
    ('cpp',['g++','-std=c++17','-O3',link,'-fPIC',*extra,str(src/'delta.cpp')]),
    ('rust',['rustc','--edition=2021','-O','--crate-type=cdylib',str(src/'delta.rs')]),
    ('daily_c',['gcc','-std=c17','-O3',link,'-fPIC',str(src/'daily.c')]),
    ('daily_cpp',['g++','-std=c++20','-O3',link,'-fPIC',*extra,str(src/'daily.cpp')]),
    ('daily_rust',['rustc','--edition=2021','-O','--crate-type=cdylib',str(src/'daily.rs')])]:
    lib=dest/((tag if tag.startswith('daily_') else 'delta_'+tag)+suffix)
    r=subprocess.run(cmd+['-o',str(lib)],cwd=dest)
    if r.returncode: raise SystemExit(f'{tag} failed')
    print(tag,lib.stat().st_size,subprocess.check_output([cmd[0],'--version'],text=True).splitlines()[0])
