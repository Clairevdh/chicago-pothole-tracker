import streamlit as st
import pandas as pd
import requests
import sqlite3
import folium
from folium.plugins import MarkerCluster
from streamlit_folium import st_folium
from html import escape
from pathlib import Path
from predictor import show_predictor

st.set_page_config(page_title='Chicago Pothole Tracker', page_icon='🚧', layout='wide')
API = 'https://data.cityofchicago.org/resource/v6vf-nfxy.json'
FIELDS = [
    'sr_number',
    'sr_type',
    'status',
    'created_date',
    'closed_date',
    'street_address',
    'zip_code',
    'community_area',
    'latitude',
    'longitude'
]
@st.cache_data(ttl=3600)
def load_data():
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504]
    )
    session.mount("https://", HTTPAdapter(max_retries=retries))

    rows = []
    try:
        while True:
            response = session.get(
                API,
                params={
                    "$select": ",".join(FIELDS),
                    "$where": "lower(sr_type) like '%pothole%' AND created_date >= '2026-01-01T00:00:00' AND created_date < '2027-01-01T00:00:00'",
                    "$order": "sr_number",
                    "$limit": 10000,
                    "$offset": len(rows)
                },
                timeout=60
            )
            response.raise_for_status()
            batch = response.json()
            rows.extend(batch)
            if len(batch) < 10000:
                break

        return pd.DataFrame(rows, columns=FIELDS)

    except requests.RequestException:
        backup = Path(__file__).with_name("backup.csv")
        if backup.exists():
            st.warning("Live city data is unavailable. Showing saved backup data.")
            return pd.read_csv(backup, dtype=str)
        raise
# Votes are stored separately from official city records.
DB = Path(__file__).with_name('votes.db')
def vote_counts():
    with sqlite3.connect(DB) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS votes (report TEXT PRIMARY KEY, total INTEGER NOT NULL)')
        return dict(conn.execute('SELECT report, total FROM votes'))

def add_vote(report):
    with sqlite3.connect(DB) as conn:
        conn.execute('INSERT INTO votes VALUES (?,1) ON CONFLICT(report) DO UPDATE SET total=total+1', (report,))

st.title('🚧 Chicago Pothole Tracker')
st.caption('Explore city reports • Find your neighborhood • Show community support')
page = st.sidebar.radio('Navigate', [
    'Home',
    'Map',
    'Report details',
    'Statistics',
    'Closure Time Predictor'
])

st.sidebar.markdown("---")
st.sidebar.subheader("Stay Updated")

st.sidebar.markdown(
    "[Subscribe to our RSS Feed]"
    "(https://raw.githubusercontent.com/"
    "Clairevdh/chicago-pothole-tracker/main/rss.xml)"
)

st.sidebar.caption("Scheduled updates every six hours.")
st.sidebar.caption('Class project by Melany Ruiz & Claire van den Herik')
st.sidebar.markdown('[Official Chicago 311 data](https://data.cityofchicago.org/d/v6vf-nfxy)')
try:
    df = load_data()
except Exception as exc:
    st.warning('City data could not be loaded. Upload a CSV exported from the Chicago 311 dataset to continue.')
    upload = st.file_uploader('311 CSV', type='csv')
    if upload is None: st.stop()
    df = pd.read_csv(upload, dtype=str)
    df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_')
    if not set(FIELDS).issubset(df.columns):
        st.error('CSV must contain: '+', '.join(FIELDS)); st.stop()
    df = df[df.sr_type.str.contains('pothole',case=False,na=False)]
    df = df[pd.to_datetime(df.created_date,errors='coerce').dt.year.eq(2026)]

# One row represents a service request, not necessarily a unique pothole.
raw_count = len(df)
df = df.dropna(subset=['sr_number']).drop_duplicates('sr_number').copy()
removed_count = raw_count - len(df)
for col in ['latitude','longitude']: df[col] = pd.to_numeric(df[col],errors='coerce')
for col in ['status','street_address','zip_code','community_area']:
    df[col] = df[col].fillna('Unknown').astype(str).str.replace(r'\.0$', '', regex=True)
