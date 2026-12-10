"""
Stanford first-year enrollment by race/ethnicity.

Tab 1 - Long-term trend, fall 2006-2025 (Common Data Set, federal/IPEDS method)
Tab 2 - Since the ruling, Classes of 2027-2030 (Stanford's check-all-that-apply releases)

Run:  streamlit run app.py
Data: the two CSV files in this folder.
"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Stanford enrollment by race/ethnicity",
    page_icon="📉",
    layout="wide",
)

HERE = Path(__file__).parent

# --------------------------------------------------------------------------
# Shared definitions
# --------------------------------------------------------------------------
URM = [
    "Black or African American",
    "Hispanic or Latino",
    "American Indian or Alaska Native",
    "Native Hawaiian or Pacific Islander",
]
SHORT = {
    "Black or African American": "Black",
    "Hispanic or Latino": "Hispanic/Latino",
    "American Indian or Alaska Native": "American Indian",
    "Native Hawaiian or Pacific Islander": "Pacific Islander",
    "Asian": "Asian",
    "White": "White",
    "International": "International",
    "Two or more races": "Two or more races",
    "Unknown": "Unknown",
    "URM combined": "URM combined",
}
# Fixed categorical order: color follows the group, never its rank.
COLORS = {
    "Black or African American": "#257de0",
    "Hispanic or Latino": "#f47230",
    "American Indian or Alaska Native": "#00b894",
    "Native Hawaiian or Pacific Islander": "#f2a600",
    "URM combined": "#6a4ce2",
}
CONTEXT_COLOR = "#a3a3a3"
DECREASE, INCREASE = "#ec4647", "#257de0"
GRID = "rgba(128,128,128,0.15)"


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(HERE / name)


fed = load("stanford_enrollment_federal_2006_2025.csv")
chk = load("stanford_enrollment_checkall_2023_2026.csv")

# Combined URM share (federal categories are mutually exclusive, so they add).
# Only from 2010: before that Pacific Islanders were reported with Asians.
urm_comb = (
    fed[fed["group"].isin(URM) & (fed["fall"] >= 2010)]
    .groupby(["fall", "class_of"], as_index=False)
    .agg(count=("count", "sum"), total=("total", "first"))
)
urm_comb["group"] = "URM combined"
urm_comb["pct"] = (urm_comb["count"] / urm_comb["total"] * 100).round(2)
fed_all = pd.concat([fed, urm_comb], ignore_index=True)

# --------------------------------------------------------------------------
# Sidebar
# --------------------------------------------------------------------------
with st.sidebar:
    st.header("Controls")
    groups = st.multiselect(
        "Groups to highlight",
        options=URM,
        default=["Black or African American", "Hispanic or Latino"],
        format_func=lambda g: SHORT[g],
    )
    show_context = st.toggle("Show Asian, White and International for context", value=False)
    st.divider()
    st.caption(
        "**Long-term tab:** Stanford Common Data Set, federal method, fall 2006–2025.\n\n"
        "**Since-the-ruling tab:** Stanford's check-all-that-apply releases, "
        "Classes of 2027–2030 (includes fall 2026)."
    )

st.title("Stanford first-year enrollment by race/ethnicity")

tab_long, tab_recent = st.tabs(
    ["Long-term trend · fall 2006–2025", "Since the ruling · Classes of 2027–2030"]
)

# ==========================================================================
# TAB 1 - LONG-TERM
# ==========================================================================
with tab_long:
    st.markdown(
        "Share of each entering first-year class, from Stanford's Common Data Set "
        "(the same race categories the federal government uses). The Supreme Court's "
        "*SFFA* ruling came in June 2023; **fall 2024 was the first class admitted after it.**"
    )

    c1, c2, c3 = st.columns([2, 2, 3])
    with c1:
        baseline = st.selectbox(
            "Compare fall 2025 against",
            options=list(range(2010, 2025)),
            index=list(range(2010, 2025)).index(2023),
            format_func=lambda y: f"Fall {y}" + (" (last pre-ruling class)" if y == 2023 else ""),
        )
    with c2:
        show_combined = st.toggle(
            "Add combined URM line",
            value=False,
            help="Black + Hispanic + American Indian + Pacific Islander. "
            "Federal categories don't overlap, so they can be added. Available from 2010.",
        )
    with c3:
        show_pre2010 = st.toggle(
            "Show 2006–2009 (older race categories)",
            value=True,
            help="Before 2010, multiracial students had to pick a single race and "
            "Pacific Islanders were counted with Asians, so these years aren't "
            "directly comparable with 2010 onward.",
        )

    lk = fed_all.set_index(["group", "fall"])["pct"]
    latest = int(fed["fall"].max())

    # KPI row
    kpi_groups = list(groups) + (["URM combined"] if show_combined else [])
    if kpi_groups:
        cols = st.columns(len(kpi_groups))
        for col, g in zip(cols, kpi_groups):
            now, then = lk[(g, latest)], lk[(g, baseline)]
            series_2010 = fed_all[(fed_all["group"] == g) & (fed_all["fall"] >= 2010)]
            note = (
                "Lowest share in the 2010–2025 data"
                if now <= series_2010["pct"].min()
                else f"2010+ low: {series_2010['pct'].min():.1f}% "
                f"(fall {int(series_2010.loc[series_2010['pct'].idxmin(), 'fall'])})"
            )
            col.metric(
                label=f"{SHORT[g]} · fall {latest}",
                value=f"{now:.1f}%",
                delta=f"{now - then:+.1f} pts vs fall {baseline}",
            )
            col.caption(note)
    else:
        st.info("Pick at least one group in the sidebar.")

    # Trend chart
    fig = go.Figure()
    start = 2006 if show_pre2010 else 2010
    plot_groups = kpi_groups + (["Asian", "White", "International"] if show_context else [])

    for g in plot_groups:
        d = fed_all[(fed_all["group"] == g) & (fed_all["fall"] >= start)].sort_values("fall")
        color = COLORS.get(g, CONTEXT_COLOR)
        focus = g in COLORS
        # Draw pre-2010 and 2010+ as separate segments: the category change is a real break.
        for seg_i, seg in enumerate([d[d["fall"] < 2010], d[d["fall"] >= 2010]]):
            if seg.empty:
                continue
            fig.add_trace(
                go.Scatter(
                    x=seg["fall"],
                    y=seg["pct"],
                    name=SHORT[g] if g != "Asian" else "Asian",
                    legendgroup=g,
                    showlegend=bool(seg_i == 1 or d["fall"].min() >= 2010),
                    mode="lines+markers",
                    line=dict(color=color, width=2, dash="solid" if focus else "dot"),
                    marker=dict(size=8, line=dict(width=2, color="white")),
                    customdata=seg[["class_of", "count", "total"]].values,
                    hovertemplate=(
                        f"<b>{SHORT[g]}</b><br>Fall %{{x}} (Class of %{{customdata[0]}})"
                        "<br>%{y:.1f}% · %{customdata[1]:,} of %{customdata[2]:,}"
                        "<extra></extra>"
                    ),
                )
            )
        last = d.iloc[-1]
        fig.add_annotation(
            x=last["fall"], y=last["pct"], text=SHORT[g], xanchor="left", xshift=10,
            showarrow=False, font=dict(size=12, color="#555"),
        )

    if show_pre2010:
        fig.add_vrect(x0=2005.5, x1=2009.5, fillcolor="rgba(128,128,128,0.08)", line_width=0)
        fig.add_annotation(
            x=2007.5, y=1, yref="paper", yanchor="bottom", showarrow=False,
            text="Older race categories", font=dict(size=11, color="#777"),
        )
    fig.add_vline(x=2023.5, line=dict(color="#999", width=1, dash="dash"))
    fig.add_annotation(
        x=2023.5, y=1, yref="paper", yanchor="bottom", xanchor="right", showarrow=False,
        text="SFFA ruling →", font=dict(size=11, color="#777"),
    )
    fig.update_layout(
        height=500,
        margin=dict(l=10, r=130, t=40, b=10),
        hovermode="closest",
        legend=dict(orientation="h", yanchor="top", y=-0.12, x=0),
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(dtick=1 if not show_pre2010 else 2, showgrid=False, title="Fall of entry"),
        yaxis=dict(title="Share of first-year class (%)", ticksuffix="%",
                   gridcolor=GRID, rangemode="tozero"),
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Shares of all first-time, first-year students, including international students "
        "(counted only as International). Gray band = 2006–2009, when race categories "
        "differed; lines break at 2010 for that reason. Fall 2020–2021 sizes were affected "
        "by COVID-era gap years."
    )

    # Data table
    with st.expander("Data table (fall 2006–2025)"):
        order = URM + ["URM combined", "Asian", "White", "Two or more races", "International", "Unknown"]
        tbl = (
            fed_all.pivot(index="group", columns="fall", values="pct")
            .reindex(order)
            .rename(index=SHORT)
        )
        tbl.columns = [str(c) for c in tbl.columns]
        st.dataframe(tbl.style.format("{:.1f}%", na_rep="–"), width="stretch")
        st.download_button(
            "Download CSV (counts and shares)",
            fed.to_csv(index=False).encode(),
            file_name="stanford_first_year_race_2006_2025.csv",
            mime="text/csv",
        )

# ==========================================================================
# TAB 2 - SINCE THE RULING (check-all-that-apply)
# ==========================================================================
with tab_recent:
    st.markdown(
        "Stanford's own post-ruling releases, which use a **check-all-that-apply** count: "
        "a multiracial student counts in every group they select, so shares sum to more "
        "than 100% and can't be added together. This is the only source that covers "
        "fall 2026 (Class of 2030) so far."
    )

    classes = sorted(chk["class_of"].unique())
    lk2 = chk.set_index(["group", "class_of"])["pct"]
    a, b = st.columns(2)
    with a:
        base2 = st.selectbox(
            "Compare Class of 2030 against",
            options=classes[:-1],
            format_func=lambda c: f"Class of {c}" + (" (last pre-ruling class)" if c == 2027 else ""),
        )
    with b:
        scale = st.radio(
            "Trend scale", ["Share of class (%)", "Indexed to baseline = 100"], horizontal=True
        )
    last2 = classes[-1]

    if groups:
        cols = st.columns(len(groups))
        for col, g in zip(cols, groups):
            now, then = lk2[(g, last2)], lk2[(g, base2)]
            col.metric(
                label=f"{SHORT[g]} · Class of {last2}",
                value=f"{now:.1f}%",
                delta=f"{now - then:+.1f} pts ({(now - then) / then * 100:+.0f}%) vs {base2}",
            )

    idx = scale.startswith("Indexed")
    fig2 = go.Figure()
    for g in list(groups) + (["Asian", "White", "International"] if show_context else []):
        raw = [lk2[(g, c)] for c in classes]
        ys = [v / lk2[(g, base2)] * 100 for v in raw] if idx else raw
        fig2.add_trace(
            go.Scatter(
                x=classes, y=ys, name=SHORT[g], mode="lines+markers",
                line=dict(color=COLORS.get(g, CONTEXT_COLOR), width=2,
                          dash="solid" if g in COLORS else "dot"),
                marker=dict(size=9, line=dict(width=2, color="white")),
                customdata=raw,
                hovertemplate=f"<b>{SHORT[g]}</b><br>Class of %{{x}}<br>%{{customdata:.1f}}% of class"
                + ("<br>Index %{y:.0f}" if idx else "") + "<extra></extra>",
            )
        )
        fig2.add_annotation(x=classes[-1], y=ys[-1], text=SHORT[g], xanchor="left", xshift=10,
                            showarrow=False, font=dict(size=12, color="#555"))
    fig2.add_vline(x=2027.5, line=dict(color="#999", width=1, dash="dash"))
    fig2.add_annotation(x=2027.5, y=1, yref="paper", yanchor="bottom", showarrow=False,
                        text="SFFA ruling, June 2023", font=dict(size=11, color="#777"))
    if idx:
        fig2.add_hline(y=100, line=dict(color="#ccc", width=1))
    fig2.update_layout(
        height=440, margin=dict(l=10, r=130, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="top", y=-0.18, x=0),
        xaxis=dict(tickmode="array", tickvals=classes,
                   ticktext=[f"Class of {c}<br>(fall {c - 4})" for c in classes], showgrid=False),
        yaxis=dict(title="Index (baseline = 100)" if idx else "Share of first-year class (%)",
                   ticksuffix="" if idx else "%", gridcolor=GRID, rangemode="tozero"),
    )
    st.plotly_chart(fig2, width="stretch")

    left, right = st.columns(2)
    with left:
        st.subheader(f"Change, Class of {base2} → {last2}")
        allg = URM + ["Asian", "White", "International"]
        ch = pd.DataFrame({"g": allg, "pp": [lk2[(g, last2)] - lk2[(g, base2)] for g in allg]})
        ch["label"] = ch["g"].map(SHORT)
        ch = ch.sort_values("pp")
        bar = go.Figure(go.Bar(
            x=ch["pp"], y=ch["label"], orientation="h",
            marker=dict(color=[DECREASE if v < 0 else INCREASE for v in ch["pp"]], cornerradius=4),
            text=[f"{v:+.1f} pts" for v in ch["pp"]], textposition="outside",
            hovertemplate="<b>%{y}</b><br>%{x:+.1f} percentage points<extra></extra>",
        ))
        span = ch["pp"].abs().max() * 1.35
        bar.add_vline(x=0, line=dict(color="#888", width=1))
        bar.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                          plot_bgcolor="rgba(0,0,0,0)", bargap=0.35,
                          xaxis=dict(title="Percentage-point change", range=[-span, span],
                                     gridcolor=GRID, zeroline=False),
                          yaxis=dict(showgrid=False))
        st.plotly_chart(bar, width="stretch")
    with right:
        st.subheader("Data")
        t2 = chk.pivot(index="group", columns="class_of", values="pct").reindex(allg).rename(index=SHORT)
        t2.columns = [str(c) for c in t2.columns]
        t2.index.name = "Class of →"
        st.dataframe(t2.style.format("{:.1f}%"), width="stretch")
        st.download_button("Download CSV", chk.to_csv(index=False).encode(),
                           file_name="stanford_checkall_2027_2030.csv", mime="text/csv")

# --------------------------------------------------------------------------
# Methodology & sources
# --------------------------------------------------------------------------
st.divider()
with st.expander("How to read this data"):
    st.markdown(
        """
