"""Export the national vendor-share comparison for the project presentation."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parents[3]

def main():
    with (ROOT/'data/sources/india_brand_shipments_2023.csv').open() as f:rows=list(csv.DictReader(f))
    fig,axes=plt.subplots(1,3,figsize=(15,7.1))
    fig.patch.set_facecolor('#fbfbf7')
    fig.subplots_adjust(left=.082,right=.974,top=.74,bottom=.23,wspace=.44)
    fig.text(.035,.915,'India’s device markets by brand',fontsize=25,weight='semibold',color='#193a33')
    fig.text(.035,.86,'National unit shipment share (%)  ·  January–June 2023',size=13,color='#425d53')
    colors=['#945323','#176454']
    for ax,cat,title in zip(axes,['mobile','computer','audio'],['Smartphones','PCs including tablets','True wireless earbuds']):
        data=[r for r in rows if r['hces_category']==cat and r['brand']!='Others']
        brands=sorted({r['brand'] for r in data},key=lambda b:-max(float(r['shipment_share_pct'] or 0) for r in data if r['brand']==b))
        ax.set_facecolor('#fbfbf7');ax.set_title(title,fontsize=14,weight='semibold',loc='left',pad=15)
        for y,b in enumerate(brands):
            observed=[]
            for i,p in enumerate(['2023Q1','2023Q2']):
                r=next((r for r in data if r['brand']==b and r['quarter']==p and r['shipment_share_pct']),None)
                if r:
                    x=float(r['shipment_share_pct']);dy=y+(-.16 if i==0 else .16)
                    ax.plot([0,x],[dy,dy],color=colors[i],lw=2)
                    ax.scatter([x],[dy],color=colors[i],s=24)
                    ax.text(x+1.1,dy,f'{x:g}',va='center',color=colors[i],fontsize=9)
                    observed.append(x)
        ax.set_yticks(range(len(brands)),brands);ax.set_ylim(max(5,len(brands)-1)+.55,-.6);ax.set_xlim(0,46)
        ax.set_xticks(range(0,41,10));ax.grid(axis='x',color='#d4ded7',linewidth=.7);ax.set_axisbelow(True)
        for s in ax.spines.values():s.set_visible(False)
        ax.tick_params(length=0,labelcolor='#284d41',labelsize=10,pad=5)
    fig.legend([Line2D([0],[0],c=c,lw=3,marker='o') for c in colors],['Q1 · January–March','Q2 · April–June'],loc='upper left',bbox_to_anchor=(.03,.835),ncol=2,frameon=False,fontsize=10)
    fig.text(.035,.142,'Only individually named vendors are plotted. A missing marker means the public source did not provide that share. The Q1 earbud overview ranks boAt first.',fontsize=10,color='#365247')
    fig.text(.035,.098,'Sources: Counterpoint Research (smartphones and earbuds) and Canalys (PCs including tablets). Shares describe national shipments across buyers and channels.',fontsize=10,color='#365247')
    fig.text(.035,.056,'HCES 2022–23 separately measures household purchase participation. The survey does not record which brand a household bought.',fontsize=10,color='#365247')
    fig.savefig(ROOT/'outputs/figures/India brand shipment comparison.png',dpi=200,facecolor=fig.get_facecolor())
    plt.close(fig)
if __name__=='__main__':main()
