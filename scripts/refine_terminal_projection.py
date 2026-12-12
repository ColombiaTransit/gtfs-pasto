"""Conservative alternative projection for two C12-B terminal stop pairs."""
import numpy as np
from correct_route_endpoints import SCALE,cumulative

TARGETS={"1000000393","1000000395"}

def refine_terminal(line,points,pos,error):
    """Use only actual projections onto existing segments.

    Retain the original when no strictly ordered alternative is within
    five meters of the original lateral error and the existing 50m gate.
    Never change stops, shape vertices, or terminal chainage.
    """
    if len(pos)<3 or round(float(pos[-2]),3)!=round(float(pos[-1]),3):
        return pos,error,{"status":"not_needed"}
    cum=cumulative(line)
    a=line[:-1]*SCALE
    v=np.diff(line,axis=0)*SCALE
    length=np.linalg.norm(v,axis=1)
    rel=points[-2]*SCALE-a
    t=np.clip(np.sum(rel*v,axis=1)/np.maximum(length**2,1e-12),0,1)
    chain=cum[:-1]+t*length
    err=np.linalg.norm(rel-t[:,None]*v,axis=1)
    # Only the last 60 m, and after the preceding stop. No interpolated
    # artificial spacing or change of terminal endpoint.
    eligible=(length>1e-8)&(chain>=pos[-1]-60)&(chain>pos[-3]+.002)&(chain<pos[-1]-.002)&(err<=min(50.02,error[-2]+5))
    if not np.any(eligible):
        return pos,error,{"status":"no_measured_alternative"}
    j=int(np.argmin(np.where(eligible,err,np.inf)))
    new=pos.copy();offset=error.copy()
    new[-2]=chain[j];offset[-2]=err[j]
    return new,offset,{"status":"measured_alternative","old_chainage_m":round(float(pos[-2]),3),
        "new_chainage_m":round(float(new[-2]),3),"old_offset_m":round(float(error[-2]),3),
        "new_offset_m":round(float(offset[-2]),3),
        "limitations":"Alternative segment projection, not evidence of a road change. Verify canonical validator independently."}
