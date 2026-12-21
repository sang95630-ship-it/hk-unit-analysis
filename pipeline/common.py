import json,os,sys,math
def cfg(path=None):
    p=path or os.environ.get('CFG','config.json');c=json.load(open(p))
    u=c['unit'];s=u['storey'];fl=u['floor'];storey=fl-sum(1 for k in s['skip_floors'] if k<fl)
    c['slice_h']=round(s['first_floor_h']+(storey-1)*s['floor_h']+s['sill'],2)
    return c
def ddir(th):
    """Unit flow vector for wind FROM bearing th (deg): (dE,dN) of travel."""
    t=math.radians(th);return (-math.sin(t),-math.cos(t))
