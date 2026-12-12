"""Figures sized for a single IEEE column or a full-width tile map."""
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
from matplotlib.ticker import StrMethodFormatter
from .config import MASS_INTENSITY_TONS_PER_MW as MI
NAVY, TEAL, ORANGE, GREY = "#193a60", "#008177", "#b24b12", "#607286"
plt.rcParams.update({"font.size":8, "axes.spines.top":False, "axes.spines.right":False,
                     "axes.edgecolor":"#acb6bf", "text.color":"#172b40",
                     "axes.labelcolor":"#172b40", "xtick.color":"#273f54",
                     "ytick.color":"#273f54", "xtick.major.size":2, "ytick.major.size":2,
                     "legend.frameon":False, "legend.fontsize":7.3, "pdf.fonttype":42})


def export(fig, folder, stem):
    path=folder/(stem+".png")
    fig.savefig(path,dpi=360,bbox_inches="tight",pad_inches=.03)
    plt.close(fig)
    return path


def axes(ylabel):
    fig,ax=plt.subplots(figsize=(3.6,2.06))
    ax.grid(axis="y",color="#d9e1ea",linewidth=.5)
    ax.set_axisbelow(True)
    ax.set_ylabel(ylabel)
    return fig,ax


def plot_historical_and_forecast(full, folder, validation):
    fig,ax=axes("Annual additions (GW)")
    annual=full.groupby("year").added_capacity_mw.sum()/1000
    end=int(full.loc[~full.is_forecast,"year"].max())
    start=max(annual.index.min(),end-15)
    last=min(annual.index.max(),end+7)
    hist=annual.loc[start:end]
    pred=annual.loc[end+1:last]
    ax.bar(hist.index,hist.values,color=NAVY,width=.78,label="Inventory")
    ax.bar(pred.index,pred.values,color=TEAL,width=.78,label="Projection")
    ax.plot(validation.year,validation.ridge_mw/1000,"o--",ms=3.5,color=ORANGE,
            label="Held-out predictions",lw=1.2)
    ax.set_xticks(sorted(set([start,end-10,end-5,end,end+4,last])))
    ax.set_xlim(start-.7,last+.7)
    ax.legend(loc="upper left",borderaxespad=.1)
    return export(fig,folder,"fig1_historical_and_forecast")


def plot_waste_scenarios_with_sensitivity(sim,sens,folder):
    fig,ax=axes("Cumulative waste (Mt)")
    nat=sim.groupby(["year","lifetime_years"]).cumulative_waste_tons.sum().unstack()/1e6
    nat=nat.loc[2020:2050]
    ax.fill_between(nat.index,nat[25]*MI["low"]/MI["central"],nat[25]*MI["high"]/MI["central"],
                    color="#a6bfdc",alpha=.8)
    for life,c,style,offset in [(18,ORANGE,"-",0),(25,NAVY,"--",0),(30,TEAL,"-.",0)]:
        ax.plot(nat.index,nat[life],color=c,ls=style,lw=1.55,label=f"{life} years")
        v=nat[life].iloc[-1]
        ax.text(2050.45,v+offset,f"{v:.2f}",va="center",color=c,fontsize=7.5)
    ax.set_xlim(2020,2055)
    ax.set_ylim(0,nat.max().max()*1.09)
    ax.set_xticks([2020,2030,2040,2050])
    ax.legend(loc="upper left")
    return export(fig,folder,"fig2_waste_scenarios_sensitivity")


def plot_state_priority_ranking(ranking,folder,top_n=10):
    fig,ax=plt.subplots(figsize=(3.65,2.34))
    top=ranking.head(top_n).iloc[::-1]
    ax.grid(axis="x",color="#d9e1ea",linewidth=.5)
    ax.set_axisbelow(True)
    start=np.zeros(len(top))
    for data,c,name in [(top.glass_tons,NAVY,"Glass"),(top.aluminum_tons,"#da8526","Aluminum"),
                        (top.silicon_tons+top.other_tons,TEAL,"Silicon + other")]:
        ax.barh(top.state,data/1000,left=start,height=.69,color=c,label=name)
        start+=data.to_numpy()/1000
    for i,total in enumerate(start):
        ax.text(total+start.max()*.018,i,f"{total:,.0f}",va="center",fontsize=7)
    ax.set_xlim(0,start.max()*1.19)
    ax.set_xlabel("Cumulative recovery potential (kt)")
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.legend(loc="lower right")
    return export(fig,folder,"fig3_state_priority_ranking")


US_TILE_GRID = {
    "AK": (0, 0), "ME": (0, 10),
    "VT": (1, 9), "NH": (1, 10),
    "WA": (2, 1), "ID": (2, 2), "MT": (2, 3), "ND": (2, 4), "MN": (2, 5), "IL": (2, 6), "WI": (2, 7), "MI": (2, 8), "NY": (2, 9), "RI": (2, 10), "MA": (2, 11),
    "OR": (3, 1), "NV": (3, 2), "WY": (3, 3), "SD": (3, 4), "IA": (3, 5), "IN": (3, 6), "OH": (3, 7), "PA": (3, 8), "NJ": (3, 9), "CT": (3, 10),
    "CA": (4, 1), "UT": (4, 2), "CO": (4, 3), "NE": (4, 4), "MO": (4, 5), "KY": (4, 6), "WV": (4, 7), "VA": (4, 8), "MD": (4, 9), "DE": (4, 10),
    "AZ": (5, 2), "NM": (5, 3), "KS": (5, 4), "AR": (5, 5), "TN": (5, 6), "NC": (5, 7), "SC": (5, 8), "DC": (5, 9),
    "OK": (6, 4), "LA": (6, 5), "MS": (6, 6), "AL": (6, 7), "GA": (6, 8),
    "HI": (7, 0), "TX": (7, 4), "FL": (7, 8),
}


def plot_us_state_tile_map(ranking,folder):
    from matplotlib.colors import PowerNorm
    values=ranking.set_index("state").cumulative_waste_tons/1000
    fig,ax=plt.subplots(figsize=(7.0,2.87))
    ax.set_xlim(-.05,12.04)
    ax.set_ylim(8.04,-.04)
    ax.axis("off")
    norm=PowerNorm(gamma=.5,vmin=0,vmax=values.max())
    cmap=plt.cm.YlGnBu
    for state,(row,col) in US_TILE_GRID.items():
        v=values.get(state,np.nan)
        fill="#d8dce0" if np.isnan(v) else cmap(norm(v))
        label="N/A" if np.isnan(v) else ("<1" if 0<v<1 else f"{v:,.0f}")
        color="white" if norm(v)>.60 else "#112e47"
        ax.add_patch(patches.FancyBboxPatch((col+.04,row+.04),.92,.92,
                     boxstyle="round,pad=.01,rounding_size=.04",linewidth=.25,
                     edgecolor="#c6d3d8",facecolor=fill))
        ax.text(col+.5,row+.33,state,ha="center",va="center",weight="bold",color=color,fontsize=8.5)
        ax.text(col+.5,row+.72,label,ha="center",va="center",fontsize=7.6,color=color)
    cb=fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=ax,fraction=.035,pad=.02,
                    ticks=[t for t in [0,50,200,500,1000,1500,2000] if t<=values.max()])
    cb.set_label("Cumulative waste (kt)")
    return export(fig,folder,"fig4_us_state_heatmap")