df['created_date'] = pd.to_datetime(df.created_date,errors='coerce')
# Use only plausible nonnegative closure intervals; missing closure is not zero days.
df['closed_date'] = pd.to_datetime(df.closed_date, errors='coerce')
df['closure_days'] = (df.closed_date - df.created_date).dt.total_seconds() / 86400
df.loc[df.closure_days.lt(0), 'closure_days'] = float('nan')
df['votes'] = df.sr_number.map(vote_counts()).fillna(0).astype(int)
def classify(status):
    s = status.lower()
    if 'complet' in s or 'closed' in s: return 'Completed / closed'
    if 'open' in s or 'progress' in s or 'pending' in s: return 'Open / active'
    return 'Other / unknown'
df['group'] = df.status.map(classify)

st.sidebar.subheader('Filter reports')
status = st.sidebar.multiselect('Status', sorted(df.group.unique()))
area = st.sidebar.selectbox('Community area number', ['All']+sorted(df.community_area.unique()))
search = st.sidebar.text_input('ZIP code or street address')
f = df.copy()
if status: f = f[f.group.isin(status)]
if area != 'All': f = f[f.community_area.eq(area)]
if search: f = f[f.zip_code.str.contains(search,case=False,regex=False)|f.street_address.str.contains(search,case=False,regex=False)]
st.caption(f'2026 reports • {len(f):,} matching records')
if f.empty: st.info('No matching reports. Try changing the filters.'); st.stop()

def metrics():
    a,b,c,d = st.columns(4)
    a.metric('Reports',len(f)); b.metric('Open / active',int(f.group.eq('Open / active').sum())); c.metric('Completed / closed',int(f.group.eq('Completed / closed').sum())); d.metric('Community votes',int(f.votes.sum()))

def table(data):
    st.dataframe(data[['sr_number','street_address','zip_code','status','votes']], hide_index=True, use_container_width=True)

if page == 'Home':
    st.header('Your streets, your community')
    metrics()
    st.write('Built for Chicago residents, drivers and cyclists who need to find reported road hazards and understand how service requests are handled across neighborhoods.')
    st.info('Use the sidebar to find a report, explore the map, or vote on a location that needs attention.')
    st.subheader('Most supported open reports')
    table(f[f.group.eq('Open / active')].sort_values(['votes','created_date'],ascending=False).head(10))
    st.subheader('Recent reports'); table(f.sort_values('created_date',ascending=False).head(10))
elif page == 'Map':
    st.header('Explore the map')
    mapped = f[f.latitude.between(41.6,42.1)&f.longitude.between(-88,-87.4)].sort_values('created_date',ascending=False)
    m = folium.Map(location=[41.88,-87.63],zoom_start=10,tiles='OpenStreetMap')
    cluster = MarkerCluster().add_to(m)
    colors = {'Open / active':'red','Completed / closed':'green','Other / unknown':'gray'}
    for r in mapped.head(2000).itertuples():
        folium.Marker([r.latitude,r.longitude],tooltip=escape(str(r.street_address)),popup=escape(f'{r.sr_number} | {r.status} | Votes: {r.votes}'),icon=folium.Icon(color=colors[r.group])).add_to(cluster)
    st.caption(f'Showing {min(len(mapped),2000):,} of {len(mapped):,} mapped reports; newest first. Red = active, green = completed/closed, gray = other. Filter to narrow results.')
    st_folium(m,height=550,use_container_width=True,returned_objects=[])
elif page == 'Report details':
    st.header('Find a report & vote')
    query = st.text_input('Search report ID or address')
    choices = f[f.sr_number.str.contains(query,case=False,regex=False)|f.street_address.str.contains(query,case=False,regex=False)].sort_values('created_date',ascending=False)
    if choices.empty: st.info('No reports match.'); st.stop()
    labels = dict(zip(choices.sr_number, choices.street_address+' — '+choices.sr_number))
    selected = st.selectbox('Choose report',list(labels),format_func=labels.get)
    r = choices[choices.sr_number.eq(selected)].iloc[0]
    st.subheader(r.street_address)
    st.write('Report ID:',r.sr_number); st.write('Official status:',r.status); st.write('ZIP / community area:',r.zip_code,r.community_area); st.write('Created:',str(r.created_date)); st.write('Closed:',str(r.closed_date) if pd.notna(r.closed_date) else 'Not recorded')
    st.metric('Community votes',int(r.votes))
    voted = st.session_state.setdefault('voted',set())
    if st.button('Vote for more attention',disabled=selected in voted or r.group=='Completed / closed'):
        add_vote(selected); voted.add(selected); st.rerun()
    st.caption('Votes are part of this class project only. They do not notify the city or change repair priorities. One vote per report per browser session.')