- **Two counting methods.** The long-term tab uses the federal (IPEDS) method from
  Stanford's Common Data Set: every student is in exactly one category, multiracial
  non-Hispanic students go in "Two or more races," and anyone Hispanic is counted as
  Hispanic. The since-the-ruling tab uses Stanford's check-all-that-apply count, which
  gives higher numbers for each group. **Don't compare numbers across the two tabs.**
- **2010 category change.** Before fall 2010, multiracial students had to pick one race
  and Pacific Islanders were counted with Asians. Part of the drop from 2009 to 2010
  comes from that change, not from admissions.
- **Unknown race.** The "unknown" share was high in some early years (12.6% in fall 2008),
  which pushes every other group's share down in those years.
- **Fall 2025** is the latest year in the Common Data Set. Fall 2026 is only available
  as Stanford's preliminary check-all-that-apply release.
- **Not causal.** The ruling is marked for reference. Application volume, yield,
  willingness to report race, class size, and COVID-era deferrals also affect these numbers.
        """
    )

st.markdown("**Sources**")
st.markdown(
    """
- Stanford Common Data Set, 2008–09 through 2025–26 (section B2), via
  [Stanford IRDS](https://irds.stanford.edu/data-findings/cds)
- Stanford Common Data Set 2006–07 and 2007–08, via the
  [Stanford Web Archive](https://swap.stanford.edu/was/20110715230924/http://ucomm.stanford.edu/cds/2010.html)
- [Stanford Report: final Class of 2028 data, with Class of 2027](https://news.stanford.edu/stories/2025/01/final-enrollment-data-for-class-of-2028-reported-in-common-data-set)
- [Stanford Report: Class of 2029 enrollment (Nov 2025)](https://news.stanford.edu/stories/2025/11/enrollment-first-year-transfer-class)
- [Stanford Report: Class of 2030 enrollment (Dec 2026)](https://news.stanford.edu/stories/2026/12/undergraduate-enrollment-financial-aid-admissions)
"""
)
