"""Compare pinned G82R2 and candidate from a temporary source tree."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
patch = runpy.run_path(str(HERE.parents[1] / 'native82/vision3.py'))
source = Path(sys.argv[1]) / patch['SOURCE']
edge = [(1024, 1024), (1056, 992)]
cases = [[], [(1024,1024)], [(1024,1024)]*6, [(4096,4096)], [(32,524288)],
         [(32,32)]*129, [(32,32), (2048,1024)], [(256,256)]*32,
         *(edge+[(32,32)]*i for i in range(3))]


def expected(groups):
    # Count tiles independently, taking complete 2x2 patch merge cells.
    for images in groups:
        batch = []
        tiles = 0
        for w,h in images:
            n = (w//32 * (h//32) + 15)//16
            if tiles and tiles+n > 128:
                yield sizes(batch,tiles)
                batch,tiles = [],0
            tiles += n
            batch.append((w,h))
        if batch:
            yield sizes(batch,tiles)


def sizes(images,tiles):
    rgb = [3*w*h for w,h in images]
    rows = tiles*64
    merged = ((tiles+3)//4)*64
    longest = max(map(max,images))//16
    parts = max(1,(tiles+16)//32)
    ffn = ((tiles+parts-1)//parts)*64*4352*2
    wide = max(ffn,rows*7680,merged*9216)
    regions = [sum(rgb),rows*4,longest*288,rows*4608,merged*9216,wide]
    scratch = sum(((n-1)//4096+2)*4096 for n in regions)
    prior = min(16<<20,((sum(rgb)-1)//4096+2)*4096)
    capacity = min(16<<20,max(*rgb,rows*4))
    copies = 1+sum((n+(16<<20)-1)//(16<<20) for n in rgb)
    return len(images),rows,scratch,capacity,prior,copies,sum(rgb)//768


def run(root, text, candidate):
    start = 'static void ValidateVisionGrid' if candidate else 'std::shared_ptr<const Encoder::Embedding> Encoder::Encode('
    methods = (text[text.index('class PinnedUpload'):text.index('// Submits the queued')] +
               text[text.index(start):text.index('  const auto packed = [&]')])
    (root/'methods.inc').write_text(methods)
    tail = text[text.index('  std::fprintf(stderr,\n               "event=qwen_vision82'):text.index('void PrepareForServing')] if candidate else 'return embeddings; }'
    (root/'event.inc').write_text(tail)
    exe = root/'probe'
    subprocess.run(['g++','-std=c++20','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',
                    '-DCANDIDATE' if candidate else '-DBASELINE','-I',root,HERE/'probe.cpp','-o',exe],
                   check=True,timeout=90)
    data = ''.join(f'{len(images)} '+''.join(f'{w} {h} ' for w,h in images)+'\n' for images in cases)
    r = subprocess.run([exe],input=data,text=True,capture_output=True,timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr)
    lines = r.stdout.splitlines()
    if not candidate:
        lines.pop(0)  # R2 already uploaded the valid first group.
    assert lines.pop(0) == f'before_error {int(not candidate)}'
    logs = r.stderr.splitlines()
    rows = list(expected([[(2048,1024)],*cases]))
    assert len(logs) == (len(rows) if candidate else 0)
    for line, (n,total,scratch,cap,prior,copies,patches) in zip(lines,rows,strict=True):
        assert tuple(map(int,line.split())) == (n,total,scratch,cap if candidate else prior,copies),line
        if candidate:
            assert logs.pop(0) == (f'event=qwen_vision82 images={n} patches={patches} padded={total} '
                                   f'scratch_bytes={scratch} upload_bytes={cap} prior_upload_bytes={prior}')
    print('candidate' if candidate else 'R2',len(rows),'groups, byte and size checks OK')


started = time.monotonic()
with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    path = root / patch['SOURCE']
    path.parent.mkdir(parents=True)
    path.write_bytes(source.read_bytes())
    original = path.read_text()
    patch['apply'](root)
    modified = path.read_text()
    try:
        patch['apply'](root)
        raise AssertionError('duplicate overlay')
    except ValueError:
        assert path.read_text() == modified
    path.write_bytes(original.replace("\n","\r\n").encode())
    patch['apply'](root)
    assert path.read_bytes() == modified.replace("\n","\r\n").encode()
    run(root,original,False)
    run(root,modified,True)
    # A plausible regression would still print the smaller capacity, while
    # actually allocating the previous buffer. The stub measures the request.
    mutant = modified.replace("PinnedUpload upload(stream, upload_bytes);",
                              "PinnedUpload upload(stream, prior_upload_bytes);")
    assert mutant != modified
    try:
        run(root,mutant,True)
    except AssertionError as error:
        assert str(error) == "1 8192 125923328 6295552 2",error
        print("stale allocation despite correct event detected")
    else:
        raise AssertionError("missed stale allocation")
print(f'{time.monotonic()-started:.2f} s')
