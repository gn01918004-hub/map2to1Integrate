import pickle, glob, re, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=pickle.load(open('work/regions.pkl','rb'))
cols={'KC0306':'tab:blue','KC0314':'tab:orange','KC0324':'tab:green','KC0337':'tab:red','KC0338':'tab:purple'}
rx=re.compile(r'^(.*?)\s*(2[67]\d{5}\.\d+)\s+(2\d{5}\.\d+)')
fig,axs=plt.subplots(1,2,figsize=(20,9),gridspec_kw={'width_ratios':[1.6,1]})
for ax,secs in [(axs[0],['KC0306','KC0314','KC0337','KC0338']),(axs[1],['KC0324'])]:
    for s in secs:
        g=R[s].buffer(50)
        for pg in getattr(g,'geoms',[g]):
            x,y=pg.exterior.xy; ax.plot(x,y,color=cols[s],lw=1.2)
        for f,mk,sz in [(f'out/{s}/{s}.cnt','.',3),(f'out/{s}/{s}C.ctl','^',25)]:
            P=[rx.match(l.strip()) for l in open(f,encoding='cp950').read().splitlines()]
            P=[m for m in P if m]
            ax.scatter([float(m.group(3)) for m in P],[float(m.group(2)) for m in P],s=sz,marker=mk,color=cols[s],alpha=.6,label=f'{s} {"控制點" if mk=="^" else "現況點"}')
        c=R[s].centroid; ax.text(c.x,c.y,s,fontsize=15,weight='bold')
    ax.set_aspect('equal'); ax.ticklabel_format(useOffset=False,style='plain'); ax.grid(alpha=.3)
fig.suptitle('Sections (cadastral boundary + 50 m) and assigned points'); fig.savefig('out/分段檢核圖.png',dpi=80,bbox_inches='tight')