elif page == 'Closure Time Predictor':
    show_predictor()

else:
    st.header('Pothole statistics'); metrics()
    source = 'Source: City of Chicago 311 Service Requests, 2026; current filters applied.'
    st.subheader('1. Where are the most pothole reports?')
    counts = f[f.community_area.ne('Unknown')].community_area.value_counts().head(15).rename_axis('Community area').reset_index(name='Reports')
    if not counts.empty:
        st.bar_chart(counts, x='Community area', y='Reports')
        st.write(f"Takeaway: Area {counts.iloc[0,0]} has the most reports in this selection ({counts.iloc[0,1]:,}). Report volume is not a per-capita hazard rate.")
    st.caption(source)
    st.subheader('2. How long do closed requests take?')
    # Compare medians rather than means to reduce the effect of unusually long cases.
    closed = f[f.group.eq('Completed / closed') & f.closure_days.notna() & f.community_area.ne('Unknown')]
    duration = closed.groupby('community_area').closure_days.agg(['median','count'])
    duration = duration[duration['count'].ge(20)].sort_values('median',ascending=False)
    if not duration.empty:
        chart = duration.head(15).reset_index().rename(columns={'community_area':'Community area','median':'Median days to closure','count':'Closed requests'})
        st.bar_chart(chart,x='Community area',y='Median days to closure')
        st.dataframe(chart,hide_index=True)
        st.write(f"Takeaway: Among areas with at least 20 valid closed requests, area {duration.index[0]} has the longest median closure time ({duration.iloc[0]['median']:.1f} days). Investigate differences before concluding unfairness.")
    else: st.info('Not enough valid closed requests for this comparison (minimum 20 per area).')
    st.caption(source+' Closure is not proof of repair; open requests are excluded.')
    st.subheader('3. When are requests most frequent?')
    monthly = f.dropna(subset=['created_date']).groupby(f.created_date.dt.strftime('%Y-%m')).size().rename_axis('Month').reset_index(name='Reports')
    if not monthly.empty:
        st.line_chart(monthly,x='Month',y='Reports')
        peak = monthly.loc[monthly.Reports.idxmax()]
        st.write(f"Takeaway: {peak['Month']} has the highest recorded monthly volume ({peak['Reports']:,}). The current month may be incomplete.")
    st.caption(source)
    st.subheader('Data quality and limitations')
    st.write(f'Loaded {raw_count:,} source rows; removed {removed_count:,} rows with missing or duplicate IDs. In the cleaned dataset, {df.community_area.eq("Unknown").sum():,} have unknown community areas and {df.latitude.isna().sum():,} have missing or invalid latitude.')
    st.write('Reporting behavior, population, road mileage, weather and workload may differ by neighborhood. These charts do not establish causal disparities. Open requests are excluded from closure-time comparisons, which can bias results toward faster cases.')
    st.markdown('[Official source: Chicago 311 Service Requests](https://data.cityofchicago.org/d/v6vf-nfxy)')
    st.subheader('Recommended actions')
    st.write('Residents: search your address and check official status before filing a duplicate request. City planners: investigate areas with high report volume or long closure times; compare against road mileage and population before allocating resources.')
    st.subheader('Most voted reports'); table(f.sort_values('votes',ascending=False).head(10))
    st.download_button('Download filtered data',f.to_csv(index=False),'pothole_reports.csv','text/csv')

st.divider()
st.caption('Unofficial educational project. Reports are not a complete inventory of potholes. A closed request does not necessarily mean a pothole was repaired.')
