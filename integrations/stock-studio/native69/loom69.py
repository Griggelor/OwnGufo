"""Use the unmodified upstream runtime for the identical Loom source tree.

Fall back to the original build if the artifact has expired or is not accessible.
Never mix generated headers or import libraries between the two builds.
"""
import hashlib
from pathlib import Path
import subprocess
from zipfile import ZipFile

ARCHIVE = '491e950b19f28b01ac636b0fcf92fe73115e76fdda30e3d99463e71fd022abd9'
DLL = '7926ce44063d085d0045b97f7c39e2fe06cc4feeeb49685ac3fbd2093e67691d'
LICENSE = '579fa63489ca4714793e90fa778b320f84527d7ebee37f1798db487e80c13cc0'
MEMBERS = {'loom_text_embed.dll': DLL, 'share/licenses/gufo/third-party/LICENSE.hrx-system': LICENSE}


def stage(archive, root):
    with archive.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != ARCHIVE:
            raise ValueError('Wrong Gufo validation archive')
    with ZipFile(archive) as z:
        files = {path:z.read(path) for path in MEMBERS}
    if any(hashlib.sha256(data).hexdigest() != MEMBERS[name] for name, data in files.items()):
        raise ValueError('Loom input changed')
    cmake = root / 'src/models/loom/runtime.cmake'
    text = cmake.read_text(encoding='utf-8')
    anchor = 'if(GUFO_LOOM_PC_FOUND)\n  find_file(GUFO_LOOM_LIBRARY'
    if text.count(anchor) != 1:
        raise ValueError('Upstream Loom integration changed')
    dest = root / 'build/pinned-loom'
    dest.mkdir(parents=True, exist_ok=False)
    (dest/'loom_text_embed.dll').write_bytes(files['loom_text_embed.dll'])
    (dest/'LICENSE').write_bytes(files['share/licenses/gufo/third-party/LICENSE.hrx-system'])
    text = text.replace(anchor, '''if(WIN32 AND EXISTS "${CMAKE_SOURCE_DIR}/build/pinned-loom/loom_text_embed.dll")
  set(GUFO_LOOM_PC_FOUND FALSE)
  set(_gufo_loom_prefix "${CMAKE_SOURCE_DIR}/build/pinned-loom")
  set(GUFO_LOOM_LIBRARY "${_gufo_loom_prefix}/loom_text_embed.dll")
  add_custom_target(gufo_loom_runtime)
elseif(GUFO_LOOM_PC_FOUND)
  find_file(GUFO_LOOM_LIBRARY''')
    cmake.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    archive = Path('build/pinned-loom.zip')
    with archive.open('xb') as f:
        result = subprocess.run(['gh','api','repos/gufo-org/gufo/actions/artifacts/17874727053/zip'],
                                stdout=f, timeout=180, check=False)
    if result.returncode:
        print('pinned=false')
    else:
        stage(archive, Path.cwd())
        print('pinned=true')
    archive.unlink()
