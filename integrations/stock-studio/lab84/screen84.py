"""Read one complete field series from G81R2 through G87. No model, no automatic policy edits."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"lab83"))
import caps
from filter80 import LAYERS, FILTER_START, WIDTH
import prefix83

audit=caps.audit
require=audit.require


def prefill(row):
    """The filtered passes form a suffix. Their order inside each width bucket is lost."""
    sent=row["filter80"]["submitted"]
    n=row["prefill_tokens"]
    require(type(n) is int and n==130000 and row["cached_tokens"]==0 and
            type(sent) is int and sent>0 and sent%LAYERS==0,"cold")
    work=sum(b["filtered_rows"]+b["fallback_rows"] for b in row["prefill_passes"].values())
    rows,rem=divmod(work,LAYERS)
    start=n-rows
    require(not rem and FILTER_START<=start<FILTER_START+32768 and 0<work<=sent*WIDTH,"work")
    # Row t scores the whole causal interval [0,t] plus 16K sampled entries.
    total=rows*(2*16384+start+n+1)//2
    # The first group's alignment is known even if the remaining pass
    # order is ambiguous. All groups inside each pass share that alignment.
    first=8192 if start%WIDTH<16 else 7680
    known=max(1,rows-(sent//LAYERS-1)*WIDTH)
    if row["filter80"]["enabled"]==1 and row["filter80"]["checks"]==LAYERS:
        known=rows
    lo=known*first+(rows-known)*7680
    hi=known*first+(rows-known)*8192
    return dict(first_filtered_position=start,filtered_rows_including_retries_per_layer=rows,
                logical_scores_per_layer=total,
                saved_scores_range_per_layer=[lo,hi],extra_sample_read_bytes_per_layer=rows*8192*4,
                submitted=sent,overflows=row["filter80"]["overflows"])


def verification(row):
    """Time is charged even if all drafts are rejected. Do not equate accepted IDs with output."""
    require(prefix83.rebuild(row),"prefix")
    routes={}
    for key,cell in row["prefix83"].items():
        shape,route,p,a=prefix83._parse(key)
        name=shape.split("_")[0]+"_"+route
        dst=routes.setdefault(name,dict(rounds=0,proposed=0,accepted=0,verify_us=0,
                                        rejected_all_verify_us=0,round_us=0))
        rounds=cell["rounds"]
        dst["rounds"]+=rounds
        dst["proposed"]+=p*rounds
        dst["accepted"]+=a*rounds
        dst["round_us"]+=cell["round_us"]
        dst["verify_us"]+=cell["verify_us"]
        if p and not a:
            dst["rejected_all_verify_us"]+=cell["verify_us"]
    return routes


def screen(data):
    widths=caps.analyze(data)
    result=dict(scope="fixed_work_cold_requests",recommendation=None)
    for i,stage in ((3,"text"),(4,"image")):
        row=data["runs"][i]["requests"][0]
        routes=verification(row)
        # Compare *every* recorded verification microsecond, not just
        # rejected rounds. Allow one truncation per round plus HTTP rounding.
        upper=sum(d["verify_us"]+d["rounds"] for d in routes.values())
        # Only rounds with a nonempty proposal and zero accepted drafts.
        # An intentionally optimistic bound: the first target still has to
        # run. Do not extrapolate it to a different token sequence or model.
        denied=sum(d["rejected_all_verify_us"] for d in routes.values())
        denied_bound=denied+sum(d["rounds"] for d in routes.values())
        targets={}
        for rate in (100,130):
            gap=max(0,row["decode_ms"]*1000-row["generated_tokens"]*1_000_000/rate)
            targets[str(rate)]=dict(gap_us=round(gap,3),exceeds_verification_only=gap>upper+.501,
                                    exceeds_zero_accept_verify_only=gap>denied_bound+.501,
                                    gap_after_zero_accept_verify_us_min=round(max(0, gap-denied_bound-.501),3))
        result[stage]=dict(prefill=prefill(row),routes=routes,verification_upper_us=upper,
                           zero_accept_verify_us=denied,
                           targets=targets,eligible_fixed_prefix_cuts=widths[stage])
    return result


if __name__=="__main__":
    try:
        require(len(sys.argv)==2,"usage")
        print(json.dumps(screen(audit.read(Path(sys.argv[1]))),indent=2,allow_nan=False))
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,RecursionError,
            ArithmeticError,OSError,audit.Invalid,audit.probe70.Stop):
        print('{"status":"incomplete_or_invalid"}')
        sys.exit(1)
