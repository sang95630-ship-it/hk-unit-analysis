"""Scatter plots measured vs computed for docs/validation.md. usage: OUT=.. DATA=.. OLD=.. python3 v2_plots.py <output folder>"""
import sys,os,numpy as np;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt;import v2_validate as q
from matplotlib import font_manager as fm
for f in fm.findSystemFonts():
    if 'wqy' in f:fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':['WenQuanYi Zen Hei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':10,'text.color':'#191919','axes.labelcolor':'#666666','xtick.color':'#666666','ytick.color':'#666666'})
NEW,OLD='#257de0','#f47230'
def panel(ax,O,sets,title,W,lim):
    a,b=lim;x=np.linspace(a,b,200);e=np.maximum(.25*np.abs(x),W);ax.fill_between(x,x-e,x+e,color='#efefef',lw=0,zorder=0);ax.plot(x,x,color='#9c9c9c',lw=1,zorder=1)
    for P,c,n in sets:s=q.stats(P,O,W);ax.scatter(O,P,s=26,color=c,edgecolor='white',lw=.6,alpha=.9,label=f"{n}：命中率 {s['q']:.0%}、平均誤差 {s['MAE']:.3f}",zorder=2 if c==OLD else 3)
    ax.set(xlim=lim,ylim=lim,xlabel='量度值',ylabel='計算值');ax.set_aspect('equal');ax.set_title(title,loc='left',fontsize=11,color='#191919');ax.legend(loc='upper left',fontsize=8.5,frameon=False,handletextpad=.2,borderaxespad=.2)
    for s in('top','right'):ax.spines[s].set_visible(False)
    for s in('left','bottom'):ax.spines[s].set_color('#d9d9d9')
    ax.tick_params(length=0)
def main(D,cs='ATC'):
    n=lambda u:np.linalg.norm(u,axis=1);p={}
    for c in cs:
        K,r=q.predict(c);o,_=q.old(c)
        if c=='C':p['C']=(K['O'],[(n(o),OLD,'舊求解器'),(r['s'],NEW,'新求解器')],'C 案（22.5°）標量風速',.06,(0,1.4));continue
        p[c+'U']=(K['O'][:,0],[(o[:,0],OLD,'舊求解器'),(r['U'][:,0],NEW,'新求解器')],f'{c} 案 順風向風速 U',.06,(-.8,1.6));p[c]=(n(K['O']),[(n(o),OLD,'舊求解器'),(n(r['U']),NEW,'新求解器')],f'{c} 案 合成風速',.06,(0,1.7))
        if 'cp' in K:ob=np.array([x[3] for x in K['cp']]);f=np.array([x[0]!='roof' for x in K['cp']]);p['cp']=(ob[f],[(r['cp'][f],NEW,'新求解器')],'T 案 迎風面及背風面風壓 Cp',.10,(-.8,1.8))
    fig,ax=plt.subplots(2,3,figsize=(13,8.8),facecolor='white')
    for a,k in zip(ax.flat,[k for k in('AU','A','TU','T','C','cp') if k in p]):panel(a,*p[k])
    for a in list(ax.flat)[len(p):]:a.axis('off')
    fig.text(.012,.985,'風洞量度值與計算值（除以來風在大廈高度的風速；灰帶為命中範圍）',va='top',fontsize=12);fig.tight_layout(rect=(0,0,1,.965));os.makedirs(D,exist_ok=True);fig.savefig(D+'/validation-scatter.png',dpi=130)
if __name__=='__main__':main(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else 'ATC')
